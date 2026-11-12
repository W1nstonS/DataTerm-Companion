from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from redis.asyncio import Redis
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.apps.accounts import service
from app.apps.accounts.dependencies import get_current_user, require_admin
from app.apps.accounts.models import CharacterProfile, CharacterSkill, CharacterStat, PoliceDossier, SkillReference, StatReference, User
from app.apps.accounts.permissions import CREATE_PERMISSIONS, READ_PERMISSIONS
from app.apps.accounts.roles import UserRole
from app.apps.accounts.schemas import (
    CursorPaginatedUsers,
    LoginRequest,
    PasswordChangeRequest,
    RefreshRequest,
    SkillRead,
    StatRead,
    TokenPair,
    UserCreate,
    UserRead,
)
from app.apps.accounts.service import blacklist_token, revoke_token
from app.core.security import decode_token, hash_password, verify_password
from app.db.redis import get_redis
from app.db.session import get_db

from app.apps.accounts.dependencies import require_cop_or_gm
from app.apps.accounts.schemas import (
    CharacterProfileRead, CharacterProfileUpdate,
    PoliceDossierPublicRead, PoliceDossierFullRead, 
    PoliceDossierUpdate, PoliceDossierUnlock
)
from fastapi import UploadFile, File, Form
from app.apps.messages.voice import save_voice_reference

router = APIRouter(prefix="/accounts", tags=["Choombas accounts"])

bearer_scheme = HTTPBearer(auto_error=False)


@router.get("/ping")
async def ping():
    return {"status": "accounts area is ready"}


@router.get("/me", response_model=UserRead)
async def read_users_me(current_user: User = Depends(get_current_user)):
    return current_user

@router.post("/me/voice-reference")
async def upload_my_voice_reference(
    ref_audio: UploadFile,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    path = await save_voice_reference(current_user.id, ref_audio)
    current_user.voice_reference_path = path
    await db.commit()
    return {"voice_reference_path": path}

@router.post("/users/{user_id}/voice-reference")
async def upload_voice_reference_for_user(
    user_id: int,
    ref_audio: UploadFile,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.id != user_id and UserRole(current_user.role) != UserRole.GAME_MASTER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only upload your own voice reference",
        )

    target = await db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")

    path = await save_voice_reference(user_id, ref_audio)
    target.voice_reference_path = path
    await db.commit()
    return {"user_id": user_id, "voice_reference_path": path}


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


@router.patch("/users/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_user_password(
    user_id: int,
    payload: PasswordChangeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.id != user_id and UserRole(current_user.role) != UserRole.GAME_MASTER:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only change your own password",
        )

    target = await db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404, detail="User not found")

    target.hashed_password = hash_password(payload.new_password)
    await service.revoke_all_user_tokens(db, user_id)
    await db.commit()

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

    conditions = []

    if actor_role == UserRole.COP:
        conditions.append(User.role != UserRole.GAME_MASTER.value)
    else:
        conditions.append(User.role.in_([r.value for r in allowed_roles]))
        
    if role is not None:
        if actor_role == UserRole.COP and role == UserRole.GAME_MASTER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cops cannot view Game Master accounts",
            )
        if actor_role != UserRole.COP and role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role {actor_role} cannot read users with role {role}",
            )
        conditions.append(User.role == role.value)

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
    if actor_role == UserRole.COP:
        if target_role == UserRole.GAME_MASTER:
            raise HTTPException(403, "Cops cannot view Game Master accounts")
    else:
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

@router.get("/users/{user_id}/profile", response_model=CharacterProfileRead)
async def get_character_profile(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    profile = await db.scalar(
        select(CharacterProfile).where(CharacterProfile.user_id == user_id)
    )
    if not profile:
        raise HTTPException(404, "Profile not found")

    skills_rows = await db.execute(
        select(CharacterSkill, SkillReference)
        .join(SkillReference, SkillReference.id == CharacterSkill.skill_id)
        .where(CharacterSkill.profile_id == profile.id)
    )
    stats_rows = await db.execute(
        select(CharacterStat, StatReference)
        .join(StatReference, StatReference.id == CharacterStat.stat_id)
        .where(CharacterStat.profile_id == profile.id)
    )

    return CharacterProfileRead(
        display_name=profile.display_name,
        address=profile.address,
        skills=[
            SkillRead(
                skill_id=cs.skill_id,
                name=ref.name,
                display_name=ref.display_name,
                category=ref.category,
                level=cs.level,
            )
            for cs, ref in skills_rows
        ],
        stats=[
            StatRead(
                stat_id=cs.stat_id,
                name=ref.name,
                display_name=ref.display_name,
                value=cs.value,
            )
            for cs, ref in stats_rows
        ],
    )

@router.patch("/users/{user_id}/profile", response_model=CharacterProfileRead)
async def update_character_profile(
    user_id: int,
    payload: CharacterProfileUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if current_user.id != user_id and UserRole(current_user.role) != UserRole.GAME_MASTER:
        raise HTTPException(403, "You can only edit your own profile")

    profile = await service.get_or_create_profile(db, user_id)

    if payload.display_name is not None:
        profile.display_name = payload.display_name
    if payload.address is not None:
        profile.address = payload.address

    if payload.skills is not None:
        try:
            await service.set_profile_skills(
                db, profile, [s.model_dump() for s in payload.skills]
            )
        except ValueError as e:
            raise HTTPException(400, str(e))

    if payload.stats is not None:
        try:
            await service.set_profile_stats(
                db, profile, [s.model_dump() for s in payload.stats]
            )
        except ValueError as e:
            raise HTTPException(400, str(e))

    await db.commit()
    return await get_character_profile(user_id, db, current_user)

@router.get("/users/{user_id}/dossier", response_model=PoliceDossierPublicRead)
async def get_dossier_public(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_cop_or_gm),
):
    if current_user.id == user_id:
        raise HTTPException(403, "You cannot view your own dossier")
    
    dossier = await db.scalar(
        select(PoliceDossier).where(PoliceDossier.user_id == user_id)
    )
    if not dossier:
        raise HTTPException(404, "Dossier not found")
    return dossier

@router.post("/users/{user_id}/dossier/unlock", response_model=PoliceDossierFullRead)
async def unlock_dossier(
    user_id: int,
    payload: PoliceDossierUnlock,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_cop_or_gm),
):
    if current_user.id == user_id:
        raise HTTPException(403, "You cannot view your own dossier")
    
    dossier = await db.scalar(
        select(PoliceDossier).where(PoliceDossier.user_id == user_id)
    )
    if not dossier:
        raise HTTPException(404, "Dossier not found")
    
    if UserRole(current_user.role) != UserRole.GAME_MASTER:
        if not dossier.secret_code or payload.code != dossier.secret_code:
            raise HTTPException(403, "Invalid secret code")
    
    return dossier

@router.patch("/users/{user_id}/dossier", response_model=PoliceDossierFullRead)
async def update_dossier(
    user_id: int,
    payload: PoliceDossierUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_cop_or_gm),
):
    actor_role = UserRole(current_user.role)
    if actor_role != (UserRole.GAME_MASTER or UserRole.COP):
        if payload.secret_notes is not None or payload.secret_code is not None:
            raise HTTPException(403, "Only Cop with privileges can modify secret fields")
    
    dossier = await db.scalar(
        select(PoliceDossier).where(PoliceDossier.user_id == user_id)
    )
    if not dossier:
        dossier = PoliceDossier(user_id=user_id)
        db.add(dossier)
    
    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(dossier, field, value)
    
    await db.commit()
    await db.refresh(dossier)
    return dossier

@router.get("/references/skills")
async def list_skill_references(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = await db.scalars(select(SkillReference).order_by(SkillReference.category, SkillReference.name))
    return [
        {
            "id": r.id,
            "name": r.name,
            "display_name": r.display_name,
            "category": r.category,
            "is_role_ability": r.is_role_ability,
        }
        for r in rows
    ]

@router.get("/references/stats")
async def list_stat_references(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = await db.scalars(select(StatReference).order_by(StatReference.sort_order))
    return [
        {"id": r.id, "name": r.name, "display_name": r.display_name}
        for r in rows
    ]