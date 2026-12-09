from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adplatform.app import SessionLocal as AdSession
from adplatform.models import Campaign, Creative
from common.database import make_engine, make_session
from common.settings import database_url
from media.models import ContentItem
from shop.app import SessionLocal as ShopSession
from shop.models import Product


PRODUCT_IMAGES = {
    1: "/static/products/headphones.jpg",
    2: "/static/products/coffee-machine.jpg",
    3: "/static/products/running-shoes.jpg",
    4: "/static/products/camera.jpg",
    5: "/static/products/pillow.jpg",
    6: "/static/products/backpack.jpg",
}

CREATIVE_IMAGES = {
    "静界 Pro 降噪耳机新品周": "/static/creative/headphones.jpg",
    "云萃咖啡机早餐季": "/static/creative/coffee-machine.jpg",
    "疾风跑鞋城市训练计划": "/static/creative/running-shoes.jpg",
    "星野相机旅行季": "/static/creative/camera.jpg",
    "森眠记忆枕睡眠计划": "/static/creative/pillow.jpg",
}

NEWS_IMAGES = {
    "城市夜间经济观察：小店营业到凌晨，街区正在醒来": "/static/news/city-night.jpg",
    "国产降噪技术进入新阶段：更轻、更安静、更省电": "/static/news/headphones-tech.jpg",
    "独立书店的周末：在屏幕之外重新相遇": "/static/news/bookstore.jpg",
    "从五公里开始：城市夜跑路线指南": "/static/news/running.jpg",
    "一杯好咖啡背后的供应链": "/static/news/coffee.jpg",
    "周末展览推荐：在光与材料之间": "/static/news/gallery.jpg",
}

FEED_IMAGES = {
    "耳机通勤实测：早高峰终于安静了": "/static/news/headphones-tech.jpg",
    "今天的咖啡参数：18g 粉，92℃": "/static/news/coffee.jpg",
    "五公里夜跑打卡": "/static/news/running.jpg",
    "周末书展淘到的三本小书": "/static/news/bookstore.jpg",
    "把旅行照片重新整理了一遍": "/static/feed/travel.jpg",
    "给桌面做了一次断舍离": "/static/feed/desk.jpg",
}

VIDEOS = [
    (
        "花朵微距：春日里的一次呼吸", "自然", "光行记", "teal", "00:30", 12600, 1,
        "/static/video/flower-poster.jpg", "/static/video/flower.mp4",
    ),
    (
        "动画短片：兔子的森林午后", "动画", "Blender Open Movies", "orange", "00:10", 8400, 2,
        "/static/video/rabbit-poster.jpg", "/static/video/bunny.mp4",
    ),
    (
        "Sintel：龙与少女的旅程", "动画", "Blender Foundation", "violet", "00:52", 21000, 3,
        "/static/video/sintel-poster.jpg", "/static/video/sintel.mp4",
    ),
]


def media_db(service: str, filename: str):
    engine = make_engine(database_url(service, filename))
    return make_session(engine)()


def update_products() -> int:
    db = ShopSession()
    try:
        count = 0
        for product in db.query(Product).order_by(Product.id).all():
            url = PRODUCT_IMAGES.get(product.id)
            if url:
                product.image_url = url
                count += 1
        db.commit()
        return count
    finally:
        db.close()


def update_creatives() -> int:
    db = AdSession()
    try:
        count = 0
        rows = db.query(Campaign, Creative).join(Creative, Creative.campaign_id == Campaign.id).all()
        for campaign, creative in rows:
            url = CREATIVE_IMAGES.get(campaign.name)
            if url:
                creative.image_url = url
                count += 1
        db.commit()
        return count
    finally:
        db.close()


def update_content(db, mapping: dict[str, str]) -> int:
    count = 0
    for item in db.query(ContentItem).all():
        url = mapping.get(item.title)
        if url:
            item.image_url = url
            count += 1
    db.commit()
    return count


def replace_videos() -> int:
    db = media_db("VIDEO", "video.db")
    try:
        db.query(ContentItem).delete()
        for title, category, author, theme, duration, likes, order, poster, video in VIDEOS:
            db.add(ContentItem(
                title=title,
                summary=f"{title} · 来自瞬映创作者的短视频",
                body=f"这是一条关于{category}的短视频演示内容。媒体站独立存储视频与作者数据。",
                category=category,
                author=author,
                cover_theme=theme,
                image_url=poster,
                poster_url=poster,
                video_url=video,
                duration=duration,
                likes=likes,
                sort_order=order,
            ))
        db.commit()
        return len(VIDEOS)
    finally:
        db.close()


def main() -> int:
    products = update_products()
    creatives = update_creatives()
    news_db = media_db("NEWS", "news.db")
    feed_db = media_db("FEED", "feed.db")
    try:
        news = update_content(news_db, NEWS_IMAGES)
        feed = update_content(feed_db, FEED_IMAGES)
    finally:
        news_db.close()
        feed_db.close()
    videos = replace_videos()

    print(f"商品图片更新：{products}")
    print(f"广告素材图片更新：{creatives}")
    print(f"新闻图片更新：{news}")
    print(f"图文流图片更新：{feed}")
    print(f"视频更新：{videos}")
    print("视觉素材同步完成")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
