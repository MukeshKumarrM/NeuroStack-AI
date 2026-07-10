"""
Security middleware: rate limiting, request size limits,
security headers, CORS hardening.
"""
import time
import logging
from collections import defaultdict
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response, JSONResponse

logger = logging.getLogger(__name__)

# Simple in-process rate limiter (use Redis in production for multi-worker)
_RATE_STORE: dict = defaultdict(list)
RATE_LIMIT_WINDOW = 60        # seconds
RATE_LIMIT_MAX = 300          # requests per window per IP
AUTH_RATE_LIMIT_MAX = 10      # stricter for auth endpoints


class SecurityMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        client_ip = request.client.host if request.client else "unknown"

        # ── Rate limiting ────────────────────────────────────────────────────
        now = time.time()
        window_start = now - RATE_LIMIT_WINDOW

        key = f"{client_ip}:{path[:30]}"
        _RATE_STORE[key] = [t for t in _RATE_STORE[key] if t > window_start]

        # Stricter limit for auth endpoints
        limit = AUTH_RATE_LIMIT_MAX if "/auth/" in path else RATE_LIMIT_MAX

        if len(_RATE_STORE[key]) >= limit:
            logger.warning(f"Rate limit exceeded: {client_ip} on {path}")
            return JSONResponse(
                {"detail": "Too many requests. Please slow down."},
                status_code=429,
                headers={"Retry-After": "60"},
            )
        _RATE_STORE[key].append(now)

        # ── Request size limit ───────────────────────────────────────────────
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > 600 * 1024 * 1024:  # 600MB hard cap
            return JSONResponse({"detail": "Request body too large"}, status_code=413)

        # ── Process request ──────────────────────────────────────────────────
        response = await call_next(request)

        # ── Security headers ─────────────────────────────────────────────────
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"

        if request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

        # Don't expose server info
        response.headers.__delitem__("server") if "server" in response.headers else None

        return response
