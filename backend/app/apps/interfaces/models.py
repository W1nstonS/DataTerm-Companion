from sqlalchemy import ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base
from app.apps.accounts.models import User
from datetime import datetime
from sqlalchemy import String, Integer, LargeBinary, func



class EncryptedFile(Base):
    __tablename__ = "encrypted_files"

    id: Mapped[int] = mapped_column(primary_key=True)
    original_name: Mapped[str] = mapped_column(String(255))
    stored_name: Mapped[str] = mapped_column(String(255), unique=True)
    mime_type: Mapped[str | None] = mapped_column(String(100), nullable=True)
    difficulty: Mapped[int] = mapped_column(Integer)
    encrypted_key: Mapped[bytes] = mapped_column(LargeBinary)
    ciphertext_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

class InterfaceSlot(Base):
    __tablename__ = "interface_slots"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    payload: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(JSONB), default=dict, server_default="{}"
    )

    user: Mapped["User"] = relationship()

class MiniSite(Base):
    __tablename__ = "mini_sites"

    id: Mapped[int] = mapped_column(primary_key=True)
    address: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    content_md: Mapped[str] = mapped_column(Text, default="", server_default="")