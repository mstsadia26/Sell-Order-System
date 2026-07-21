import csv
import io

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.dependencies import get_current_user
from app.models.customer import Customer
from app.models.order import Order
from app.services.notification_service import send_order_status_update
from app.services.order_service import (
    get_orders_by_session,
    update_order_status,
)

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("", response_class=HTMLResponse)
async def order_list(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
):
    if user:
        result = await db.execute(
            select(Order)
            .where(Order.customer_id == user.id)
            .order_by(Order.created_at.desc())
        )
        orders = list(result.scalars().all())
    else:
        session_id = request.cookies.get("session_id", "anon")
        orders = await get_orders_by_session(db, session_id)

    return request.app.state.templates.TemplateResponse(
        request, "orders/list.html", {"orders": orders, "user": user},
    )


@router.get("/{order_id}/confirmation", response_class=HTMLResponse)
async def order_confirmation(
    request: Request,
    order_id: str,
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
):
    order = await db.execute(
        select(Order)
        .where(Order.id == order_id)
        .options(
            selectinload(Order.items),
            selectinload(Order.events),
        )
    )
    order = order.scalar_one_or_none()
    if not order:
        return HTMLResponse("Order not found", status_code=404)

    return request.app.state.templates.TemplateResponse(
        request,
        "orders/confirm.html",
        {"order": order, "user": user},
    )


@router.get("/{order_id}", response_class=HTMLResponse)
async def order_detail(
    request: Request,
    order_id: str,
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
):
    order = await db.execute(
        select(Order)
        .where(Order.id == order_id)
        .options(
            selectinload(Order.items),
            selectinload(Order.events),
            selectinload(Order.payments),
            selectinload(Order.customer),
        )
    )
    order = order.scalar_one_or_none()
    if not order:
        return HTMLResponse("Order not found", status_code=404)

    can_cancel = order.status in ("confirmed", "paid")

    return request.app.state.templates.TemplateResponse(
        request,
        "orders/detail.html",
        {"order": order, "user": user, "can_cancel": can_cancel},
    )


@router.post("/{order_id}/cancel")
async def cancel_order(
    request: Request,
    order_id: str,
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
):
    order = await db.execute(
        select(Order)
        .where(Order.id == order_id)
        .options(selectinload(Order.customer))
    )
    order = order.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status not in ("confirmed", "paid"):
        raise HTTPException(
            status_code=400,
            detail=f"Cannot cancel order in status '{order.status}'",
        )

    await update_order_status(db, order_id, "cancelled", {"reason": "Customer requested"})
    await send_order_status_update(order, order.customer)

    response = RedirectResponse(url=f"/orders/{order_id}", status_code=303)
    response.set_cookie("flash", "Order cancelled", max_age=5, httponly=True)
    return response


@router.get("/export/csv")
async def export_orders_csv(
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
):
    result = await db.execute(
        select(Order)
        .order_by(Order.created_at.desc())
        .limit(1000)
    )
    orders = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Order ID", "Status", "Subtotal", "Tax", "Shipping", "Total", "Created"])
    for o in orders:
        writer.writerow([
            o.id, o.status, o.subtotal, o.tax, o.shipping, o.grand_total, o.created_at
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=orders.csv"},
    )
