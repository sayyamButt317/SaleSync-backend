import bcrypt
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError

from app.Model.auth_model import AuthUser, TokenPayload, UserRole
from app.config.credentials_config import config

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/user/login",
    auto_error=False,
)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def get_password_hash(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def create_access_token(
    *,
    user_id: str,
    email: str,
    role: UserRole,
    tenant_id: str | None = None,
    tenant_slug: str | None = None,
    expires_delta: timedelta | None = None,
    auth_method: str = "password",
) -> str:
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=config.ACCESS_TOKEN_EXPIRE_MINUTES)
    )
    payload = {
        "sub": email,
        "user_id": user_id,
        "role": role.value,
        "tenant_id": tenant_id,
        "tenant_slug": tenant_slug,
        "auth_method": auth_method,
        "exp": expire,
    }
    return jwt.encode(payload, config.SECRET_KEY, algorithm=config.ALGORITHM)


def decode_access_token(token: str) -> TokenPayload:
    try:
        payload = jwt.decode(
            token, config.SECRET_KEY, algorithms=[config.ALGORITHM]
        )
        sub = payload.get("sub")
        user_id = payload.get("user_id")
        role = payload.get("role")

        if not sub or not user_id or not role:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token payload",
            )

        return TokenPayload(
            sub=sub,
            user_id=user_id,
            role=UserRole(role),
            tenant_id=payload.get("tenant_id"),
            tenant_slug=payload.get("tenant_slug"),
            auth_method=payload.get("auth_method", "password"),
        )
    except InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def _auth_user_from_token(token_data: TokenPayload) -> AuthUser:
    return AuthUser(
        id=token_data.user_id,
        email=token_data.sub,
        role=token_data.role,
        tenant_id=token_data.tenant_id,
        tenant_slug=token_data.tenant_slug,
    )


async def get_current_user(
    token: Annotated[str | None, Depends(oauth2_scheme)],
) -> AuthUser:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return _auth_user_from_token(decode_access_token(token))


async def get_current_admin(
    current_user: Annotated[AuthUser, Depends(get_current_user)],
) -> AuthUser:
    if current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user


def require_tenant_access(
    current_user: AuthUser,
    tenant_id: str | None = None,
    tenant_slug: str | None = None,
) -> None:
    if current_user.role == UserRole.SUPER_ADMIN:
        return

    if tenant_id and current_user.tenant_id != tenant_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied for this tenant",
        )

    if tenant_slug and current_user.tenant_slug != tenant_slug:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied for this tenant",
        )
