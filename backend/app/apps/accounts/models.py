from datetime import datetime

from sqlalchemy import Boolean, Integer, String, ForeignKey, func, DateTime, Index, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.apps.accounts.roles import UserRole
from app.db.base import Base

from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.mutable import MutableDict, MutableList


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(
        String(50), default=UserRole.NOBODY, server_default=UserRole.NOBODY
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )

    character_profile: Mapped["CharacterProfile"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )
    police_dossier: Mapped["PoliceDossier"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )

    __table_args__ = (
        Index(
            "ix_users_email_trgm",
            "email",
            postgresql_using="gin",
            postgresql_ops={"email": "gin_trgm_ops"},
        ),
    )


class CharacterProfile(Base):
    __tablename__ = "character_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    display_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    
    # Статы и навыки как JSONB (словарь и список)
    stats: Mapped[dict] = mapped_column(
        MutableDict.as_mutable(JSONB), default=dict, server_default="{}"
    )
    skills: Mapped[list] = mapped_column(
        MutableList.as_mutable(JSONB), default=list, server_default="[]"
    )

    user: Mapped["User"] = relationship(back_populates="character_profile")

class PoliceDossier(Base):
    __tablename__ = "police_dossiers"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    
    # Часть 1: видят все копы и GM (но не владелец)
    public_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    # Часть 2: видят только копы с кодом, и GM
    secret_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Код для доступа к secret_notes (храним как есть, это не пароль пользователя)
    secret_code: Mapped[str | None] = mapped_column(String(20), nullable=True)

    user: Mapped["User"] = relationship(back_populates="police_dossier")


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    jti: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())

    user: Mapped["User"] = relationship(back_populates="refresh_tokens")

    __table_args__ = (
        Index("ix_refresh_tokens_user_revoked", "user_id", "revoked_at"),
    )

class SkillReference(Base):
    __tablename__ = "skill_references"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(50), index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_role_ability: Mapped[bool] = mapped_column(Boolean, default=False)

class StatReference(Base):
    __tablename__ = "stat_references"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(50))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)

class CharacterSkill(Base):
    __tablename__ = "character_skills"
    profile_id: Mapped[int] = mapped_column(ForeignKey("character_profiles.id", ondelete="CASCADE"), primary_key=True)
    skill_id: Mapped[int] = mapped_column(ForeignKey("skill_references.id"), primary_key=True)
    level: Mapped[int] = mapped_column(Integer, default=0) # 0-10
    
    skill: Mapped["SkillReference"] = relationship()

class CharacterStat(Base):
    __tablename__ = "character_stats"
    profile_id: Mapped[int] = mapped_column(ForeignKey("character_profiles.id", ondelete="CASCADE"), primary_key=True)
    stat_id: Mapped[int] = mapped_column(ForeignKey("stat_references.id"), primary_key=True)
    value: Mapped[int] = mapped_column(Integer, default=1) # 1-10
    
    stat: Mapped["StatReference"] = relationship()