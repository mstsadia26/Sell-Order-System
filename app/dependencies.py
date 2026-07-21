from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.customer import Customer
from app.services.auth_service import decode_token


async def get_current_user(
    request: Request, db: AsyncSession = Depends(get_db)
) -> Customer | None:
    token = request.cookies.get("auth_token")
    if not token:
        return None
    data = decode_token(token)
    if not data:
        return None
    result = await db.execute(
        select(Customer).where(Customer.id == data["user_id"])
    )
    return result.scalar_one_or_none()
