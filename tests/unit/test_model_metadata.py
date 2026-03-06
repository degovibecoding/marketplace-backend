from __future__ import annotations

from app.models import Offer, Product, ProductAttribute, Seller


def test_model_indexes_and_constraints_are_declared() -> None:
    product_index_names = {index.name for index in Product.__table__.indexes}
    product_attribute_index_names = {
        index.name for index in ProductAttribute.__table__.indexes
    }
    offer_index_names = {index.name for index in Offer.__table__.indexes}
    offer_constraint_names = {
        constraint.name for constraint in Offer.__table__.constraints if constraint.name
    }
    seller_constraint_names = {
        constraint.name for constraint in Seller.__table__.constraints if constraint.name
    }

    assert "ix_products_created_at_id_desc" in product_index_names
    assert "ix_product_attributes_product_id" in product_attribute_index_names
    assert "ix_offers_product_id_delivery_date" in offer_index_names
    assert "ix_offers_product_id_price_amount_id" in offer_index_names
    assert "ix_offers_seller_id" in offer_index_names
    assert "uq_offers_product_id_seller_id" in offer_constraint_names
    assert "ck_sellers_rating_between_1_and_5" in seller_constraint_names
