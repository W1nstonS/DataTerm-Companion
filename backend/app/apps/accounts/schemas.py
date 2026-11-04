from datetime import datetime

from pydantic import BaseModel, EmailStr, ConfigDict, Field

from app.apps.accounts.roles import UserRole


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