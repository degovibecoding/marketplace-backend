from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, ForeignKey, Index, Numeric, String, Uuid, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.product import Product
    from app.models.seller import Seller


class Offer(Base):
    __tablename__ = "offers"
    __table_args__ = (
        Index("ix_offers_product_id_delivery_date", "product_id", "delivery_date"),
        Index("ix_offers_product_id_price_amount_id", "product_id", "price_amount", "id"),
        Index("ix_offers_seller_id", "seller_id"),
        UniqueConstraint("product_id", "seller_id", name="uq_offers_product_id_seller_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    product_id: Mapped[uuid.UUID] = mapped_column(
        Uuid,
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False,
    )
    seller_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("sellers.id"), nullable=False)
    price_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    price_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    delivery_date: Mapped[date] = mapped_column(Date, nullable=False)

    product: Mapped["Product"] = relationship(back_populates="offers")
    seller: Mapped["Seller"] = relationship(back_populates="offers")
