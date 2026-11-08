from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.apps.interfaces.models import InterfaceSlot
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.apps.accounts.models import CharacterProfile, CharacterStat, CharacterSkill, StatReference, SkillReference


async def get_user_stat(
    db: AsyncSession, user_id: int, stat_name: str
) -> int:
    """Возвращает значение стата по имени (например, 'intelligence')."""
    stmt = (
        select(CharacterStat.value)
        .join(StatReference, StatReference.id == CharacterStat.stat_id)
        .join(CharacterProfile, CharacterProfile.id == CharacterStat.profile_id)
        .where(
            CharacterProfile.user_id == user_id,
            StatReference.name == stat_name,
        )
    )
    value = await db.scalar(stmt)
    return value or 0


async def get_best_skill(
    db: AsyncSession, user_id: int, category: str
) -> int:
    """Возвращает максимальный уровень навыка в категории (например, 'intelligence')."""
    stmt = (
        select(CharacterSkill.level)
        .join(SkillReference, SkillReference.id == CharacterSkill.skill_id)
        .join(CharacterProfile, CharacterProfile.id == CharacterSkill.profile_id)
        .where(
            CharacterProfile.user_id == user_id,
            SkillReference.category == category,
        )
        .order_by(CharacterSkill.level.desc())
        .limit(1)
    )
    value = await db.scalar(stmt)
    return value or 0


async def get_slot(db: AsyncSession, user_id: int) -> InterfaceSlot | None:
    return await db.scalar(
        select(InterfaceSlot).where(InterfaceSlot.user_id == user_id)
    )


async def set_slot(
    db: AsyncSession, user_id: int, payload: dict
) -> InterfaceSlot:
    slot = await get_slot(db, user_id)
    if slot is None:
        slot = InterfaceSlot(user_id=user_id, payload=payload)
        db.add(slot)
    else:
        slot.payload = payload
    await db.commit()
    await db.refresh(slot)
    return slot