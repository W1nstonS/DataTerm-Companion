from typing import Any, Literal
from pydantic import BaseModel, ConfigDict

class FileUploadResponse(BaseModel):
    file_id: int
    difficulty: int
    original_name: str


class DecryptRequest(BaseModel):
    mode: Literal["auto", "manual"]
    roll_result: int | None = None

class InterfaceSlotRead(BaseModel):
    payload: dict[str, Any]

    model_config = ConfigDict(from_attributes=True)


class InterfaceSlotUpdate(BaseModel):
    payload: dict[str, Any]

class MiniSiteCreate(BaseModel):
    address: str
    title: str
    content_md: str = ""


class MiniSiteUpdate(BaseModel):
    address: str | None = None
    title: str | None = None
    content_md: str | None = None


class MiniSiteRead(BaseModel):
    id: int
    address: str
    slug: str
    title: str
    content_md: str

    model_config = ConfigDict(from_attributes=True)


class MiniSiteListItem(BaseModel):
    id: int
    address: str
    slug: str
    title: str

    model_config = ConfigDict(from_attributes=True)