from __future__ import annotations

import re
import secrets

from flask import g, request

from common.settings import AD_UID_COOKIE, AD_UID_COOKIE_DOMAIN, COOKIE_SECURE


UID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


def ensure_visitor_id() -> str:
    if getattr(g, "ad_uid", None):
        return g.ad_uid
    candidate = request.cookies.get(AD_UID_COOKIE, "")
    if not UID_PATTERN.fullmatch(candidate):
        candidate = secrets.token_urlsafe(18)
        g.ad_uid_changed = True
    else:
        g.ad_uid_changed = False
    g.ad_uid = candidate
    return candidate


def attach_visitor_cookie(response):
    uid = getattr(g, "ad_uid", None)
    if not uid:
        return response
    if not request.cookies.get(AD_UID_COOKIE) or getattr(g, "ad_uid_changed", False):
        response.set_cookie(
            AD_UID_COOKIE,
            uid,
            max_age=60 * 60 * 24 * 365,
            httponly=True,
            samesite="Lax",
            secure=COOKIE_SECURE,
            domain=AD_UID_COOKIE_DOMAIN or None,
            path="/",
        )
    return response
