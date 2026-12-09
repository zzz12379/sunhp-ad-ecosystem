from __future__ import annotations

from datetime import datetime

from flask import Flask, abort, g, jsonify, redirect, render_template, request
from werkzeug.middleware.proxy_fix import ProxyFix

from common.cookies import attach_visitor_cookie, ensure_visitor_id
from common.database import create_schema, make_engine, make_session
from common.http import ApiError, request_json
from common.settings import AD_BASE_URL, SECRET_KEY
from common.ui import current_time_display
from media.models import Base, ContentItem


def create_media_app(
    *,
    site_code: str,
    site_label: str,
    site_name: str,
    database_url: str,
    slot_code: str,
    slot_name: str,
    api_key: str,
    template_folder: str,
    theme_class: str,
):
    engine = make_engine(database_url)
    SessionLocal = make_session(engine)
    create_schema(Base, engine)

    app = Flask(__name__, template_folder=template_folder)
    app.config.update(SECRET_KEY=SECRET_KEY, SESSION_COOKIE_HTTPONLY=True)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    @app.teardown_appcontext
    def remove_session(exception=None):
        SessionLocal.remove()

    @app.before_request
    def identify_visitor():
        ensure_visitor_id()

    @app.after_request
    def secure_response(response):
        attach_visitor_cookie(response)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.context_processor
    def inject_site():
        return {
            "site_code": site_code,
            "site_label": site_label,
            "site_name": site_name,
            "slot_code": slot_code,
            "slot_name": slot_name,
            "theme_class": theme_class,
            "ad_url": AD_BASE_URL,
            "now_display": current_time_display(),
        }

    @app.template_filter("pretty_time")
    def pretty_time(value: datetime | None):
        return value.strftime("%m月%d日 %H:%M") if value else "-"

    def fetch_ad(user_key: str) -> tuple[dict | None, str]:
        try:
            payload = request_json(
                "POST",
                f"{AD_BASE_URL}/api/v1/ad/request",
                {"user_key": user_key, "slot_code": slot_code},
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=3.0,
            )
            ad = payload.get("ad")
            if not ad:
                return None, payload.get("reason", "暂无匹配广告")
            try:
                report = request_json(
                    "POST",
                    f"{AD_BASE_URL}/api/v1/ad/impression",
                    {"token": ad["request_token"]},
                    headers={"Authorization": f"Bearer {api_key}"},
                    timeout=2.0,
                )
                ad["impression_status"] = report.get("status", "recorded")
                ad["billed_amount"] = report.get("amount", 0)
            except ApiError as exc:
                ad["impression_status"] = f"上报失败：{exc}"
                ad["billed_amount"] = 0
            return ad, ""
        except ApiError as exc:
            return None, f"广告平台接口错误：{exc}"

    def render_home():
        items = SessionLocal.query(ContentItem).order_by(ContentItem.sort_order, ContentItem.id).all()
        ad, ad_error = fetch_ad(g.ad_uid)
        return render_template("index.html", items=items, ad=ad, ad_error=ad_error)

    @app.get("/")
    def index():
        return render_home()

    @app.get("/content/<int:content_id>")
    def content_detail(content_id: int):
        item = SessionLocal.get(ContentItem, content_id)
        if not item:
            abort(404)
        ad, ad_error = fetch_ad(g.ad_uid)
        return render_template("detail.html", item=item, ad=ad, ad_error=ad_error)

    @app.get("/go/<token>")
    def ad_click(token: str):
        try:
            payload = request_json(
                "POST",
                f"{AD_BASE_URL}/api/v1/ad/click",
                {"token": token},
                headers={"Authorization": f"Bearer {api_key}"},
                timeout=3.0,
            )
            landing_url = payload.get("landing_url")
            if landing_url:
                return redirect(landing_url, code=302)
            return "广告点击已记录，但落地页缺失。", 502
        except ApiError as exc:
            return render_template("click_error.html", error=str(exc)), 502

    @app.get("/health")
    def health():
        return jsonify({"service": site_code, "status": "ok", "database": database_url.split(":", 1)[0]})

    return app
