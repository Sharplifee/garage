import logging
from pathlib import Path

from scrapy.http import HtmlResponse, Request

from garagecrawler.pipelines import TargetExportPipeline
from garagecrawler.spiders.config_spider import ConfigSpider

HTML = """
<html><body>
<div class="quote">
  <span class="text">Hello</span>
  <small class="author">Ada</small>
  <a class="tag">a</a>
  <a class="tag">b</a>
</div>
<div class="quote">
  <span class="text">World</span>
  <small class="author">Grace</small>
  <a class="tag">c</a>
</div>
<li class="next"><a href="/page/2/">Next</a></li>
</body></html>
"""


def _write_target(path: Path, max_pages: int = 2) -> None:
    path.write_text(
        f"""
name: sample
mode: standard
start_urls:
  - https://quotes.toscrape.com/
allowed_domains:
  - quotes.toscrape.com
max_pages: {max_pages}
item:
  css: div.quote
pagination:
  css: li.next a::attr(href)
fields:
  text:
    css: span.text::text
  author:
    css: small.author::text
  tags:
    css: a.tag::text
""",
        encoding="utf-8",
    )


def _response(url: str, body: str = HTML) -> HtmlResponse:
    request = Request(url, meta={"page": 1})
    return HtmlResponse(url=url, body=body.encode(), encoding="utf-8", request=request)


def test_parse_extracts_fields_and_follows_one_page(tmp_path: Path):
    target = tmp_path / "sample.yml"
    _write_target(target, max_pages=2)
    spider = ConfigSpider(target_path=str(target), output_dir=str(tmp_path))
    results = list(spider.parse(_response("https://quotes.toscrape.com/")))
    items = [row for row in results if isinstance(row, dict)]
    requests = [row for row in results if isinstance(row, Request)]
    assert items[0]["text"] == "Hello"
    assert items[0]["author"] == "Ada"
    assert items[0]["tags"] == ["a", "b"]
    assert items[0]["source_url"] == "https://quotes.toscrape.com/"
    assert len(items) == 2
    assert len(requests) == 1
    assert requests[0].url == "https://quotes.toscrape.com/page/2/"
    assert requests[0].meta["page"] == 2


def test_parse_stops_at_max_pages_and_skips_challenge(tmp_path: Path):
    target = tmp_path / "sample.yml"
    _write_target(target, max_pages=1)
    spider = ConfigSpider(target_path=str(target), output_dir=str(tmp_path))
    results = list(spider.parse(_response("https://quotes.toscrape.com/")))
    assert all(isinstance(row, dict) for row in results)
    challenge = _response(
        "https://quotes.toscrape.com/",
        body="<html>cf-browser-verification</html>",
    )
    assert list(spider.parse(challenge)) == []


def test_pipeline_writes_jsonl_and_csv(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CRAWL_RUN_ID", "testrun")
    spider = type("S", (), {})()
    spider.output_dir = str(tmp_path)
    spider.target_name = "quotes"
    spider.field_names = ["text", "tags"]
    spider.logger = logging.getLogger("pipeline-test")
    pipeline = TargetExportPipeline()
    pipeline.open_spider(spider)
    pipeline.process_item(
        {"source_url": "https://example.com/1", "text": "Hi", "tags": ["a", "b"]},
        spider,
    )
    pipeline.close_spider(spider)
    jsonl = (tmp_path / "quotes-testrun.jsonl").read_text(encoding="utf-8")
    csv_text = (tmp_path / "quotes-testrun.csv").read_text(encoding="utf-8")
    assert '"text": "Hi"' in jsonl
    assert "a | b" in csv_text
    assert spider.export_count == 1
