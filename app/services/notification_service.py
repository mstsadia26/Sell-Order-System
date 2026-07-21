import smtplib
from email.mime.text import MIMEText
from pathlib import Path

from jinja2 import Environment, FileSystemLoader

from app.config import settings
from app.models.customer import Customer
from app.models.order import Order

_email_env = Environment(
    loader=FileSystemLoader(Path(__file__).parent.parent / "templates" / "emails")
)


def _render(template_name: str, **kwargs) -> str:
    template = _email_env.get_template(template_name)
    return template.render(**kwargs)


async def send_email(to: str, subject: str, body: str) -> bool:
    if not settings.smtp_host:
        return False

    msg = MIMEText(body, "html")
    msg["Subject"] = subject
    msg["From"] = settings.smtp_from_email
    msg["To"] = to

    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            if settings.smtp_user:
                server.starttls()
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(msg)
        return True
    except Exception:
        return False


async def send_order_confirmation(
    order: Order, customer: Customer | None
) -> bool:
    to = customer.email if customer else None
    if not to:
        return False

    items_html = "".join(
        f"<tr><td>{item.name}</td><td>{item.quantity}</td>"
        f"<td>৳{float(item.unit_price):.2f}</td><td>৳{float(item.total):.2f}</td></tr>"
        for item in order.items
    )

    body = _render(
        "order_confirmation.html",
        order=order,
        items_html=items_html,
        app_url=settings.app_url,
    )

    return await send_email(
        to=to,
        subject=f"Order Confirmed — #{str(order.id)[:8]}",
        body=body,
    )


async def send_order_status_update(
    order: Order, customer: Customer | None
) -> bool:
    to = customer.email if customer else None
    if not to:
        return False

    body = _render(
        "order_status_update.html",
        order=order,
        app_url=settings.app_url,
    )

    return await send_email(
        to=to,
        subject=f"Order {order.status} — #{str(order.id)[:8]}",
        body=body,
    )


async def send_low_stock_alert(
    product_name: str, sku: str, stock_qty: int, threshold: int
) -> bool:
    if not settings.admin_email:
        return False

    body = _render(
        "low_stock_alert.html",
        product_name=product_name,
        sku=sku,
        stock_qty=stock_qty,
        threshold=threshold,
        app_url=settings.app_url,
    )

    return await send_email(
        to=settings.admin_email,
        subject=f"Low Stock Alert — {product_name} ({sku})",
        body=body,
    )
