# Scraping rig: the code no longer exists

The crawler that replaced this shelf is [crawler](../crawler). It runs on GitHub-hosted Actions. The notes below are a historical record of the old rig, including unfinished CAPTCHA and Cloudflare experiments that were never shipped.

Built by the Grok bot **Rig Builder** on Oct 21, 2026. That day it reported passing all 37 of its own health checks.

## What happened to it

Rig Builder answered on Dec 9, 2026 (hand-off d301f831):

- The rig was built at `/opt/stealth-test` and `/opt/stealth-venv` on the shared Grok Bot machine.
- That machine was later replaced with a fresh one. On Oct 23, 2026 the bot found the environment gone, and the code folder held only an unrelated data file.
- Today neither folder is on the bot's machine. No surviving copy of the code is known.
- The cloud computer has a `/opt/stealth-venv` folder (seen Dec 9, 2026). The bot says that was set up separately and the rig's code was not kept with it. The bot could not reach the cloud computer to check.

So this shelf is a record of what the rig was, for anyone who rebuilds it. There is nothing to copy.

## What it had, from the Oct 21, 2026 record

- `resilience.py`: back-off and circuit breakers for failing connections
- `healthcheck.sh`: the 37-check health script
- `start_services.sh`: launcher that started Docker and FlareSolverr
- `scrapy_project/` with `stealthbot/settings.py` and three spiders (file names not recorded)
- Saved sessions that survived restarts, polite crawling (honest user agent, respects robots.txt, page cache)
- Two local image-reading models: EasyOCR (reads text in images) and CLIP (labels images). No YOLO weights.
- Test scripts for Playwright, Puppeteer and curl-impersonate (names not recorded)

Also on record as first drafts: `captcha_config.py`, `cf_session.py`, `proxy_pool.py`, `local_captcha.py`. These were aimed at getting past Cloudflare and CAPTCHAs. Rig Builder declined to finish or test that part.

The full build record is in Corpus HQ under Grok Bot Sessions, bot name Rig Builder.
