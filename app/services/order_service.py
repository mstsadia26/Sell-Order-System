from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cart_item import CartItem
from app.models.customer import Customer
from app.models.order import Order, OrderItem
from app.models.order_event import OrderEvent


async def create_order_from_cart(
    db: AsyncSession,
    session_id: str | None = None,
    customer: Customer | None = None,
    shipping_address: dict | None = None,
) -> Order:
    from app.services.cart_service import get_cart_items

    cart_items = await get_cart_items(db, session_id=session_id, customer=customer)
    if not cart_items:
        raise ValueError("Cart is empty")

    subtotal = Decimal("0")
    order_items_data = []
    for cart_item in cart_items:
        product = cart_item.product
        total = Decimal(str(product.price)) * cart_item.quantity
        subtotal += total
        order_items_data.append(
            {
                "product_id": cart_item.product_id,
                "sku": product.sku,
                "name": product.name,
                "unit_price": product.price,
                "quantity": cart_item.quantity,
                "total": float(total),
            }
        )

    tax = subtotal * Decimal("0.1")
    shipping = Decimal("10.00") if subtotal < Decimal("100") else Decimal("0")
    grand_total = subtotal + tax + shipping

    order = Order(
        customer_id=customer.id if customer else None,
        session_id=session_id if not customer else None,
        status="confirmed",
        subtotal=float(subtotal),
        tax=float(tax),
        shipping=float(shipping),
        discount=0,
        grand_total=float(grand_total),
        shipping_address=shipping_address,
    )
    db.add(order)
    await db.flush()

    for item_data in order_items_data:
        order_item = OrderItem(order_id=order.id, **item_data)
        db.add(order_item)

    event = OrderEvent(
        order_id=order.id,
        event_type="order.confirmed",
        data={"items_count": len(order_items_data), "total": float(grand_total)},
    )
    db.add(event)

    for cart_item in cart_items:
        await db.delete(cart_item)

    await db.commit()
    await db.refresh(order)
    return order


async def get_order(db: AsyncSession, order_id: str) -> Order | None:
    result = await db.execute(
        select(Order).where(Order.id == order_id)
    )
    return result.scalar_one_or_none()


async def get_orders_by_session(
    db: AsyncSession, session_id: str
) -> list[Order]:
    result = await db.execute(
        select(Order)
        .where(Order.session_id == session_id)
        .order_by(Order.created_at.desc())
    )
    return list(result.scalars().all())


async def update_order_status(
    db: AsyncSession, order_id: str, status: str, event_data: dict | None = None
) -> Order | None:
    result = await db.execute(
        select(Order).where(Order.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        return None
    order.status = status
    event = OrderEvent(
        order_id=order.id,
        event_type=f"order.{status}",
        data=event_data,
    )
    db.add(event)
    await db.commit()
    await db.refresh(order)
    return order
