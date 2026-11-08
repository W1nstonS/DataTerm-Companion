from sqlalchemy.ext.asyncio import AsyncSession

from app.apps.accounts.dependencies import get_current_user, require_admin
from app.apps.accounts.models import User
from app.apps.interfaces.schemas import InterfaceSlotRead, InterfaceSlotUpdate
from app.db.session import get_db
import os
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import Response

from app.apps.interfaces import crypto, noise, service
from app.apps.interfaces.models import EncryptedFile
from app.apps.interfaces.schemas import DecryptRequest, FileUploadResponse

router = APIRouter(prefix="/interfaces", tags=["Interfaces"])

UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.get("/me", response_model=InterfaceSlotRead)
async def read_my_slot(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Игрок читает свой слот. Чужой запросить физически не может — user_id не принимается."""
    slot = await service.get_slot(db, current_user.id)
    if slot is None:
        return InterfaceSlotRead(payload={})
    return slot


@router.get(
    "/users/{user_id}",
    response_model=InterfaceSlotRead,
    dependencies=[Depends(require_admin)],
)
async def read_user_slot(
    user_id: int,
    db: AsyncSession = Depends(get_db),
):
    """GM читает слот любого пользователя."""
    slot = await service.get_slot(db, user_id)
    if slot is None:
        return InterfaceSlotRead(payload={})
    return slot


@router.put(
    "/users/{user_id}",
    response_model=InterfaceSlotRead,
    dependencies=[Depends(require_admin)],
)
async def write_user_slot(
    user_id: int,
    payload: InterfaceSlotUpdate,
    db: AsyncSession = Depends(get_db),
):
    """GM перезаписывает слот пользователя целиком."""
    return await service.set_slot(db, user_id=user_id, payload=payload.payload)


@router.post(
    "/files",
    response_model=FileUploadResponse,
    dependencies=[Depends(require_admin)],
)
async def upload_and_encrypt(
    file: Annotated[UploadFile, File()],
    difficulty: Annotated[int, Form()],
    db: AsyncSession = Depends(get_db),
):
    """GM загружает файл и шифрует его. Сложность сохраняется в БД."""
    data = await file.read()
    ciphertext, encrypted_key, nonce, stored_name = crypto.encrypt_file(data)

    path = os.path.join(UPLOAD_DIR, stored_name)
    with open(path, "wb") as f:
        f.write(ciphertext)

    record = EncryptedFile(
        original_name=file.filename or "file",
        stored_name=stored_name,
        mime_type=file.content_type,
        difficulty=difficulty,
        encrypted_key=encrypted_key,
        nonce=nonce,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    return FileUploadResponse(
        file_id=record.id,
        difficulty=difficulty,
        original_name=record.original_name,
    )


@router.post("/files/{file_id}/decrypt")
async def attempt_decrypt(
    file_id: int,
    body: DecryptRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Игрок пытается расшифровать файл. Возвращает оригинал или шумную версию."""
    record = await db.get(EncryptedFile, file_id)
    if not record:
        raise HTTPException(404, "File not found")

    if body.mode == "manual":
        if body.roll_result is None:
            raise HTTPException(422, "roll_result required for manual mode")
        total = body.roll_result
    else:
        int_stat = await service.get_user_stat(current_user.id, "intelligence", db)
        best_skill = await service.get_best_skill(
            current_user.id, category="intelligence", db=db
            )
        import random
        dice = random.randint(1, 10)
        total = int_stat + best_skill + dice

    path = os.path.join(UPLOAD_DIR, record.stored_name)
    with open(path, "rb") as f:
        ciphertext = f.read()

    original = crypto.decrypt_file(ciphertext, record.encrypted_key, record.nonce)

    if total >= record.difficulty:
        content = original
        filename = record.original_name
    else:
        deficit = record.difficulty - total
        content = noise.add_noise(original, record.mime_type, deficit)
        filename = f"corrupted_{record.original_name}"

    return Response(
        content=content,
        media_type=record.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get(
    "/files/{file_id}/decrypt-gm",
    dependencies=[Depends(require_admin)],
)
async def decrypt_as_gm(
    file_id: int,
    db: AsyncSession = Depends(get_db),
):
    """GM всегда получает оригинал без проверок."""
    record = await db.get(EncryptedFile, file_id)
    if not record:
        raise HTTPException(404, "File not found")

    path = os.path.join(UPLOAD_DIR, record.stored_name)
    with open(path, "rb") as f:
        ciphertext = f.read()

    original = crypto.decrypt_file(ciphertext, record.encrypted_key, record.nonce)

    return Response(
        content=original,
        media_type=record.mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{record.original_name}"'
        },
    )