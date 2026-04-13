import uuid
from typing import Optional
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.dialects.postgresql import UUID, ARRAY
from sqlalchemy import ForeignKey, text, Numeric, String
from app.models.base import Base, TimestampMixin

class UserPreference(Base, TimestampMixin):
    __tablename__ = "user_preferences"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=text("gen_random_uuid()"))
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    preferred_sizes: Mapped[list[str]] = mapped_column(ARRAY(String), server_default="{}")
    preferred_brands: Mapped[list[str]] = mapped_column(ARRAY(String), server_default="{}")
    preferred_colors: Mapped[list[str]] = mapped_column(ARRAY(String), server_default="{}")
    max_price_usd: Mapped[Optional[float]] = mapped_column(Numeric(10, 2))
    preferred_categories: Mapped[list[str]] = mapped_column(ARRAY(String), server_default="{}")
    last_search_queries: Mapped[list[str]] = mapped_column(ARRAY(String), server_default="{}")