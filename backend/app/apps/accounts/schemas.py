from datetime import datetime

from pydantic import BaseModel, EmailStr, ConfigDict, Field

from app.apps.accounts.roles import UserRole
from typing import Annotated, Any


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: UserRole


# class UserCreateByAdmin(BaseModel):
#     email: EmailStr
#     password: str = Field(min_length=8, max_length=128)
    

class UserRead(BaseModel):
    id: int
    email: EmailStr
    role: UserRole
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    refresh_token: str


class CursorPaginatedUsers(BaseModel):
    items: list[UserRead]
    next_cursor: int | None
    prev_cursor: int | None
    has_more: bool
    total: int

# --- Character Profile ---
class CharacterProfileBase(BaseModel):
    display_name: str | None = None
    address: str | None = None
    stats: dict[str, Any] = Field(default_factory=dict)
    skills: list[str] = Field(default_factory=list)


class CharacterProfileRead(CharacterProfileBase):
    pass

# --- Police Dossier ---
class PoliceDossierPublicRead(BaseModel):
    """То, что видит любой коп и GM (без секретной части)."""
    public_notes: str | None = None

class PoliceDossierFullRead(PoliceDossierPublicRead):
    """То, что видит коп с кодом или GM (с секретной частью)."""
    secret_notes: str | None = None

class PoliceDossierUpdate(BaseModel):
    """Для обновления: можно менять public_notes, secret_notes и secret_code (только GM)."""
    public_notes: str | None = None
    secret_notes: str | None = None
    secret_code: str | None = None

# Схема для запроса кода
class PoliceDossierUnlock(BaseModel):
    code: str

class SkillInput(BaseModel):
    skill_id: int
    level: Annotated[int, Field(ge=0, le=10)]

class StatInput(BaseModel):
    stat_id: int
    value: Annotated[int, Field(ge=1, le=10)]

class CharacterProfileUpdate(BaseModel):
    display_name: str | None = None
    address: str | None = None
    skills: list[SkillInput] = []
    stats: list[StatInput] = []

class SkillRead(BaseModel):
    skill_id: int
    name: str
    display_name: str
    category: str
    level: int

class StatRead(BaseModel):
    stat_id: int
    name: str
    display_name: str
    value: int

class CharacterProfileRead(BaseModel):
    display_name: str | None
    address: str | None
    skills: list[SkillRead]
    stats: list[StatRead]

    model_config = ConfigDict(from_attributes=True)