import logging
from collections import deque

import pytest
from scrapy.exceptions import IgnoreRequest
from scrapy.http import HtmlResponse, Request
from twisted.internet.defer import Deferred

from garagecrawler.middlewares import (
    DomainStopMiddleware,
    QuickRetryMiddleware,
    block_reason,
)


class Spider:
    def __init__(self, mode="standard"):
        self.mode = mode
        self.logger = logging.getLogger("test-spider")


def _response(url, status=200, body=b"<html>ok</html>"):
    request = Request(url)
    return HtmlResponse(url=url, status=status, body=body, encoding="utf-8", request=request)


def test_quick_retry_once_on_network_error_only():
    middleware = QuickRetryMiddleware()
    spider = Spider()
    request = Request("https://example.com/a")
    retried = middleware.process_exception(request, TimeoutError("slow"), spider)
    assert retried is not None
    assert retried.dont_filter is True
    assert retried.meta["quick_retries"] == 1
    assert retried.url == request.url
    assert middleware.process_exception(retried, TimeoutError("slow"), spider) is None
    assert middleware.process_exception(request, RuntimeError("bug"), spider) is None
    assert middleware.process_exception(request, IgnoreRequest("drop"), spider) is None


def test_standard_mode_stops_domain_on_block_and_drops_queue():
    middleware = DomainStopMiddleware()
    spider = Spider("standard")
    queued = Deferred()
    seen = []
    queued.addErrback(lambda failure: seen.append(failure.value) or None)

    class Slot:
        def __init__(self):
            self.queue = deque([(Request("https://example.com/queued"), queued)])

    class Downloader:
        def __init__(self):
            self.slots = {"example.com": Slot()}

    class Engine:
        downloader = Downloader()

    class Crawler:
        engine = Engine()
        stats = None

    spider.crawler = Crawler()
    first = Request("https://example.com/page")
    try:
        middleware.process_response(
            first,
            _response("https://example.com/page", status=429),
            spider,
        )
        raised = False
    except IgnoreRequest:
        raised = True
    assert raised
    assert "example.com" in middleware.stopped
    assert seen and isinstance(seen[0], IgnoreRequest)
    assert len(spider.crawler.engine.downloader.slots["example.com"].queue) == 0

    with pytest.raises(IgnoreRequest):
        middleware.process_request(Request("https://example.com/later"), spider)
    # A different host is untouched.
    assert middleware.process_request(Request("https://other.example/a"), spider) is None


def test_status_and_challenge_rules():
    assert block_reason(_response("https://example.com/", status=403)) == "HTTP 403"
    assert block_reason(_response("https://example.com/", status=429)) == "HTTP 429"
    assert block_reason(_response("https://example.com/", status=503, body=b"down")) is None
    challenge = _response(
        "https://example.com/",
        body=b"<html><title>Just a moment...</title>cf-browser-verification</html>",
    )
    assert block_reason(challenge) is not None
    quote = _response(
        "https://quotes.toscrape.com/",
        body=b'<div class="quote"><span class="text">Hello</span></div>',
    )
    assert block_reason(quote) is None

    middleware = DomainStopMiddleware()
    spider = Spider("full_speed")
    response = _response("https://example.com/nope", status=403)
    assert middleware.process_response(Request(response.url), response, spider) is response
    assert middleware.stopped == set()
    assert middleware.process_request(Request("https://example.com/next"), spider) is None
