from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.apps.accounts.models import User
from app.apps.messages.models import Conversation, Message


async def get_or_create_conversation(
    db: AsyncSession, user_a_id: int, user_b_id: int
) -> Conversation:
    """Возвращает диалог между двумя пользователями или создаёт его."""
    # Сортируем id, чтобы unique-индекс работал независимо от порядка
    u1, u2 = sorted([user_a_id, user_b_id])
    conv = await db.scalar(
        select(Conversation).where(
            Conversation.user1_id == u1,
            Conversation.user2_id == u2,
        )
    )
    if conv is None:
        conv = Conversation(user1_id=u1, user2_id=u2)
        db.add(conv)
        await db.flush()
    return conv


async def user_in_conversation(
    db: AsyncSession, conversation_id: int, user_id: int
) -> bool:
    conv = await db.get(Conversation, conversation_id)
    if conv is None:
        return False
    return user_id in (conv.user1_id, conv.user2_id)


async def find_user_by_email(db: AsyncSession, email: str) -> User | None:
    return await db.scalar(select(User).where(User.email == email))