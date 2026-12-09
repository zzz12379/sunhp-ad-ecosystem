from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from adplatform.app import SessionLocal
from adplatform.models import Member
from common.security import hash_api_key


KEY_BY_MEMBER = {
    "shop": os.getenv("SHOP_API_KEY", "dev-shop-key"),
    "news": os.getenv("NEWS_MEDIA_API_KEY", "dev-news-key"),
    "feed": os.getenv("FEED_MEDIA_API_KEY", "dev-feed-key"),
    "video": os.getenv("VIDEO_MEDIA_API_KEY", "dev-video-key"),
}


def main() -> int:
    db = SessionLocal()
    try:
        members = db.query(Member).filter(Member.code.in_(list(KEY_BY_MEMBER))).all()
        if len(members) != len(KEY_BY_MEMBER):
            found = {member.code for member in members}
            missing = sorted(set(KEY_BY_MEMBER) - found)
            print(f"缺少会员：{', '.join(missing)}")
            return 1
        for member in members:
            member.api_key_hash = hash_api_key(KEY_BY_MEMBER[member.code])
            print(f"已同步 {member.code} 的 API Key")
        db.commit()
        print("API Key 同步完成")
        return 0
    finally:
        db.remove()


if __name__ == "__main__":
    raise SystemExit(main())
