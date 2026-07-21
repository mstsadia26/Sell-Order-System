import asyncio

from passlib.hash import bcrypt

from app.database import async_session, init_db
from app.models.customer import Customer
from app.models.product import Product


async def seed():
    await init_db()
    from sqlalchemy import select

    async with async_session() as session:
        result = await session.execute(select(Customer).where(Customer.email == "admin@example.com"))
        existing = result.scalar_one_or_none()
        if not existing:
            admin = Customer(
                email="admin@example.com",
                name="Admin User",
                hashed_password=bcrypt.hash("admin123"),
            )
            session.add(admin)

        IMG = "https://images.unsplash.com/photo-"
        products_data = [
            ("TEE-001", "Classic Cotton T-Shirt", "Comfortable 100% cotton t-shirt available in multiple sizes.", 850, 50, "1521572163474-6864f9cf17ab"),
            ("TEE-002", "Striped Polo Shirt", "Breathable striped polo shirt perfect for casual wear.", 1200, 35, "1596755094514-f87e34085b2c"),
            ("MUG-001", "Ceramic Coffee Mug", "Elegant ceramic mug perfect for your morning coffee.", 450, 100, "1514228742587-6b1558fcca3d"),
            ("MUG-002", "Stainless Steel Travel Mug", "Double-walled insulated travel mug keeps drinks hot for hours.", 850, 60, "1571939228382-b2f2b585ce15"),
            ("BAG-001", "Canvas Tote Bag", "Eco-friendly canvas tote bag for everyday use.", 750, 75, "1597484661643-2f5fef640dd1"),
            ("BAG-002", "Leather Messenger Bag", "Genuine leather messenger bag with padded laptop compartment.", 3500, 20, "1553062407-98eeb64c6a62"),
            ("HAT-001", "Baseball Cap", "Classic baseball cap with adjustable strap.", 600, 30, "1588850561407-ed78c282e89b"),
            ("HAT-002", "Winter Beanie", "Soft knit beanie hat for cold weather.", 550, 45, "1576871337622-98d48d1cf531"),
            ("NBK-001", "Leather Notebook", "Premium leather-bound notebook with 200 pages.", 1200, 40, "1544716278-ca5e3f4abd8c"),
            ("NBK-002", "Spiral Sketchbook", "Large-format sketchbook with 100 pages of heavy-weight paper.", 600, 55, "1513364776144-60967b0f800f"),
            ("DESK-001", "Minimalist Desk Lamp", "LED desk lamp with adjustable brightness and color temperature.", 1800, 25, "1497366811353-6870744d04b2"),
            ("DESK-002", "Wooden Pen Holder", "Handcrafted wooden pen holder for your desk.", 450, 80, "1497366216548-37526070297c"),
        ]
        for sku, name, desc, price, qty, photo_id in products_data:
            img_url = f"{IMG}{photo_id}?w=400&h=400&fit=crop"
            existing = await session.execute(
                select(Product).where(Product.sku == sku)
            )
            product = existing.scalar_one_or_none()
            if product:
                product.image_url = img_url
            else:
                session.add(Product(
                    sku=sku, name=name, description=desc, price=price, stock_qty=qty,
                    image_url=img_url,
                ))
        await session.commit()
        print(f"Seeded admin user (admin@example.com / admin123) and {len(products_data)} products")


if __name__ == "__main__":
    asyncio.run(seed())
