from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.order_service import (
    get_orders_by_session,
    update_order_status,
)
from app.services.inventory_service import (
    deduct_stock,
    get_low_stock_products,
    restock,
)


@pytest.mark.asyncio
async def test_get_orders_by_session():
    db = AsyncMock(spec=AsyncSession)
    result_mock = MagicMock()
    result_mock.scalars.return_value.all.return_value = []
    db.execute = AsyncMock(return_value=result_mock)

    orders = await get_orders_by_session(db, "test-session")
    assert orders == []


@pytest.mark.asyncio
async def test_update_order_status():
    db = AsyncMock(spec=AsyncSession)
    order = MagicMock()
    order.id = "order-1"
    order.status = "confirmed"

    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = order
    db.execute = AsyncMock(return_value=result_mock)

    updated = await update_order_status(db, "order-1", "paid", {"note": "test"})
    assert updated is not None
    assert updated.status == "paid"


@pytest.mark.asyncio
async def test_update_order_status_not_found():
    db = AsyncMock(spec=AsyncSession)
    result_mock = MagicMock()
    result_mock.scalar_one_or_none.return_value = None
    db.execute = AsyncMock(return_value=result_mock)

    updated = await update_order_status(db, "nonexistent", "paid")
    assert updated is None


@pytest.mark.asyncio
async def test_deduct_stock_success():
    db = AsyncMock(spec=AsyncSession)
    product = MagicMock()
    product.id = "prod-1"
    product.stock_qty = 10

    result_mock = MagicMock()
    result_mock.scalar_one.return_value = product
    db.execute = AsyncMock(return_value=result_mock)

    result = await deduct_stock(db, "prod-1", 3)
    assert result is True
    assert product.stock_qty == 7


@pytest.mark.asyncio
async def test_deduct_stock_insufficient():
    db = AsyncMock(spec=AsyncSession)
    product = MagicMock()
    product.id = "prod-1"
    product.stock_qty = 2

    result_mock = MagicMock()
    result_mock.scalar_one.return_value = product
    db.execute = AsyncMock(return_value=result_mock)

    result = await deduct_stock(db, "prod-1", 5)
    assert result is False


@pytest.mark.asyncio
async def test_restock():
    db = AsyncMock(spec=AsyncSession)
    product = MagicMock()
    product.id = "prod-1"
    product.stock_qty = 5

    result_mock = MagicMock()
    result_mock.scalar_one.return_value = product
    db.execute = AsyncMock(return_value=result_mock)

    result = await restock(db, "prod-1", 10)
    assert result is not None
    assert product.stock_qty == 15


@pytest.mark.asyncio
async def test_get_low_stock_products():
    db = AsyncMock(spec=AsyncSession)
    result_mock = MagicMock()
    result_mock.scalars.return_value.all.return_value = []
    db.execute = AsyncMock(return_value=result_mock)

    products = await get_low_stock_products(db)
    assert products == []
