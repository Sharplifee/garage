"""Local-server checks: cookies survive across requests, and a block stops the domain."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent


class _Server:
    def __init__(self, handler):
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def _run(target: Path, output: Path, overrides: dict | None = None) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["CRAWL_LOG_LEVEL"] = "ERROR"
    env["CRAWL_RUN_ID"] = target.stem
    env["PYTHONPATH"] = str(ROOT)
    code = (
        "import os, sys\n"
        f"sys.path.insert(0, {str(ROOT)!r})\n"
        "os.environ.setdefault('SCRAPY_SETTINGS_MODULE', 'garagecrawler.settings')\n"
        "from pathlib import Path\n"
        "from garagecrawler.runner import run_target\n"
        f"raise SystemExit(run_target(Path({str(target)!r}), None, Path({str(output)!r}), "
        f"{overrides!r}))\n"
    )
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=REPO,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def test_cookies_carry_across_requests_in_one_run(tmp_path: Path):
    seen: list[tuple[str, str | None]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.path, self.headers.get("Cookie")))
            if self.path == "/robots.txt":
                body = b"User-agent: *\nAllow: /\n"
                content_type = "text/plain"
                cookie = None
            elif self.path == "/two":
                body = b"<html><body><div class='row'>two</div></body></html>"
                content_type = "text/html"
                cookie = "session=abc; Path=/"
            else:
                body = (
                    b"<html><body><div class='row'>one</div>"
                    b"<a class='next' href='/two'>n</a></body></html>"
                )
                content_type = "text/html"
                cookie = "session=abc; Path=/"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            if cookie:
                self.send_header("Set-Cookie", cookie)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            return

    server = _Server(Handler)
    try:
        target = tmp_path / "cookies.yml"
        target.write_text(
            f"""
name: cookies
mode: standard
start_urls:
  - http://127.0.0.1:{server.port}/
allowed_domains:
  - 127.0.0.1
max_pages: 2
item:
  css: div.row
pagination:
  css: a.next::attr(href)
fields:
  text:
    css: div.row::text
""",
            encoding="utf-8",
        )
        result = _run(target, tmp_path / "out")
        assert result.returncode == 0, result.stderr + result.stdout
        cookies = {path: cookie for path, cookie in seen}
        assert cookies.get("/two") and "session=abc" in cookies["/two"]
        lines = (tmp_path / "out" / "cookies-cookies.jsonl").read_text(encoding="utf-8").splitlines()
        assert [json.loads(line)["text"] for line in lines] == ["one", "two"]
    finally:
        server.close()


def test_standard_mode_does_not_follow_a_block(tmp_path: Path):
    seen: list[str] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            if self.path == "/robots.txt":
                body = b"User-agent: *\nAllow: /\n"
                status = 200
                content_type = "text/plain"
            else:
                body = (
                    b"<html>cf-browser-verification"
                    b"<a class='next' href='/two'>n</a></html>"
                )
                status = 403
                content_type = "text/html"
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            return

    server = _Server(Handler)
    try:
        target = tmp_path / "blocked.yml"
        target.write_text(
            f"""
name: blocked
mode: standard
start_urls:
  - http://127.0.0.1:{server.port}/start
allowed_domains:
  - 127.0.0.1
max_pages: 3
item:
  css: div.row
pagination:
  css: a.next::attr(href)
fields:
  text:
    css: div.row::text
""",
            encoding="utf-8",
        )
        result = _run(target, tmp_path / "out")
        assert result.returncode == 1, result.stderr + result.stdout
        assert "/two" not in seen
        assert "/start" in seen
    finally:
        server.close()
