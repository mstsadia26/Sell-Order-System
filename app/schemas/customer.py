from pydantic import BaseModel


class CustomerCreate(BaseModel):
    email: str
    name: str
    phone: str | None = None
    shipping_address: dict | None = None
