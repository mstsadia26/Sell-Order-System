from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import HTMLResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.customer import Customer
from app.models.product import Product
from app.services.cart_service import add_to_cart, get_cart_count

router = APIRouter(prefix="/products", tags=["products"])


@router.get("", response_class=HTMLResponse)
async def product_list(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
    search: str = Query(default=""),
    min_price: str = Query(default=""),
    max_price: str = Query(default=""),
):
    min_price_val = float(min_price) if min_price else 0.0
    max_price_val = float(max_price) if max_price else 0.0

    query = select(Product).where(Product.is_active == True)  # noqa: E712

    if search:
        query = query.where(
            Product.name.ilike(f"%{search}%")
            | Product.sku.ilike(f"%{search}%")
            | Product.description.ilike(f"%{search}%")
        )
    if min_price_val > 0:
        query = query.where(Product.price >= min_price_val)
    if max_price_val > 0:
        query = query.where(Product.price <= max_price_val)

    query = query.order_by(Product.name)
    result = await db.execute(query)
    products = result.scalars().all()

    return request.app.state.templates.TemplateResponse(
        request,
        "products/list.html",
        {
            "products": products,
            "user": user,
            "search": search,
            "min_price": min_price,
            "max_price": max_price,
        },
    )


@router.get("/{product_id}", response_class=HTMLResponse)
async def product_detail(
    request: Request,
    product_id: str,
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
):
    result = await db.execute(
        select(Product).where(Product.id == product_id)
    )
    product = result.scalar_one_or_none()
    if not product:
        return HTMLResponse("Product not found", status_code=404)
    return request.app.state.templates.TemplateResponse(
        request,
        "products/detail.html",
        {"product": product, "user": user},
    )


@router.get("/{product_id}/add-to-cart", response_class=HTMLResponse)
async def add_to_cart_route(
    request: Request,
    product_id: str,
    db: AsyncSession = Depends(get_db),
    user: Customer | None = Depends(get_current_user),
):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    session_id = request.cookies.get("session_id")
    await add_to_cart(db, product_id, session_id=session_id, customer=user)

    count = await get_cart_count(db, session_id=session_id, customer=user)

    return HTMLResponse(
        f'{count}'
        f'<div hx-swap-oob="beforeend" id="toast-container">'
        f'<div class="toast">✓ {product.name} added to cart</div></div>'
    )
