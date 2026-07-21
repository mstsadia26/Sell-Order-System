from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.customer import Customer
from app.services.auth_service import (
    authenticate_user,
    create_token,
    register_user,
)
from app.services.cart_service import merge_anonymous_cart

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/register", response_class=HTMLResponse)
async def register_page(request: Request):
    return request.app.state.templates.TemplateResponse(
        request, "auth/register.html",
    )


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return request.app.state.templates.TemplateResponse(
        request, "auth/login.html",
    )


class RegisterForm(BaseModel):
    name: str
    email: str
    password: str


@router.post("/register")
async def register(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    form = await request.form()
    name = form.get("name")
    email = form.get("email")
    password = form.get("password")

    if not name or not email or not password:
        raise HTTPException(status_code=400, detail="All fields required")

    try:
        customer = await register_user(db, email, name, password)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    session_id = request.cookies.get("session_id")
    if session_id:
        await merge_anonymous_cart(db, session_id, customer)

    token = create_token(str(customer.id))
    response = RedirectResponse(url="/products", status_code=303)
    response.set_cookie(
        key="auth_token",
        value=token,
        max_age=60 * 60 * 24 * 7,
        httponly=True,
    )
    return response


class LoginForm(BaseModel):
    email: str
    password: str


@router.post("/login")
async def login(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    form = await request.form()
    email = form.get("email")
    password = form.get("password")

    customer = await authenticate_user(db, email, password)
    if not customer:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    session_id = request.cookies.get("session_id")
    if session_id:
        await merge_anonymous_cart(db, session_id, customer)

    token = create_token(str(customer.id))
    response = RedirectResponse(url="/products", status_code=303)
    response.set_cookie(
        key="auth_token",
        value=token,
        max_age=60 * 60 * 24 * 7,
        httponly=True,
    )
    return response


@router.post("/logout")
async def logout():
    response = RedirectResponse(url="/products", status_code=303)
    response.delete_cookie("auth_token")
    return response


@router.get("/me", response_class=HTMLResponse)
async def get_me(
    request: Request,
    user: Customer | None = Depends(get_current_user),
):
    if not user:
        return HTMLResponse("")
    return HTMLResponse(
        f"""
        <span style="margin-right:1rem;">👤 {user.name}</span>
        <form action="/auth/logout" method="post" style="display:inline;">
            <button class="outline secondary" style="padding:0.2rem 0.8rem;">Logout</button>
        </form>
        """
    )
