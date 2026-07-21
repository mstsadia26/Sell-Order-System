from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.order import Order, OrderItem
from app.models.product import Product

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_class=HTMLResponse)
async def admin_dashboard(request: Request, db: AsyncSession = Depends(get_db)):
    order_count = (await db.execute(select(func.count(Order.id)))).scalar() or 0
    product_count = (await db.execute(select(func.count(Product.id)).where(Product.is_active == True))).scalar() or 0
    total_revenue = (await db.execute(select(func.coalesce(func.sum(Order.grand_total), 0)).where(Order.status == "paid"))).scalar() or 0

    low_stock_result = await db.execute(
        select(Product).where(Product.is_active == True, Product.stock_qty <= Product.low_stock_threshold).order_by(Product.stock_qty)
    )
    low_stock = list(low_stock_result.scalars().all())

    recent_orders_result = await db.execute(
        select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc()).limit(5)
    )
    recent_orders = list(recent_orders_result.scalars().all())

    return request.app.state.templates.TemplateResponse(
        request,
        "admin/dashboard.html",
        {
            "order_count": order_count,
            "product_count": product_count,
            "total_revenue": float(total_revenue),
            "low_stock_count": len(low_stock),
            "low_stock_products": low_stock[:5],
            "recent_orders": recent_orders,
        },
    )


@router.get("/products", response_class=HTMLResponse)
async def admin_products(request: Request, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Product).order_by(Product.created_at.desc())
    )
    products = list(result.scalars().all())
    return request.app.state.templates.TemplateResponse(
        request, "admin/products.html", {"products": products},
    )


@router.post("/products/{product_id}/toggle-active")
async def toggle_product_active(product_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404)
    product.is_active = not product.is_active
    await db.commit()
    return HTMLResponse("OK")


@router.post("/products/{product_id}/update-stock")
async def update_product_stock(request: Request, product_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Product).where(Product.id == product_id))
    product = result.scalar_one_or_none()
    if not product:
        raise HTTPException(status_code=404)
    form = await request.form()
    product.price = float(form.get("price", product.price))
    product.stock_qty = int(form.get("stock_qty", product.stock_qty))
    product.low_stock_threshold = int(form.get("low_stock_threshold", product.low_stock_threshold))
    await db.commit()
    return RedirectResponse(url="/dashboard/products", status_code=303)


@router.get("/orders", response_class=HTMLResponse)
async def admin_orders(request: Request, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Order)
        .options(selectinload(Order.items).selectinload(OrderItem.product))
        .order_by(Order.created_at.desc())
        .limit(50)
    )
    orders = list(result.scalars().all())
    return request.app.state.templates.TemplateResponse(
        request, "admin/orders.html", {"orders": orders},
    )


@router.get("/orders/{order_id}", response_class=HTMLResponse)
async def admin_order_detail(request: Request, order_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Order)
        .options(
            selectinload(Order.items).selectinload(OrderItem.product),
            selectinload(Order.payments),
            selectinload(Order.events),
            selectinload(Order.customer),
        )
        .where(Order.id == order_id)
    )
    order = result.scalar_one_or_none()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    return request.app.state.templates.TemplateResponse(
        request, "admin/order_detail.html", {"order": order},
    )


@router.post("/orders/{order_id}/status")
async def update_order_status_admin(request: Request, order_id: str, db: AsyncSession = Depends(get_db)):
    from app.services.order_service import update_order_status

    form = await request.form()
    new_status = form.get("status")
    if new_status not in ("confirmed", "paid", "processing", "shipped", "delivered", "cancelled", "refunded"):
        raise HTTPException(status_code=400, detail="Invalid status")

    await update_order_status(db, order_id, new_status)
    referer = request.headers.get("referer", "")
    if f"/dashboard/orders/{order_id}" in referer:
        return RedirectResponse(url=f"/dashboard/orders/{order_id}", status_code=303)
    return RedirectResponse(url="/dashboard/orders", status_code=303)
