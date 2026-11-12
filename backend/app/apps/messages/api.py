import secrets
import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.apps.accounts.dependencies import get_current_user, require_admin
from app.apps.accounts.models import CharacterProfile, User
from app.apps.accounts.roles import UserRole
from app.apps.messages import service
from app.apps.messages import ws as ws_manager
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
    WsTicketResponse,
)
from app.apps.messages.voice import generate_speech_with_reference
from app.db.redis import get_redis
from app.db.session import get_db

router = APIRouter(prefix="/messages", tags=["Messages"])

WS_TICKET_TTL = 15

@router.post("/ws-ticket", response_model=WsTicketResponse)
async def create_ws_ticket(
    current_user: User = Depends(get_current_user),
    redis=Depends(get_redis),
):
    """
    Одноразовый ticket для WebSocket. Живёт 15 секунд, сгорает после GETDEL.
    """
    ticket = secrets.token_urlsafe(32)
    await redis.setex(f"ws_ticket:{ticket}", WS_TICKET_TTL, current_user.id)
    return WsTicketResponse(ticket=ticket, expires_in=WS_TICKET_TTL)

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
    "/conversations",
    response_model=ConversationRead,
    status_code=status.HTTP_201_CREATED,
)
async def start_conversation(
    payload: StartConversationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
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

    await ws_manager.publish_event(
        await get_redis(),
        {
            "target_user_id": target.id,
            "payload": {
                "type": "new_message",
                "conversation_id": conv.id,
                "message": MessageRead.model_validate(msg).model_dump(mode="json"),
            },
        },
    )
    return conv


@router.post(
    "/conversations/{conversation_id}",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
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
    await db.flush()

    if payload.generate_voice:
        audio = await generate_speech_with_reference(
            payload.text, current_user.voice_reference_path
        )
        audio_dir = Path("uploads/audio")
        audio_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{uuid.uuid4().hex}.wav"
        (audio_dir / fname).write_bytes(audio)
        msg.audio_path = f"/uploads/audio/{fname}"

    await db.commit()
    await db.refresh(msg)

    peer_id = conv.user2_id if conv.user1_id == current_user.id else conv.user1_id
    await ws_manager.publish_event(
        await get_redis(),
        {
            "target_user_id": peer_id,
            "payload": {
                "type": "new_message",
                "conversation_id": conv.id,
                "message": MessageRead.model_validate(msg).model_dump(mode="json"),
            },
        },
    )
    return msg

@router.get(
    "/as-gm/users/{user_id}/conversations",
    response_model=list[ConversationListItem],
    dependencies=[Depends(require_admin)],
)
async def list_user_conversations_as_gm(
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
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
    "/as-gm/conversations",
    response_model=ConversationRead,
    status_code=status.HTTP_201_CREATED,
)
async def start_conversation_as_gm(
    payload: GMStartConversationRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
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
        sender_id=as_user.id,
        text=payload.text,
    )
    db.add(msg)
    await db.flush()

    if payload.generate_voice:
        as_user = await db.get(User, payload.as_user_id)
        audio = await generate_speech_with_reference(
            payload.text, as_user.voice_reference_path
        )
        audio_dir = Path("uploads/audio")
        audio_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{uuid.uuid4().hex}.wav"
        (audio_dir / fname).write_bytes(audio)
        msg.audio_path = f"/uploads/audio/{fname}"

    await db.commit()
    await db.refresh(conv)

    await ws_manager.publish_event(
        await get_redis(),
        {
            "target_user_id": target.id,
            "payload": {
                "type": "new_message",
                "conversation_id": conv.id,
                "message": MessageRead.model_validate(msg).model_dump(mode="json"),
            },
        },
    )
    return conv


@router.post(
    "/as-gm/conversations/{conversation_id}/messages",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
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
        audio = await generate_speech_with_reference(
            payload.text, as_user.voice_reference_path
        )
        audio_dir = Path("uploads/audio")
        audio_dir.mkdir(parents=True, exist_ok=True)
        fname = f"{uuid.uuid4().hex}.wav"
        (audio_dir / fname).write_bytes(audio)
        msg.audio_path = f"/uploads/audio/{fname}"

    await db.commit()
    await db.refresh(msg)

    peer_id = conv.user2_id if conv.user1_id == payload.as_user_id else conv.user1_id
    await ws_manager.publish_event(
        await get_redis(),
        {
            "target_user_id": peer_id,
            "payload": {
                "type": "new_message",
                "conversation_id": conv.id,
                "message": MessageRead.model_validate(msg).model_dump(mode="json"),
            },
        },
    )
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

    conv = await db.get(Conversation, msg.conversation_id)
    is_participant = current_user.id in (conv.user1_id, conv.user2_id)
    is_gm = UserRole(current_user.role) == UserRole.GAME_MASTER
    if not is_participant and not is_gm:
        raise HTTPException(403, "Not a participant")

    path = Path(msg.audio_path.lstrip("/"))
    if not path.exists():
        raise HTTPException(404, "File missing on disk")

    return FileResponse(path, media_type="audio/wav", filename=path.name)

@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    ticket: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    redis = await get_redis()
    user_id_raw = await redis.getdel(f"ws_ticket:{ticket}")
    if user_id_raw is None:
        await websocket.close(code=1008)
        return

    user_id = int(user_id_raw)
    user = await db.get(User, user_id)
    if user is None:
        await websocket.close(code=1008)
        return

    await ws_manager.connect(user.id, websocket)
    try:
        while True:
            data = await websocket.receive_json()

            if data.get("type") == "typing":
                conv_id = data.get("conversation_id")
                if conv_id is None:
                    continue
                conv = await db.get(Conversation, conv_id)
                if conv is None:
                    continue
                if user.id not in (conv.user1_id, conv.user2_id):
                    continue

                peer_id = conv.user2_id if conv.user1_id == user.id else conv.user1_id
                await ws_manager.publish_event(
                    await get_redis(),
                    {
                        "target_user_id": peer_id,
                        "payload": {
                            "type": "typing",
                            "conversation_id": conv.id,
                            "user_id": user.id,
                            "is_typing": data.get("is_typing", False),
                        },
                    },
                )
    except WebSocketDisconnect:
        ws_manager.disconnect(user.id)