"""Prometheus metrics middleware."""
import time, re, logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)

try:
    from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST
    REQUEST_COUNT = Counter("neurostack_requests_total", "Total requests", ["method", "endpoint", "status"])
    REQUEST_LATENCY = Histogram("neurostack_request_duration_seconds", "Request duration", ["method", "endpoint"],
                                 buckets=[.01, .05, .1, .25, .5, 1, 2.5, 5, 10])
    ACTIVE_REQUESTS = Gauge("neurostack_active_requests", "Active requests")
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False


class PrometheusMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if not PROMETHEUS_AVAILABLE or request.url.path == "/metrics":
            return await call_next(request)
        ACTIVE_REQUESTS.inc()
        start = time.time()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            path = re.sub(r"/[0-9a-f-]{36}", "/{id}", request.url.path)
            path = re.sub(r"/\d+", "/{id}", path)
            REQUEST_COUNT.labels(method=request.method, endpoint=path, status=str(status)).inc()
            REQUEST_LATENCY.labels(method=request.method, endpoint=path).observe(time.time() - start)
            ACTIVE_REQUESTS.dec()


def metrics_endpoint():
    if not PROMETHEUS_AVAILABLE:
        return Response("# prometheus_client not installed\n", media_type="text/plain")
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
