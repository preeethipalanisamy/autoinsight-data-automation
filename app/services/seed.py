from __future__ import annotations

import random
import uuid
import secrets
from faker import Faker
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import hash_password
from app.models import Category, Customer, Inventory, Product, Seller

fake = Faker("en_IN")


def _handling_profile(name: str) -> str:
    value = name.casefold()
    if "headphone" in value or "watch" in value:
        return "fragile"
    if any(term in value for term in ("speaker", "cookware", "bedsheet")):
        return "bulky"
    return "standard"

CATEGORY_DATA = [
    ("electronics", "Electronics", "Devices and accessories for everyday work and life", "monitor"),
    ("fashion", "Fashion", "Wardrobe essentials and contemporary style", "shirt"),
    ("home-kitchen", "Home & Kitchen", "Thoughtful upgrades for comfortable homes", "lamp"),
    ("beauty", "Beauty & Personal Care", "Everyday personal care and wellness essentials", "sparkles"),
    ("sports", "Sports & Fitness", "Equipment for movement, training and recovery", "dumbbell"),
    ("books", "Books", "Ideas, stories and practical knowledge", "book"),
]
PRODUCTS = [
    ("Nova Wireless Headphones", 2499, "electronics", "headphones", "Balanced sound, soft ear cushions and long listening comfort."),
    ("Pulse Smartwatch", 3999, "electronics", "watch", "A clean everyday watch with activity and notification features."),
    ("Arc Bluetooth Speaker", 1799, "electronics", "speaker", "Compact wireless audio for desks and weekend trips."),
    ("Orbit USB-C Hub", 1299, "electronics", "hub", "A practical multi-port hub for modern laptops."),
    ("Lumen Desk Lamp", 1499, "home-kitchen", "lamp", "Adjustable task lighting for focused work."),
    ("BrewMate Coffee Press", 999, "home-kitchen", "coffee", "A simple press for a fresh cup at home."),
    ("Terra Cookware Set", 4299, "home-kitchen", "pan", "Durable cookware for everyday meal preparation."),
    ("Cloud Cotton Bedsheet", 1599, "home-kitchen", "bed", "Soft cotton bedding in a versatile neutral finish."),
    ("Everyday Canvas Tote", 699, "fashion", "bag", "A reusable carryall for daily essentials."),
    ("Classic Denim Jacket", 2299, "fashion", "jacket", "A versatile layer designed for repeat wear."),
    ("Move Running Shoes", 2899, "fashion", "shoe", "Lightweight cushioning for daily movement."),
    ("Studio Water Bottle", 499, "sports", "bottle", "Reusable bottle for workouts and commutes."),
    ("Core Yoga Mat", 1199, "sports", "mat", "A grippy mat for home practice and mobility."),
    ("Flex Resistance Bands", 599, "sports", "bands", "Three resistance levels for flexible strength routines."),
    ("Daily Hydration Serum", 899, "beauty", "serum", "A lightweight synthetic-demo skincare product."),
    ("Calm Hand Cream", 299, "beauty", "cream", "A compact personal-care essential."),
    ("The Practical Analyst", 549, "books", "book", "A fictional guide to asking useful business questions."),
    ("Small Ideas, Big Systems", 699, "books", "book", "A fictional collection of systems-thinking essays."),
]


def opening_inventory_values(product: Product) -> tuple[int, int]:
    """Return a repeatable category-appropriate opening stock and reorder point."""
    try:
        sku_number = int(product.sku.rsplit("-", 1)[-1])
    except (TypeError, ValueError):
        sku_number = product.id or 1
    category = product.category.slug if product.category else ""
    stock_ranges = {
        "electronics": (18, 52), "fashion": (28, 82), "home-kitchen": (16, 48),
        "beauty": (42, 105), "sports": (24, 72), "books": (30, 90),
    }
    low, high = stock_ranges.get(category, (20, 60))
    quantity = low + ((sku_number * 17) % (high - low + 1))
    reorder = max(6, min(16, round(quantity * 0.18)))
    return quantity, reorder


def seed_database(db: Session) -> None:
    if db.scalar(select(Category.id).limit(1)) is None:
        categories = [Category(slug=s, name=n, description=d) for s, n, d, _ in CATEGORY_DATA]
        db.add_all(categories)
        db.flush()
    categories = {c.slug: c for c in db.scalars(select(Category)).all()}

    if db.scalar(select(Seller.id).limit(1)) is None:
        seller_names = ["Northstar Retail Co.", "Everyday Goods Studio", "Urban Nest Sellers", "Brightline Commerce", "Field & Form Market", "Paperplane Books", "Motion Supply House", "Wellbeing Collective"]
        cities = [("Bengaluru", "Karnataka"), ("Chennai", "Tamil Nadu"), ("Pune", "Maharashtra"), ("Hyderabad", "Telangana"), ("Kochi", "Kerala"), ("Jaipur", "Rajasthan"), ("Delhi", "Delhi"), ("Coimbatore", "Tamil Nadu")]
        service_profiles = ["express", "standard", "economy", "express", "standard", "express", "standard", "economy"]
        db.add_all([Seller(seller_code=f"SEL-{i+1:04d}", seller_name=n, city=cities[i][0], state=cities[i][1],
                           fulfillment_profile=service_profiles[i]) for i, n in enumerate(seller_names)])
        db.flush()
    sellers = db.scalars(select(Seller).order_by(Seller.id)).all()

    if db.scalar(select(Product.id).limit(1)) is None:
        for i, (name, price, slug, image, desc) in enumerate(PRODUCTS):
            seller = sellers[i % len(sellers)]
            product = Product(sku=f"AUTO-{i+1:04d}", name=name, description=desc,
                              price=price, image_key=image, category_id=categories[slug].id,
                              seller_id=seller.id, fulfillment_profile=_handling_profile(name))
            db.add(product)
            db.flush()
            quantity, reorder = opening_inventory_values(product)
            db.add(Inventory(product_id=product.id, quantity_available=quantity,
                             reorder_level=reorder))
        # Expand the assortment without pretending the fictional catalogue is external data.
        for i in range(19, 61):
            source = PRODUCTS[(i - 19) % len(PRODUCTS)]
            name, price, slug, image, desc = source
            product = Product(sku=f"AUTO-{i:04d}", name=f"{name} — Edition {i-18}",
                              description=desc, price=round(price * (0.85 + (i % 6) * 0.07), 2),
                              image_key=image, category_id=categories[slug].id,
                              seller_id=sellers[i % len(sellers)].id,
                              fulfillment_profile=_handling_profile(name))
            db.add(product)
            db.flush()
            quantity, reorder = opening_inventory_values(product)
            db.add(Inventory(product_id=product.id, quantity_available=quantity,
                             reorder_level=reorder))

    if settings.seed_demo_customers and db.scalar(select(Customer.id).limit(1)) is None:
        for i in range(24):
            db.add(Customer(customer_code=f"CUS-{i+1:05d}", full_name=fake.name(),
                            email=f"demo.customer{i+1}@autoinsight.local",
                            password_hash=hash_password("CustomerDemo!2026"),
                            city=fake.city(), state=fake.state()))
    # Production-safe synthetic customer profiles are data identities for the
    # simulator, not shared demo-login accounts. Their random credentials are
    # never exposed; real customers can still register and sign in normally.
    if db.scalar(select(Customer.id).where(Customer.customer_code.like("CUS-SYN-%")).limit(1)) is None:
        unusable_password_hash = hash_password(secrets.token_urlsafe(48))
        for i in range(24):
            db.add(Customer(customer_code=f"CUS-SYN-{i+1:04d}",
                            full_name=fake.name(),
                            email=f"synthetic.customer{i+1}@autoinsight.local",
                            password_hash=unusable_password_hash,
                            city=fake.city(), state=fake.state(), is_active=True))
    admin = db.scalar(select(Customer).where(Customer.email == "admin@autoinsight.local"))
    if admin is None:
        db.add(Customer(customer_code="CUS-ADMIN", full_name="AutoInsight Administrator",
                        email="admin@autoinsight.local", password_hash=hash_password(settings.admin_password),
                        city="Bengaluru", state="Karnataka", is_admin=True))
    db.commit()
