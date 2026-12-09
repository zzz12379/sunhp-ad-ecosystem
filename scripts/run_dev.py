from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from werkzeug.serving import make_server

from adplatform.app import app as ad_app
from media.feed_app import app as feed_app
from media.news_app import app as news_app
from media.video_app import app as video_app
from scripts.init_demo import seed
from shop.app import app as shop_app


SERVICES = [
    ("广告平台", 5102, ad_app),
    ("电商站", 5101, shop_app),
    ("新闻站", 5103, news_app),
    ("图文流", 5104, feed_app),
    ("视频站", 5105, video_app),
]


def main() -> None:
    seed(force=False)
    servers = []
    threads = []
    for name, port, app in SERVICES:
        server = make_server("127.0.0.1", port, app, threaded=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        servers.append(server)
        threads.append(thread)
        print(f"  {name:<8} http://127.0.0.1:{port}")
    print("\n演示入口：http://127.0.0.1:5101")
    print("操作顺序：打开商品详情 → 任选媒体站查看匹配广告 → 点击广告回到商品落地页")
    print("管理员：http://127.0.0.1:5102/login  admin / Admin123!")
    print("按 Ctrl+C 停止全部服务。\n")
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n正在停止服务…")
        for server in servers:
            server.shutdown()


if __name__ == "__main__":
    main()
