"""Spider whose URLs, fields, and pagination come from a target file."""

from __future__ import annotations

from pathlib import Path

import scrapy

from garagecrawler.config import CRAWLER_ROOT, load_target
from garagecrawler.middlewares import block_reason


def _select_all(node, spec: dict):
    if "css" in spec:
        return node.css(spec["css"])
    return node.xpath(spec["xpath"])


def _select_values(node, spec: dict):
    if "css" in spec:
        values = node.css(spec["css"]).getall()
    else:
        values = node.xpath(spec["xpath"]).getall()
    cleaned = [value.strip() for value in values if value and value.strip()]
    if not cleaned:
        return None
    if len(cleaned) == 1:
        return cleaned[0]
    return cleaned


def _select_first(node, spec: dict | None):
    if not spec:
        return None
    if "css" in spec:
        return node.css(spec["css"]).get()
    return node.xpath(spec["xpath"]).get()


class ConfigSpider(scrapy.Spider):
    name = "config"

    def __init__(
        self,
        target_path: str,
        max_pages: str | int | None = None,
        output_dir: str | None = None,
        *args,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.config = load_target(Path(target_path))
        self.mode = self.config["mode"]
        self.target_name = self.config["name"]
        self.name = self.target_name
        self.allowed_domains = list(self.config["allowed_domains"])
        self.start_urls = list(self.config["start_urls"])
        self.field_names = list(self.config["fields"].keys())
        if max_pages is None or max_pages == "":
            self.max_pages = int(self.config["max_pages"])
        else:
            self.max_pages = int(max_pages)
        self.output_dir = str(output_dir or (CRAWLER_ROOT / "output"))
        if self.mode == "full_speed":
            # Slot size for a site the operator runs. Delay stays at zero.
            self.download_delay = 0
            self.max_concurrent_requests = 128
        else:
            self.download_delay = 0

    def parse(self, response):
        reason = block_reason(response)
        if reason:
            self.logger.warning(
                "Not extracting %s (%s). No links are followed from this response.",
                response.url,
                reason,
            )
            return
        page = int(response.meta.get("page") or 1)
        for node in _select_all(response, self.config["item"]):
            item = {"source_url": response.url}
            for field_name, spec in self.config["fields"].items():
                item[field_name] = _select_values(node, spec)
            yield item
        if page >= self.max_pages:
            return
        href = _select_first(response, self.config.get("pagination"))
        if href:
            yield response.follow(
                href,
                callback=self.parse,
                meta={"page": page + 1},
            )
