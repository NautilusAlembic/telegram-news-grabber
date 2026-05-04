import datetime
import hashlib
import secrets

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AdminUser(Base):
    __tablename__ = "admin_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    salt: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    @staticmethod
    def hash_password(password: str, salt: str) -> str:
        return hashlib.sha256((salt + password).encode()).hexdigest()

    @classmethod
    def create(cls, username: str, password: str) -> "AdminUser":
        salt = secrets.token_hex(16)
        return cls(
            username=username,
            password_hash=cls.hash_password(password, salt),
            salt=salt,
        )

    def check_password(self, password: str) -> bool:
        return self.password_hash == self.hash_password(password, self.salt)

    def set_password(self, password: str) -> None:
        self.salt = secrets.token_hex(16)
        self.password_hash = self.hash_password(password, self.salt)


class SourceChannel(Base):
    __tablename__ = "source_channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    channel_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_message_id: Mapped[int] = mapped_column(BigInteger, default=0)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    grabbed_messages: Mapped[list["GrabbedMessage"]] = relationship(
        back_populates="source_channel", cascade="all, delete-orphan"
    )


class TargetChannel(Base):
    __tablename__ = "target_channels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    channel_id: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now()
    )


class GrabbedMessage(Base):
    __tablename__ = "grabbed_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_channel_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("source_channels.id", ondelete="CASCADE")
    )
    original_message_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=True)
    has_media: Mapped[bool] = mapped_column(Boolean, default=False)
    is_posted: Mapped[bool] = mapped_column(Boolean, default=False)
    grabbed_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now()
    )
    posted_at: Mapped[datetime.datetime | None] = mapped_column(DateTime, nullable=True)

    source_channel: Mapped["SourceChannel"] = relationship(back_populates="grabbed_messages")


class ChannelMapping(Base):
    __tablename__ = "channel_mappings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_channel_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("source_channels.id", ondelete="CASCADE")
    )
    target_channel_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("target_channels.id", ondelete="CASCADE")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, server_default=func.now()
    )

    source_channel: Mapped["SourceChannel"] = relationship()
    target_channel: Mapped["TargetChannel"] = relationship()
