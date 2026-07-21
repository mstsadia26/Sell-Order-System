from fastapi import FastAPI
from markupsafe import Markup
from sqladmin import Admin, ModelView
from sqladmin.filters import AllUniqueStringValuesFilter, BooleanFilter

from app.database import engine
from app.models.cart_item import CartItem
from app.models.customer import Customer
from app.models.order import Order, OrderItem
from app.models.order_event import OrderEvent
from app.models.payment import Payment
from app.models.product import Product
from app.models.stock_movement import StockMovement


def _product_image(instance: Product, _prop: str = "") -> str:
    url = instance.image_url
    if not url:
        return Markup('<span style="color:#999;">no image</span>')
    return Markup(f'<img src="{url}" alt="{instance.name}" style="max-width:80px;max-height:80px;object-fit:cover;border-radius:4px;">')


def _stock_badge(instance: Product, _prop: str = "") -> str:
    qty = instance.stock_qty if instance.stock_qty is not None else 0
    threshold = instance.low_stock_threshold if instance.low_stock_threshold is not None else 5
    if qty <= 0:
        return Markup(f"<span style='color:red;font-weight:bold;'>{qty} (OUT)</span>")
    if qty <= threshold:
        return Markup(f"<span style='color:orange;'>{qty} (LOW)</span>")
    return Markup(f"<span style='color:green;'>{qty}</span>")


def _qty_colored(instance: StockMovement, _prop: str = "") -> str:
    q = instance.quantity or 0
    color = "red" if q < 0 else "green"
    return Markup(f"<span style='color:{color};font-weight:bold;'>{q:+d}</span>")


def _status_badge(instance: Order, _prop: str = "") -> str:
    status = instance.status or "unknown"
    colors = {
        "confirmed": "blue", "paid": "green", "processing": "orange",
        "shipped": "purple", "delivered": "green", "cancelled": "red", "refunded": "red",
    }
    c = colors.get(status, "gray")
    return Markup(f"<span style='color:{c};font-weight:bold;'>{status}</span>")


class ProductAdmin(ModelView, model=Product):
    column_list = [
        Product.image_url, Product.sku, Product.name, Product.price,
        Product.stock_qty, Product.is_active,
    ]
    column_searchable_list = [Product.name, Product.sku]
    column_sortable_list = [Product.price, Product.stock_qty, Product.created_at]
    column_default_sort = ("stock_qty", True)
    form_excluded_columns = [Product.created_at, Product.updated_at]
    column_filters = [BooleanFilter(Product.is_active)]
    column_formatters = {Product.image_url: _product_image, Product.stock_qty: _stock_badge}
    column_labels = {Product.image_url: "Image", Product.stock_qty: "Stock"}


class StockMovementAdmin(ModelView, model=StockMovement):
    column_list = [
        StockMovement.product_id, StockMovement.quantity,
        StockMovement.movement_type, StockMovement.reference,
        StockMovement.note, StockMovement.created_at,
    ]
    column_sortable_list = [StockMovement.created_at]
    column_default_sort = ("created_at", True)
    column_filters = [AllUniqueStringValuesFilter(StockMovement.movement_type)]
    can_create = False
    can_edit = False
    can_delete = False
    column_formatters = {StockMovement.quantity: _qty_colored}


class CustomerAdmin(ModelView, model=Customer):
    column_list = [Customer.email, Customer.name, Customer.is_active, Customer.created_at]
    column_searchable_list = [Customer.email, Customer.name]
    form_excluded_columns = [Customer.created_at, Customer.updated_at, Customer.hashed_password]


class OrderAdmin(ModelView, model=Order):
    column_list = [Order.id, Order.status, Order.grand_total, Order.created_at]
    column_searchable_list = [Order.id]
    column_sortable_list = [Order.created_at, Order.grand_total, Order.status]
    column_filters = [AllUniqueStringValuesFilter(Order.status)]
    column_formatters = {Order.status: _status_badge}


class OrderItemAdmin(ModelView, model=OrderItem):
    column_list = [OrderItem.order_id, OrderItem.sku, OrderItem.name, OrderItem.quantity, OrderItem.total]
    can_create = False
    can_edit = False
    can_delete = False


class PaymentAdmin(ModelView, model=Payment):
    column_list = [Payment.order_id, Payment.amount, Payment.status, Payment.method, Payment.created_at]
    can_create = False
    can_edit = False
    can_delete = False


class OrderEventAdmin(ModelView, model=OrderEvent):
    column_list = [OrderEvent.order_id, OrderEvent.event_type, OrderEvent.created_at]
    can_create = False
    can_edit = False
    can_delete = False


class CartItemAdmin(ModelView, model=CartItem):
    column_list = [CartItem.session_id, CartItem.customer_id, CartItem.product_id, CartItem.quantity]
    can_create = False
    can_edit = False
    can_delete = False


def setup_admin(app: FastAPI):
    import os
    templates_dir = os.path.join(os.path.dirname(__file__), "..", "templates")
    admin = Admin(app, engine=engine, title="Sell Order Admin", templates_dir=templates_dir)
    admin.add_view(ProductAdmin)
    admin.add_view(StockMovementAdmin)
    admin.add_view(CustomerAdmin)
    admin.add_view(OrderAdmin)
    admin.add_view(OrderItemAdmin)
    admin.add_view(PaymentAdmin)
    admin.add_view(OrderEventAdmin)
    admin.add_view(CartItemAdmin)
