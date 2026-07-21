from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.services.inventory_service import (
    adjust_stock,
    get_low_stock_products,
    get_stock_movements,
    restock,
)

router = APIRouter(prefix="/dashboard/inventory", tags=["inventory"])


@router.get("/low-stock", response_class=HTMLResponse)
async def low_stock_page(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    products = await get_low_stock_products(db)
    return request.app.state.templates.TemplateResponse(
        request,
        "admin/low_stock.html",
        {"products": products},
    )


@router.get("/movements", response_class=HTMLResponse)
async def movements_page(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    movements = await get_stock_movements(db)
    return request.app.state.templates.TemplateResponse(
        request,
        "admin/movements.html",
        {"movements": movements[:50]},
    )


@router.post("/restock/{product_id}")
async def restock_product(
    request: Request,
    product_id: str,
    db: AsyncSession = Depends(get_db),
):
    form = await request.form()
    quantity = int(form.get("quantity", 0))
    note = form.get("note", "")

    if quantity <= 0:
        raise HTTPException(status_code=400, detail="Quantity must be positive")

    await restock(db, product_id, quantity, note=note or None)
    await db.commit()
    return HTMLResponse("OK")


@router.post("/adjust/{product_id}")
async def adjust_product_stock(
    request: Request,
    product_id: str,
    db: AsyncSession = Depends(get_db),
):
    form = await request.form()
    new_qty = int(form.get("quantity", 0))
    note = form.get("note", "")

    if new_qty < 0:
        raise HTTPException(status_code=400, detail="Quantity cannot be negative")

    await adjust_stock(db, product_id, new_qty, note=note or None)
    await db.commit()
    return HTMLResponse("OK")
