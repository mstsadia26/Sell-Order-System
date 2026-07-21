import stripe
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.order import Order
from app.models.payment import Payment

stripe.api_key = settings.stripe_secret_key


async def create_checkout_session(
    order: Order, customer_email: str | None = None
) -> tuple[str, str]:
    items = []
    for item in order.items:
        items.append(
            {
                "price_data": {
                    "currency": "usd",
                    "product_data": {"name": item.name},
                    "unit_amount": int(float(item.unit_price) * 100),
                },
                "quantity": item.quantity,
            }
        )

    session_params = {
        "mode": "payment",
        "line_items": items,
        "client_reference_id": str(order.id),
        "metadata": {"order_id": str(order.id)},
        "success_url": f"{settings.app_url}/orders/{order.id}/confirmation",
        "cancel_url": f"{settings.app_url}/checkout/cancel",
    }
    if customer_email:
        session_params["customer_email"] = customer_email

    checkout_session = stripe.checkout.Session.create(**session_params)

    return checkout_session.url, checkout_session.id


async def record_payment(
    db: AsyncSession,
    order_id: str,
    stripe_payment_intent_id: str,
    amount: float,
    status: str,
    method: str | None = None,
) -> Payment:
    payment = Payment(
        order_id=order_id,
        stripe_payment_intent_id=stripe_payment_intent_id,
        amount=amount,
        status=status,
        method=method,
    )
    db.add(payment)
    await db.commit()
    await db.refresh(payment)
    return payment
