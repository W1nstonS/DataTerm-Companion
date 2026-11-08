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