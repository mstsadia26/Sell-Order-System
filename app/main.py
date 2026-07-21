import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings
from app.database import init_db
from app.routers.admin import setup_admin
from app.routers.auth import router as auth_router
from app.routers.cart import router as cart_router
from app.routers.checkout import router as checkout_router
from app.routers.dashboard import router as dashboard_router
from app.routers.inventory import router as inventory_router
from app.routers.orders import router as orders_router
from app.routers.products import router as products_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)

templates = Jinja2Templates(directory="app/templates")

_original_template_response = templates.TemplateResponse


def _inject_flash(request, name, context=None, **kwargs):
    if context is None:
        context = {}
    if "flash" not in context:
        context["flash"] = getattr(request.state, "flash", None)
    return _original_template_response(request, name, context, **kwargs)


templates.TemplateResponse = _inject_flash
app.state.templates = templates


class SessionMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        session_id = request.cookies.get("session_id")
        if not session_id:
            session_id = str(uuid.uuid4())
            response = await call_next(request)
            response.set_cookie(
                key="session_id",
                value=session_id,
                max_age=60 * 60 * 24 * 365,
                httponly=True,
            )
            return response
        return await call_next(request)


class FlashMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        flash = request.cookies.get("flash")
        request.state.flash = flash
        response = await call_next(request)
        if flash:
            response.delete_cookie("flash")
        return response


app.add_middleware(SessionMiddleware)
app.add_middleware(FlashMiddleware)

app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(auth_router)
app.include_router(products_router)
app.include_router(cart_router)
app.include_router(checkout_router)
app.include_router(orders_router)
app.include_router(dashboard_router)
app.include_router(inventory_router)

setup_admin(app)


@app.get("/")
async def home():
    return RedirectResponse(url="/products")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.exception_handler(404)
async def not_found(request: Request, exc):
    return templates.TemplateResponse(
        request, "404.html", {"flash": request.state.flash}, status_code=404
    )



