from __future__ import annotations

import os

from common.settings import database_url
from media.common import create_media_app


app = create_media_app(
    site_code="video",
    site_label="VIDEO · 短视频",
    site_name="瞬映",
    database_url=database_url("VIDEO", "video.db"),
    slot_code="VIDEO_SIDEBAR_01",
    slot_name="视频页右侧信息流广告",
    api_key=os.getenv("VIDEO_MEDIA_API_KEY", "dev-video-key"),
    template_folder="templates/video",
    theme_class="theme-video",
)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5105, debug=True)
