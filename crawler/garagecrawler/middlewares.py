"""One network retry, and a per-domain stop after a block in standard mode."""

from __future__ import annotations

import logging
from collections import deque
from typing import Any
from urllib.parse import urlparse

from scrapy.core.downloader.handlers.http11 import TunnelError
from scrapy.exceptions import IgnoreRequest
from scrapy.http import Request, Response
from twisted.internet.defer import TimeoutError as DeferTimeout
from twisted.internet.error import (
    ConnectError,
    ConnectionDone,
    ConnectionLost,
    ConnectionRefusedError as TwistedRefused,
    DNSLookupError,
    TCPTimedOutError,
    TimeoutError as TwistedTimeout,
)
from twisted.python.failure import Failure
from twisted.web.client import ResponseFailed

logger = logging.getLogger(__name__)

# Connection failures only. HTTP statuses, including 429 and 403, are not retried.
NETWORK_ERRORS = (
    TimeoutError,
    ConnectionResetError,
    BrokenPipeError,
    DeferTimeout,
    TwistedTimeout,
    TCPTimedOutError,
    DNSLookupError,
    TwistedRefused,
    ConnectionRefusedError,
    ConnectError,
    ConnectionLost,
    ConnectionDone,
    ResponseFailed,
    TunnelError,
)

# Markers that mean "this response is a bot challenge". Matching logs the block
# and, in standard mode, stops the domain. Nothing here solves the challenge.
CHALLENGE_MARKERS = (
    "cf-browser-verification",
    "cf-challenge-running",
    "/cdn-cgi/challenge-platform",
    "challenges.cloudflare.com",
    "attention required! | cloudflare",
    "just a moment...",
    "verify you are human",
    "hcaptcha.com",
    "g-recaptcha",
)


def block_reason(response: Response) -> str | None:
    """Return why this response should stop a standard-mode domain, or None."""
    status = getattr(response, "status", None)
    if status == 403:
        return "HTTP 403"
    if status == 429:
        return "HTTP 429"
    text = _body_text(response)
    for marker in CHALLENGE_MARKERS:
        if marker in text:
            return f"challenge page ({marker})"
    return None


def _body_text(response: Response) -> str:
    try:
        text = response.text
    except Exception:
        return ""
    if not text:
        return ""
    return text[:50000].lower()


def _host(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def _stat(spider: Any, key: str, count: int = 1) -> None:
    crawler = getattr(spider, "crawler", None)
    stats = getattr(crawler, "stats", None) if crawler is not None else None
    if stats is not None:
        stats.inc_value(key, count)


class QuickRetryMiddleware:
    """Retry a request once, immediately, after a network error."""

    def process_exception(self, request: Request, exception: Exception, spider: Any):
        if not isinstance(exception, NETWORK_ERRORS):
            return None
        retries = int(request.meta.get("quick_retries", 0))
        if retries >= 1:
            spider.logger.info(
                "Network error for %s (%s) after one retry. Giving up on this request.",
                request.url,
                exception.__class__.__name__,
            )
            return None
        spider.logger.info(
            "Network error for %s (%s). Retrying once.",
            request.url,
            exception.__class__.__name__,
        )
        meta = {**request.meta, "quick_retries": retries + 1}
        return request.replace(meta=meta, dont_filter=True)


class DomainStopMiddleware:
    """In standard mode, stop a domain after 403, 429, or a challenge page.

    Requests already sitting in that domain's download queue are dropped.
    Later requests are dropped in process_request. Dropped requests are not retried.
    full_speed logs the same responses and leaves other URLs running.
    """

    def __init__(self) -> None:
        self.stopped: set[str] = set()

    def process_request(self, request: Request, spider: Any):
        if getattr(spider, "mode", "standard") == "full_speed":
            return None
        host = _host(request.url)
        if host and host in self.stopped:
            spider.logger.info(
                "Dropping %s; %s is stopped for this run.",
                request.url,
                host,
            )
            _stat(spider, "garage/requests_dropped")
            raise IgnoreRequest(f"{host} is stopped for this run")
        return None

    def process_response(self, request: Request, response: Response, spider: Any):
        reason = block_reason(response)
        if not reason:
            return response
        host = _host(response.url) or _host(request.url)
        if getattr(spider, "mode", "standard") == "full_speed":
            spider.logger.warning(
                "Block at %s (%s). full_speed leaves other URLs for %s running. "
                "This response is not retried.",
                response.url,
                reason,
                host or "the host",
            )
            return response
        if host and host not in self.stopped:
            self.stopped.add(host)
            dropped = self._drop_queued(spider, host)
            spider.logger.warning(
                "Stopping %s for this run after %s at %s. "
                "Dropped %s queued request(s). Further requests are dropped and not retried.",
                host,
                reason,
                response.url,
                dropped,
            )
            _stat(spider, "garage/domain_stopped")
            if dropped:
                _stat(spider, "garage/requests_dropped", dropped)
        raise IgnoreRequest(f"{host or response.url} stopped: {reason}")

    def _drop_queued(self, spider: Any, host: str) -> int:
        crawler = getattr(spider, "crawler", None)
        engine = getattr(crawler, "engine", None) if crawler is not None else None
        downloader = getattr(engine, "downloader", None) if engine is not None else None
        if downloader is None:
            return 0
        dropped = 0
        for key, slot in list(getattr(downloader, "slots", {}).items()):
            if str(key).lower() != host:
                continue
            queued = deque(slot.queue)
            slot.queue.clear()
            for queued_request, deferred in queued:
                dropped += 1
                if not deferred.called:
                    deferred.errback(
                        Failure(IgnoreRequest(f"{host} is stopped for this run"))
                    )
                else:
                    logger.debug("Queued request already finished: %s", queued_request.url)
        return dropped
