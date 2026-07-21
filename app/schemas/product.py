from pydantic import BaseModel


class ProductRead(BaseModel):
    id: str
    sku: str
    name: str
    description: str
    price: float
    stock_qty: int
    is_active: bool
    image_url: str | None = None

    model_config = {"from_attributes": True}


class ProductCreate(BaseModel):
    sku: str
    name: str
    description: str = ""
    price: float
    stock_qty: int = 0
    is_active: bool = True
    image_url: str | None = None
