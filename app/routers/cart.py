from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.dependencies import get_current_user
from app.models.cart_item import CartItem
from app.models.customer import Customer
from app.services.cart_service import get_cart_items

router = APIRouter(prefix="/cart", tags=["cart"])

TEMPLATE_FULL = "cart/index.html"
TEMPLATE_PARTIAL = "cart/_content.html"


async def _cart_data(request: Request, db, user):
    session_id = request.cookies.get("session_id")
    items = await get_cart_items(db, session_id=session_id, customer=user)
    total = sum(float(item.product.price) * item.quantity for item in items)
    return items, total


@router.get("", response_class=HTMLResponse)
async def view_cart(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
):
    items, total = await _cart_data(request, db, user)
    return request.app.state.templates.TemplateResponse(
        request,
        TEMPLATE_FULL,
        {"items": items, "total": total, "user": user},
    )


def _owner_filter(item, user, session_id):
    if user:
        return CartItem.customer_id == user.id
    return CartItem.session_id == session_id


@router.post("/update/{item_id}", response_class=HTMLResponse)
async def update_cart_item(
    request: Request,
    item_id: str,
    quantity: int = 1,
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
):
    result = await db.execute(
        select(CartItem).where(CartItem.id == item_id)
    )
    item = result.scalar_one_or_none()
    if item:
        if quantity <= 0:
            await db.delete(item)
        else:
            item.quantity = quantity
        await db.commit()

    items, total = await _cart_data(request, db, user)
    return request.app.state.templates.TemplateResponse(
        request, TEMPLATE_PARTIAL, {"items": items, "total": total, "user": user},
    )


@router.post("/remove/{item_id}", response_class=HTMLResponse)
async def remove_cart_item(
    request: Request,
    item_id: str,
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
):
    result = await db.execute(
        select(CartItem).where(CartItem.id == item_id)
    )
    item = result.scalar_one_or_none()
    if item:
        await db.delete(item)
        await db.commit()

    items, total = await _cart_data(request, db, user)
    return request.app.state.templates.TemplateResponse(
        request, TEMPLATE_PARTIAL, {"items": items, "total": total, "user": user},
    )
