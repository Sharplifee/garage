# Crawler

Scrapy crawler that runs on GitHub-hosted runners. Targets are YAML or JSON files, so a new site is a new file. The example target is [quotes.toscrape.com](https://quotes.toscrape.com/).

The repo is public. Target files, workflow logs, and this README are public. Cookies stay in memory for one process and are never written to disk. Put a contact address in the `CRAWL_CONTACT` Actions secret if you want one in the User-Agent. Do not put tokens or session cookies in a target file.

## Modes

Each target has a `mode`.

`standard` (the default) obeys robots.txt. Concurrency is 32 overall and 16 per domain. Download delay is 0, AutoThrottle is off, and the HTTP cache is off. One immediate retry covers a network error (timeout or dropped connection). HTTP statuses are not retried. On HTTP 403, HTTP 429, or a challenge page, the crawler logs the block, drops queued requests for that domain, and does not retry them.

`full_speed` is for a site you run or have permission to crawl. It turns robots.txt off, keeps delay and AutoThrottle at zero, and raises concurrency to 128 overall and 128 per domain. Scrapy needs a finite number of in-flight requests; 0 would send nothing, so 128 is the ceiling, with no delay between requests. A 403, 429, or challenge page is logged and that response is not retried or followed. Other URLs for the target still run.

Both modes send `GarageCrawler/1.0 (+https://github.com/Sharplifee/garage; contact: …)` and connect directly. The proxy middleware is off.

A challenge page is logged from markers such as `cf-browser-verification`, `/cdn-cgi/challenge-platform`, or `hcaptcha.com`. The crawler stops or skips that response. It does not solve CAPTCHAs, impersonate a browser, or rotate proxies.

## Add a target

Copy `targets/quotes.yml` to `targets/<name>.yml` or `targets/<name>.json`. `all` is reserved: the workflow uses it to run every file in `targets/`.

```yaml
name: quotes
mode: standard          # or full_speed, for a site you run or may crawl
start_urls:
  - https://quotes.toscrape.com/
allowed_domains:
  - quotes.toscrape.com
max_pages: 2
item:
  css: div.quote        # or xpath: //div[@class="quote"]
pagination:
  css: li.next a::attr(href)
fields:
  text:
    css: span.text::text
  author:
    css: small.author::text
  tags:
    css: a.tag::text
```

Use exactly one of `css` or `xpath` on `item`, `pagination`, and each field. `pagination` may be omitted. `max_pages` defaults to 1. A field with several matches is a list in JSON Lines and a ` | `-joined cell in CSV. Every row includes `source_url`.

Keep the quotes example on `standard`. That site is a public practice page, not one this repo operates.

## Run locally

```bash
pip install -r crawler/requirements.txt
python crawler/run.py --target quotes --max-pages 2
```

`--target` takes a name from `crawler/targets/`, a path to a YAML or JSON file, or `all`. `--output-dir` defaults to `crawler/output/`. Files are named `{target}-{run_id}.jsonl` and `{target}-{run_id}.csv`. Set `CRAWL_RUN_ID` to choose the id. A run with zero items exits 1.

## GitHub Actions

`.github/workflows/crawl.yml` runs on GitHub-hosted `ubuntu-latest`.

- Schedule: 06:17 UTC every day, target `quotes`, using `max_pages` from the file. Scheduled workflows run from the default branch only.
- Manual: **Actions → crawl → Run workflow**. Inputs are the target (`quotes` or `all`), max pages (empty keeps the file value), and whether to commit results.

From the `gh` CLI, after the workflow file is on `main`:

```bash
gh workflow run crawl.yml --ref main -f target=quotes -f max_pages=2 -f commit_results=false
gh run list --workflow crawl.yml
```

GitHub only offers `workflow_dispatch` for workflow files that exist on the default branch. A branch that is not merged yet cannot be dispatched, even with `--ref` pointing at that branch.

The run installs dependencies with the pip cache, crawls, and uploads `crawler/output/` as an artifact named `crawl-<run id>`. Open the run in the Actions tab and download the artifact. The log line `crawl finished ...` prints the item count and file names. The upload step still runs when the crawl exits 1, so a blocked run leaves the log and any partial files.

## Data branch

Set **commit results** to true to push that run's files to the `crawl-data` branch under `data/`. Each run adds a new pair of files, so history stays on that branch and `main` stays source-only. The push uses the workflow `GITHUB_TOKEN` with `contents: write`. No personal access token is required.

`crawler/commit_data.sh` performs the commit. It runs only when `GITHUB_ACTIONS=true`.

## Secrets

| Secret | Required | Purpose |
| --- | --- | --- |
| `CRAWL_CONTACT` | No | Email or URL placed in the User-Agent so a site owner can reach you. When the secret is unset, the agent says `contact: unset`. The value is sent on every request and Scrapy prints the User-Agent in the run log, so use an address you are willing to publish. |

No other secrets. The data-branch push uses the built-in `GITHUB_TOKEN`.

## Tests

`.github/workflows/test.yml` runs `pytest crawler/tests` on push and pull request. The tests cover target loading, the single network retry, the domain stop, field extraction, file output, in-run cookies, and a block that ends the domain. They do not call the public example site.
