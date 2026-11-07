import asyncio
from sqlalchemy import select, func
from app.db.session import async_session_factory
from app.apps.accounts.models import SkillReference, StatReference
from app.apps.accounts.seed_data import SKILLS, STATS

async def seed():
    async with async_session_factory() as db:
        # Проверяем, пустая ли таблица статов
        count = await db.scalar(select(func.count()).select_from(StatReference))
        if count == 0:
            for s in STATS:
                db.add(StatReference(**s))
            print(f"Seeded {len(STATS)} stats")

        count = await db.scalar(select(func.count()).select_from(SkillReference))
        if count == 0:
            for name, display, category, is_role in SKILLS:
                db.add(SkillReference(
                    name=name, display_name=display,
                    category=category, is_role_ability=is_role,
                ))
            print(f"Seeded {len(SKILLS)} skills")

        await db.commit()

if __name__ == "__main__":
    asyncio.run(seed())