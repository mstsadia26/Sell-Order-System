import uuid
from datetime import timedelta

from itsdangerous import URLSafeTimedSerializer
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.customer import Customer

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
serializer = URLSafeTimedSerializer(settings.app_secret_key, salt="auth")


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_token(user_id: str) -> str:
    return serializer.dumps({"user_id": user_id})


def decode_token(token: str) -> dict | None:
    try:
        return serializer.loads(token, max_age=int(timedelta(days=7).total_seconds()))
    except Exception:
        return None


async def register_user(
    db: AsyncSession, email: str, name: str, password: str
) -> Customer:
    result = await db.execute(select(Customer).where(Customer.email == email))
    if result.scalar_one_or_none():
        raise ValueError("Email already registered")

    customer = Customer(
        id=uuid.uuid4(),
        email=email,
        name=name,
        hashed_password=hash_password(password),
    )
    db.add(customer)
    await db.commit()
    await db.refresh(customer)
    return customer


async def authenticate_user(
    db: AsyncSession, email: str, password: str
) -> Customer | None:
    result = await db.execute(select(Customer).where(Customer.email == email))
    customer = result.scalar_one_or_none()
    if not customer or not customer.hashed_password:
        return None
    if not verify_password(password, customer.hashed_password):
        return None
    return customer


async def get_customer_by_id(db: AsyncSession, customer_id: str) -> Customer | None:
    result = await db.execute(
        select(Customer).where(Customer.id == customer_id)
    )
    return result.scalar_one_or_none()
