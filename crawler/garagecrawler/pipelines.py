"""Write one JSON Lines file and one CSV per target per run."""

from __future__ import annotations

import csv
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

_RUN_ID = re.compile(r"[A-Za-z0-9._-]{1,80}")


def run_id() -> str:
    raw = os.environ.get("CRAWL_RUN_ID", "").strip()
    if raw and _RUN_ID.fullmatch(raw):
        return raw
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


class TargetExportPipeline:
    def open_spider(self, spider) -> None:
        out = Path(spider.output_dir)
        out.mkdir(parents=True, exist_ok=True)
        stem = f"{spider.target_name}-{run_id()}"
        self.jsonl_path = out / f"{stem}.jsonl"
        self.csv_path = out / f"{stem}.csv"
        self.jsonl_file = self.jsonl_path.open("w", encoding="utf-8")
        self.csv_file = self.csv_path.open("w", encoding="utf-8", newline="")
        self.fieldnames = ["source_url", *spider.field_names]
        self.writer = csv.DictWriter(
            self.csv_file,
            fieldnames=self.fieldnames,
            extrasaction="ignore",
            restval="",
        )
        self.writer.writeheader()
        self.count = 0
        spider.export_jsonl = str(self.jsonl_path)
        spider.export_csv = str(self.csv_path)

    def process_item(self, item, spider):
        row = {key: item.get(key) for key in self.fieldnames}
        self.jsonl_file.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.jsonl_file.flush()
        flat = {key: _csv_cell(value) for key, value in row.items()}
        self.writer.writerow(flat)
        self.csv_file.flush()
        self.count += 1
        return item

    def close_spider(self, spider) -> None:
        self.jsonl_file.close()
        self.csv_file.close()
        spider.export_count = self.count
        spider.logger.info(
            "Wrote %s items to %s and %s",
            self.count,
            self.jsonl_path,
            self.csv_path,
        )


def _csv_cell(value) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return " | ".join(str(part) for part in value)
    return str(value)
