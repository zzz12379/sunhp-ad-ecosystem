from __future__ import annotations

import os

from common.settings import database_url
from media.common import create_media_app


app = create_media_app(
    site_code="feed",
    site_label="FEED · 图文信息流",
    site_name="微光",
    database_url=database_url("FEED", "feed.db"),
    slot_code="FEED_INLINE_01",
    slot_name="信息流第三条",
    api_key=os.getenv("FEED_MEDIA_API_KEY", "dev-feed-key"),
    template_folder="templates/feed",
    theme_class="theme-feed",
)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5104, debug=True)
