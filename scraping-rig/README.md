# Scraping rig: NOT in the garage yet

Built by the Grok bot **Rig Builder** on Oct 21, 2026. That day it reported passing all 37 of its own health checks.

What it reported having:

- A bulk crawler (Scrapy) with three spiders
- Saved sessions that survive restarts
- Back-off and circuit breakers for failing connections
- Polite crawling: honest user agent, respects robots.txt, caches pages
- FlareSolverr running locally
- Two local image-reading models: EasyOCR (reads text in images) and CLIP (labels images). No YOLO weights.

It declined to build anything meant to get past Cloudflare, CAPTCHAs, fingerprint checks or bans on other people's sites.

**Where it is:** the build was done at `/opt/stealth-test` and `/opt/stealth-venv` on the cloud computer. On Dec 9, 2026 `/opt/stealth-test` was not on the cloud computer. Only the Python environment at `/opt/stealth-venv` was. The code may be on the bot's own machine or may be gone.

**To put it on this shelf:** Rig Builder has to say where the files are and hand over the code. The full build record is in Corpus HQ under Grok Bot Sessions, bot name Rig Builder.
