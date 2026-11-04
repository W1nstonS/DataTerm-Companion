from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.apps.accounts import service
from app.apps.accounts.dependencies import get_current_user, require_admin
from app.apps.accounts.models import User
from app.apps.accounts.permissions import CREATE_PERMISSIONS, READ_PERMISSIONS
from app.apps.accounts.roles import UserRole
from app.apps.accounts.schemas import (
    CursorPaginatedUsers,
    LoginRequest,
    RefreshRequest,
    TokenPair,
    UserCreate,
    UserRead,
)
from app.apps.accounts.service import blacklist_token, revoke_token
from app.core.security import decode_token, hash_password, verify_password
from app.db.redis import get_redis
from app.db.session import get_db

router = APIRouter(prefix="/accounts", tags=["Choombas accounts"])

bearer_scheme = HTTPBearer(auto_error=False)


@router.get("/ping")
async def ping():
    return {"status": "accounts area is ready"}


@router.get("/me", response_model=UserRead)
async def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user


# @router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
# async def register_user(
#     payload: UserCreate,
#     db: AsyncSession = Depends(get_db),
# ) -> User:
#     existing = await db.scalar(select(User).where(User.email == payload.email))
#     if existing is not None:
#         raise HTTPException(
#             status_code=status.HTTP_409_CONFLICT,
#             detail="User with this email already exists",
#         )
#     user = User(
#         email=payload.email,
#         hashed_password=hash_password(payload.password),
#     )
#     db.add(user)
#     await db.commit()
#     await db.refresh(user)
#     return user


@router.post("/login", response_model=TokenPair)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    user = await db.scalar(select(User).where(User.email == payload.email))
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await service.issue_token_pair(db, user)


@router.post("/refresh", response_model=TokenPair)
async def refresh(
    payload: RefreshRequest,
    db: AsyncSession = Depends(get_db),
):
    token_payload = decode_token(payload.refresh_token, expected_type="refresh")
    if token_payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )
    pair = await service.rotate_refresh_token(db, payload.refresh_token, token_payload)
    if pair is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token is invalid, revoked or expired",
        )
    return pair


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    payload: RefreshRequest,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
):
    refresh_payload = decode_token(payload.refresh_token, expected_type="refresh")
    if refresh_payload:
        await revoke_token(db, payload.refresh_token, refresh_payload)

    if credentials:
        access_payload = decode_token(credentials.credentials, expected_type="access")
        if access_payload:
            jti = access_payload.get("jti")
            exp = access_payload.get("exp")
            if jti and exp:
                await blacklist_token(redis, jti, exp)


@router.post("/users", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def create_user(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> User:
    actor_role = UserRole(current_user.role)
    allowed = CREATE_PERMISSIONS.get(actor_role, set())
    if payload.role not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role {actor_role} cannot create user with role {payload.role}",
        )

    existing = await db.scalar(select(User).where(User.email == payload.email))
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered")

    user = User(
        email=payload.email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
    )
    db.add(user)
    await db.commit()
    await db.refresh(user)
    return user


@router.get("/users", response_model=CursorPaginatedUsers)
async def list_users(
    cursor: int | None = Query(None, description="Last user id from previous page"),
    page: int | None = Query(None, ge=1, description="Jump to page (uses OFFSET)"),
    size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, description="Search by email or role (partial)"),
    role: UserRole | None = Query(None, description="Filter by exact role"),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    current_user: User = Depends(get_current_user),
) -> CursorPaginatedUsers:
    actor_role = UserRole(current_user.role)
    allowed_roles = READ_PERMISSIONS.get(actor_role, set())

    if not allowed_roles:
        return CursorPaginatedUsers(
            items=[], next_cursor=None, prev_cursor=None, has_more=False, total=0
        )

    conditions = [User.role.in_([r.value for r in allowed_roles])]

    if role is not None:
        if role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role {actor_role} cannot read users with role {role}",
            )
        conditions.append(User.role == role.value)

    if search:
        conditions.append(
            or_(
                User.email.ilike(f"%{search}%"),
                User.role.ilike(f"%{search.lower()}%"),
            )
        )

    total = await service.get_cached_user_count(redis, conditions, db)

    if page is not None:
        offset = (page - 1) * size
        stmt = (
            select(User)
            .where(*conditions)
            .order_by(User.id)
            .offset(offset)
            .limit(size + 1)
        )
    else:
        if cursor is not None:
            conditions.append(User.id > cursor)
        stmt = (
            select(User)
            .where(*conditions)
            .order_by(User.id)
            .limit(size + 1)
        )

    result = await db.scalars(stmt)
    rows = list(result)

    has_more = len(rows) > size
    items = rows[:size]

    next_cursor = items[-1].id if has_more and items else None
    prev_cursor = (
        items[0].id if (cursor is not None or page is not None) and items else None
    )

    return CursorPaginatedUsers(
        items=items,
        next_cursor=next_cursor,
        prev_cursor=prev_cursor,
        has_more=has_more,
        total=total,
    )


@router.get("/users/{user_id}", response_model=UserRead)
async def read_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> User:
    target = await db.get(User, user_id)
    if not target:
        raise HTTPException(status_code=404, detail="User not found")

    actor_role = UserRole(current_user.role)
    target_role = UserRole(target.role)
    allowed = READ_PERMISSIONS.get(actor_role, set())
    if target_role not in allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role {actor_role} cannot read user with role {target_role}",
        )
    return target


@router.patch("/users/{user_id}/role", response_model=UserRead)
async def update_user_role(
    user_id: int,
    new_role: UserRole,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[User, Depends(require_admin)] = None,
) -> User:
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.role = new_role
    await db.commit()
    await db.refresh(user)
    return user


@router.delete("/users/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: Annotated[User, Depends(require_admin)] = None,
):
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    await db.delete(user)
    await db.commit()