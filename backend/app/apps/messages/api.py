from pathlib import Path
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.apps.accounts.dependencies import get_current_user, require_admin
from app.apps.accounts.models import CharacterProfile, User
from app.apps.accounts.roles import UserRole
from app.apps.messages import service
from app.apps.messages.models import Conversation, Message
from app.apps.messages.schemas import (
    ConversationDetail,
    ConversationListItem,
    ConversationRead,
    GMSendMessageRequest,
    GMStartConversationRequest,
    MessageRead,
    SendMessageRequest,
    StartConversationRequest,
)
from app.db.session import get_db
from backend.app.apps.messages.voice import generate_speech

router = APIRouter(prefix="/messages", tags=["Messages"])


@router.get("/conversations", response_model=list[ConversationListItem])
async def list_conversations(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = await db.scalars(
        select(Conversation)
        .where(
            (Conversation.user1_id == current_user.id)
            | (Conversation.user2_id == current_user.id)
        )
        .order_by(Conversation.last_message_at.desc())
    )
    result = []
    for conv in rows:
        peer_id = conv.user2_id if conv.user1_id == current_user.id else conv.user1_id
        peer = await db.get(User, peer_id)
        # Имя из профиля, если есть
        display_name = await db.scalar(
            select(CharacterProfile.display_name).where(
                CharacterProfile.user_id == peer_id
            )
        )
        # Последнее сообщение
        last_msg = await db.scalar(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at.desc())
            .limit(1)
        )
        result.append(
            ConversationListItem(
                id=conv.id,
                peer_id=peer_id,
                peer_email=peer.email if peer else "",
                peer_display_name=display_name,
                last_message_text=last_msg.text if last_msg else None,
                last_message_at=conv.last_message_at,
            )
        )
    return result

@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = await db.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(404, "Conversation not found")

    is_participant = current_user.id in (conv.user1_id, conv.user2_id)
    is_gm = UserRole(current_user.role) == UserRole.GAME_MASTER
    if not is_participant and not is_gm:
        raise HTTPException(403, "You are not a participant")

    # Собеседник — тот, кто не current_user
    peer_id = conv.user2_id if conv.user1_id == current_user.id else conv.user1_id
    peer = await db.get(User, peer_id)
    display_name = await db.scalar(
        select(CharacterProfile.display_name).where(
            CharacterProfile.user_id == peer_id
        )
    )

    msgs = await db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
    )

    return ConversationDetail(
        id=conv.id,
        peer_id=peer_id,
        peer_email=peer.email if peer else "",
        peer_display_name=display_name,
        messages=list(msgs),
    )

@router.post(
    "/conversations/{conversation_id}",
    response_model=MessageRead,
    status_code=201,
)
async def send_message(
    conversation_id: int,
    payload: SendMessageRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    conv = await db.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    if current_user.id not in (conv.user1_id, conv.user2_id):
        raise HTTPException(403, "You are not a participant")

    msg = Message(
        conversation_id=conversation_id,
        sender_id=current_user.id,
        text=payload.text,
    )
    db.add(msg)
    await db.flush()  # чтобы был msg.id

    if payload.generate_voice:
        audio = await generate_speech(payload.text, current_user.voice_profile_id)
        audio_dir = Path("uploads/audio")
        audio_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{uuid.uuid4().hex}.wav"
        (audio_dir / fname).write_bytes(audio)
        msg.audio_path = f"/uploads/audio/{fname}"

    await db.commit()
    await db.refresh(msg)
    return msg


@router.post("/conversations", response_model=ConversationRead, status_code=201)
async def start_conversation(
    payload: StartConversationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Игрок пишет по email. Если такого нет — 404."""
    target = await service.find_user_by_email(db, payload.email)
    if target is None:
        raise HTTPException(404, "No user with this email")
    if target.id == current_user.id:
        raise HTTPException(400, "Cannot start conversation with yourself")

    conv = await service.get_or_create_conversation(db, current_user.id, target.id)
    msg = Message(
        conversation_id=conv.id,
        sender_id=current_user.id,
        text=payload.text,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(conv)
    return conv


@router.post(
    "/conversations/as-gm",
    response_model=ConversationRead,
    status_code=201,
)
async def start_conversation_as_gm(
    payload: GMStartConversationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """GM пишет от лица любого пользователя любому другому."""
    if UserRole(current_user.role) != UserRole.GAME_MASTER:
        raise HTTPException(403, "Only Game Master can do this")

    target = await service.find_user_by_email(db, payload.target_email)
    if target is None:
        raise HTTPException(404, "No user with this email")

    as_user = await db.get(User, payload.as_user_id)
    if as_user is None:
        raise HTTPException(404, "as_user not found")

    conv = await service.get_or_create_conversation(db, as_user.id, target.id)
    msg = Message(
        conversation_id=conv.id,
        sender_id=as_user.id,  # от лица as_user
        text=payload.text,
    )
    db.add(msg)
    await db.flush()

    if payload.generate_voice:
        # Голос берём у as_user, а не у GM
        as_user = await db.get(User, payload.as_user_id)
        audio = await generate_speech(payload.text, as_user.voice_profile_id)
        audio_dir = Path("uploads/audio")
        audio_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{uuid.uuid4().hex}.wav"
        (audio_dir / fname).write_bytes(audio)
        msg.audio_path = f"/uploads/audio/{fname}"

    await db.commit()
    await db.refresh(conv)
    return conv


@router.get(
    "/as-gm/users/{user_id}/conversations",
    response_model=list[ConversationListItem],
    dependencies=[Depends(require_admin)],
)
async def list_user_conversations_as_gm(
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    GM видит все переписки выбранного пользователя.
    peer_* вычисляются относительно user_id (как будто смотрит сам пользователь).
    """
    user = await db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")

    rows = await db.scalars(
        select(Conversation)
        .where(
            (Conversation.user1_id == user_id)
            | (Conversation.user2_id == user_id)
        )
        .order_by(Conversation.last_message_at.desc())
    )

    result = []
    for conv in rows:
        peer_id = conv.user2_id if conv.user1_id == user_id else conv.user1_id
        peer = await db.get(User, peer_id)
        display_name = await db.scalar(
            select(CharacterProfile.display_name).where(
                CharacterProfile.user_id == peer_id
            )
        )
        last_msg = await db.scalar(
            select(Message)
            .where(Message.conversation_id == conv.id)
            .order_by(Message.created_at.desc())
            .limit(1)
        )
        result.append(
            ConversationListItem(
                id=conv.id,
                peer_id=peer_id,
                peer_email=peer.email if peer else "",
                peer_display_name=display_name,
                last_message_text=last_msg.text if last_msg else None,
                last_message_at=conv.last_message_at,
            )
        )
    return result

@router.post(
    "/as-gm/conversations/{conversation_id}/messages",
    response_model=MessageRead,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
async def send_message_as_gm(
    conversation_id: int,
    payload: GMSendMessageRequest,
    db: AsyncSession = Depends(get_db),
):
    conv = await db.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    if payload.as_user_id not in (conv.user1_id, conv.user2_id):
        raise HTTPException(400, "as_user is not a participant")

    msg = Message(
        conversation_id=conversation_id,
        sender_id=payload.as_user_id,
        text=payload.text,
    )
    db.add(msg)
    await db.flush()

    if payload.generate_voice:
        as_user = await db.get(User, payload.as_user_id)
        audio = await generate_speech(payload.text, as_user.voice_profile_id)
        audio_dir = Path("uploads/audio")
        audio_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{uuid.uuid4().hex}.wav"
        (audio_dir / fname).write_bytes(audio)
        msg.audio_path = f"/uploads/audio/{fname}"

    await db.commit()
    await db.refresh(msg)
    return msg

@router.get(
    "/as-gm/users/{user_id}/conversations/{conversation_id}",
    response_model=ConversationDetail,
    dependencies=[Depends(require_admin)],
)
async def get_conversation_as_gm(
    user_id: int,
    conversation_id: int,
    db: AsyncSession = Depends(get_db),
):
    """
    GM открывает диалог «как пользователь user_id».
    peer_* вычисляются относительно user_id, а не GM.
    """
    conv = await db.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    if user_id not in (conv.user1_id, conv.user2_id):
        raise HTTPException(400, "User is not a participant of this conversation")

    peer_id = conv.user2_id if conv.user1_id == user_id else conv.user1_id
    peer = await db.get(User, peer_id)
    display_name = await db.scalar(
        select(CharacterProfile.display_name).where(
            CharacterProfile.user_id == peer_id
        )
    )

    msgs = await db.scalars(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at)
    )

    return ConversationDetail(
        id=conv.id,
        peer_id=peer_id,
        peer_email=peer.email if peer else "",
        peer_display_name=display_name,
        messages=list(msgs),
    )

@router.post(
    "/conversations/{conversation_id}",
    response_model=MessageRead,
    status_code=201,
)
async def send_message(
    conversation_id: int,
    payload: SendMessageRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Отправить сообщение в существующий диалог."""
    conv = await db.get(Conversation, conversation_id)
    if conv is None:
        raise HTTPException(404, "Conversation not found")
    if current_user.id not in (conv.user1_id, conv.user2_id):
        raise HTTPException(403, "You are not a participant")

    msg = Message(
        conversation_id=conversation_id,
        sender_id=current_user.id,
        text=payload.text,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return msg


@router.get("/messages/{message_id}/audio")
async def get_message_audio(
    message_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    msg = await db.get(Message, message_id)
    if msg is None or msg.audio_path is None:
        raise HTTPException(404, "Audio not found")
    # Проверяем, что current_user в диалоге
    conv = await db.get(Conversation, msg.conversation_id)
    if current_user.id not in (conv.user1_id, conv.user2_id) and UserRole(current_user.role) != UserRole.GAME_MASTER:
        raise HTTPException(403, "Not a participant")
    path = Path(msg.audio_path.lstrip("/"))  # если хранишь как /uploads/...
    if not path.exists():
        raise HTTPException(404, "File missing on disk")
    return FileResponse(path, media_type="audio/wav", filename=path.name)