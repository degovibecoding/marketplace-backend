"""Baseline: products, product_attributes, sellers, offers.

Revision ID: 001
Revises:
Create Date: Baseline migration

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "sellers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("rating", sa.Numeric(2, 1), nullable=False),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_sellers_rating_between_1_and_5"),
        sa.PrimaryKeyConstraint("id", name="pk_sellers"),
    )

    op.create_table(
        "products",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("price_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("price_currency", sa.String(3), nullable=False),
        sa.Column("stock", sa.Integer(), nullable=False),
        sa.Column("image_object_key", sa.Text(), nullable=True),
        sa.Column("thumbnail_object_key", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("stock >= 0", name="ck_products_stock_non_negative"),
        sa.PrimaryKeyConstraint("id", name="pk_products"),
    )
    op.create_index("ix_products_created_at_id_desc", "products", ["created_at", "id"])

    op.create_table(
        "product_attributes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column("value", sa.Text(), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE", name="fk_product_attributes_product_id_products"),
        sa.PrimaryKeyConstraint("id", name="pk_product_attributes"),
    )
    op.create_index("ix_product_attributes_product_id", "product_attributes", ["product_id"])

    op.create_table(
        "offers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("product_id", sa.Uuid(), nullable=False),
        sa.Column("seller_id", sa.Uuid(), nullable=False),
        sa.Column("price_amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("price_currency", sa.String(3), nullable=False),
        sa.Column("delivery_date", sa.Date(), nullable=False),
        sa.ForeignKeyConstraint(["product_id"], ["products.id"], ondelete="CASCADE", name="fk_offers_product_id_products"),
        sa.ForeignKeyConstraint(["seller_id"], ["sellers.id"], name="fk_offers_seller_id_sellers"),
        sa.PrimaryKeyConstraint("id", name="pk_offers"),
        sa.UniqueConstraint("product_id", "seller_id", name="uq_offers_product_id_seller_id"),
    )
    op.create_index("ix_offers_product_id_delivery_date", "offers", ["product_id", "delivery_date"])
    op.create_index("ix_offers_product_id_price_amount_id", "offers", ["product_id", "price_amount", "id"])
    op.create_index("ix_offers_seller_id", "offers", ["seller_id"])


def downgrade() -> None:
    op.drop_index("ix_offers_seller_id", table_name="offers")
    op.drop_index("ix_offers_product_id_price_amount_id", table_name="offers")
    op.drop_index("ix_offers_product_id_delivery_date", table_name="offers")
    op.drop_table("offers")
    op.drop_index("ix_product_attributes_product_id", table_name="product_attributes")
    op.drop_table("product_attributes")
    op.drop_index("ix_products_created_at_id_desc", table_name="products")
    op.drop_table("products")
    op.drop_table("sellers")
