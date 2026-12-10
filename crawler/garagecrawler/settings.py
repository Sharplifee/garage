"""Project settings. Mode-specific values are applied by the runner."""

from __future__ import annotations

import os

BOT_NAME = "garagecrawler"
SPIDER_MODULES = ["garagecrawler.spiders"]
NEWSPIDER_MODULE = "garagecrawler.spiders"

_contact = os.environ.get("CRAWL_CONTACT", "").strip() or "unset"
USER_AGENT = (
    "GarageCrawler/1.0 "
    "(+https://github.com/Sharplifee/garage; contact: "
    f"{_contact})"
)

# Standard-mode defaults. full_speed overrides robots and concurrency.
ROBOTSTXT_OBEY = True
CONCURRENT_REQUESTS = 32
CONCURRENT_REQUESTS_PER_DOMAIN = 16
DOWNLOAD_DELAY = 0
RANDOMIZE_DOWNLOAD_DELAY = False
AUTOTHROTTLE_ENABLED = False
HTTPCACHE_ENABLED = False
COOKIES_ENABLED = True

# Scrapy's RetryMiddleware retries HTTP 429. Leave it off.
# QuickRetryMiddleware performs the single network retry.
RETRY_ENABLED = False
RETRY_TIMES = 0
RETRY_HTTP_CODES = []

TELNETCONSOLE_ENABLED = False
DOWNLOAD_TIMEOUT = 20
LOG_LEVEL = "INFO"

DOWNLOADER_MIDDLEWARES = {
    "garagecrawler.middlewares.DomainStopMiddleware": 555,
    "garagecrawler.middlewares.QuickRetryMiddleware": 550,
    "scrapy.downloadermiddlewares.retry.RetryMiddleware": None,
    # Direct connections. Env proxies are ignored.
    "scrapy.downloadermiddlewares.httpproxy.HttpProxyMiddleware": None,
}

ITEM_PIPELINES = {
    "garagecrawler.pipelines.TargetExportPipeline": 300,
}
