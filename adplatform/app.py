from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta
from functools import wraps
from pathlib import Path
from urllib.parse import urlparse

from flask import Flask, Response, flash, g, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy import func
from sqlalchemy.orm import joinedload
from werkzeug.middleware.proxy_fix import ProxyFix

from adplatform.models import (
    AdRequest,
    AdSlot,
    AdminAudit,
    Base,
    BehaviorEvent,
    Campaign,
    Click,
    Creative,
    Impression,
    LedgerEntry,
    Member,
    PlatformUser,
    UserInterest,
    utcnow,
)
from adplatform.services import (
    parse_tags,
    profile_for_user,
    provider_earnings,
    record_behavior,
    report_ad_event,
    select_ad,
)
from common.cookies import attach_visitor_cookie, ensure_visitor_id
from common.database import create_schema, make_engine, make_session
from common.security import (
    bearer_token,
    csrf_token,
    hash_api_key,
    hash_password,
    login_required,
    new_api_key,
    validate_csrf,
    verify_api_key,
    verify_password,
)
from common.settings import AD_BASE_URL, SECRET_KEY, database_url
from common.ui import current_time_display, dt, money, percent


DATABASE_URL = database_url("AD", "adplatform.db")
engine = make_engine(DATABASE_URL)
SessionLocal = make_session(engine)
create_schema(Base, engine)

app = Flask(__name__)
app.config.update(SECRET_KEY=SECRET_KEY, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax", MAX_CONTENT_LENGTH=8 * 1024 * 1024)
CREATIVE_IMAGE_DIR = Path(__file__).resolve().parent / "static" / "creative"
CREATIVE_IMAGE_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_IMAGE_MIMES = {"image/jpeg", "image/png", "image/webp"}
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.jinja_env.filters.update(money=money, dt=dt, percent=percent)


@app.teardown_appcontext
def remove_session(exception=None):
    SessionLocal.remove()


@app.before_request
def load_logged_in_user():
    ensure_visitor_id()
    user_id = session.get("user_id")
    g.user = SessionLocal.get(PlatformUser, user_id) if user_id else None


@app.after_request
def secure_response(response):
    attach_visitor_cookie(response)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    return response


@app.context_processor
def inject_globals():
    return {"csrf_token": csrf_token, "current_user": g.get("user"), "now_display": current_time_display()}


def role_required(*roles: str):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if not g.user or g.user.status != "ACTIVE" or g.user.role not in roles:
                flash("当前账号无权访问该页面。", "error")
                return redirect(url_for("dashboard"))
            return view(*args, **kwargs)

        return wrapped

    return decorator


def authenticated_member(expected_type: str) -> Member:
    token = bearer_token()
    if not token:
        raise PermissionError("缺少媒体 API Key")
    members = SessionLocal.query(Member).filter(Member.status == "ACTIVE", Member.member_type == expected_type).all()
    for member in members:
        if verify_api_key(token, member.api_key_hash):
            g.api_member = member
            return member
    raise PermissionError("API Key 无效")


def api_error(message: str, status: int = 400):
    return jsonify({"error": message}), status


@app.get("/health")
def health():
    return jsonify({"service": "ad-platform", "status": "ok", "database": DATABASE_URL.split(":", 1)[0]})


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        validate_csrf()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = SessionLocal.query(PlatformUser).filter(PlatformUser.username == username).one_or_none()
        if user and user.status == "ACTIVE" and verify_password(password, user.password_hash):
            session.clear()
            session["user_id"] = user.id
            session["csrf_token"] = csrf_token()
            next_path = request.args.get("next", "")
            if next_path.startswith("/") and not next_path.startswith("//"):
                return redirect(next_path)
            return redirect(url_for("dashboard"))
        flash("用户名或密码错误，或账号已停用。", "error")
    return render_template("login.html")


@app.post("/logout")
def logout():
    validate_csrf()
    session.clear()
    return redirect(url_for("login"))


@app.get("/")
def dashboard():
    if not g.user:
        return redirect(url_for("login"))
    if g.user.role == "ADMIN":
        return redirect(url_for("admin_dashboard"))
    if g.user.role == "ADVERTISER":
        return redirect(url_for("advertiser_dashboard"))
    return redirect(url_for("provider_dashboard"))


@app.get("/admin")
@role_required("ADMIN")
def admin_dashboard():
    db = SessionLocal
    pending_reviews = (
        db.query(Campaign)
        .join(Creative, Creative.campaign_id == Campaign.id)
        .filter(Campaign.status == "PENDING", Creative.review_status == "PENDING")
        .count()
    )
    summary = {
        "members": db.query(Member).count(),
        "ecommerce": db.query(Member).filter(Member.member_type == "ECOMMERCE").count(),
        "media": db.query(Member).filter(Member.member_type == "MEDIA").count(),
        "active_campaigns": db.query(Campaign).filter(Campaign.status == "ACTIVE").count(),
        "pending_reviews": pending_reviews,
        "profiles": db.query(UserInterest.user_key).distinct().count(),
        "impressions": db.query(Impression).count(),
        "clicks": db.query(Click).count(),
        "spend": float(db.query(func.coalesce(func.sum(LedgerEntry.amount), 0.0)).scalar() or 0.0),
    }
    audits = db.query(AdminAudit).order_by(AdminAudit.created_at.desc()).limit(8).all()
    return render_template("admin_dashboard.html", summary=summary, audits=audits)


@app.route("/admin/members", methods=["GET", "POST"])
@role_required("ADMIN")
def admin_members():
    db = SessionLocal
    if request.method == "POST":
        validate_csrf()
        code = request.form.get("code", "").strip().lower()
        name = request.form.get("name", "").strip()
        member_type = request.form.get("member_type", "").strip().upper()
        domain = request.form.get("domain", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if member_type not in {"ECOMMERCE", "MEDIA"} or not code or not name or not username or len(password) < 8:
            flash("请完整填写会员信息，密码至少 8 位。", "error")
        elif db.query(Member).filter(Member.code == code).first() or db.query(PlatformUser).filter(PlatformUser.username == username).first():
            flash("会员代码或用户名已存在。", "error")
        else:
            api_key = new_api_key(member_type.lower())
            member = Member(
                code=code,
                name=name,
                member_type=member_type,
                domain=domain,
                api_key_hash=hash_api_key(api_key),
                status="ACTIVE",
            )
            db.add(member)
            db.flush()
            role = "ADVERTISER" if member_type == "ECOMMERCE" else "INVENTORY"
            db.add(
                PlatformUser(
                    username=username,
                    password_hash=hash_password(password),
                    display_name=name,
                    role=role,
                    member_id=member.id,
                    status="ACTIVE",
                )
            )
            db.add(AdminAudit(actor_id=g.user.id, action="CREATE_MEMBER", detail=f"{code} / {name}"))
            db.commit()
            flash(f"会员已创建。API Key 只显示这一次：{api_key}", "success")
            return redirect(url_for("admin_members"))
    members = db.query(Member).order_by(Member.member_type, Member.code).all()
    users = db.query(PlatformUser).order_by(PlatformUser.id).all()
    slots = db.query(AdSlot).order_by(AdSlot.member_id, AdSlot.code).all()
    return render_template("admin_members.html", members=members, users=users, slots=slots)


@app.post("/admin/members/<int:member_id>/toggle")
@role_required("ADMIN")
def admin_toggle_member(member_id: int):
    validate_csrf()
    member = SessionLocal.get(Member, member_id)
    if member:
        member.status = "SUSPENDED" if member.status == "ACTIVE" else "ACTIVE"
        SessionLocal.add(AdminAudit(actor_id=g.user.id, action="TOGGLE_MEMBER", detail=f"{member.code} -> {member.status}"))
        SessionLocal.commit()
    return redirect(url_for("admin_members"))


@app.get("/admin/reviews")
@role_required("ADMIN")
def admin_reviews():
    campaigns = (
        SessionLocal.query(Campaign)
        .options(joinedload(Campaign.creative), joinedload(Campaign.member), joinedload(Campaign.creator))
        .filter(Campaign.status.in_(["PENDING", "ACTIVE", "REJECTED", "PAUSED"]))
        .order_by(Campaign.status, Campaign.created_at.desc())
        .all()
    )
    tags = {campaign.id: parse_tags(campaign.creative.target_tags_json) if campaign.creative else [] for campaign in campaigns}
    return render_template("admin_reviews.html", campaigns=campaigns, campaign_tags=tags)


@app.post("/admin/reviews/<int:campaign_id>")
@role_required("ADMIN")
def admin_review_campaign(campaign_id: int):
    validate_csrf()
    campaign = SessionLocal.get(Campaign, campaign_id)
    if campaign and campaign.creative:
        action = request.form.get("action", "")
        note = request.form.get("note", "").strip()
        if action == "approve":
            campaign.status = "ACTIVE"
            campaign.creative.review_status = "APPROVED"
            campaign.creative.review_note = note or "审核通过"
        elif action == "reject":
            campaign.status = "REJECTED"
            campaign.creative.review_status = "REJECTED"
            campaign.creative.review_note = note or "审核未通过"
        else:
            flash("未知审核操作。", "error")
            return redirect(url_for("admin_reviews"))
        campaign.creative.reviewed_at = utcnow()
        SessionLocal.add(AdminAudit(actor_id=g.user.id, action=f"REVIEW_{action.upper()}", detail=f"campaign={campaign.id}"))
        SessionLocal.commit()
        flash("审核结果已保存。", "success")
    return redirect(url_for("admin_reviews"))


@app.get("/admin/profiles")
@role_required("ADMIN")
def admin_profiles():
    user_keys = [
        row[0]
        for row in SessionLocal.query(UserInterest.user_key)
        .group_by(UserInterest.user_key)
        .order_by(func.max(UserInterest.updated_at).desc())
        .limit(100)
        .all()
    ]
    profiles = []
    for key in user_keys:
        interests = profile_for_user(SessionLocal, key)
        event_count = SessionLocal.query(BehaviorEvent).filter(BehaviorEvent.user_key == key).count()
        profiles.append({"user_key": key, "interests": interests, "event_count": event_count})
    return render_template("admin_profiles.html", profiles=profiles)


@app.post("/admin/profiles/<user_key>/tags")
@role_required("ADMIN")
def admin_add_profile_tag(user_key: str):
    validate_csrf()
    tag = request.form.get("tag", "").strip()
    try:
        score = max(0.0, min(float(request.form.get("score", "1") or 1), 100.0))
    except ValueError:
        score = 1.0
    if tag:
        row = SessionLocal.query(UserInterest).filter_by(user_key=user_key, tag=tag).one_or_none()
        if row is None:
            row = UserInterest(user_key=user_key, tag=tag, score=score, updated_at=utcnow())
            SessionLocal.add(row)
        else:
            row.score = score
            row.updated_at = utcnow()
        SessionLocal.add(AdminAudit(actor_id=g.user.id, action="EDIT_PROFILE", detail=f"{user_key}:{tag}={score}"))
        SessionLocal.commit()
        flash("兴趣标签已更新。", "success")
    return redirect(url_for("admin_profiles"))


@app.get("/advertiser")
@role_required("ADVERTISER")
def advertiser_dashboard():
    campaigns = (
        SessionLocal.query(Campaign)
        .options(joinedload(Campaign.creative))
        .filter(Campaign.member_id == g.user.member_id)
        .order_by(Campaign.created_at.desc())
        .all()
    )
    stats = {campaign.id: _campaign_stats(campaign.id) for campaign in campaigns}
    return render_template("advertiser_dashboard.html", campaigns=campaigns, stats=stats, member=g.user.member)


def _campaign_stats(campaign_id: int) -> dict[str, float | int]:
    db = SessionLocal
    impressions = db.query(Impression).join(AdRequest, Impression.request_id == AdRequest.id).filter(AdRequest.campaign_id == campaign_id).count()
    clicks = db.query(Click).join(AdRequest, Click.request_id == AdRequest.id).filter(AdRequest.campaign_id == campaign_id).count()
    spend = float(
        db.query(func.coalesce(func.sum(LedgerEntry.amount), 0.0))
        .filter(LedgerEntry.campaign_id == campaign_id)
        .scalar()
        or 0.0
    )
    ctr = (clicks / impressions * 100.0) if impressions else 0.0
    return {"impressions": impressions, "clicks": clicks, "ctr": ctr, "spend": spend}


def _campaign_prefill(source) -> dict[str, str]:
    product_name = str(source.get("product_name", "")).strip()
    campaign_name = str(source.get("name", "")).strip()
    title = str(source.get("title", "")).strip()
    description = str(source.get("description", "")).strip()
    landing_url = str(source.get("landing_url", "")).strip()
    target_tags = str(source.get("target_tags", "")).strip()
    image_url = str(source.get("prefill_image_url", "")).strip()

    if product_name:
        campaign_name = campaign_name or f"{product_name}推广"
        title = title or product_name
    description = description or str(source.get("product_description", "")).strip()
    landing_url = landing_url or str(source.get("product_url", "")).strip()
    target_tags = target_tags or str(source.get("product_tags", "")).strip()
    image_url = image_url or str(source.get("product_image", "")).strip()
    return {
        "name": campaign_name,
        "title": title,
        "description": description,
        "landing_url": landing_url,
        "target_tags": target_tags,
        "image_url": image_url,
    }


@app.route("/campaign/new", methods=["GET", "POST"])
@role_required("ADVERTISER")
def campaign_new():
    now = datetime.now().replace(microsecond=0)
    default_start = (now + timedelta(minutes=5)).strftime("%Y-%m-%dT%H:%M")
    default_end = (now + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M")
    source = request.form if request.method == "POST" else request.args
    prefill = _campaign_prefill(source)

    def render_form():
        return render_template("campaign_new.html", default_start=default_start, default_end=default_end, prefill=prefill)

    if request.method == "POST":
        validate_csrf()
        try:
            budget = float(request.form.get("budget", "0"))
            bid = float(request.form.get("bid", "0"))
            start_at = datetime.fromisoformat(request.form.get("start_at", ""))
            end_at = datetime.fromisoformat(request.form.get("end_at", ""))
        except ValueError:
            flash("预算、出价或投放时间格式不正确。", "error")
            return render_form()
        landing_url = request.form.get("landing_url", "").strip()
        parsed = urlparse(landing_url)
        if budget <= 0 or bid <= 0 or end_at <= start_at:
            flash("预算和出价必须大于 0，结束时间必须晚于开始时间。", "error")
        elif parsed.scheme not in {"http", "https"} or not parsed.netloc:
            flash("落地页必须是完整的 http/https 地址。", "error")
        else:
            image_url = prefill["image_url"]
            uploaded = request.files.get("creative_image")
            if uploaded and uploaded.filename:
                extension = Path(uploaded.filename).suffix.lower()
                if extension not in ALLOWED_IMAGE_EXTENSIONS or uploaded.mimetype not in ALLOWED_IMAGE_MIMES:
                    flash("只支持 JPG、PNG、WEBP 图片，且文件不能超过 8 MB。", "error")
                    return render_form()
                filename = f"{uuid.uuid4().hex}{extension}"
                uploaded.save(CREATIVE_IMAGE_DIR / filename)
                image_url = f"/static/creative/{filename}"
            elif image_url and not (image_url.startswith("http://") or image_url.startswith("https://") or image_url.startswith("/static/")):
                image_url = ""

            campaign = Campaign(
                member_id=g.user.member_id,
                created_by_id=g.user.id,
                name=request.form.get("name", "").strip(),
                status="PENDING",
                pricing_model=request.form.get("pricing_model", "CPM"),
                bid=bid,
                budget_total=budget,
                budget_spent=0.0,
                start_at=start_at,
                end_at=end_at,
                landing_url=landing_url,
            )
            SessionLocal.add(campaign)
            SessionLocal.flush()
            creative = Creative(
                campaign_id=campaign.id,
                title=request.form.get("title", "").strip(),
                description=request.form.get("description", "").strip(),
                image_theme=request.form.get("image_theme", "teal"),
                image_url=image_url,
                target_tags_json=json.dumps(
                    [tag.strip() for tag in request.form.get("target_tags", "").replace("，", ",").split(",") if tag.strip()],
                    ensure_ascii=False,
                ),
                review_status="PENDING",
            )
            SessionLocal.add(creative)
            SessionLocal.commit()
            flash("广告已提交平台审核。", "success")
            return redirect(url_for("advertiser_dashboard"))
    return render_form()


@app.get("/campaign/<int:campaign_id>")
@role_required("ADVERTISER", "ADMIN")
def campaign_detail(campaign_id: int):
    campaign = SessionLocal.get(Campaign, campaign_id)
    if not campaign or (g.user.role == "ADVERTISER" and campaign.member_id != g.user.member_id):
        return ("Not found", 404)
    requests = (
        SessionLocal.query(AdRequest)
        .options(joinedload(AdRequest.media_member), joinedload(AdRequest.slot))
        .filter(AdRequest.campaign_id == campaign.id)
        .order_by(AdRequest.created_at.desc())
        .limit(30)
        .all()
    )
    tags = parse_tags(campaign.creative.target_tags_json) if campaign.creative else []
    return render_template(
        "campaign_detail.html",
        campaign=campaign,
        stats=_campaign_stats(campaign.id),
        requests=requests,
        tags=tags,
    )


@app.post("/campaign/<int:campaign_id>/toggle")
@role_required("ADVERTISER")
def campaign_toggle(campaign_id: int):
    validate_csrf()
    campaign = SessionLocal.get(Campaign, campaign_id)
    if campaign and campaign.member_id == g.user.member_id and campaign.creative and campaign.creative.review_status == "APPROVED":
        campaign.status = "PAUSED" if campaign.status == "ACTIVE" else "ACTIVE"
        SessionLocal.commit()
    return redirect(url_for("advertiser_dashboard"))


@app.get("/provider")
@role_required("INVENTORY")
def provider_dashboard():
    member = g.user.member
    earnings = provider_earnings(SessionLocal, member.id)
    slots = SessionLocal.query(AdSlot).filter(AdSlot.member_id == member.id).order_by(AdSlot.code).all()
    requests = (
        SessionLocal.query(AdRequest)
        .options(joinedload(AdRequest.campaign), joinedload(AdRequest.creative), joinedload(AdRequest.slot))
        .filter(AdRequest.media_member_id == member.id)
        .order_by(AdRequest.created_at.desc())
        .limit(20)
        .all()
    )
    impressions = {row[0] for row in SessionLocal.query(Impression.request_id).filter(Impression.media_member_id == member.id).all()}
    clicks = {row[0] for row in SessionLocal.query(Click.request_id).filter(Click.media_member_id == member.id).all()}
    return render_template(
        "provider_dashboard.html",
        member=member,
        earnings=earnings,
        slots=slots,
        requests=requests,
        impression_ids=impressions,
        click_ids=clicks,
    )


@app.post("/api/v1/behaviors")
def api_behaviors():
    try:
        authenticated_member("ECOMMERCE")
        payload = request.get_json(silent=True) or {}
        user_key = str(payload.get("user_key", "")).strip()
        if len(user_key) < 16:
            return api_error("user_key 无效")
        result = record_behavior(SessionLocal, user_key, payload)
        return jsonify({"accepted": True, **result})
    except PermissionError as exc:
        return api_error(str(exc), 401)
    except (ValueError, TypeError) as exc:
        return api_error(str(exc), 422)


@app.post("/api/v1/ad/request")
def api_ad_request():
    try:
        member = authenticated_member("MEDIA")
        payload = request.get_json(silent=True) or {}
        user_key = str(payload.get("user_key", "")).strip()
        slot_code = str(payload.get("slot_code", "")).strip()
        if len(user_key) < 16:
            return api_error("user_key 无效")
        ad = select_ad(SessionLocal, media_member_id=member.id, user_key=user_key, slot_code=slot_code)
        if ad is None:
            return jsonify({"ad": None, "reason": "暂无与用户兴趣匹配的在投广告"})
        image_path = ad.pop("creative_image_path", "")
        if image_path.startswith(("http://", "https://")):
            ad["creative_image_url"] = image_path
        elif image_path.startswith("/static/"):
            ad["creative_image_url"] = url_for("static", filename=image_path.removeprefix("/static/"), _external=True)
        else:
            ad["creative_image_url"] = url_for("creative_image", creative_id=ad["creative_id"], _external=True)
        return jsonify({"ad": ad})
    except PermissionError as exc:
        return api_error(str(exc), 401)
    except ValueError as exc:
        return api_error(str(exc), 422)


@app.post("/api/v1/ad/impression")
def api_impression():
    try:
        member = authenticated_member("MEDIA")
        payload = request.get_json(silent=True) or {}
        result = report_ad_event(SessionLocal, media_member_id=member.id, token=str(payload.get("token", "")), kind="IMPRESSION")
        return jsonify(result)
    except PermissionError as exc:
        return api_error(str(exc), 403)
    except LookupError as exc:
        return api_error(str(exc), 404)
    except ValueError as exc:
        return api_error(str(exc), 409)


@app.post("/api/v1/ad/click")
def api_click():
    try:
        member = authenticated_member("MEDIA")
        payload = request.get_json(silent=True) or {}
        result = report_ad_event(SessionLocal, media_member_id=member.id, token=str(payload.get("token", "")), kind="CLICK")
        return jsonify(result)
    except PermissionError as exc:
        return api_error(str(exc), 403)
    except LookupError as exc:
        return api_error(str(exc), 404)
    except ValueError as exc:
        return api_error(str(exc), 409)


@app.get("/api/v1/creatives/<int:creative_id>/image")
def creative_image(creative_id: int):
    creative = SessionLocal.get(Creative, creative_id)
    if not creative or creative.review_status != "APPROVED":
        return ("Not found", 404)
    palettes = {
        "teal": ("#0f766e", "#99f6e4", "#134e4a"),
        "orange": ("#c2410c", "#fed7aa", "#7c2d12"),
        "violet": ("#6d28d9", "#ddd6fe", "#4c1d95"),
        "blue": ("#1d4ed8", "#bfdbfe", "#1e3a8a"),
        "rose": ("#be123c", "#fecdd3", "#881337"),
    }
    bg, glow, fg = palettes.get(creative.image_theme, palettes["teal"])
    title = escape(creative.title[:18])
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="960" height="420" viewBox="0 0 960 420">
<defs><radialGradient id="g"><stop stop-color="{glow}" stop-opacity=".9"/><stop offset="1" stop-color="{glow}" stop-opacity="0"/></radialGradient></defs>
<rect width="960" height="420" rx="32" fill="{bg}"/><circle cx="780" cy="80" r="300" fill="url(#g)"/>
<path d="M0 340 C240 220 420 420 960 250 L960 420 L0 420Z" fill="{fg}" opacity=".75"/>
<text x="64" y="172" fill="#fff" font-size="52" font-family="Microsoft YaHei,Noto Sans SC,sans-serif" font-weight="700">{title}</text>
<text x="66" y="232" fill="#fff" opacity=".84" font-size="24" font-family="Microsoft YaHei,Noto Sans SC,sans-serif">SUNHP 精准广告 · 兴趣匹配</text>
<text x="66" y="318" fill="#fff" font-size="20" font-family="Microsoft YaHei,Noto Sans SC,sans-serif" opacity=".65">POWERED BY ADPLATFORM</text>
</svg>"""
    return Response(svg, mimetype="image/svg+xml", headers={"Cache-Control": "public, max-age=300"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5102, debug=True)

from adplatform.log_center import log_bp
app.register_blueprint(log_bp)
