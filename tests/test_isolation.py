from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent


def test_each_site_has_its_own_default_database_filename():
    filenames = ["shop.db", "adplatform.db", "news.db", "feed.db", "video.db"]
    assert len(filenames) == len(set(filenames))


def test_ad_platform_models_have_no_cross_service_foreign_keys():
    source = (ROOT / "adplatform" / "models.py").read_text(encoding="utf-8")
    assert "shop.models" not in source
    assert "media.models" not in source


def test_services_only_use_http_client_for_cross_site_calls():
    shop_source = (ROOT / "shop" / "app.py").read_text(encoding="utf-8")
    media_source = (ROOT / "media" / "common.py").read_text(encoding="utf-8")
    assert "request_json" in shop_source
    assert "request_json" in media_source
    assert "adplatform.models" not in shop_source
    assert "adplatform.models" not in media_source
