from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.product import Product
from app.models.stock_movement import StockMovement
from app.config import settings


async def check_stock(
    db: AsyncSession, product_id: str, quantity: int
) -> tuple[bool, str]:
    result = await db.execute(
        select(Product).where(Product.id == product_id)
    )
    product = result.scalar_one_or_none()
    if not product:
        return False, "Product not found"
    if product.stock_qty < quantity:
        return False, f"Only {product.stock_qty} in stock"
    return True, ""


async def deduct_stock(
    db: AsyncSession, product_id: str, quantity: int, reference: str | None = None
) -> bool:
    result = await db.execute(
        select(Product).where(Product.id == product_id)
    )
    product = result.scalar_one()
    if product.stock_qty < quantity:
        return False
    product.stock_qty -= quantity
    movement = StockMovement(
        product_id=product_id,
        quantity=-quantity,
        movement_type="outbound",
        reference=reference,
    )
    db.add(movement)
    await db.flush()
    return True


async def restock(
    db: AsyncSession,
    product_id: str,
    quantity: int,
    note: str | None = None,
) -> Product:
    result = await db.execute(
        select(Product).where(Product.id == product_id)
    )
    product = result.scalar_one()
    product.stock_qty += quantity
    movement = StockMovement(
        product_id=product_id,
        quantity=quantity,
        movement_type="inbound",
        note=note,
    )
    db.add(movement)
    await db.flush()
    return product


async def adjust_stock(
    db: AsyncSession,
    product_id: str,
    new_quantity: int,
    note: str | None = None,
) -> Product:
    result = await db.execute(
        select(Product).where(Product.id == product_id)
    )
    product = result.scalar_one()
    diff = new_quantity - product.stock_qty
    product.stock_qty = new_quantity
    movement = StockMovement(
        product_id=product_id,
        quantity=diff,
        movement_type="adjustment",
        note=note,
    )
    db.add(movement)
    await db.flush()
    return product


async def get_low_stock_products(
    db: AsyncSession, threshold: int | None = None
) -> list[Product]:
    t = threshold if threshold is not None else settings.low_stock_threshold
    result = await db.execute(
        select(Product)
        .where(
            Product.is_active == True,  # noqa: E712
            Product.stock_qty <= t,
        )
        .order_by(Product.stock_qty)
    )
    return list(result.scalars().all())


async def get_stock_movements(
    db: AsyncSession, product_id: str | None = None, limit: int = 50
) -> list[StockMovement]:
    query = select(StockMovement).order_by(StockMovement.created_at.desc())
    if product_id:
        query = query.where(StockMovement.product_id == product_id)
    result = await db.execute(query.limit(limit))
    return list(result.scalars().all())


async def bulk_deduct_order_stock(
    db: AsyncSession, order_id: str, items: list[dict]
) -> list[dict]:
    failed = []
    for item in items:
        ok = await deduct_stock(
            db,
            item["product_id"],
            item["quantity"],
            reference=f"order:{order_id}",
        )
        if not ok:
            failed.append(item)
    await db.flush()
    return failed
