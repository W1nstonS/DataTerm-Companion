from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.apps.accounts.models import User
from app.apps.accounts.permissions import CREATE_PERMISSIONS, READ_PERMISSIONS
from app.apps.accounts.roles import UserRole
from app.core.security import decode_token
from app.db.redis import get_redis
from app.db.session import get_db

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise credentials_exception

    payload = decode_token(credentials.credentials, expected_type="access")
    if payload is None:
        raise credentials_exception

    jti = payload.get("jti")
    if jti and await redis.exists(f"token:blacklist:{jti}"):
        raise credentials_exception

    email = payload.get("sub")
    if email is None:
        raise credentials_exception

    user = await db.scalar(select(User).where(User.email == email))
    if user is None:
        raise credentials_exception
    return user


async def require_admin(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    if UserRole(current_user.role) != UserRole.GAME_MASTER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Game Master can perform this action",
        )
    return current_user


def require_create_permission(target_role: UserRole):
    async def checker(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        actor_role = UserRole(current_user.role)
        allowed = CREATE_PERMISSIONS.get(actor_role, set())
        if target_role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role {actor_role} cannot create user with role {target_role}",
            )
        return current_user

    return checker


def require_read_permission(target_role: UserRole):
    async def checker(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        actor_role = UserRole(current_user.role)
        allowed = READ_PERMISSIONS.get(actor_role, set())
        if target_role not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role {actor_role} cannot read user with role {target_role}",
            )
        return current_user

    return checker

async def require_cop_or_gm(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    role = UserRole(current_user.role)
    if role not in (UserRole.COP, UserRole.GAME_MASTER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Cop can access police dossiers",
        )
    return current_user