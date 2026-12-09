from __future__ import annotations

import os

from common.settings import database_url
from media.common import create_media_app


app = create_media_app(
    site_code="news",
    site_label="NEWS · 新闻媒体",
    site_name="潮汐新闻",
    database_url=database_url("NEWS", "news.db"),
    slot_code="NEWS_HOME_TOP",
    slot_name="新闻首页顶部横幅",
    api_key=os.getenv("NEWS_MEDIA_API_KEY", "dev-news-key"),
    template_folder="templates/news",
    theme_class="theme-news",
)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5103, debug=True)
