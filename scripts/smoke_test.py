from __future__ import annotations

import http.cookiejar
import re
import sqlite3
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.settings import DATA_DIR


SHOP = "http://127.0.0.1:5101"
NEWS = "http://127.0.0.1:5103"
FEED = "http://127.0.0.1:5104"
VIDEO = "http://127.0.0.1:5105"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def fetch(opener, url: str) -> tuple[int, str, str]:
    try:
        with opener.open(url, timeout=8) as response:
            return response.status, response.geturl(), response.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return exc.code, exc.geturl(), body


def main() -> int:
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    status, _, product_html = fetch(opener, f"{SHOP}/product/1")
    assert status == 200, f"shop product failed: {status}"
    assert "本次浏览已实时上报广告平台" in product_html, "behavior was not reported to ad platform"
    cookies = {cookie.name: cookie.value for cookie in jar}
    assert "sunhp_ad_uid" in cookies, "anonymous ad uid cookie missing"
    print("[OK] 电商浏览行为已实时上报")

    for label, base in (("新闻", NEWS), ("图文流", FEED), ("视频", VIDEO)):
        status, _, html = fetch(opener, f"{base}/")
        assert status == 200, f"{label} page failed: {status}"
        assert "静界 Pro" in html, f"{label} did not return the interest-matched headphone ad"
        print(f"[OK] {label}站返回与耳机兴趣匹配的广告")

    status, _, news_html = fetch(opener, NEWS)
    match = re.search(r'href="(/go/[A-Za-z0-9_-]+)"', news_html)
    assert match, "click URL not found"
    click_url = NEWS + match.group(1)
    status, final_url, clicked_html = fetch(opener, click_url)
    assert status == 200, f"click redirect failed: {status}"
    assert final_url.startswith(f"{SHOP}/product/1"), f"unexpected landing URL: {final_url}"
    assert "静界 Pro 主动降噪耳机" in clicked_html, "landing page content not found"
    print("[OK] 广告点击已上报并跳转电商落地页")

    with sqlite3.connect(DATA_DIR / "adplatform.db") as db:
        impressions = db.execute("select count(*) from impressions").fetchone()[0]
        clicks = db.execute("select count(*) from clicks").fetchone()[0]
        spend = db.execute("select coalesce(sum(amount),0) from ledger_entries").fetchone()[0]
    assert impressions >= 3, f"expected at least 3 impressions, got {impressions}"
    assert clicks >= 1, f"expected at least 1 click, got {clicks}"
    assert spend > 0, "settlement amount should be positive"
    print(f"[OK] 结算记录正常：曝光 {impressions}，点击 {clicks}，费用 CNY {spend:.4f}")
    print("SMOKE TEST PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
