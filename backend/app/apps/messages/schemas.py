from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr


class StartConversationRequest(BaseModel):
    """Игрок начинает диалог, зная email собеседника."""
    email: EmailStr
    text: str


class SendMessageRequest(BaseModel):
    text: str
    generate_voice: bool = False


class MessageRead(BaseModel):
    id: int
    sender_id: int | None
    text: str | None
    audio_path: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConversationRead(BaseModel):
    id: int
    user1_id: int
    user2_id: int
    last_message_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConversationDetail(BaseModel):
    id: int
    peer_id: int
    peer_email: str
    peer_display_name: str | None
    messages: list[MessageRead]

class GMSendMessageRequest(BaseModel):
    as_user_id: int
    text: str
    generate_voice: bool = False

class GMStartConversationRequest(BaseModel):
    as_user_id: int
    target_email: EmailStr
    text: str
    generate_voice: bool = False


class ConversationListItem(BaseModel):
    id: int
    peer_id: int          # id собеседника (не текущего пользователя)
    peer_email: str       # email собеседника, чтобы показать в списке
    peer_display_name: str | None  # display_name из CharacterProfile, если есть
    last_message_text: str | None
    last_message_at: datetime