from fastapi import APIRouter, Depends, HTTPException, status, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from pydantic import BaseModel, EmailStr
from typing import Optional
from database import get_db
from models.models import User, UserRole, Notification
from services.auth import (
    hash_password, verify_password, create_access_token,
    create_refresh_token, decode_token, get_current_user
)
import uuid
import logging

router = APIRouter()
logger = logging.getLogger(__name__)


# ─── Schemas ──────────────────────────────────────────────────────────────────

class RegisterRequest(BaseModel):
    email: EmailStr
    username: str
    full_name: str
    password: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: dict

class UserResponse(BaseModel):
    id: str
    email: str
    username: str
    full_name: str
    role: str
    avatar_url: Optional[str]
    is_verified: bool
    created_at: str

class UpdateProfileRequest(BaseModel):
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None
    username: Optional[str] = None

class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _user_dict(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "full_name": user.full_name,
        "role": user.role.value,
        "avatar_url": user.avatar_url,
        "is_verified": user.is_verified,
        "created_at": str(user.created_at),
    }

def _create_welcome_notification(user: User, db: Session):
    notif = Notification(
        id=str(uuid.uuid4()),
        user_id=user.id,
        title="Welcome to NeuroStack AI!",
        message="Start by creating a project, uploading a dataset, and training your first model.",
        type="info",
    )
    db.add(notif)
    db.commit()


# ─── Registration & Login ─────────────────────────────────────────────────────

@router.post("/register", response_model=TokenResponse)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == data.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    if db.query(User).filter(User.username == data.username).first():
        raise HTTPException(status_code=400, detail="Username already taken")

    user = User(
        id=str(uuid.uuid4()),
        email=data.email,
        username=data.username,
        full_name=data.full_name,
        hashed_password=hash_password(data.password),
        role=UserRole.editor,
        is_active=True,
        is_verified=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    _create_welcome_notification(user, db)

    # Send verification email asynchronously
    try:
        from services.email import send_verification_email
        token = create_access_token({"sub": user.id, "purpose": "verify_email"})
        send_verification_email(user.email, user.full_name, token)
    except Exception as e:
        logger.warning(f"Verification email failed: {e}")

    return TokenResponse(
        access_token=create_access_token({"sub": user.id}),
        refresh_token=create_refresh_token({"sub": user.id}),
        user=_user_dict(user),
    )


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email, User.is_active == True).first()
    if not user or not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    return TokenResponse(
        access_token=create_access_token({"sub": user.id}),
        refresh_token=create_refresh_token({"sub": user.id}),
        user=_user_dict(user),
    )


@router.post("/refresh")
def refresh_token(body: dict, db: Session = Depends(get_db)):
    token = body.get("refresh_token")
    if not token:
        raise HTTPException(status_code=400, detail="Refresh token required")
    payload = decode_token(token)
    if payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid token type")
    user = db.query(User).filter(User.id == payload["sub"]).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return {
        "access_token": create_access_token({"sub": user.id}),
        "token_type": "bearer",
    }


# ─── Me & Profile ─────────────────────────────────────────────────────────────

@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return _user_dict(current_user)


@router.patch("/me")
def update_profile(data: UpdateProfileRequest, db: Session = Depends(get_db),
                   current_user: User = Depends(get_current_user)):
    if data.full_name is not None:
        current_user.full_name = data.full_name
    if data.avatar_url is not None:
        current_user.avatar_url = data.avatar_url
    if data.username is not None:
        existing = db.query(User).filter(
            User.username == data.username, User.id != current_user.id
        ).first()
        if existing:
            raise HTTPException(status_code=400, detail="Username already taken")
        current_user.username = data.username
    db.commit()
    db.refresh(current_user)
    return _user_dict(current_user)


@router.post("/me/change-password")
def change_password(data: ChangePasswordRequest, db: Session = Depends(get_db),
                    current_user: User = Depends(get_current_user)):
    if not current_user.hashed_password:
        raise HTTPException(status_code=400, detail="No password set (OAuth account)")
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(status_code=401, detail="Current password is incorrect")
    current_user.hashed_password = hash_password(data.new_password)
    db.commit()
    return {"message": "Password changed successfully"}


# ─── Email verification ───────────────────────────────────────────────────────

@router.get("/verify-email")
def verify_email(token: str, db: Session = Depends(get_db)):
    try:
        payload = decode_token(token)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or expired verification link")
    if payload.get("purpose") != "verify_email":
        raise HTTPException(status_code=400, detail="Invalid token purpose")
    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_verified = True
    db.commit()
    return {"message": "Email verified successfully"}


# ─── Password Reset ───────────────────────────────────────────────────────────

@router.post("/forgot-password")
def forgot_password(body: dict, db: Session = Depends(get_db)):
    email = body.get("email")
    user = db.query(User).filter(User.email == email).first()
    if user:
        try:
            from services.email import send_password_reset_email
            token = create_access_token(
                {"sub": user.id, "purpose": "reset_password"},
                # 1-hour expiry handled by short ACCESS_TOKEN_EXPIRE_MINUTES if set
            )
            send_password_reset_email(user.email, user.full_name, token)
        except Exception as e:
            logger.warning(f"Password reset email failed: {e}")
    # Always return success (prevent email enumeration)
    return {"message": "If an account with that email exists, a reset link has been sent."}


@router.post("/reset-password")
def reset_password(body: dict, db: Session = Depends(get_db)):
    token = body.get("token")
    new_password = body.get("password")
    if not token or not new_password:
        raise HTTPException(status_code=400, detail="Token and password required")
    try:
        payload = decode_token(token)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid or expired reset link")
    if payload.get("purpose") != "reset_password":
        raise HTTPException(status_code=400, detail="Invalid token purpose")
    user = db.query(User).filter(User.id == payload.get("sub")).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.hashed_password = hash_password(new_password)
    db.commit()
    return {"message": "Password reset successfully"}


# ─── OAuth — Google ───────────────────────────────────────────────────────────

@router.get("/oauth/google")
def oauth_google_redirect():
    from config import settings
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=501, detail="Google OAuth not configured")
    params = (
        "https://accounts.google.com/o/oauth2/v2/auth"
        f"?client_id={settings.GOOGLE_CLIENT_ID}"
        "&redirect_uri={frontend}/api/auth/oauth/google/callback"
        "&response_type=code&scope=openid%20email%20profile"
    ).format(frontend="http://localhost:8000")
    return RedirectResponse(url=params)


@router.get("/oauth/google/callback")
async def oauth_google_callback(code: str, db: Session = Depends(get_db)):
    from config import settings
    import httpx
    if not settings.GOOGLE_CLIENT_ID:
        raise HTTPException(status_code=501, detail="Google OAuth not configured")

    async with httpx.AsyncClient() as client:
        token_res = await client.post("https://oauth2.googleapis.com/token", data={
            "client_id": settings.GOOGLE_CLIENT_ID,
            "client_secret": settings.GOOGLE_CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": "http://localhost:8000/api/auth/oauth/google/callback",
        })
        token_data = token_res.json()
        if "error" in token_data:
            raise HTTPException(status_code=400, detail=token_data["error"])

        user_res = await client.get(
            "https://www.googleapis.com/oauth2/v2/userinfo",
            headers={"Authorization": f"Bearer {token_data['access_token']}"},
        )
        google_user = user_res.json()

    google_id = google_user.get("id")
    email = google_user.get("email")

    user = db.query(User).filter(User.google_id == google_id).first()
    if not user:
        user = db.query(User).filter(User.email == email).first()
        if user:
            user.google_id = google_id
        else:
            username = email.split("@")[0].replace(".", "_")[:30]
            if db.query(User).filter(User.username == username).first():
                username = username + "_" + str(uuid.uuid4())[:4]
            user = User(
                id=str(uuid.uuid4()),
                email=email,
                username=username,
                full_name=google_user.get("name", email),
                avatar_url=google_user.get("picture"),
                google_id=google_id,
                is_active=True,
                is_verified=True,
            )
            db.add(user)
            db.commit()
            _create_welcome_notification(user, db)
        db.commit()
        db.refresh(user)

    access_token = create_access_token({"sub": user.id})
    refresh_token = create_refresh_token({"sub": user.id})
    # Redirect to frontend with tokens
    from config import settings as cfg
    return RedirectResponse(
        url=f"{cfg.FRONTEND_URL}/auth/callback?access_token={access_token}&refresh_token={refresh_token}"
    )


# ─── OAuth — GitHub ───────────────────────────────────────────────────────────

@router.get("/oauth/github")
def oauth_github_redirect():
    from config import settings
    if not settings.GITHUB_CLIENT_ID:
        raise HTTPException(status_code=501, detail="GitHub OAuth not configured")
    url = (
        f"https://github.com/login/oauth/authorize"
        f"?client_id={settings.GITHUB_CLIENT_ID}"
        "&scope=user:email"
        "&redirect_uri=http://localhost:8000/api/auth/oauth/github/callback"
    )
    return RedirectResponse(url=url)


@router.get("/oauth/github/callback")
async def oauth_github_callback(code: str, db: Session = Depends(get_db)):
    from config import settings
    import httpx
    if not settings.GITHUB_CLIENT_ID:
        raise HTTPException(status_code=501, detail="GitHub OAuth not configured")

    async with httpx.AsyncClient() as client:
        token_res = await client.post(
            "https://github.com/login/oauth/access_token",
            data={
                "client_id": settings.GITHUB_CLIENT_ID,
                "client_secret": settings.GITHUB_CLIENT_SECRET,
                "code": code,
            },
            headers={"Accept": "application/json"},
        )
        access_token = token_res.json().get("access_token")
        if not access_token:
            raise HTTPException(status_code=400, detail="GitHub OAuth failed")

        user_res = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
        )
        github_user = user_res.json()

        email_res = await client.get(
            "https://api.github.com/user/emails",
            headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
        )
        emails = email_res.json()
        primary_email = next((e["email"] for e in emails if e.get("primary")), None)
        if not primary_email:
            primary_email = github_user.get("email") or f"gh_{github_user['id']}@github.local"

    github_id = str(github_user["id"])
    user = db.query(User).filter(User.github_id == github_id).first()
    if not user:
        user = db.query(User).filter(User.email == primary_email).first()
        if user:
            user.github_id = github_id
        else:
            username = (github_user.get("login") or "user")[:30]
            if db.query(User).filter(User.username == username).first():
                username = username + "_" + str(uuid.uuid4())[:4]
            user = User(
                id=str(uuid.uuid4()),
                email=primary_email,
                username=username,
                full_name=github_user.get("name") or github_user.get("login", "User"),
                avatar_url=github_user.get("avatar_url"),
                github_id=github_id,
                is_active=True,
                is_verified=True,
            )
            db.add(user)
            db.commit()
            _create_welcome_notification(user, db)
        db.commit()
        db.refresh(user)

    ns_access = create_access_token({"sub": user.id})
    ns_refresh = create_refresh_token({"sub": user.id})
    from config import settings as cfg
    return RedirectResponse(
        url=f"{cfg.FRONTEND_URL}/auth/callback?access_token={ns_access}&refresh_token={ns_refresh}"
    )


# ─── OAuth — Microsoft ────────────────────────────────────────────────────────

@router.get("/oauth/microsoft")
def oauth_microsoft_redirect():
    from config import settings
    if not settings.MICROSOFT_CLIENT_ID:
        raise HTTPException(status_code=501, detail="Microsoft OAuth not configured. Set MICROSOFT_CLIENT_ID.")
    tenant = settings.MICROSOFT_TENANT_ID
    url = (
        f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/authorize"
        f"?client_id={settings.MICROSOFT_CLIENT_ID}"
        "&response_type=code"
        "&redirect_uri=http://localhost:8000/api/auth/oauth/microsoft/callback"
        "&scope=openid%20email%20profile%20User.Read"
        "&response_mode=query"
    )
    return RedirectResponse(url=url)


@router.get("/oauth/microsoft/callback")
async def oauth_microsoft_callback(code: str, db: Session = Depends(get_db)):
    from config import settings
    import httpx
    if not settings.MICROSOFT_CLIENT_ID:
        raise HTTPException(status_code=501, detail="Microsoft OAuth not configured")

    tenant = settings.MICROSOFT_TENANT_ID
    async with httpx.AsyncClient() as client:
        token_res = await client.post(
            f"https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token",
            data={
                "client_id": settings.MICROSOFT_CLIENT_ID,
                "client_secret": settings.MICROSOFT_CLIENT_SECRET,
                "code": code,
                "grant_type": "authorization_code",
                "redirect_uri": "http://localhost:8000/api/auth/oauth/microsoft/callback",
                "scope": "openid email profile User.Read",
            },
        )
        token_data = token_res.json()
        if "error" in token_data:
            raise HTTPException(status_code=400, detail=token_data.get("error_description", token_data["error"]))

        user_res = await client.get(
            "https://graph.microsoft.com/v1.0/me",
            headers={"Authorization": f"Bearer {token_data['access_token']}"},
        )
        ms_user = user_res.json()

    ms_id = ms_user.get("id")
    email = ms_user.get("mail") or ms_user.get("userPrincipalName", "")
    full_name = ms_user.get("displayName", email)

    user = db.query(User).filter(User.microsoft_id == ms_id).first()
    if not user:
        user = db.query(User).filter(User.email == email).first()
        if user:
            user.microsoft_id = ms_id
        else:
            username = email.split("@")[0].replace(".", "_")[:30]
            if db.query(User).filter(User.username == username).first():
                username = username + "_" + str(uuid.uuid4())[:4]
            user = User(
                id=str(uuid.uuid4()),
                email=email,
                username=username,
                full_name=full_name,
                microsoft_id=ms_id,
                is_active=True,
                is_verified=True,
            )
            db.add(user)
            db.commit()
            _create_welcome_notification(user, db)
        db.commit()
        db.refresh(user)

    access_token = create_access_token({"sub": user.id})
    refresh_token = create_refresh_token({"sub": user.id})
    from config import settings as cfg
    return RedirectResponse(
        url=f"{cfg.FRONTEND_URL}/auth/callback?access_token={access_token}&refresh_token={refresh_token}"
    )


# ─── Two-Factor Authentication (TOTP) ────────────────────────────────────────

@router.post("/2fa/setup")
def setup_2fa(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Generate a TOTP secret and return QR code URI."""
    try:
        import pyotp, qrcode, base64
        from io import BytesIO
    except ImportError:
        raise HTTPException(
            status_code=501,
            detail="2FA requires pyotp and qrcode. pip install pyotp qrcode[pil]"
        )

    secret = pyotp.random_base32()
    totp = pyotp.TOTP(secret)
    uri = totp.provisioning_uri(
        name=current_user.email,
        issuer_name="NeuroStack AI"
    )

    # Generate QR code as base64 PNG
    img = qrcode.make(uri)
    buf = BytesIO()
    img.save(buf, format="PNG")
    qr_b64 = base64.b64encode(buf.getvalue()).decode()

    # Store secret temporarily (not enabled until verified)
    current_user.totp_secret = secret
    db.commit()

    return {
        "secret": secret,
        "uri": uri,
        "qr_code": f"data:image/png;base64,{qr_b64}",
        "message": "Scan the QR code with your authenticator app, then verify with /2fa/verify"
    }


@router.post("/2fa/verify")
def verify_2fa(
    body: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Verify a TOTP code and enable 2FA on the account."""
    code = body.get("code", "")
    try:
        import pyotp
    except ImportError:
        raise HTTPException(status_code=501, detail="pyotp not installed")

    if not current_user.totp_secret:
        raise HTTPException(status_code=400, detail="Run /2fa/setup first")

    totp = pyotp.TOTP(current_user.totp_secret)
    if not totp.verify(code, valid_window=1):
        raise HTTPException(status_code=400, detail="Invalid or expired code")

    current_user.totp_enabled = True
    db.commit()
    return {"message": "Two-factor authentication enabled", "totp_enabled": True}


@router.post("/2fa/disable")
def disable_2fa(
    body: dict,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Disable 2FA after verifying a code."""
    code = body.get("code", "")
    if not current_user.totp_enabled:
        raise HTTPException(status_code=400, detail="2FA is not enabled")

    try:
        import pyotp
        totp = pyotp.TOTP(current_user.totp_secret)
        if not totp.verify(code, valid_window=1):
            raise HTTPException(status_code=400, detail="Invalid code")
    except ImportError:
        raise HTTPException(status_code=501, detail="pyotp not installed")

    current_user.totp_enabled = False
    current_user.totp_secret = None
    db.commit()
    return {"message": "Two-factor authentication disabled"}


@router.post("/2fa/validate")
def validate_2fa_login(body: dict, db: Session = Depends(get_db)):
    """
    Called after password login when totp_enabled=True.
    Body: { "user_id": "...", "code": "123456" }
    Returns full tokens if valid.
    """
    user_id = body.get("user_id")
    code = body.get("code", "")

    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
    if not user or not user.totp_enabled or not user.totp_secret:
        raise HTTPException(status_code=400, detail="2FA not configured for this user")

    try:
        import pyotp
        totp = pyotp.TOTP(user.totp_secret)
        if not totp.verify(code, valid_window=1):
            raise HTTPException(status_code=401, detail="Invalid 2FA code")
    except ImportError:
        raise HTTPException(status_code=501, detail="pyotp not installed")

    return {
        "access_token": create_access_token({"sub": user.id}),
        "refresh_token": create_refresh_token({"sub": user.id}),
        "token_type": "bearer",
        "user": _user_dict(user),
    }


@router.get("/me/2fa-status")
def get_2fa_status(current_user: User = Depends(get_current_user)):
    return {
        "totp_enabled": current_user.totp_enabled or False,
        "has_secret": current_user.totp_secret is not None,
    }
