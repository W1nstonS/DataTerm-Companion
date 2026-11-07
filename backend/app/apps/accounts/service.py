import hashlib
from datetime import datetime, timezone

from redis.asyncio import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.apps.accounts.models import RefreshToken, User
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_token,
)
from app.apps.accounts.models import (
    CharacterProfile, CharacterSkill, CharacterStat,
    SkillReference, StatReference,
)


async def issue_token_pair(db: AsyncSession, user: User) -> dict:
    access = create_access_token(user.email)
    refresh, jti, expires_at = create_refresh_token(user.email)

    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh),
            jti=jti,
            expires_at=expires_at,
        )
    )
    await db.commit()

    return {"access_token": access, "refresh_token": refresh, "token_type": "bearer"}


async def rotate_refresh_token(
    db: AsyncSession, raw_token: str, payload: dict
) -> dict | None:
    jti = payload.get("jti")
    if not jti:
        return None

    stored = await db.scalar(select(RefreshToken).where(RefreshToken.jti == jti))
    if stored is None:
        return None

    now = datetime.now(timezone.utc)

    if stored.revoked_at is not None:
        await revoke_all_user_tokens(db, stored.user_id)
        return None

    if stored.token_hash != hash_token(raw_token):
        await revoke_all_user_tokens(db, stored.user_id)
        return None

    if stored.expires_at <= now:
        stored.revoked_at = now
        await db.commit()
        return None

    stored.revoked_at = now
    await db.commit()

    user = await db.get(User, stored.user_id)
    if user is None:
        return None

    return await issue_token_pair(db, user)


async def revoke_token(db: AsyncSession, raw_token: str, payload: dict) -> bool:
    jti = payload.get("jti")
    if not jti:
        return False
    stored = await db.scalar(select(RefreshToken).where(RefreshToken.jti == jti))
    if stored is None or stored.revoked_at is not None:
        return False
    if stored.token_hash != hash_token(raw_token):
        return False
    stored.revoked_at = datetime.now(timezone.utc)
    await db.commit()
    return True


async def revoke_all_user_tokens(db: AsyncSession, user_id: int) -> None:
    now = datetime.now(timezone.utc)
    tokens = await db.scalars(
        select(RefreshToken).where(
            RefreshToken.user_id == user_id,
            RefreshToken.revoked_at.is_(None),
        )
    )
    for t in tokens:
        t.revoked_at = now
    await db.commit()


async def blacklist_token(redis: Redis, jti: str, exp_timestamp: int) -> None:
    """Добавляет jti в чёрный список с TTL до истечения токена."""
    now = int(datetime.now(timezone.utc).timestamp())
    ttl = exp_timestamp - now
    if ttl > 0:
        await redis.setex(f"token:blacklist:{jti}", ttl, "1")


async def get_cached_user_count(
    redis: Redis,
    conditions: list,
    db: AsyncSession,
) -> int:
    """Возвращает COUNT из кэша или считает и кэширует на 30 секунд."""
    conditions_hash = hashlib.md5(
        str([str(c) for c in conditions]).encode()
    ).hexdigest()
    cache_key = f"users:count:{conditions_hash}"
    cached = await redis.get(cache_key)
    if cached is not None:
        return int(cached)

    total = await db.scalar(
        select(func.count()).select_from(User).where(*conditions)
    ) or 0
    await redis.setex(cache_key, 30, total)
    return total

async def get_or_create_profile(db: AsyncSession, user_id: int) -> CharacterProfile:
    profile = await db.scalar(
        select(CharacterProfile).where(CharacterProfile.user_id == user_id)
    )
    if profile is None:
        profile = CharacterProfile(user_id=user_id)
        db.add(profile)
        await db.commit()
        await db.refresh(profile)
    return profile


async def set_profile_skills(
    db: AsyncSession, profile: CharacterProfile, skills: list[dict]
) -> None:
    """Заменяет все навыки профиля. skills = [{"skill_id": 1, "level": 5}]"""
    # Удаляем старые
    existing = await db.scalars(
        select(CharacterSkill).where(CharacterSkill.profile_id == profile.id)
    )
    for row in existing:
        await db.delete(row)

    # Валидируем skill_id и вставляем
    if skills:
        ids = [s["skill_id"] for s in skills]
        found = await db.scalars(select(SkillReference.id).where(SkillReference.id.in_(ids)))
        found_ids = set(found)
        missing = set(ids) - found_ids
        if missing:
            raise ValueError(f"Unknown skill ids: {missing}")

        for s in skills:
            db.add(CharacterSkill(
                profile_id=profile.id,
                skill_id=s["skill_id"],
                level=s["level"],
            ))
    await db.commit()


async def set_profile_stats(
    db: AsyncSession, profile: CharacterProfile, stats: list[dict]
) -> None:
    """Заменяет все статы профиля. stats = [{"stat_id": 1, "value": 5}]"""
    existing = await db.scalars(
        select(CharacterStat).where(CharacterStat.profile_id == profile.id)
    )
    for row in existing:
        await db.delete(row)

    if stats:
        ids = [s["stat_id"] for s in stats]
        found = await db.scalars(select(StatReference.id).where(StatReference.id.in_(ids)))
        found_ids = set(found)
        missing = set(ids) - found_ids
        if missing:
            raise ValueError(f"Unknown stat ids: {missing}")

        for s in stats:
            db.add(CharacterStat(
                profile_id=profile.id,
                stat_id=s["stat_id"],
                value=s["value"],
            ))
    await db.commit()