from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.cart_item import CartItem
from app.models.customer import Customer


async def get_cart_items(
    db: AsyncSession,
    session_id: str | None = None,
    customer: Customer | None = None,
):
    if customer:
        result = await db.execute(
            select(CartItem)
            .where(CartItem.customer_id == customer.id)
            .options(selectinload(CartItem.product))
            .order_by(CartItem.created_at)
        )
        return list(result.scalars().all())

    if session_id:
        result = await db.execute(
            select(CartItem)
            .where(CartItem.session_id == session_id)
            .options(selectinload(CartItem.product))
            .order_by(CartItem.created_at)
        )
        return list(result.scalars().all())

    return []


async def merge_anonymous_cart(
    db: AsyncSession, session_id: str, customer: Customer
):
    result = await db.execute(
        select(CartItem).where(CartItem.session_id == session_id)
    )
    anon_items = result.scalars().all()

    if not anon_items:
        return

    result = await db.execute(
        select(CartItem).where(CartItem.customer_id == customer.id)
    )
    user_items = result.scalars().all()
    user_map = {str(item.product_id): item for item in user_items}

    for anon_item in anon_items:
        existing = user_map.get(str(anon_item.product_id))
        if existing:
            existing.quantity += anon_item.quantity
            await db.delete(anon_item)
        else:
            anon_item.session_id = None
            anon_item.customer_id = customer.id

    await db.commit()


async def get_cart_count(
    db: AsyncSession,
    session_id: str | None = None,
    customer: Customer | None = None,
) -> int:
    if customer:
        result = await db.execute(
            select(CartItem).where(CartItem.customer_id == customer.id)
        )
    elif session_id:
        result = await db.execute(
            select(CartItem).where(CartItem.session_id == session_id)
        )
    else:
        return 0
    return len(result.scalars().all())


async def add_to_cart(
    db: AsyncSession,
    product_id: str,
    session_id: str | None = None,
    customer: Customer | None = None,
):
    if customer:
        result = await db.execute(
            select(CartItem).where(
                CartItem.customer_id == customer.id,
                CartItem.product_id == product_id,
            )
        )
    else:
        result = await db.execute(
            select(CartItem).where(
                CartItem.session_id == session_id,
                CartItem.product_id == product_id,
            )
        )

    existing = result.scalar_one_or_none()
    if existing:
        existing.quantity += 1
    else:
        item = CartItem(
            session_id=session_id if not customer else None,
            customer_id=customer.id if customer else None,
            product_id=product_id,
        )
        db.add(item)

    await db.commit()
