from __future__ import annotations

from datetime import datetime
from html import escape

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None


def current_time_display() -> dict[str, str]:
    try:
        now = datetime.now(ZoneInfo("Asia/Shanghai")) if ZoneInfo else datetime.now()
    except Exception:
        now = datetime.now()
    weekdays = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]
    return {
        "date": f"{now.year}年{now.month}月{now.day}日",
        "weekday": weekdays[now.weekday()],
        "time": now.strftime("%H:%M:%S"),
    }


def money(value: float | int | None) -> str:
    return f"¥{float(value or 0):,.2f}"


def percent(value: float | int | None) -> str:
    return f"{float(value or 0):.1f}%"


def dt(value: datetime | None) -> str:
    return value.strftime("%Y-%m-%d %H:%M") if value else "-"


def e(value: object) -> str:
    return escape(str(value or ""))
