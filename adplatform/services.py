from __future__ import annotations

import json
import math
import secrets
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from adplatform.models import (
    AdRequest,
    AdSlot,
    BehaviorEvent,
    Campaign,
    Click,
    Creative,
    Impression,
    LedgerEntry,
    UserInterest,
    utcnow,
)


EVENT_WEIGHTS = {"view": 1.0, "add_to_cart": 3.0, "purchase": 5.0}
MAX_TAGS_PER_BEHAVIOR = 12


def parse_tags(raw: str | list[str] | None) -> list[str]:
    if isinstance(raw, list):
        values = raw
    else:
        try:
            values = json.loads(raw or "[]")
        except (json.JSONDecodeError, TypeError):
            values = []
    result: list[str] = []
    for value in values:
        tag = str(value).strip()
        if tag and tag not in result:
            result.append(tag)
    return result[:MAX_TAGS_PER_BEHAVIOR]


def _decay_interests(session: Session, user_key: str, now: datetime) -> None:
    rows = session.query(UserInterest).filter(UserInterest.user_key == user_key).all()
    for row in rows:
        last = row.updated_at or now
        days = max((now - last).total_seconds() / 86400.0, 0.0)
        row.score *= math.pow(0.5, days / 7.0)
        row.updated_at = now


def record_behavior(session: Session, user_key: str, payload: dict[str, Any]) -> dict[str, Any]:
    now = utcnow()
    event_type = str(payload.get("event_type", "view"))
    base_weight = EVENT_WEIGHTS.get(event_type, 1.0)
    supplied_weight = float(payload.get("weight") or base_weight)
    weight = max(0.1, min(supplied_weight, 10.0))
    category = str(payload.get("category", "")).strip()
    tags = parse_tags(payload.get("tags"))
    if category and category not in tags:
        tags.insert(0, category)

    occurred_at = payload.get("occurred_at")
    if occurred_at:
        try:
            parsed = datetime.fromisoformat(str(occurred_at).replace("Z", "+00:00")).replace(tzinfo=None)
        except ValueError:
            parsed = now
    else:
        parsed = now

    _decay_interests(session, user_key, now)
    for tag in tags:
        row = (
            session.query(UserInterest)
            .filter(UserInterest.user_key == user_key, UserInterest.tag == tag)
            .one_or_none()
        )
        if row is None:
            row = UserInterest(user_key=user_key, tag=tag, score=0.0, updated_at=now)
            session.add(row)
        row.score = min(float(row.score or 0.0) + weight, 100.0)
        row.updated_at = now

    session.add(
        BehaviorEvent(
            user_key=user_key,
            event_type=event_type,
            product_id=str(payload.get("product_id", "")),
            product_name=str(payload.get("product_name", "")),
            category=category,
            tags_json=json.dumps(tags, ensure_ascii=False),
            weight=weight,
            occurred_at=parsed,
            received_at=now,
        )
    )

    rows = (
        session.query(UserInterest)
        .filter(UserInterest.user_key == user_key)
        .order_by(UserInterest.score.desc())
        .all()
    )
    for stale in rows[24:]:
        session.delete(stale)
    session.commit()
    return {
        "user_key": user_key,
        "accepted_tags": tags,
        "top_interests": [
            {"tag": row.tag, "score": round(row.score, 3)} for row in rows[:8]
        ],
    }


def profile_for_user(session: Session, user_key: str) -> list[dict[str, Any]]:
    rows = (
        session.query(UserInterest)
        .filter(UserInterest.user_key == user_key)
        .order_by(UserInterest.score.desc())
        .all()
    )
    return [{"tag": row.tag, "score": round(row.score, 3), "updated_at": row.updated_at} for row in rows]


def _active_campaigns(session: Session, now: datetime):
    return (
        session.query(Campaign, Creative)
        .join(Creative, Creative.campaign_id == Campaign.id)
        .filter(
            Campaign.status == "ACTIVE",
            Creative.review_status == "APPROVED",
            Campaign.start_at <= now,
            Campaign.end_at >= now,
            Campaign.budget_spent < Campaign.budget_total,
        )
        .all()
    )


def select_ad(
    session: Session,
    *,
    media_member_id: int,
    user_key: str,
    slot_code: str,
) -> dict[str, Any] | None:
    slot = (
        session.query(AdSlot)
        .filter(
            AdSlot.member_id == media_member_id,
            AdSlot.code == slot_code,
            AdSlot.status == "ACTIVE",
        )
        .one_or_none()
    )
    if slot is None:
        raise ValueError("广告位不存在或已停用")

    interests = profile_for_user(session, user_key)
    if not interests:
        return None
    profile = {item["tag"]: float(item["score"]) for item in interests}
    candidates: list[tuple[float, Campaign, Creative, list[str]]] = []
    now = utcnow()

    for campaign, creative in _active_campaigns(session, now):
        target_tags = parse_tags(creative.target_tags_json)
        matched = [tag for tag in target_tags if tag in profile]
        if not matched:
            continue
        interest_score = sum(profile[tag] for tag in matched)
        # Relevance is dominant; bid nudges otherwise comparable creatives.
        rank_score = interest_score * 100.0 + float(campaign.bid or 0.0)
        candidates.append((rank_score, campaign, creative, matched))

    if not candidates:
        return None

    _, campaign, creative, matched = max(candidates, key=lambda item: item[0])
    token = secrets.token_urlsafe(24)
    request = AdRequest(
        request_token=token,
        user_key=user_key,
        media_member_id=media_member_id,
        slot_id=slot.id,
        campaign_id=campaign.id,
        creative_id=creative.id,
        match_score=sum(profile[tag] for tag in matched),
        created_at=now,
    )
    session.add(request)
    session.commit()
    return {
        "request_token": token,
        "campaign_id": campaign.id,
        "creative_id": creative.id,
        "title": creative.title,
        "description": creative.description,
        "image_theme": creative.image_theme,
        "creative_image_path": creative.image_url,
        "cta": "立即查看",
        "landing_url": campaign.landing_url,
        "matched_tags": matched,
        "match_score": round(request.match_score, 3),
        "slot": {"code": slot.code, "name": slot.name, "size": slot.size},
        "pricing_model": campaign.pricing_model,
    }


def report_ad_event(
    session: Session,
    *,
    media_member_id: int,
    token: str,
    kind: str,
) -> dict[str, Any]:
    kind = kind.upper()
    if kind not in {"IMPRESSION", "CLICK"}:
        raise ValueError("未知事件类型")
    request = session.query(AdRequest).filter(AdRequest.request_token == token).one_or_none()
    if request is None:
        raise LookupError("广告请求不存在")
    if request.media_member_id != media_member_id:
        raise PermissionError("广告请求不属于该媒体")

    model = Impression if kind == "IMPRESSION" else Click
    existing = session.query(model).filter(model.request_id == request.id).one_or_none()
    if existing is not None:
        return {
            "status": "duplicate",
            "kind": kind,
            "amount": round(float(existing.cost), 6),
            "landing_url": request.campaign.landing_url if kind == "CLICK" else None,
        }

    campaign = request.campaign
    amount = 0.0
    if kind == "IMPRESSION" and campaign.pricing_model == "CPM":
        amount = float(campaign.bid) / 1000.0
    if kind == "CLICK" and campaign.pricing_model == "CPC":
        amount = float(campaign.bid)
    remaining = max(float(campaign.budget_total) - float(campaign.budget_spent), 0.0)
    if amount > remaining:
        raise ValueError("广告预算不足")

    event = model(request_id=request.id, media_member_id=media_member_id, cost=amount)
    session.add(event)
    session.add(
        LedgerEntry(
            campaign_id=campaign.id,
            media_member_id=media_member_id,
            request_id=request.id,
            kind=kind,
            amount=amount,
        )
    )
    campaign.budget_spent = float(campaign.budget_spent) + amount
    session.commit()
    return {
        "status": "recorded",
        "kind": kind,
        "amount": round(amount, 6),
        "landing_url": campaign.landing_url if kind == "CLICK" else None,
    }


def campaign_stats(session: Session) -> dict[int, dict[str, int]]:
    impressions = dict(
        session.query(AdRequest.campaign_id, func.count(Impression.id))
        .join(Impression, Impression.request_id == AdRequest.id)
        .group_by(AdRequest.campaign_id)
        .all()
    )
    clicks = dict(
        session.query(AdRequest.campaign_id, func.count(Click.id))
        .join(Click, Click.request_id == AdRequest.id)
        .group_by(AdRequest.campaign_id)
        .all()
    )
    return {
        campaign_id: {
            "impressions": int(impressions.get(campaign_id, 0)),
            "clicks": int(clicks.get(campaign_id, 0)),
        }
        for campaign_id in set(impressions) | set(clicks)
    }


def provider_earnings(session: Session, member_id: int) -> dict[str, Any]:
    total = (
        session.query(func.coalesce(func.sum(LedgerEntry.amount), 0.0))
        .filter(LedgerEntry.media_member_id == member_id)
        .scalar()
    )
    impressions = session.query(func.count(Impression.id)).filter(Impression.media_member_id == member_id).scalar()
    clicks = session.query(func.count(Click.id)).filter(Click.media_member_id == member_id).scalar()
    return {"total": float(total or 0.0), "impressions": int(impressions or 0), "clicks": int(clicks or 0)}


def expire_old_requests(session: Session, days: int = 30) -> int:
    cutoff = utcnow() - timedelta(days=days)
    count = session.query(AdRequest).filter(AdRequest.created_at < cutoff).count()
    return count
