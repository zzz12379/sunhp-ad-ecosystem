from __future__ import annotations

from datetime import datetime

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import declarative_base, relationship


Base = declarative_base()


def utcnow() -> datetime:
    return datetime.utcnow()


class Merchant(Base):
    __tablename__ = "merchants"

    id = Column(Integer, primary_key=True)
    name = Column(String(100), nullable=False)
    domain = Column(String(200), default="shop.sunhp.cn")
    status = Column(String(20), default="ACTIVE", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    users = relationship("MerchantUser", back_populates="merchant")


class MerchantUser(Base):
    __tablename__ = "merchant_users"

    id = Column(Integer, primary_key=True)
    merchant_id = Column(Integer, ForeignKey("merchants.id"), nullable=False)
    username = Column(String(60), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(100), nullable=False)
    status = Column(String(20), default="ACTIVE", nullable=False)

    merchant = relationship("Merchant", back_populates="users")


class Product(Base):
    __tablename__ = "products"

    id = Column(Integer, primary_key=True)
    merchant_id = Column(Integer, ForeignKey("merchants.id"), nullable=False, index=True)
    name = Column(String(160), nullable=False)
    category = Column(String(80), nullable=False)
    tags_json = Column(Text, default="[]", nullable=False)
    description = Column(Text, default="", nullable=False)
    price = Column(Float, default=0.0, nullable=False)
    stock = Column(Integer, default=0, nullable=False)
    image_theme = Column(String(30), default="teal", nullable=False)
    image_url = Column(String(300), default="", nullable=False)
    status = Column(String(20), default="ACTIVE", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    merchant = relationship("Merchant")


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (UniqueConstraint("user_key", "product_id", name="uq_cart_user_product"),)

    id = Column(Integer, primary_key=True)
    user_key = Column(String(80), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False, index=True)
    quantity = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    product = relationship("Product")

class BehaviorLog(Base):
    __tablename__ = "behavior_logs"

    id = Column(Integer, primary_key=True)
    user_key = Column(String(80), nullable=False, index=True)
    product_id = Column(Integer, nullable=False)
    event_type = Column(String(30), nullable=False)
    status = Column(String(20), default="PENDING", nullable=False, index=True)
    error = Column(String(300), default="")
    created_at = Column(DateTime, default=utcnow, nullable=False)
