from datetime import datetime, timedelta, timezone
import secrets
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
import httpx
import jwt
from loguru import logger
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    generate_otp_code,
    hash_otp_code,
    hash_password,
    verify_otp_code,
    verify_password,
)
from app.db.session import get_db
from app.models.entities import (
    CandidateProfile,
    JobPreference,
    NotificationPreference,
    User,
)
from app.notifications.email import send_password_reset_email, send_verification_email
from app.schemas.api import (
    EmailActionRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserResponse,
    VerifyEmailRequest,
)

router = APIRouter(prefix="/auth", tags=["auth"])


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _auth_action_url(action: str, email: str, code: str) -> str:
    base = get_settings().FRONTEND_URL.rstrip("/")
    query = urlencode({"action": action, "email": email, "code": code})
    return f"{base}/login?{query}"


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(payload: RegisterRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    email_norm = payload.email.lower().strip()
    existing = await db.scalar(select(User).where(User.email == email_norm))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email is already registered",
        )

    code = generate_otp_code()
    user = User(
        email=email_norm,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name.strip(),
        role="user",
        is_verified=False,
        verification_code_hash=hash_otp_code(email_norm, "verify", code),
        verification_expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    db.add(user)
    await db.flush()

    db.add(CandidateProfile(user_id=user.id))
    db.add(JobPreference(user_id=user.id))
    db.add(NotificationPreference(user_id=user.id, notification_email=user.email))
    await db.commit()

    verify_url = _auth_action_url("verify", user.email, code)
    email_res = await send_verification_email(user.email, user.full_name, code, verify_url)
    if not email_res.success and email_res.error:
        logger.info(f"Verification email not sent for {user.email}: {email_res.error}")

    require_verify = get_settings().effective_require_email_verification
    token = "" if require_verify else create_access_token(user.id, extra_claims={"role": user.role})
    return TokenResponse(
        access_token=token,
        is_verified=user.is_verified,
        verification_email_sent=email_res.success,
    )


@router.post("/login", response_model=TokenResponse)
async def login(payload: LoginRequest, db: AsyncSession = Depends(get_db)) -> TokenResponse:
    user = await db.scalar(select(User).where(User.email == payload.email.lower().strip()))
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is inactive")
    if not user.is_verified:
        now = datetime.now(timezone.utc)
        expires_at = _ensure_utc(user.verification_expires_at)
        sent_fresh = False
        if expires_at is None or expires_at < now:
            code = generate_otp_code()
            user.verification_code_hash = hash_otp_code(user.email, "verify", code)
            user.verification_expires_at = now + timedelta(minutes=30)
            await db.commit()
            verify_url = _auth_action_url("verify", user.email, code)
            res = await send_verification_email(user.email, user.full_name, code, verify_url)
            sent_fresh = res.success
        detail = (
            "Email not verified. We sent a fresh 6-digit verification code via Brevo."
            if sent_fresh
            else "Email not verified. Enter the 6-digit verification code sent to your email or click Resend."
        )
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)

    token = create_access_token(user.id, extra_claims={"role": user.role})
    return TokenResponse(access_token=token, is_verified=user.is_verified)


@router.post("/verify-email", response_model=MessageResponse)
async def verify_email(
    payload: VerifyEmailRequest, db: AsyncSession = Depends(get_db)
) -> MessageResponse:
    email_norm = payload.email.lower().strip()
    user = await db.scalar(select(User).where(User.email == email_norm))
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification code or email",
        )
    if user.is_verified:
        return MessageResponse(
            message="Email is already verified.",
            verified=True,
            access_token=create_access_token(user.id, extra_claims={"role": user.role}),
        )

    expires_at = _ensure_utc(user.verification_expires_at)
    if expires_at is None or expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Verification code expired. Request a new code.",
        )
    if not verify_otp_code(email_norm, "verify", payload.code, user.verification_code_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid verification code or email",
        )

    user.is_verified = True
    user.verified_at = datetime.now(timezone.utc)
    user.verification_code_hash = None
    user.verification_expires_at = None
    await db.commit()
    token = create_access_token(user.id, extra_claims={"role": user.role})
    return MessageResponse(
        message="Email verified successfully.",
        verified=True,
        access_token=token,
    )


@router.post("/resend-verification", response_model=MessageResponse)
async def resend_verification(
    payload: EmailActionRequest, db: AsyncSession = Depends(get_db)
) -> MessageResponse:
    email_norm = payload.email.lower().strip()
    user = await db.scalar(select(User).where(User.email == email_norm))
    email_sent = False
    if user is not None and user.is_active and not user.is_verified:
        code = generate_otp_code()
        user.verification_code_hash = hash_otp_code(email_norm, "verify", code)
        user.verification_expires_at = datetime.now(timezone.utc) + timedelta(minutes=30)
        await db.commit()
        verify_url = _auth_action_url("verify", user.email, code)
        res = await send_verification_email(user.email, user.full_name, code, verify_url)
        email_sent = res.success
        if not res.success and res.error:
            logger.warning(f"Resend verification failed for {user.email}: {res.error}")

    return MessageResponse(
        message="If your account needs verification, a 6-digit code was sent via Brevo.",
        email_sent=email_sent,
    )


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    payload: EmailActionRequest, db: AsyncSession = Depends(get_db)
) -> MessageResponse:
    email_norm = payload.email.lower().strip()
    user = await db.scalar(select(User).where(User.email == email_norm))
    email_sent = False
    if user is not None and user.is_active:
        code = generate_otp_code()
        user.reset_code_hash = hash_otp_code(email_norm, "reset", code)
        user.reset_expires_at = datetime.now(timezone.utc) + timedelta(minutes=15)
        await db.commit()
        reset_url = _auth_action_url("reset", user.email, code)
        res = await send_password_reset_email(user.email, user.full_name, code, reset_url)
        email_sent = res.success
        if not res.success and res.error:
            logger.warning(f"Password reset email failed for {user.email}: {res.error}")

    return MessageResponse(
        message="If an account with that email exists, a 6-digit password reset code was sent.",
        email_sent=email_sent,
    )


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    payload: ResetPasswordRequest, db: AsyncSession = Depends(get_db)
) -> MessageResponse:
    email_norm = payload.email.lower().strip()
    user = await db.scalar(select(User).where(User.email == email_norm))
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid reset code or email",
        )

    expires_at = _ensure_utc(user.reset_expires_at)
    if expires_at is None or expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reset code expired. Request a new reset code.",
        )
    if not verify_otp_code(email_norm, "reset", payload.code, user.reset_code_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid reset code or email",
        )

    user.hashed_password = hash_password(payload.new_password)
    user.reset_code_hash = None
    user.reset_expires_at = None
    if not user.is_verified:
        user.is_verified = True
        user.verified_at = datetime.now(timezone.utc)
        user.verification_code_hash = None
        user.verification_expires_at = None
    await db.commit()
    return MessageResponse(message="Password reset successfully. You can now sign in.", verified=True)


@router.get("/me", response_model=UserResponse)
async def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        role=current_user.role,
        is_active=current_user.is_active,
        is_verified=current_user.is_verified,
        created_at=current_user.created_at,
    )


@router.get("/providers")
async def auth_providers() -> dict[str, bool]:
    settings = get_settings()
    return {
        "google_enabled": bool(settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET),
        "brevo_enabled": bool(settings.BREVO_API_KEY),
    }


@router.get("/google/login")
async def google_login(mode: str = Query(default="login")) -> RedirectResponse:
    settings = get_settings()
    frontend_login = f"{settings.FRONTEND_URL.rstrip('/')}/login"
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        return RedirectResponse(
            url=f"{frontend_login}?error=google_not_configured",
            status_code=status.HTTP_302_FOUND,
        )

    state = create_access_token(
        "google-oauth",
        expires_delta=timedelta(minutes=10),
        extra_claims={
            "purpose": "google_oauth",
            "mode": "register" if mode == "register" else "login",
            "nonce": secrets.token_urlsafe(12),
        },
    )
    params = urlencode(
        {
            "client_id": settings.GOOGLE_CLIENT_ID,
            "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        }
    )
    return RedirectResponse(
        url=f"https://accounts.google.com/o/oauth2/v2/auth?{params}",
        status_code=status.HTTP_302_FOUND,
    )


@router.get("/google/callback")
async def google_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> RedirectResponse:
    settings = get_settings()
    frontend_login = f"{settings.FRONTEND_URL.rstrip('/')}/login"

    if error or not code or not state:
        return RedirectResponse(
            url=f"{frontend_login}?error=google_cancelled",
            status_code=status.HTTP_302_FOUND,
        )
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        return RedirectResponse(
            url=f"{frontend_login}?error=google_not_configured",
            status_code=status.HTTP_302_FOUND,
        )

    try:
        state_payload = decode_access_token(state)
        if state_payload.get("purpose") != "google_oauth":
            raise ValueError("Invalid OAuth state purpose")
    except (jwt.PyJWTError, ValueError):
        return RedirectResponse(
            url=f"{frontend_login}?error=google_invalid_state",
            status_code=status.HTTP_302_FOUND,
        )

    try:
        async with httpx.AsyncClient(timeout=15.0) as http_client:
            token_resp = await http_client.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": settings.GOOGLE_CLIENT_ID,
                    "client_secret": settings.GOOGLE_CLIENT_SECRET,
                    "redirect_uri": settings.GOOGLE_REDIRECT_URI,
                    "grant_type": "authorization_code",
                },
            )
            token_resp.raise_for_status()
            google_access_token = token_resp.json().get("access_token")
            if not google_access_token:
                raise ValueError("Missing Google access token")

            info_resp = await http_client.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {google_access_token}"},
            )
            info_resp.raise_for_status()
            profile = info_resp.json()
    except Exception as exc:
        logger.warning(f"Google OAuth exchange failed: {exc}")
        return RedirectResponse(
            url=f"{frontend_login}?error=google_auth_failed",
            status_code=status.HTTP_302_FOUND,
        )

    email_raw = (profile.get("email") or "").lower().strip()
    sub = str(profile.get("sub") or "").strip()
    if not email_raw or not sub or not profile.get("email_verified"):
        return RedirectResponse(
            url=f"{frontend_login}?error=google_unverified_email",
            status_code=status.HTTP_302_FOUND,
        )

    user = await db.scalar(
        select(User).where(or_(User.google_sub == sub, User.email == email_raw))
    )
    if user is None:
        user = User(
            email=email_raw,
            hashed_password=hash_password(secrets.token_urlsafe(32)),
            full_name=str(profile.get("name") or "").strip(),
            role="user",
            auth_provider="google",
            google_sub=sub,
            is_verified=True,
            verified_at=datetime.now(timezone.utc),
        )
        db.add(user)
        await db.flush()
        db.add(CandidateProfile(user_id=user.id))
        db.add(JobPreference(user_id=user.id))
        db.add(NotificationPreference(user_id=user.id, notification_email=user.email))
        await db.commit()
    else:
        if not user.is_active:
            return RedirectResponse(
                url=f"{frontend_login}?error=user_inactive",
                status_code=status.HTTP_302_FOUND,
            )
        changed = False
        if not user.google_sub:
            user.google_sub = sub
            changed = True
        if not user.is_verified:
            user.is_verified = True
            user.verified_at = datetime.now(timezone.utc)
            user.verification_code_hash = None
            user.verification_expires_at = None
            changed = True
        if not user.full_name and profile.get("name"):
            user.full_name = str(profile["name"]).strip()
            changed = True
        if changed:
            await db.commit()

    app_token = create_access_token(user.id, extra_claims={"role": user.role})
    return RedirectResponse(
        url=f"{frontend_login}#google_token={app_token}",
        status_code=status.HTTP_302_FOUND,
    )
