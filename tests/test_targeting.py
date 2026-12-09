from __future__ import annotations

import json
from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from adplatform.models import (
    AdRequest,
    AdSlot,
    Base,
    Campaign,
    Creative,
    Click,
    Impression,
    LedgerEntry,
    Member,
    PlatformUser,
    UserInterest,
    utcnow,
)
from adplatform.services import record_behavior, report_ad_event, select_ad
from common.security import hash_api_key, hash_password


def make_session():
    engine = create_engine("sqlite:///:memory:", future=True, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def seed_campaign(db):
    shop = Member(code="shop", name="Shop", member_type="ECOMMERCE", api_key_hash=hash_api_key("shop-key"), status="ACTIVE")
    media = Member(code="news", name="News", member_type="MEDIA", api_key_hash=hash_api_key("news-key"), status="ACTIVE")
    db.add_all([shop, media])
    db.flush()
    advertiser = PlatformUser(
        username="advertiser",
        password_hash=hash_password("Password123!"),
        display_name="Advertiser",
        role="ADVERTISER",
        member_id=shop.id,
        status="ACTIVE",
    )
    db.add(advertiser)
    db.flush()
    slot = AdSlot(member_id=media.id, code="NEWS_HOME_TOP", name="Top", size="970x90", status="ACTIVE")
    db.add(slot)
    db.flush()
    campaign = Campaign(
        member_id=shop.id,
        created_by_id=advertiser.id,
        name="Headphone",
        status="ACTIVE",
        pricing_model="CPM",
        bid=12.0,
        budget_total=100.0,
        budget_spent=0.0,
        start_at=utcnow() - timedelta(hours=1),
        end_at=utcnow() + timedelta(days=2),
        landing_url="http://shop.test/product/1",
    )
    db.add(campaign)
    db.flush()
    db.add(
        Creative(
            campaign_id=campaign.id,
            title="降噪耳机",
            description="安静一点",
            image_theme="teal",
            target_tags_json=json.dumps(["数码", "耳机", "降噪"], ensure_ascii=False),
            review_status="APPROVED",
        )
    )
    db.commit()
    return shop, media, campaign


def test_behavior_updates_profile_with_decay_and_match():
    db = make_session()
    seed_campaign(db)
    result = record_behavior(
        db,
        "visitor_1234567890",
        {
            "event_type": "view",
            "product_id": "1",
            "product_name": "降噪耳机",
            "category": "数码",
            "tags": ["数码", "耳机", "降噪", "蓝牙"],
        },
    )
    assert "耳机" in result["accepted_tags"]
    ad = select_ad(db, media_member_id=2, user_key="visitor_1234567890", slot_code="NEWS_HOME_TOP")
    assert ad is not None
    assert ad["title"] == "降噪耳机"
    assert "耳机" in ad["matched_tags"]


def test_no_interest_means_no_ad():
    db = make_session()
    seed_campaign(db)
    assert select_ad(db, media_member_id=2, user_key="visitor_no_profile_123", slot_code="NEWS_HOME_TOP") is None


def test_impression_and_click_are_idempotent_and_billed():
    db = make_session()
    seed_campaign(db)
    record_behavior(
        db,
        "visitor_1234567890",
        {"event_type": "view", "product_id": "1", "category": "数码", "tags": ["耳机"]},
    )
    ad = select_ad(db, media_member_id=2, user_key="visitor_1234567890", slot_code="NEWS_HOME_TOP")
    first = report_ad_event(db, media_member_id=2, token=ad["request_token"], kind="IMPRESSION")
    duplicate = report_ad_event(db, media_member_id=2, token=ad["request_token"], kind="IMPRESSION")
    assert first["status"] == "recorded"
    assert first["amount"] == 0.012
    assert duplicate["status"] == "duplicate"
    assert db.query(Impression).count() == 1
    assert db.query(LedgerEntry).count() == 1


def test_click_on_cpc_campaign_charges_bid():
    db = make_session()
    shop, media, campaign = seed_campaign(db)
    campaign.pricing_model = "CPC"
    campaign.bid = 1.25
    db.commit()
    record_behavior(
        db,
        "visitor_1234567890",
        {"event_type": "view", "product_id": "1", "category": "数码", "tags": ["耳机"]},
    )
    ad = select_ad(db, media_member_id=media.id, user_key="visitor_1234567890", slot_code="NEWS_HOME_TOP")
    result = report_ad_event(db, media_member_id=media.id, token=ad["request_token"], kind="CLICK")
    assert result["amount"] == 1.25
    assert result["landing_url"] == "http://shop.test/product/1"
    assert db.query(Click).count() == 1

