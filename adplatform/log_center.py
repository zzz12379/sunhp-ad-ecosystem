from __future__ import annotations

import csv
import io
import json
import time
from datetime import datetime, timedelta, timezone

from flask import (
    Blueprint,
    Response,
    current_app,
    g,
    redirect,
    render_template_string,
    request,
    session,
)

from adplatform.models import (
    AdRequest,
    AdminAudit,
    BehaviorEvent,
    Click,
    Impression,
    LedgerEntry,
    PlatformUser,
)


log_bp = Blueprint("log_center", __name__, url_prefix="/admin")

CHINA_TZ = timezone(timedelta(hours=8))


def _to_china_time(value):
    if value is None:
        return datetime.min
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(CHINA_TZ).replace(tzinfo=None)


def _mask(value: str) -> str:
    text = str(value or "")
    if len(text) > 12:
        return f"{text[:6]}...{text[-4:]}"
    return text


def _admin_db():
    if not session.get("user_id"):
        return None

    from adplatform.app import SessionLocal

    db = SessionLocal()
    user = db.get(PlatformUser, session["user_id"])
    if not user or user.role != "ADMIN":
        db.close()
        return None
    return db


def _add(items, when, source, level, action, actor, message, detail=""):
    items.append(
        {
            "time": _to_china_time(when),
            "source": source,
            "level": level,
            "action": action,
            "actor": actor,
            "message": message,
            "detail": detail,
        }
    )


def _collect(db):
    items = []

    audits = (
        db.query(AdminAudit)
        .order_by(AdminAudit.created_at.desc())
        .limit(80)
        .all()
    )
    for row in audits:
        _add(
            items,
            row.created_at,
            "admin",
            "INFO",
            row.action,
            f"管理员#{row.actor_id}",
            row.detail,
        )

    behaviors = (
        db.query(BehaviorEvent)
        .order_by(BehaviorEvent.received_at.desc())
        .limit(80)
        .all()
    )
    for row in behaviors:
        detail = {
            "product_id": row.product_id,
            "product_name": row.product_name,
            "category": row.category,
            "tags": row.tags_json,
            "weight": row.weight,
        }
        _add(
            items,
            row.received_at,
            "shop",
            "INFO",
            f"BEHAVIOR_{row.event_type.upper()}",
            _mask(row.user_key),
            f"{row.product_name or '(未命名商品)'} / 商品 #{row.product_id}",
            json.dumps(detail, ensure_ascii=False),
        )

    requests = (
        db.query(AdRequest)
        .order_by(AdRequest.created_at.desc())
        .limit(80)
        .all()
    )
    for row in requests:
        detail = {
            "request_id": row.id,
            "media_member_id": row.media_member_id,
            "slot_id": row.slot_id,
            "campaign_id": row.campaign_id,
            "creative_id": row.creative_id,
            "match_score": row.match_score,
        }
        _add(
            items,
            row.created_at,
            "platform",
            "INFO",
            "AD_REQUEST",
            _mask(row.user_key),
            f"媒体 {row.media_member_id} 请求广告，匹配计划 #{row.campaign_id}",
            json.dumps(detail, ensure_ascii=False),
        )

    impressions = (
        db.query(Impression)
        .order_by(Impression.reported_at.desc())
        .limit(80)
        .all()
    )
    for row in impressions:
        _add(
            items,
            row.reported_at,
            "platform",
            "INFO",
            "AD_IMPRESSION",
            f"媒体#{row.media_member_id}",
            f"广告请求 #{row.request_id} 曝光，费用 ¥{row.cost:.4f}",
            json.dumps(
                {"request_id": row.request_id, "cost": row.cost},
                ensure_ascii=False,
            ),
        )

    clicks = (
        db.query(Click)
        .order_by(Click.reported_at.desc())
        .limit(80)
        .all()
    )
    for row in clicks:
        _add(
            items,
            row.reported_at,
            "platform",
            "INFO",
            "AD_CLICK",
            f"媒体#{row.media_member_id}",
            f"广告请求 #{row.request_id} 点击，费用 ¥{row.cost:.4f}",
            json.dumps(
                {"request_id": row.request_id, "cost": row.cost},
                ensure_ascii=False,
            ),
        )

    ledgers = (
        db.query(LedgerEntry)
        .order_by(LedgerEntry.created_at.desc())
        .limit(80)
        .all()
    )
    for row in ledgers:
        _add(
            items,
            row.created_at,
            "platform",
            "INFO",
            f"SETTLEMENT_{row.kind}",
            f"媒体#{row.media_member_id}",
            f"计划 #{row.campaign_id} 结算 ¥{row.amount:.4f}",
            json.dumps(
                {
                    "campaign_id": row.campaign_id,
                    "amount": row.amount,
                    "request_id": row.request_id,
                },
                ensure_ascii=False,
            ),
        )

    items.sort(key=lambda item: item["time"], reverse=True)
    return items[:200]


def _filtered(db):
    source = request.args.get("source", "").strip()
    keyword = request.args.get("q", "").strip().lower()
    items = _collect(db)

    if source:
        items = [item for item in items if item["source"] == source]

    if keyword:
        items = [
            item
            for item in items
            if keyword in (item["action"] or "").lower()
            or keyword in (item["message"] or "").lower()
            or keyword in (item["actor"] or "").lower()
        ]

    return items, source, keyword


PAGE = """
<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>日志中心 · SunHP</title>
<style>
body{margin:0;background:#f4f7f5;color:#10231f;font-family:"Microsoft YaHei",system-ui,sans-serif}
header{background:#fff;border-bottom:1px solid #dce6e1;padding:16px 28px;display:flex;gap:20px;align-items:center}
header a{color:#0f766e;text-decoration:none}
.wrap{max-width:1320px;margin:26px auto;padding:0 22px}
h1{margin:0 0 8px;font-size:30px}
.muted{color:#61736e;font-size:13px}
form{display:flex;gap:10px;flex-wrap:wrap;margin:18px 0;background:#fff;padding:16px;border:1px solid #dce6e1;border-radius:16px}
select,input,button{font:inherit;padding:9px 11px;border:1px solid #cbd8d3;border-radius:9px;background:#fff}
button,.export{background:#0f766e;color:#fff;border:0;border-radius:9px;padding:10px 14px;text-decoration:none;cursor:pointer}
.card{background:#fff;border:1px solid #dce6e1;border-radius:18px;overflow:hidden;box-shadow:0 16px 40px rgba(16,35,31,.06)}
table{width:100%;border-collapse:collapse;font-size:13px}
th,td{padding:12px 14px;border-bottom:1px solid #edf2ef;text-align:left;vertical-align:top}
th{color:#61736e;font-size:12px;background:#fbfdfc}
.badge{display:inline-block;padding:3px 7px;border-radius:99px;font-size:11px;font-weight:700}
.admin{background:#e3edff;color:#1d4ed8}
.shop{background:#fff0d5;color:#8a5a00}
.platform{background:#dcfae6;color:#067647}
code{font-size:11px;white-space:pre-wrap;word-break:break-word}
details summary{cursor:pointer;color:#0f766e}
.toolbar{display:flex;justify-content:space-between;align-items:center;margin-bottom:14px}
</style>
</head>
<body>
<header>
  <a href="/admin">← 返回管理后台</a>
  <a href="/admin/reviews">广告审核</a>
  <a href="/admin/members">会员管理</a>
</header>
<div class="wrap">
  <h1>日志中心</h1>
  <div class="muted">聚合管理员审计、电商行为、广告请求、曝光、点击和结算日志。HTTP 访问日志写入 systemd journal。</div>

  <form method="get">
    <select name="source">
      <option value="">全部来源</option>
      <option value="admin" {{ 'selected' if selected_source == 'admin' else '' }}>管理操作</option>
      <option value="shop" {{ 'selected' if selected_source == 'shop' else '' }}>电商行为</option>
      <option value="platform" {{ 'selected' if selected_source == 'platform' else '' }}>广告平台</option>
    </select>
    <input name="q" value="{{ keyword }}" placeholder="搜索动作、内容或用户">
    <button type="submit">筛选</button>
  </form>

  <div class="toolbar">
    <span class="muted">当前显示 {{ items|length }} 条</span>
    <a class="export" href="{{ url_for('log_center.admin_logs_export', source=selected_source, q=keyword) }}">导出 CSV</a>
  </div>

  <div class="card">
    <table>
      <thead>
        <tr>
          <th>时间</th>
          <th>来源</th>
          <th>动作</th>
          <th>操作者</th>
          <th>内容</th>
          <th>详情</th>
        </tr>
      </thead>
      <tbody>
      {% for item in items %}
        <tr>
          <td>{{ item.time.strftime('%Y-%m-%d %H:%M:%S') if item.time else '-' }}</td>
          <td><span class="badge {{ item.source }}">{{ item.source }}</span></td>
          <td><strong>{{ item.action }}</strong></td>
          <td>{{ item.actor }}</td>
          <td>{{ item.message }}</td>
          <td>
            {% if item.detail %}
            <details><summary>查看</summary><code>{{ item.detail }}</code></details>
            {% else %}-{% endif %}
          </td>
        </tr>
      {% else %}
        <tr><td colspan="6">暂无日志</td></tr>
      {% endfor %}
      </tbody>
    </table>
  </div>
</div>
</body>
</html>
"""


@log_bp.route("/logs")
def admin_logs():
    if not session.get("user_id"):
        return redirect("/login")

    db = _admin_db()
    if db is None:
        return redirect("/")

    try:
        items, source, keyword = _filtered(db)
        return render_template_string(
            PAGE,
            items=items,
            selected_source=source,
            keyword=keyword,
        )
    finally:
        db.close()


@log_bp.route("/logs/export")
def admin_logs_export():
    if not session.get("user_id"):
        return Response("Unauthorized", 401)

    db = _admin_db()
    if db is None:
        return Response("Forbidden", 403)

    try:
        items, _, _ = _filtered(db)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["time", "source", "level", "action", "actor", "message", "detail"])
        for item in items:
            writer.writerow(
                [
                    item["time"].strftime("%Y-%m-%d %H:%M:%S") if item["time"] else "",
                    item["source"],
                    item["level"],
                    item["action"],
                    item["actor"],
                    item["message"],
                    item["detail"],
                ]
            )
        return Response(
            "\ufeff" + output.getvalue(),
            mimetype="text/csv; charset=utf-8",
            headers={"Content-Disposition": "attachment; filename=sunhp-logs.csv"},
        )
    finally:
        db.close()


@log_bp.before_app_request
def mark_request_start():
    g._request_log_started = time.monotonic()


@log_bp.after_app_request
def log_http_request(response):
    if request.path.startswith("/static/"):
        return response

    elapsed = int(
        (time.monotonic() - getattr(g, "_request_log_started", time.monotonic())) * 1000
    )
    user = getattr(g, "user", None)
    actor = user.username if user else "anonymous"
    ip = request.headers.get("X-Forwarded-For") or request.remote_addr or "-"
    message = (
        f"method={request.method} path={request.full_path.rstrip('?')} "
        f"status={response.status_code} ms={elapsed} ip={ip} actor={actor}"
    )

    if response.status_code >= 500:
        current_app.logger.error("http_access %s", message)
    elif response.status_code >= 400:
        current_app.logger.warning("http_access %s", message)
    else:
        current_app.logger.info("http_access %s", message)

    return response