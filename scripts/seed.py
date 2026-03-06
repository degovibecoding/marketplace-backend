"""
Seed database: sellers, products with attributes and offers, placeholder images in MinIO.
Run after migrations: alembic upgrade head
Usage: python -m scripts.seed
"""
from __future__ import annotations

import asyncio
import io
import random
import uuid
from datetime import date, timedelta
from decimal import Decimal

from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import create_engine, create_session_factory, get_engine
from app.integrations.s3_client import ensure_bucket_exists, upload_bytes
from app.models import Offer, Product, ProductAttribute, Seller

NUM_SELLERS_MIN = 15
NUM_SELLERS_MAX = 20
NUM_PRODUCTS_MIN = 100
NUM_PRODUCTS_MAX = 150
ATTRIBUTES_PER_PRODUCT_MIN = 2
ATTRIBUTES_PER_PRODUCT_MAX = 6
OFFERS_PER_PRODUCT_MIN = 2
OFFERS_PER_PRODUCT_MAX = 10
THUMB_SIZE = (400, 400)
IMAGE_SIZE = (800, 800)

ATTRIBUTE_KEYS = ("Color", "Memory", "Size", "Material", "Weight", "Brand")
ATTRIBUTE_VALUES = ("Black", "Red", "256GB", "512GB", "M", "L", "Cotton", "Metal", "1.2 kg", "Acme")
PRODUCT_NAMES = (
    "Wireless Headphones", "Laptop Stand", "USB-C Hub", "Desk Lamp", "Notebook Set",
    "Coffee Maker", "Bluetooth Speaker", "Keyboard", "Mouse Pad", "Monitor Arm",
    "Webcam", "Microphone", "Tablet Case", "Phone Stand", "Cable Organizer",
    "Desk Mat", "Pen Holder", "Shelf Unit", "Chair Mat", "Whiteboard",
)


def _current_week_dates() -> tuple[date, date]:
    today = date.today()
    start = today - timedelta(days=today.weekday())
    end = start + timedelta(days=6)
    return start, end


def _random_date_in_week(start: date, end: date) -> date:
    days = (end - start).days + 1
    return start + timedelta(days=random.randint(0, days - 1))


def _generate_placeholder_image(name: str, size: tuple[int, int], rgb: tuple[int, int, int]) -> bytes:
    img = Image.new("RGB", size, rgb)
    buffer = io.BytesIO()
    img.save(buffer, format="JPEG", quality=85)
    return buffer.getvalue()


async def _upload_product_images(session: AsyncSession, product: Product) -> None:
    settings = get_settings()
    product_id = str(product.id)
    uid = uuid.uuid4().hex[:8]
    orig_key = f"products/{product_id}/original/{uid}.jpg"
    thumb_key = f"products/{product_id}/thumb/{uid}.jpg"

    rgb = (random.randint(50, 255), random.randint(50, 255), random.randint(50, 255))
    orig_bytes = _generate_placeholder_image(product.name, IMAGE_SIZE, rgb)
    thumb_bytes = _generate_placeholder_image(product.name, THUMB_SIZE, rgb)

    await upload_bytes(orig_key, orig_bytes, "image/jpeg", settings)
    await upload_bytes(thumb_key, thumb_bytes, "image/jpeg", settings)

    product.image_object_key = orig_key
    product.thumbnail_object_key = thumb_key


async def run_seed() -> None:
    settings = get_settings()
    await ensure_bucket_exists(settings)

    engine = get_engine()
    session_factory = create_session_factory(engine)
    start_week, end_week = _current_week_dates()

    async with session_factory() as session:
        # Sellers
        n_sellers = random.randint(NUM_SELLERS_MIN, NUM_SELLERS_MAX)
        sellers: list[Seller] = []
        for i in range(n_sellers):
            s = Seller(
                name=f"Seller {i + 1} LLC",
                rating=Decimal(str(round(random.uniform(1.0, 5.0), 1))),
            )
            session.add(s)
            sellers.append(s)
        await session.flush()

        # Products with attributes and offers
        n_products = random.randint(NUM_PRODUCTS_MIN, NUM_PRODUCTS_MAX)
        products: list[Product] = []
        for i in range(n_products):
            name = random.choice(PRODUCT_NAMES) + f" #{i + 1}"
            price = Decimal(str(round(random.uniform(10.0, 9999.99), 2)))
            product = Product(
                name=name,
                price_amount=price,
                price_currency=random.choice(["RUB", "USD", "EUR"]),
                stock=random.randint(0, 500),
            )
            session.add(product)
            products.append(product)

        await session.flush()

        for product in products:
            n_attr = random.randint(ATTRIBUTES_PER_PRODUCT_MIN, ATTRIBUTES_PER_PRODUCT_MAX)
            keys_used = random.sample(ATTRIBUTE_KEYS, min(n_attr, len(ATTRIBUTE_KEYS)))
            for k in keys_used:
                session.add(
                    ProductAttribute(
                        product_id=product.id,
                        key=k,
                        value=random.choice(ATTRIBUTE_VALUES),
                    )
                )

            n_offers = random.randint(OFFERS_PER_PRODUCT_MIN, min(OFFERS_PER_PRODUCT_MAX, len(sellers)))
            chosen_sellers = random.sample(sellers, n_offers)
            for seller in chosen_sellers:
                offer_price = product.price_amount * Decimal(str(round(random.uniform(0.9, 1.15), 2)))
                session.add(
                    Offer(
                        product_id=product.id,
                        seller_id=seller.id,
                        price_amount=offer_price,
                        price_currency=product.price_currency,
                        delivery_date=_random_date_in_week(start_week, end_week),
                    )
                )

        await session.flush()

        for product in products:
            await _upload_product_images(session, product)

        await session.commit()

    print(f"Seed done: {len(sellers)} sellers, {len(products)} products.")


def main() -> None:
    asyncio.run(run_seed())


if __name__ == "__main__":
    main()
