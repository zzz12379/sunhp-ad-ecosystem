from __future__ import annotations

import os
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
OUTPUT_ROOT = ROOT
DATA_DIR = Path(os.getenv("DATA_DIR", str(ROOT / "data")))
DATA_DIR.mkdir(parents=True, exist_ok=True)


def _load_dotenv() -> None:
    path = ROOT / ".env"
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()


def env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def default_database_url(filename: str) -> str:
    return f"sqlite:///{(DATA_DIR / filename).as_posix()}"


def database_url(service: str, filename: str) -> str:
    return os.getenv(f"{service.upper()}_DATABASE_URL", default_database_url(filename))


def public_base_url(site: str, default_port: int) -> str:
    return os.getenv(f"{site.upper()}_PUBLIC_BASE_URL", f"http://127.0.0.1:{default_port}").rstrip("/")


SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-this-secret")
AD_UID_COOKIE = "sunhp_ad_uid"
AD_UID_COOKIE_DOMAIN = os.getenv("AD_UID_COOKIE_DOMAIN", "")
COOKIE_SECURE = env_bool("COOKIE_SECURE", False)
SHOP_BASE_URL = public_base_url("SHOP", 5101)
AD_BASE_URL = public_base_url("AD", 5102)
NEWS_BASE_URL = public_base_url("NEWS", 5103)
FEED_BASE_URL = public_base_url("FEED", 5104)
VIDEO_BASE_URL = public_base_url("VIDEO", 5105)
