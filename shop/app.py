from __future__ import annotations

import json
import os
from datetime import datetime
from functools import wraps
from html import escape
from urllib.parse import urlencode

from flask import Flask, Response, flash, g, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy import func
from werkzeug.middleware.proxy_fix import ProxyFix

from common.cookies import attach_visitor_cookie, ensure_visitor_id
from common.database import create_schema, make_engine, make_session
from common.http import ApiError, request_json
from common.security import csrf_token, hash_password, validate_csrf, verify_password
from common.ui import current_time_display
from common.settings import AD_BASE_URL, FEED_BASE_URL, NEWS_BASE_URL, SECRET_KEY, VIDEO_BASE_URL, database_url
from shop.models import Base, BehaviorLog, CartItem, Merchant, MerchantUser, Product, utcnow


DATABASE_URL = database_url("SHOP", "shop.db")
SHOP_API_KEY = os.getenv("SHOP_API_KEY", "dev-shop-key")
engine = make_engine(DATABASE_URL)
SessionLocal = make_session(engine)
create_schema(Base, engine)

app = Flask(__name__)
app.config.update(SECRET_KEY=SECRET_KEY, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.jinja_env.filters["tag_list"] = lambda raw: json.loads(raw or "[]")


def product_image_src(product):
    if product.image_url:
        return product.image_url
    return url_for("product_image", product_id=product.id)


app.jinja_env.globals["product_image_src"] = product_image_src


def product_image_absolute_src(product):
    if product.image_url.startswith(("http://", "https://")):
        return product.image_url
    if product.image_url.startswith("/static/"):
        return url_for("static", filename=product.image_url.removeprefix("/static/"), _external=True)
    return url_for("product_image", product_id=product.id, _external=True)


def product_ad_url(product):
    tags = json.loads(product.tags_json or "[]")
    query = urlencode({
        "product_name": product.name,
        "product_description": product.description,
        "product_tags": ", ".join(tags),
        "product_url": url_for("product_detail", product_id=product.id, _external=True),
        "product_image": product_image_absolute_src(product),
    })
    return f"{AD_BASE_URL}/campaign/new?{query}"


app.jinja_env.globals["product_ad_url"] = product_ad_url


@app.teardown_appcontext
def remove_session(exception=None):
    SessionLocal.remove()


@app.before_request
def prepare_request():
    ensure_visitor_id()
    merchant_id = session.get("merchant_id")
    g.merchant = SessionLocal.get(Merchant, merchant_id) if merchant_id else None


@app.after_request
def secure_response(response):
    attach_visitor_cookie(response)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


def _cart_count():
    value = (
        SessionLocal.query(func.coalesce(func.sum(CartItem.quantity), 0))
        .filter(CartItem.user_key == g.ad_uid)
        .scalar()
    )
    return int(value or 0)


@app.context_processor
def inject_globals():
    return {
        "csrf_token": csrf_token,
        "merchant": g.get("merchant"),
        "news_url": NEWS_BASE_URL,
        "feed_url": FEED_BASE_URL,
        "video_url": VIDEO_BASE_URL,
        "ad_url": AD_BASE_URL,
        "now_display": current_time_display(),
        "cart_count": _cart_count(),
    }


def parse_tags(raw: str) -> list[str]:
    values = raw.replace("，", ",").split(",")
    result: list[str] = []
    for value in values:
        tag = value.strip()
        if tag and tag not in result:
            result.append(tag)
    return result[:12]


def merchant_login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.merchant:
            return redirect(url_for("merchant_login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def submit_behavior(user_key: str, product: Product, event_type: str) -> BehaviorLog:
    log = BehaviorLog(user_key=user_key, product_id=product.id, event_type=event_type)
    SessionLocal.add(log)
    SessionLocal.commit()
    payload = {
        "user_key": user_key,
        "event_type": event_type,
        "product_id": str(product.id),
        "product_name": product.name,
        "category": product.category,
        "tags": json.loads(product.tags_json or "[]"),
        "occurred_at": datetime.utcnow().isoformat() + "Z",
    }
    try:
        request_json(
            "POST",
            f"{AD_BASE_URL}/api/v1/behaviors",
            payload,
            headers={"Authorization": f"Bearer {SHOP_API_KEY}"},
            timeout=2.0,
        )
        log.status = "SENT"
        log.error = ""
    except ApiError as exc:
        # The event remains in the outbox for operational retry; the page still works.
        log.status = "FAILED"
        log.error = str(exc)[:300]
    SessionLocal.commit()
    return log


@app.get("/health")
def health():
    return jsonify({"service": "shop", "status": "ok"})


@app.get("/")
def index():
    products = SessionLocal.query(Product).filter(Product.status == "ACTIVE").order_by(Product.id).all()
    return render_template("index.html", products=products)


@app.get("/product/<int:product_id>")
def product_detail(product_id: int):
    product = SessionLocal.get(Product, product_id)
    if not product or product.status != "ACTIVE":
        return ("Not found", 404)
    log = submit_behavior(g.ad_uid, product, "view")
    related = (
        SessionLocal.query(Product)
        .filter(Product.category == product.category, Product.id != product.id, Product.status == "ACTIVE")
        .limit(4)
        .all()
    )
    return render_template("product.html", product=product, related=related, tracking_ok=log.status == "SENT")


@app.get("/cart")
def cart_view():
    rows = (
        SessionLocal.query(CartItem)
        .filter(CartItem.user_key == g.ad_uid)
        .order_by(CartItem.updated_at.desc())
        .all()
    )
    items = []
    total = 0.0
    for row in rows:
        if row.product is None:
            continue
        subtotal = float(row.product.price or 0.0) * int(row.quantity or 0)
        total += subtotal
        items.append({"product": row.product, "quantity": int(row.quantity or 0), "subtotal": subtotal})
    return render_template("cart.html", items=items, total=total)


@app.post("/cart/<int:product_id>")
def add_to_cart(product_id: int):
    validate_csrf()
    product = (
        SessionLocal.query(Product)
        .filter(Product.id == product_id, Product.status == "ACTIVE")
        .with_for_update()
        .one_or_none()
    )
    if not product:
        return ("Not found", 404)
    if int(product.stock or 0) <= 0:
        flash("库存不足，无法加入购物车。", "error")
        return redirect(url_for("product_detail", product_id=product.id))

    item = (
        SessionLocal.query(CartItem)
        .filter(CartItem.user_key == g.ad_uid, CartItem.product_id == product.id)
        .one_or_none()
    )
    if item is None:
        item = CartItem(user_key=g.ad_uid, product_id=product.id, quantity=1)
        SessionLocal.add(item)
    else:
        item.quantity += 1
        item.updated_at = utcnow()

    product.stock -= 1
    SessionLocal.commit()
    log = submit_behavior(g.ad_uid, product, "add_to_cart")
    if log.status == "SENT":
        flash(f"已加入购物车，当前库存 {product.stock}。", "success")
    else:
        flash(f"已加入购物车，当前库存 {product.stock}；广告行为上报稍后重试。", "error")
    return redirect(url_for("product_detail", product_id=product.id))


@app.post("/cart/<int:product_id>/increment")
def increment_cart(product_id: int):
    validate_csrf()
    item = (
        SessionLocal.query(CartItem)
        .filter(CartItem.user_key == g.ad_uid, CartItem.product_id == product_id)
        .one_or_none()
    )
    if item is None or item.product is None:
        flash("购物车中不存在该商品。", "error")
        return redirect(url_for("cart_view"))
    product = (
        SessionLocal.query(Product)
        .filter(Product.id == product_id, Product.status == "ACTIVE")
        .with_for_update()
        .one_or_none()
    )
    if product is None or int(product.stock or 0) <= 0:
        flash("库存不足。", "error")
        return redirect(url_for("cart_view"))
    product.stock -= 1
    item.quantity += 1
    item.updated_at = utcnow()
    SessionLocal.commit()
    submit_behavior(g.ad_uid, product, "add_to_cart")
    return redirect(url_for("cart_view"))


@app.post("/cart/<int:product_id>/decrement")
def decrement_cart(product_id: int):
    validate_csrf()
    item = (
        SessionLocal.query(CartItem)
        .filter(CartItem.user_key == g.ad_uid, CartItem.product_id == product_id)
        .one_or_none()
    )
    if item is None:
        return redirect(url_for("cart_view"))
    product = SessionLocal.get(Product, product_id)
    if item.quantity <= 1:
        if product is not None:
            product.stock += 1
        SessionLocal.delete(item)
    else:
        item.quantity -= 1
        item.updated_at = utcnow()
        if product is not None:
            product.stock += 1
    SessionLocal.commit()
    return redirect(url_for("cart_view"))


@app.post("/cart/<int:product_id>/remove")
def remove_from_cart(product_id: int):
    validate_csrf()
    item = (
        SessionLocal.query(CartItem)
        .filter(CartItem.user_key == g.ad_uid, CartItem.product_id == product_id)
        .one_or_none()
    )
    if item is None:
        return redirect(url_for("cart_view"))
    product = SessionLocal.get(Product, product_id)
    if product is not None:
        product.stock += int(item.quantity or 0)
    SessionLocal.delete(item)
    SessionLocal.commit()
    flash("已从购物车移除。", "success")
    return redirect(url_for("cart_view"))

@app.get("/product-image/<int:product_id>.svg")
def product_image(product_id: int):
    product = SessionLocal.get(Product, product_id)
    if not product:
        return ("Not found", 404)
    palettes = {
        "teal": ("#0f766e", "#99f6e4", "#ecfdf5"),
        "orange": ("#c2410c", "#fed7aa", "#fff7ed"),
        "violet": ("#6d28d9", "#ddd6fe", "#f5f3ff"),
        "blue": ("#1d4ed8", "#bfdbfe", "#eff6ff"),
        "rose": ("#be123c", "#fecdd3", "#fff1f2"),
    }
    bg, glow, soft = palettes.get(product.image_theme, palettes["teal"])
    name = escape(product.name[:16])
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600" viewBox="0 0 800 600">
<defs><radialGradient id="g"><stop stop-color="{glow}"/><stop offset="1" stop-color="{glow}" stop-opacity="0"/></radialGradient></defs>
<rect width="800" height="600" rx="30" fill="{soft}"/><circle cx="610" cy="110" r="300" fill="url(#g)" opacity=".9"/>
<circle cx="215" cy="340" r="120" fill="{bg}" opacity=".12"/><path d="M90 450 C220 290 420 540 730 330" fill="none" stroke="{bg}" stroke-width="22" opacity=".18"/>
<rect x="64" y="64" width="210" height="40" rx="20" fill="{bg}" opacity=".12"/><text x="96" y="92" fill="{bg}" font-size="18" font-family="Microsoft YaHei,sans-serif">{escape(product.category)}</text>
<text x="64" y="488" fill="{bg}" font-size="46" font-weight="700" font-family="Microsoft YaHei,sans-serif">{name}</text>
<text x="66" y="534" fill="{bg}" opacity=".64" font-size="22" font-family="Microsoft YaHei,sans-serif">SUNHP SELECT</text>
</svg>"""
    return Response(svg, mimetype="image/svg+xml", headers={"Cache-Control": "public, max-age=300"})


@app.route("/merchant/login", methods=["GET", "POST"])
def merchant_login():
    if g.merchant:
        return redirect(url_for("merchant_dashboard"))
    if request.method == "POST":
        validate_csrf()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = SessionLocal.query(MerchantUser).filter(MerchantUser.username == username).one_or_none()
        if user and user.status == "ACTIVE" and verify_password(password, user.password_hash):
            session.clear()
            session["merchant_id"] = user.merchant_id
            session["csrf_token"] = csrf_token()
            return redirect(url_for("merchant_dashboard"))
        flash("账号或密码错误。", "error")
    return render_template("merchant_login.html")


@app.post("/merchant/logout")
def merchant_logout():
    validate_csrf()
    session.clear()
    return redirect(url_for("index"))


@app.get("/merchant")
@merchant_login_required
def merchant_dashboard():
    products = SessionLocal.query(Product).filter(Product.merchant_id == g.merchant.id).order_by(Product.id.desc()).all()
    logs = SessionLocal.query(BehaviorLog).order_by(BehaviorLog.created_at.desc()).limit(12).all()
    sent = SessionLocal.query(BehaviorLog).filter(BehaviorLog.status == "SENT").count()
    failed = SessionLocal.query(BehaviorLog).filter(BehaviorLog.status == "FAILED").count()
    return render_template("merchant_dashboard.html", products=products, logs=logs, sent=sent, failed=failed)


@app.route("/merchant/products/new", methods=["GET", "POST"])
@merchant_login_required
def merchant_product_new():
    if request.method == "POST":
        validate_csrf()
        product = _product_from_form()
        SessionLocal.add(product)
        SessionLocal.commit()
        flash("商品已创建。", "success")
        return redirect(url_for("merchant_dashboard"))
    return render_template("product_form.html", product=None)


@app.route("/merchant/products/<int:product_id>/edit", methods=["GET", "POST"])
@merchant_login_required
def merchant_product_edit(product_id: int):
    product = SessionLocal.get(Product, product_id)
    if not product or product.merchant_id != g.merchant.id:
        return ("Not found", 404)
    if request.method == "POST":
        validate_csrf()
        _product_from_form(product)
        SessionLocal.commit()
        flash("商品已更新。", "success")
        return redirect(url_for("merchant_dashboard"))
    return render_template("product_form.html", product=product)


@app.post("/merchant/products/<int:product_id>/toggle")
@merchant_login_required
def merchant_product_toggle(product_id: int):
    validate_csrf()
    product = SessionLocal.get(Product, product_id)
    if product and product.merchant_id == g.merchant.id:
        product.status = "INACTIVE" if product.status == "ACTIVE" else "ACTIVE"
        SessionLocal.commit()
    return redirect(url_for("merchant_dashboard"))


def _product_from_form(product: Product | None = None) -> Product:
    product = product or Product(merchant_id=g.merchant.id)
    product.name = request.form.get("name", "").strip()
    product.category = request.form.get("category", "").strip()
    product.tags_json = json.dumps(parse_tags(request.form.get("tags", "")), ensure_ascii=False)
    product.description = request.form.get("description", "").strip()
    product.price = max(float(request.form.get("price", "0") or 0), 0.0)
    product.stock = max(int(request.form.get("stock", "0") or 0), 0)
    product.image_theme = request.form.get("image_theme", "teal")
    return product


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5101, debug=True)
