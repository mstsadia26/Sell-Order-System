from pydantic import BaseModel


class OrderItemRead(BaseModel):
    id: str
    product_id: str
    sku: str
    name: str
    unit_price: float
    quantity: int
    total: float

    model_config = {"from_attributes": True}


class OrderRead(BaseModel):
    id: str
    status: str
    subtotal: float
    tax: float
    shipping: float
    discount: float
    grand_total: float
    items: list[OrderItemRead] = []
    created_at: str

    model_config = {"from_attributes": True}
