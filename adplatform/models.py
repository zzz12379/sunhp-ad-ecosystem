from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import declarative_base, relationship


Base = declarative_base()


def utcnow() -> datetime:
    return datetime.utcnow()


class Member(Base):
    __tablename__ = "members"

    id = Column(Integer, primary_key=True)
    code = Column(String(40), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    member_type = Column(String(20), nullable=False)  # ECOMMERCE / MEDIA
    domain = Column(String(200), default="")
    api_key_hash = Column(String(64), nullable=False)
    status = Column(String(20), default="ACTIVE", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    users = relationship("PlatformUser", back_populates="member")


class PlatformUser(Base):
    __tablename__ = "platform_users"

    id = Column(Integer, primary_key=True)
    username = Column(String(60), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(100), nullable=False)
    role = Column(String(30), nullable=False)  # ADMIN / ADVERTISER / INVENTORY
    member_id = Column(Integer, ForeignKey("members.id"), nullable=True)
    status = Column(String(20), default="ACTIVE", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    member = relationship("Member", back_populates="users")


class AdSlot(Base):
    __tablename__ = "ad_slots"
    __table_args__ = (UniqueConstraint("member_id", "code", name="uq_slot_member_code"),)

    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    code = Column(String(60), nullable=False)
    name = Column(String(100), nullable=False)
    size = Column(String(30), nullable=False)
    status = Column(String(20), default="ACTIVE", nullable=False)

    member = relationship("Member")


class Campaign(Base):
    __tablename__ = "campaigns"

    id = Column(Integer, primary_key=True)
    member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    created_by_id = Column(Integer, ForeignKey("platform_users.id"), nullable=False)
    name = Column(String(120), nullable=False)
    status = Column(String(20), default="PENDING", nullable=False, index=True)
    pricing_model = Column(String(10), default="CPM", nullable=False)  # CPM / CPC
    bid = Column(Float, default=0.0, nullable=False)
    budget_total = Column(Float, default=0.0, nullable=False)
    budget_spent = Column(Float, default=0.0, nullable=False)
    start_at = Column(DateTime, default=utcnow, nullable=False)
    end_at = Column(DateTime, nullable=False)
    landing_url = Column(String(500), nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)

    member = relationship("Member")
    creator = relationship("PlatformUser")
    creative = relationship("Creative", back_populates="campaign", uselist=False)


class Creative(Base):
    __tablename__ = "creatives"

    id = Column(Integer, primary_key=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id"), unique=True, nullable=False)
    title = Column(String(100), nullable=False)
    description = Column(String(300), nullable=False)
    image_theme = Column(String(30), default="teal", nullable=False)
    image_url = Column(String(300), default="", nullable=False)
    target_tags_json = Column(Text, default="[]", nullable=False)
    review_status = Column(String(20), default="PENDING", nullable=False, index=True)
    review_note = Column(String(500), default="")
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    campaign = relationship("Campaign", back_populates="creative")


class UserInterest(Base):
    __tablename__ = "user_interests"
    __table_args__ = (UniqueConstraint("user_key", "tag", name="uq_user_interest_tag"),)

    id = Column(Integer, primary_key=True)
    user_key = Column(String(80), nullable=False, index=True)
    tag = Column(String(60), nullable=False)
    score = Column(Float, default=0.0, nullable=False)
    updated_at = Column(DateTime, default=utcnow, nullable=False)


class BehaviorEvent(Base):
    __tablename__ = "behavior_events"

    id = Column(Integer, primary_key=True)
    user_key = Column(String(80), nullable=False, index=True)
    event_type = Column(String(30), nullable=False)
    product_id = Column(String(60), nullable=False)
    product_name = Column(String(200), default="")
    category = Column(String(100), default="")
    tags_json = Column(Text, default="[]", nullable=False)
    weight = Column(Float, default=1.0, nullable=False)
    occurred_at = Column(DateTime, default=utcnow, nullable=False, index=True)
    received_at = Column(DateTime, default=utcnow, nullable=False)


class AdRequest(Base):
    __tablename__ = "ad_requests"

    id = Column(Integer, primary_key=True)
    request_token = Column(String(80), unique=True, nullable=False, index=True)
    user_key = Column(String(80), nullable=False, index=True)
    media_member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    slot_id = Column(Integer, ForeignKey("ad_slots.id"), nullable=False)
    campaign_id = Column(Integer, ForeignKey("campaigns.id"), nullable=False, index=True)
    creative_id = Column(Integer, ForeignKey("creatives.id"), nullable=False)
    match_score = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)

    media_member = relationship("Member")
    slot = relationship("AdSlot")
    campaign = relationship("Campaign")
    creative = relationship("Creative")


class Impression(Base):
    __tablename__ = "impressions"

    id = Column(Integer, primary_key=True)
    request_id = Column(Integer, ForeignKey("ad_requests.id"), unique=True, nullable=False)
    media_member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    cost = Column(Float, default=0.0, nullable=False)
    reported_at = Column(DateTime, default=utcnow, nullable=False, index=True)

    request = relationship("AdRequest")


class Click(Base):
    __tablename__ = "clicks"

    id = Column(Integer, primary_key=True)
    request_id = Column(Integer, ForeignKey("ad_requests.id"), unique=True, nullable=False)
    media_member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    cost = Column(Float, default=0.0, nullable=False)
    reported_at = Column(DateTime, default=utcnow, nullable=False, index=True)

    request = relationship("AdRequest")


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"
    __table_args__ = (UniqueConstraint("request_id", "kind", name="uq_ledger_request_kind"),)

    id = Column(Integer, primary_key=True)
    campaign_id = Column(Integer, ForeignKey("campaigns.id"), nullable=False, index=True)
    media_member_id = Column(Integer, ForeignKey("members.id"), nullable=False, index=True)
    request_id = Column(Integer, ForeignKey("ad_requests.id"), nullable=False)
    kind = Column(String(20), nullable=False)  # IMPRESSION / CLICK
    amount = Column(Float, default=0.0, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)

    campaign = relationship("Campaign")
    media_member = relationship("Member")


class AdminAudit(Base):
    __tablename__ = "admin_audits"

    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer, ForeignKey("platform_users.id"), nullable=False)
    action = Column(String(80), nullable=False)
    detail = Column(String(500), default="")
    created_at = Column(DateTime, default=utcnow, nullable=False)
