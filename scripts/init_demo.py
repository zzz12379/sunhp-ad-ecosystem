from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common.database import create_schema, make_engine, make_session
from common.security import hash_api_key, hash_password
from common.settings import SHOP_BASE_URL, database_url

from adplatform import models as ad_models
from media import models as media_models
from shop import models as shop_models


def now():
    return datetime.utcnow()


def _session_for(base, env_name: str, filename: str):
    engine = make_engine(database_url(env_name, filename))
    if os.getenv("DEMO_RESET", "").lower() in {"1", "true", "yes"}:
        base.metadata.drop_all(engine)
    create_schema(base, engine)
    return make_session(engine)


def seed(force: bool = False) -> None:
    if force:
        os.environ["DEMO_RESET"] = "1"
    shop_db = _session_for(shop_models.Base, "SHOP", "shop.db")
    ad_db = _session_for(ad_models.Base, "AD", "adplatform.db")
    news_db = _session_for(media_models.Base, "NEWS", "news.db")
    feed_db = _session_for(media_models.Base, "FEED", "feed.db")
    video_db = _session_for(media_models.Base, "VIDEO", "video.db")

    if ad_db.query(ad_models.Member).count() and not force:
        print("演示数据已存在，跳过初始化。需要重建请运行：python scripts/init_demo.py --reset")
        for db in (shop_db, ad_db, news_db, feed_db, video_db):
            db.remove()
        return

    _seed_shop(shop_db)
    _seed_ad_platform(ad_db)
    _seed_news(news_db)
    _seed_feed(feed_db)
    _seed_video(video_db)
    for db in (shop_db, ad_db, news_db, feed_db, video_db):
        db.remove()
    print("演示数据初始化完成。")


def _seed_shop(db) -> None:
    merchant = shop_models.Merchant(name="SunHP 数码优选", domain="shop.sunhp.cn", status="ACTIVE")
    db.add(merchant)
    db.flush()
    db.add(
        shop_models.MerchantUser(
            merchant_id=merchant.id,
            username="merchant",
            password_hash=hash_password("Merchant123!"),
            display_name="优选商家",
            status="ACTIVE",
        )
    )
    products = [
        ("静界 Pro 主动降噪耳机", "数码", ["数码", "耳机", "降噪", "蓝牙", "通勤"], 899.0, 120, "teal", "40dB 深度主动降噪，30 小时续航。为地铁通勤与专注工作而生，支持双设备无缝切换。"),
        ("云萃半自动咖啡机", "家电", ["家电", "咖啡", "厨房", "早餐"], 1599.0, 38, "orange", "20Bar 高压萃取与自动奶泡系统，在家的第一杯精品咖啡。"),
        ("疾风轻量跑鞋", "运动", ["运动", "跑步", "鞋", "户外", "轻量"], 499.0, 200, "blue", "单只 198g，碳纤维推进板与高回弹中底，为日常五公里到半马设计。"),
        ("星野便携相机", "数码", ["摄影", "旅行", "相机", "数码", "Vlog"], 3299.0, 25, "violet", "一英寸大底，4K 60fps，口袋尺寸。把旅行中的光与故事完整带走。"),
        ("森眠记忆枕", "家居", ["睡眠", "家居", "枕头", "健康"], 269.0, 86, "rose", "分区承托颈椎，慢回弹记忆棉，适配侧睡与仰睡。"),
        ("晴空通勤双肩包", "配饰", ["通勤", "背包", "旅行", "数码"], 359.0, 64, "orange", "16 英寸电脑仓、防泼水面料与独立鞋仓，轻装应对每一天。"),
    ]
    for index, (name, category, tags, price, stock, theme, description) in enumerate(products, start=1):
        db.add(
            shop_models.Product(
                merchant_id=merchant.id,
                name=name,
                category=category,
                tags_json=json.dumps(tags, ensure_ascii=False),
                description=description,
                price=price,
                stock=stock,
                image_theme=theme,
                status="ACTIVE",
            )
        )
    db.commit()


def _seed_ad_platform(db) -> None:
    members = [
        ("shop", "SunHP 数码优选", "ECOMMERCE", "shop.sunhp.cn", "dev-shop-key"),
        ("news", "潮汐新闻", "MEDIA", "news.sunhp.cn", "dev-news-key"),
        ("feed", "微光图文", "MEDIA", "feed.sunhp.cn", "dev-feed-key"),
        ("video", "瞬映视频", "MEDIA", "video.sunhp.cn", "dev-video-key"),
    ]
    member_map = {}
    for code, name, member_type, domain, api_key in members:
        member = ad_models.Member(
            code=code,
            name=name,
            member_type=member_type,
            domain=domain,
            api_key_hash=hash_api_key(api_key),
            status="ACTIVE",
        )
        db.add(member)
        db.flush()
        member_map[code] = member

    admin = ad_models.PlatformUser(
        username="admin",
        password_hash=hash_password("Admin123!"),
        display_name="平台管理员",
        role="ADMIN",
        status="ACTIVE",
    )
    advertiser = ad_models.PlatformUser(
        username="advertiser",
        password_hash=hash_password("Advertiser123!"),
        display_name="优选商家投放员",
        role="ADVERTISER",
        member_id=member_map["shop"].id,
        status="ACTIVE",
    )
    db.add_all([admin, advertiser])
    for code, username in (("news", "news_provider"), ("feed", "feed_provider"), ("video", "video_provider")):
        db.add(
            ad_models.PlatformUser(
                username=username,
                password_hash=hash_password("Provider123!"),
                display_name=f"{member_map[code].name}运营",
                role="INVENTORY",
                member_id=member_map[code].id,
                status="ACTIVE",
            )
        )
    db.flush()

    slots = [
        ("news", "NEWS_HOME_TOP", "新闻首页顶部横幅", "970x90"),
        ("feed", "FEED_INLINE_01", "信息流第三条", "640x180"),
        ("video", "VIDEO_SIDEBAR_01", "视频页右侧信息流广告", "320x180"),
    ]
    slot_map = {}
    for code, slot_code, name, size in slots:
        slot = ad_models.AdSlot(member_id=member_map[code].id, code=slot_code, name=name, size=size, status="ACTIVE")
        db.add(slot)
        db.flush()
        slot_map[slot_code] = slot

    campaign_specs = [
        ("静界 Pro 降噪耳机新品周", "静界 Pro · 把世界调成静音", "40dB 深度降噪，30 小时续航。通勤路上，只听你想听的。", "teal", ["数码", "耳机", "降噪", "蓝牙", "通勤"], "CPM", 12.0, 2000.0, 1, "ACTIVE", "APPROVED"),
        ("云萃咖啡机早餐季", "在家，也能喝到一杯好咖啡", "20Bar 高压萃取，一键奶泡。把清晨的第一缕香气留给自己。", "orange", ["家电", "咖啡", "厨房", "早餐"], "CPC", 1.2, 1500.0, 2, "ACTIVE", "APPROVED"),
        ("疾风跑鞋城市训练计划", "轻 198g，跑得更远一点", "碳纤维推进板与高回弹中底，陪你从五公里跑到半马。", "blue", ["运动", "跑步", "鞋", "户外"], "CPM", 10.0, 1200.0, 3, "ACTIVE", "APPROVED"),
        ("星野相机旅行季", "把旅途的光，完整带走", "一英寸大底，4K 60fps，口袋里的创作相机。", "violet", ["摄影", "旅行", "相机", "Vlog"], "CPC", 1.5, 1800.0, 4, "ACTIVE", "APPROVED"),
        ("森眠记忆枕睡眠计划", "今晚，让颈椎真正休息", "分区承托、慢回弹记忆棉，找回一夜好眠。", "rose", ["睡眠", "家居", "枕头"], "CPM", 8.0, 800.0, 5, "PENDING", "PENDING"),
    ]
    creative_images = {
        "静界 Pro 降噪耳机新品周": "/static/creative/headphones.jpg",
        "云萃咖啡机早餐季": "/static/creative/coffee-machine.jpg",
        "疾风跑鞋城市训练计划": "/static/creative/running-shoes.jpg",
        "星野相机旅行季": "/static/creative/camera.jpg",
        "森眠记忆枕睡眠计划": "/static/creative/pillow.jpg",
    }
    for name, title, description, theme, tags, pricing, bid, budget, product_id, status, review_status in campaign_specs:
        campaign = ad_models.Campaign(
            member_id=member_map["shop"].id,
            created_by_id=advertiser.id,
            name=name,
            status=status,
            pricing_model=pricing,
            bid=bid,
            budget_total=budget,
            budget_spent=0.0,
            start_at=now() - timedelta(hours=2),
            end_at=now() + timedelta(days=30),
            landing_url=f"{SHOP_BASE_URL}/product/{product_id}",
        )
        db.add(campaign)
        db.flush()
        db.add(
            ad_models.Creative(
                campaign_id=campaign.id,
                title=title,
                description=description,
                image_theme=theme,
                target_tags_json=json.dumps(tags, ensure_ascii=False),
                review_status=review_status,
                review_note="演示数据：审核通过" if review_status == "APPROVED" else "",
                reviewed_at=now() if review_status == "APPROVED" else None,
            )
        )
    db.add(ad_models.AdminAudit(actor_id=admin.id, action="SEED_DEMO", detail="初始化演示会员、广告位与广告计划"))
    db.commit()


def _seed_news(db) -> None:
    items = [
        ("城市夜间经济观察：小店营业到凌晨，街区正在醒来", "从深夜食堂到 24 小时书店，城市公共空间正在重新定义夜晚。", "晚上十点，街角咖啡店刚刚换上一盏暖色灯。越来越多的经营者开始把营业时间向后延展，也把城市生活带到更丰富的时段。", "城市", "林川", "teal", 1),
        ("国产降噪技术进入新阶段：更轻、更安静、更省电", "新一代混合主动降噪方案正在消费电子市场加速落地。", "算法、芯片和声学结构协同进化，使主动降噪设备在重量和续航之间取得新的平衡。通勤、开放办公和长途飞行成为最主要的使用场景。", "科技", "周屿", "blue", 2),
        ("独立书店的周末：在屏幕之外重新相遇", "纸页、咖啡与小型分享会，让社区重新拥有慢下来的空间。", "周末的独立书店里，人们围坐在一张长桌旁交换最近读到的句子。它们不在热搜上，却构成了城市生活细腻的纹理。", "文化", "苏禾", "orange", 3),
        ("从五公里开始：城市夜跑路线指南", "沿河步道、公园外环与老城街巷，三条适合初跑者的路线。", "夜跑最重要的是安全和节奏。选择照明良好、补给方便且人流适中的路线，让跑步成为一件可以长期坚持的事。", "运动", "陈野", "violet", 4),
        ("一杯好咖啡背后的供应链", "从产地处理法到烘焙曲线，日常风味来自一连串微小选择。", "咖啡的甜感、酸质和醇厚度并不只由冲煮决定。生豆处理、运输与烘焙计划共同塑造了杯中风味。", "生活", "许知", "rose", 5),
        ("周末展览推荐：在光与材料之间", "三场关于摄影、建筑与手工艺的展览将在本周开幕。", "摄影展以城市夜色为主题，建筑展关注旧厂房更新，手工艺展则把材料本身作为主角。", "文化", "宋黎", "teal", 6),
    ]
    for title, summary, body, category, author, theme, order in items:
        db.add(media_models.ContentItem(title=title, summary=summary, body=body, category=category, author=author, cover_theme=theme, sort_order=order, published_at=now() - timedelta(hours=order)))
    db.commit()


def _seed_feed(db) -> None:
    items = [
        ("耳机通勤实测：早高峰终于安静了", "连续戴了两周，地铁低频噪音明显变轻，双设备切换也很顺。", "最近把通勤路线从地铁换成公交，环境噪声更复杂，反而更能看出降噪能力的差别。", "数码", "阿远", "teal", 1286, 1, ""),
        ("今天的咖啡参数：18g 粉，92℃", "新豆子第一次试，酸甜平衡比预期更好。", "研磨度比昨天粗半格，出液时间 28 秒。记录一下，明天继续微调。", "生活", "Mori", "orange", 642, 2, ""),
        ("五公里夜跑打卡", "沿河的风很舒服，最后一公里反而越跑越轻。", "今天没有追配速，只关注呼吸和落脚。运动最开心的部分，是身体逐渐配合起来。", "运动", "小北", "blue", 864, 3, ""),
        ("周末书展淘到的三本小书", "一本关于城市，一本关于摄影，还有一本薄薄的随笔。", "纸书的触感是屏幕替代不了的。今天的展位不大，但每一本都挑得很认真。", "文化", "青禾", "violet", 431, 4, ""),
        ("把旅行照片重新整理了一遍", "删掉重复构图后，留下的都是光线刚好的瞬间。", "以前总舍不得删，现在更在意故事线索。每座城市留下三张就够。", "旅行", "Nana", "rose", 903, 5, ""),
        ("给桌面做了一次断舍离", "只留下每天真正会用的东西，思路也清晰了。", "键盘、台灯、一副耳机和一本正在读的书。减少选择之后，注意力更容易回来。", "生活", "栗子", "teal", 577, 6, ""),
    ]
    for title, summary, body, category, author, theme, likes, order, duration in items:
        db.add(media_models.ContentItem(title=title, summary=summary, body=body, category=category, author=author, cover_theme=theme, likes=likes, sort_order=order, duration=duration, published_at=now() - timedelta(minutes=order * 26)))
    db.commit()


def _seed_video(db) -> None:
    items = [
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
    for title, category, author, theme, duration, likes, order, poster, video in items:
        db.add(media_models.ContentItem(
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
            published_at=now() - timedelta(hours=order),
        ))
    db.commit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="初始化 SunHP 多站点广告生态演示数据")
    parser.add_argument("--reset", action="store_true", help="删除演示数据库后重建")
    args = parser.parse_args()
    seed(force=args.reset)
