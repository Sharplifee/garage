"""CLI entry. One process per target so cookies and mode stay isolated."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

os.environ.setdefault("SCRAPY_SETTINGS_MODULE", "garagecrawler.settings")

from garagecrawler.config import (  # noqa: E402
    CRAWLER_ROOT,
    TargetError,
    list_target_paths,
    load_target,
    resolve_target,
    settings_for_mode,
)
from garagecrawler.spiders.config_spider import ConfigSpider  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.max_pages is not None and args.max_pages < 1:
        print("max-pages must be >= 1", file=sys.stderr)
        return 2
    os.environ.setdefault(
        "CRAWL_RUN_ID",
        datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"),
    )
    output_dir = Path(args.output_dir)
    if args.target == "all":
        paths = list_target_paths()
        if not paths:
            print(f"No target files in {CRAWLER_ROOT / 'targets'}.", file=sys.stderr)
            return 2
        rc = 0
        for path in paths:
            cmd = [
                sys.executable,
                str(CRAWLER_ROOT / "run.py"),
                "--target",
                path.stem,
                "--output-dir",
                str(output_dir),
            ]
            if args.max_pages is not None:
                cmd.extend(["--max-pages", str(args.max_pages)])
            print("+", " ".join(cmd), flush=True)
            result = subprocess.run(cmd, check=False)
            rc = rc or result.returncode
        return rc
    try:
        path = resolve_target(args.target)
    except TargetError as exc:
        print(exc, file=sys.stderr)
        return 2
    return run_target(path, args.max_pages, output_dir)


def run_target(
    target_path: Path,
    max_pages: int | None,
    output_dir: Path,
    settings_overrides: dict | None = None,
) -> int:
    from scrapy.crawler import CrawlerProcess
    from scrapy.utils.project import get_project_settings

    try:
        config = load_target(target_path)
    except TargetError as exc:
        print(exc, file=sys.stderr)
        return 2
    settings = get_project_settings()
    for key, value in settings_for_mode(config["mode"]).items():
        settings.set(key, value, priority="cmdline")
    if settings_overrides:
        for key, value in settings_overrides.items():
            settings.set(key, value, priority="cmdline")
    settings.set("LOG_LEVEL", os.environ.get("CRAWL_LOG_LEVEL", "INFO"), priority="cmdline")
    output_dir.mkdir(parents=True, exist_ok=True)

    process = CrawlerProcess(settings, install_root_handler=True)
    crawler = process.create_crawler(ConfigSpider)
    process.crawl(
        crawler,
        target_path=str(target_path),
        max_pages=max_pages,
        output_dir=str(output_dir),
    )
    process.start(install_signal_handlers=True)

    stats = crawler.stats.get_stats() if crawler.stats is not None else {}
    count = int(stats.get("item_scraped_count") or 0)
    stopped = int(stats.get("garage/domain_stopped") or 0)
    spider = crawler.spider
    jsonl = getattr(spider, "export_jsonl", "")
    csv_path = getattr(spider, "export_csv", "")
    print(
        f"crawl finished target={config['name']} mode={config['mode']} "
        f"items={count} domains_stopped={stopped} jsonl={jsonl} csv={csv_path}",
        flush=True,
    )
    if count == 0:
        print(f"No items scraped for {config['name']}.", file=sys.stderr)
        return 1
    return 0


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run a config-driven Scrapy crawl.")
    parser.add_argument(
        "--target",
        required=True,
        help="Target name, path to a YAML or JSON file, or 'all'.",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="Override max_pages from the target file.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=CRAWLER_ROOT / "output",
        help="Directory for JSON Lines and CSV files.",
    )
    return parser.parse_args(argv)
