import hashlib
from pathlib import Path
import random

from pydantic import FilePath
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.apps.accounts.dependencies import get_current_user, require_admin
from app.apps.accounts.models import User
from app.apps.interfaces.schemas import InterfaceSlotRead, InterfaceSlotUpdate, MiniSiteCreate, MiniSiteListItem, MiniSiteRead, MiniSiteUpdate
from app.db.session import get_db
import os
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, Response

from app.apps.interfaces import crypto, noise, service
from app.apps.interfaces.models import EncryptedFile, MiniSite
from app.apps.interfaces.schemas import DecryptRequest, FileUploadResponse

from app.apps.messages import ws as ws_manager
from app.db.redis import get_redis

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
    data = await file.read()
    ciphertext, encrypted_key, nonce, stored_name = crypto.encrypt_file(data)

    # Сохраняем на диск
    path = os.path.join(UPLOAD_DIR, stored_name)
    with open(path, "wb") as f:
        f.write(ciphertext)

    # ВЫЧИСЛЯЕМ ХЕШ ШИФРОТЕКСТА
    ciphertext_hash = hashlib.sha256(ciphertext).hexdigest()

    record = EncryptedFile(
        original_name=file.filename or "file",
        stored_name=stored_name,
        mime_type=file.content_type,
        difficulty=difficulty,
        encrypted_key=encrypted_key,
        nonce=nonce,
        ciphertext_hash=ciphertext_hash,   # <-- добавить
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

@router.get("/files/{file_id}/encrypted")
async def download_encrypted(
    file_id: int,
    db: AsyncSession = Depends(get_db),
):
    record = await db.get(EncryptedFile, file_id)
    if record is None:
        raise HTTPException(404, "File not found")
    path = Path("uploads") / record.stored_name
    if not path.exists():
        raise HTTPException(404, "File missing on disk")
    return FileResponse(
        path,
        media_type="application/octet-stream",
        filename=f"{record.original_name}.enc",
    )


@router.post("/files/decrypt")
async def decrypt_uploaded_file(
    file: UploadFile,
    mode: str = Form(...),
    roll_result: int | None = Form(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """
    Расшифровка загруженного файла.
    Принимает multipart/form-data:
      - file: зашифрованный .enc файл
      - mode: "auto" | "manual"
      - roll_result: int (только для mode="manual")
    """
    # 1. Валидация mode
    if mode not in ("auto", "manual"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="mode must be 'auto' or 'manual'",
        )
    if mode == "manual" and roll_result is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="roll_result required for manual mode",
        )

    # 2. Читаем шифротекст и ищем запись по хешу
    ciphertext = await file.read()
    if not ciphertext:
        raise HTTPException(400, "Empty file")

    ciphertext_hash = hashlib.sha256(ciphertext).hexdigest()
    record = await db.scalar(
        select(EncryptedFile).where(
            EncryptedFile.ciphertext_hash == ciphertext_hash
        )
    )
    if record is None:
        raise HTTPException(404, "Unknown encrypted file")

    # 3. Вычисляем бросок
    if mode == "manual":
        total = roll_result
    else:
        from app.apps.interfaces.service import (
            get_best_skill,
            get_user_stat,
        )

        int_stat = await get_user_stat(db, current_user.id, "intelligence")
        best_skill = await get_best_skill(db, current_user.id, "intelligence")
        dice = random.randint(1, 10)
        total = int_stat + best_skill + dice

    # 4. Расшифровываем файл (приватный ключ у сервера)
    path = FilePath(UPLOAD_DIR) / record.stored_name
    if not path.exists():
        # На случай, если файл удалили с диска
        raise HTTPException(500, "Encrypted file missing on disk")

    disk_ciphertext = path.read_bytes()
    original = crypto.decrypt_file(
        disk_ciphertext, record.encrypted_key, record.nonce
    )

    # 5. Определяем, что отдавать
    if total >= record.difficulty:
        content = original
        filename = record.original_name
    else:
        deficit = record.difficulty - total
        content = noise.add_noise(original, record.mime_type, deficit)
        filename = f"corrupted_{record.original_name}"

    # 6. Возвращаем файл
    return Response(
        content=content,
        media_type=record.mime_type or "application/octet-stream",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )

def make_slug(address: str) -> str:
    import re
    return re.sub(r"[^a-zA-Z0-9\-]+", "-", address).strip("-").lower()


@router.get("/sites", response_model=list[MiniSiteListItem])
async def list_sites(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Список сайтов. Доступно игрокам и GM."""
    rows = await db.scalars(select(MiniSite).order_by(MiniSite.address))
    return list(rows)


@router.get("/sites/{slug}", response_model=MiniSiteRead)
async def get_site(
    slug: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Один сайт по slug. Доступно игрокам и GM."""
    site = await db.scalar(select(MiniSite).where(MiniSite.slug == slug))
    if site is None:
        raise HTTPException(404, "Site not found")
    return site


@router.post(
    "/sites",
    response_model=MiniSiteRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_admin)],
)
async def create_site(
    payload: MiniSiteCreate,
    db: AsyncSession = Depends(get_db),
):
    """Только GM создаёт сайт."""
    slug = make_slug(payload.address)
    existing = await db.scalar(
        select(MiniSite).where(
            (MiniSite.address == payload.address) | (MiniSite.slug == slug)
        )
    )
    if existing:
        raise HTTPException(409, "Site with this address already exists")

    site = MiniSite(
        address=payload.address,
        slug=slug,
        title=payload.title,
        content_md=payload.content_md,
    )
    db.add(site)
    await db.commit()
    await db.refresh(site)
    return site


@router.patch(
    "/sites/{slug}",
    response_model=MiniSiteRead,
    dependencies=[Depends(require_admin)],
)
async def update_site(
    slug: str,
    payload: MiniSiteUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Только GM обновляет сайт."""
    site = await db.scalar(select(MiniSite).where(MiniSite.slug == slug))
    if site is None:
        raise HTTPException(404, "Site not found")

    if payload.address is not None and payload.address != site.address:
        new_slug = make_slug(payload.address)
        conflict = await db.scalar(
            select(MiniSite).where(
                (MiniSite.address == payload.address)
                | (MiniSite.slug == new_slug),
                MiniSite.id != site.id,
            )
        )
        if conflict:
            raise HTTPException(409, "Address already taken")
        site.address = payload.address
        site.slug = new_slug

    if payload.title is not None:
        site.title = payload.title
    if payload.content_md is not None:
        site.content_md = payload.content_md

    await db.commit()
    await db.refresh(site)
    return site


@router.delete(
    "/sites/{slug}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_admin)],
)
async def delete_site(
    slug: str,
    db: AsyncSession = Depends(get_db),
):
    """Только GM удаляет сайт."""
    site = await db.scalar(select(MiniSite).where(MiniSite.slug == slug))
    if site is None:
        raise HTTPException(404, "Site not found")
    await db.delete(site)
    await db.commit()

async def write_user_slot(
    user_id: int,
    payload: InterfaceSlotUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    slot = await service.set_slot(db, user_id=user_id, payload=payload.payload)

    await ws_manager.publish_event(
        get_redis(),
        {
            "target_user_id": user_id,   # кому именно обновить слот
            "payload": {
                "type": "slot_updated",
                "user_id": user_id,
                "payload": slot.payload,
            },
        },
    )
    return slot