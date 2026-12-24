import json
from pathlib import Path

import pytest

from garagecrawler.config import (
    TargetError,
    load_target,
    resolve_target,
    settings_for_mode,
)
from garagecrawler.settings import (
    AUTOTHROTTLE_ENABLED,
    CONCURRENT_REQUESTS,
    CONCURRENT_REQUESTS_PER_DOMAIN,
    COOKIES_ENABLED,
    DOWNLOAD_DELAY,
    DOWNLOADER_MIDDLEWARES,
    HTTPCACHE_ENABLED,
    RETRY_ENABLED,
    ROBOTSTXT_OBEY,
)


def test_quotes_example_is_standard():
    target = load_target(resolve_target("quotes"))
    assert target["name"] == "quotes"
    assert target["mode"] == "standard"
    assert target["start_urls"] == ["https://quotes.toscrape.com/"]
    assert target["max_pages"] == 2
    assert "text" in target["fields"]


def test_settings_defaults_are_fast_and_direct():
    assert ROBOTSTXT_OBEY is True
    assert AUTOTHROTTLE_ENABLED is False
    assert DOWNLOAD_DELAY == 0
    assert HTTPCACHE_ENABLED is False
    assert RETRY_ENABLED is False
    assert COOKIES_ENABLED is True
    assert CONCURRENT_REQUESTS == 32
    assert CONCURRENT_REQUESTS_PER_DOMAIN == 16
    assert DOWNLOADER_MIDDLEWARES["scrapy.downloadermiddlewares.retry.RetryMiddleware"] is None
    assert (
        DOWNLOADER_MIDDLEWARES["scrapy.downloadermiddlewares.httpproxy.HttpProxyMiddleware"]
        is None
    )


def test_mode_settings():
    standard = settings_for_mode("standard")
    full = settings_for_mode("full_speed")
    assert standard["ROBOTSTXT_OBEY"] is True
    assert standard["CONCURRENT_REQUESTS"] == 32
    assert standard["CONCURRENT_REQUESTS_PER_DOMAIN"] == 16
    assert standard["DOWNLOAD_DELAY"] == 0
    assert standard["AUTOTHROTTLE_ENABLED"] is False
    assert standard["HTTPCACHE_ENABLED"] is False
    assert standard["RETRY_ENABLED"] is False
    assert standard["COOKIES_ENABLED"] is True
    assert full["ROBOTSTXT_OBEY"] is False
    assert full["DOWNLOAD_DELAY"] == 0
    assert full["AUTOTHROTTLE_ENABLED"] is False
    assert full["HTTPCACHE_ENABLED"] is False
    assert full["CONCURRENT_REQUESTS"] == 128
    assert full["CONCURRENT_REQUESTS_PER_DOMAIN"] == 128
    with pytest.raises(TargetError):
        settings_for_mode("stealth")


def test_json_target_and_validation(tmp_path: Path):
    path = tmp_path / "demo.json"
    path.write_text(
        json.dumps(
            {
                "name": "demo",
                "start_urls": ["https://example.com/a"],
                "allowed_domains": ["example.com"],
                "item": {"xpath": "//article"},
                "fields": {"title": {"xpath": "h1/text()"}},
            }
        ),
        encoding="utf-8",
    )
    target = load_target(path)
    assert target["mode"] == "standard"
    assert target["max_pages"] == 1
    assert resolve_target(str(path)) == path

    path.write_text(
        json.dumps(
            {
                "name": "demo",
                "mode": "turbo",
                "start_urls": ["https://example.com/"],
                "allowed_domains": ["example.com"],
                "item": {"css": "article"},
                "fields": {"title": {"css": "h1::text"}},
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(TargetError):
        load_target(path)
