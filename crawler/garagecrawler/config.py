"""Load a target file and the crawl settings for its mode."""

from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlparse

PACKAGE_ROOT = Path(__file__).resolve().parent
CRAWLER_ROOT = PACKAGE_ROOT.parent
TARGETS_DIR = CRAWLER_ROOT / "targets"

MODES = ("standard", "full_speed")
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,60}")

# Scrapy refuses to send anything when per-domain concurrency is 0.
# 128 is the in-flight ceiling for full_speed, with delay left at 0.
_FULL_SPEED_CONCURRENCY = 128


class TargetError(ValueError):
    """A target file is missing a field or has a bad value."""


def settings_for_mode(mode: str) -> dict:
    """Settings that differ by mode. Shared defaults live in settings.py."""
    if mode not in MODES:
        raise TargetError(f"mode must be one of {', '.join(MODES)}")
    common = {
        "AUTOTHROTTLE_ENABLED": False,
        "DOWNLOAD_DELAY": 0,
        "RANDOMIZE_DOWNLOAD_DELAY": False,
        "HTTPCACHE_ENABLED": False,
        "RETRY_ENABLED": False,
        "RETRY_TIMES": 0,
        "RETRY_HTTP_CODES": [],
        "COOKIES_ENABLED": True,
    }
    if mode == "full_speed":
        common.update(
            {
                "ROBOTSTXT_OBEY": False,
                "CONCURRENT_REQUESTS": _FULL_SPEED_CONCURRENCY,
                "CONCURRENT_REQUESTS_PER_DOMAIN": _FULL_SPEED_CONCURRENCY,
                "REACTOR_THREADPOOL_MAXSIZE": 32,
            }
        )
    else:
        common.update(
            {
                "ROBOTSTXT_OBEY": True,
                "CONCURRENT_REQUESTS": 32,
                "CONCURRENT_REQUESTS_PER_DOMAIN": 16,
                "REACTOR_THREADPOOL_MAXSIZE": 16,
            }
        )
    return common


def list_target_paths() -> list[Path]:
    paths = [
        *TARGETS_DIR.glob("*.yml"),
        *TARGETS_DIR.glob("*.yaml"),
        *TARGETS_DIR.glob("*.json"),
    ]
    return sorted(paths, key=lambda path: path.name)


def resolve_target(name: str) -> Path:
    candidate = Path(name)
    if candidate.is_file() and candidate.suffix.lower() in {".yml", ".yaml", ".json"}:
        return candidate
    matches = [path for path in list_target_paths() if path.stem == name]
    if len(matches) == 1:
        return matches[0]
    if len(matches) > 1:
        raise TargetError(f"More than one target file is named {name!r}.")
    known = ", ".join(path.stem for path in list_target_paths()) or "(none)"
    raise TargetError(f"Unknown target {name!r}. Known targets: {known}.")


def load_target(path: Path) -> dict:
    path = Path(path)
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(text)
    elif suffix in {".yml", ".yaml"}:
        import yaml

        data = yaml.safe_load(text)
    else:
        raise TargetError(f"{path} must be .yml, .yaml, or .json.")
    if not isinstance(data, dict):
        raise TargetError(f"{path} must contain an object.")
    return _validate(data, path)


def _validate(data: dict, path: Path) -> dict:
    name = data.get("name")
    if not isinstance(name, str) or not _NAME.fullmatch(name):
        raise TargetError(f"{path}: name must be a short slug (letters, numbers, _, -).")
    mode = data.get("mode", "standard")
    if mode not in MODES:
        raise TargetError(f"{path}: mode must be one of {', '.join(MODES)}.")
    start_urls = data.get("start_urls")
    if (
        not isinstance(start_urls, list)
        or not start_urls
        or not all(_http_url(url) for url in start_urls)
    ):
        raise TargetError(f"{path}: start_urls must be a list of http(s) URLs.")
    domains = data.get("allowed_domains")
    if (
        not isinstance(domains, list)
        or not domains
        or not all(isinstance(domain, str) and domain.strip() for domain in domains)
    ):
        raise TargetError(f"{path}: allowed_domains must be a non-empty list.")
    fields = data.get("fields")
    if not isinstance(fields, dict) or not fields:
        raise TargetError(f"{path}: fields must map field names to selectors.")
    for field_name, spec in fields.items():
        if not isinstance(field_name, str) or not field_name.strip():
            raise TargetError(f"{path}: field names must be strings.")
        _selector(spec, f"{path}: fields.{field_name}")
    _selector(data.get("item"), f"{path}: item")
    pagination = data.get("pagination")
    if pagination is not None:
        _selector(pagination, f"{path}: pagination")
    max_pages = data.get("max_pages", 1)
    if isinstance(max_pages, bool) or not isinstance(max_pages, int) or max_pages < 1:
        raise TargetError(f"{path}: max_pages must be an integer >= 1.")
    return {
        "name": name,
        "mode": mode,
        "start_urls": list(start_urls),
        "allowed_domains": [domain.strip() for domain in domains],
        "fields": dict(fields),
        "item": data["item"],
        "pagination": pagination,
        "max_pages": max_pages,
    }


def _http_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _selector(spec: object, label: str) -> None:
    if not isinstance(spec, dict):
        raise TargetError(f"{label} must be a mapping with css or xpath.")
    has_css = "css" in spec
    has_xpath = "xpath" in spec
    if has_css == has_xpath:
        raise TargetError(f"{label} needs exactly one of css or xpath.")
    key = "css" if has_css else "xpath"
    if not isinstance(spec[key], str) or not spec[key].strip():
        raise TargetError(f"{label}.{key} must be a non-empty string.")
