"""Authentication, session management, account deletion, and RBAC admin overview."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.core.config import get_settings
from app.core.security import (
    _decode_token,
    _extract_token,
    check_rate_limit,
    clear_auth_cookie,
    create_access_token,
    get_current_user,
    hash_password,
    require_admin,
    set_auth_cookie,
    verify_password,
)
from app.db.users import get_user_repo
from app.schemas.api import AuthResponse, LoginRequest, RegisterRequest, UserProfile
from app.services.file_service import get_file_service

router = APIRouter(prefix="/api", tags=["Auth & RBAC"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/auth/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(req: RegisterRequest, request: Request, response: Response) -> AuthResponse:
    settings = get_settings()
    if not settings.allow_public_registration:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is disabled on this server.",
        )

    check_rate_limit(f"register:{_client_ip(request)}")

    repo = get_user_repo()
    # First account on a fresh local instance receives 'admin' role; subsequent users receive 'user'.
    role = "admin" if repo.count_users() == 0 else "user"
    user = repo.create(
        email=str(req.email),
        full_name=req.full_name,
        password_hash=hash_password(req.password),
        role=role,
    )
    token = create_access_token(user_id=user["id"], role=user["role"])
    set_auth_cookie(response, token)
    return AuthResponse(user=UserProfile(**user), message="Account created and signed in.")


@router.post("/auth/login", response_model=AuthResponse)
async def login(req: LoginRequest, request: Request, response: Response) -> AuthResponse:
    check_rate_limit(f"login:{_client_ip(request)}")
    check_rate_limit(f"login_email:{str(req.email).strip().lower()}")

    repo = get_user_repo()
    user_record = repo.get_by_email_with_secret(str(req.email))
    # Generic error message prevents user-enumeration attacks
    if not user_record or not verify_password(req.password, user_record["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )
    if not user_record["is_active"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is disabled.",
        )

    public_user = {k: v for k, v in user_record.items() if k != "password_hash"}
    token = create_access_token(user_id=public_user["id"], role=public_user["role"])
    set_auth_cookie(response, token)
    return AuthResponse(user=UserProfile(**public_user), message="Signed in successfully.")


@router.post("/auth/logout")
async def logout(response: Response) -> dict:
    clear_auth_cookie(response)
    return {"message": "Signed out successfully."}


@router.get("/auth/session")
async def get_session(request: Request) -> dict:
    """Non-error session probe for initial page load (avoids noisy 401s in DevTools).

    Returns 200 `{authenticated: false, user: null}` when signed out, never leaking data.
    Protected API endpoints and `/api/auth/me` continue to strictly return 401.
    """
    token = _extract_token(request)
    if not token:
        return {"authenticated": False, "user": None}
    try:
        payload = _decode_token(token)
        user_id = payload.get("sub")
        if not user_id:
            return {"authenticated": False, "user": None}
        user = get_user_repo().get_by_id(user_id)
        if not user or not user["is_active"]:
            return {"authenticated": False, "user": None}
        return {"authenticated": True, "user": UserProfile(**user).model_dump()}
    except HTTPException:
        return {"authenticated": False, "user": None}


@router.get("/auth/me", response_model=UserProfile)
async def get_me(current_user: dict = Depends(get_current_user)) -> UserProfile:
    return UserProfile(**current_user)


@router.delete("/auth/me")
async def delete_my_account(
    response: Response,
    current_user: dict = Depends(get_current_user),
) -> dict:
    """Right-to-erasure: delete user account, cascaded DB rows, and disk uploads."""
    user_id = current_user["id"]
    get_file_service().delete_all_user_files(user_id=user_id)
    get_user_repo().delete_user(user_id)
    clear_auth_cookie(response)
    return {"deleted": True, "message": "Account and all associated data permanently removed."}


@router.get("/admin/overview")
async def admin_overview(_admin: dict = Depends(require_admin)) -> dict:
    """RBAC-protected admin summary exposing aggregate counts only (never private content)."""
    return get_user_repo().get_admin_overview()
