from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models.customer import Customer
from app.models.order import Order
from app.services.cart_service import get_cart_items
from app.services.inventory_service import (
    bulk_deduct_order_stock,
    get_low_stock_products,
)
from app.services.notification_service import (
    send_low_stock_alert,
    send_order_confirmation,
)
from app.services.order_service import (
    create_order_from_cart,
    update_order_status,
)
from app.services.payment_service import (
    create_checkout_session,
    record_payment,
)

router = APIRouter(prefix="/checkout", tags=["checkout"])


@router.get("", response_class=HTMLResponse)
async def checkout_page(
    request: Request,
    user: Customer | None = Depends(get_current_user),
):
    return request.app.state.templates.TemplateResponse(
        request,
        "checkout/index.html",
        {
            "user": user,
            "stripe_publishable_key": settings.stripe_publishable_key,
        },
    )


@router.post("")
async def initiate_checkout(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
):
    session_id = request.cookies.get("session_id")
    items = await get_cart_items(db, session_id=session_id, customer=user)

    if not items:
        raise HTTPException(status_code=400, detail="Cart is empty")

    form_data = await request.form()
    shipping_name = form_data.get("shipping_name", "")
    shipping_address = form_data.get("shipping_address", "")
    shipping_city = form_data.get("shipping_city", "")
    shipping_zip = form_data.get("shipping_zip", "")

    address_data = {
        "name": shipping_name,
        "line1": shipping_address,
        "city": shipping_city,
        "postal_code": shipping_zip,
    } if shipping_name else None

    order = await create_order_from_cart(
        db,
        session_id=session_id,
        customer=user,
        shipping_address=address_data,
    )

    order = await db.execute(
        select(Order)
        .where(Order.id == order.id)
        .options(selectinload(Order.items))
    )
    order = order.scalar_one()

    customer_email = user.email if user else None
    checkout_url, _ = await create_checkout_session(order, customer_email)
    return RedirectResponse(url=checkout_url, status_code=303)


@router.get("/cancel", response_class=HTMLResponse)
async def checkout_cancel(
    request: Request,
    user: Customer | None = Depends(get_current_user),
):
    return request.app.state.templates.TemplateResponse(
        request, "checkout/cancel.html", {"user": user},
    )


@router.post("/webhook")
async def stripe_webhook(request: Request, db: AsyncSession = Depends(get_db)):
    import stripe

    payload = await request.body()
    sig_header = request.headers.get("stripe-signature")

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.stripe_webhook_secret
        )
    except (ValueError, stripe.error.SignatureVerificationError):
        raise HTTPException(status_code=400, detail="Invalid signature")

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        order_id = session["metadata"]["order_id"]
        payment_intent = session.get("payment_intent")

        await record_payment(
            db,
            order_id=order_id,
            stripe_payment_intent_id=payment_intent,
            amount=session["amount_total"] / 100,
            status="completed",
            method=session.get("payment_method_types", ["card"])[0],
        )

        order = await update_order_status(
            db, order_id, "paid", {"payment_intent": payment_intent}
        )

        if order:
            order = await db.execute(
                select(Order)
                .where(Order.id == order.id)
                .options(
                    selectinload(Order.items),
                    selectinload(Order.customer),
                )
            )
            order = order.scalar()

            item_list = [
                {"product_id": item.product_id, "quantity": item.quantity}
                for item in order.items
            ]
            await bulk_deduct_order_stock(db, order_id, item_list)
            await db.commit()

            customer = order.customer if hasattr(order, 'customer') else None
            await send_order_confirmation(order, customer)

            low_stock = await get_low_stock_products(db)
            for p in low_stock[:3]:
                await send_low_stock_alert(
                    product_name=p.name,
                    sku=p.sku,
                    stock_qty=p.stock_qty,
                    threshold=p.low_stock_threshold,
                )

    return {"status": "ok"}
