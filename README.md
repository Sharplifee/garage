# Garage

Every tool built for finding, researching and judging leads lives here, one shelf per tool. Started Dec 9, 2026.

This repo is public on purpose: public projects get free, unlimited run time on GitHub's standard machines. Because it is public, **no key, password or token ever goes in here.** Keys stay in the saved keys list (`credentials_registry`) and each tool reads them from there when it runs.

## Rules for any chat, bot or person

1. **Read this page before building anything.** If a tool here already does the job, use it or copy it.
2. **Save back.** If you change a tool anywhere (the cloud computer, a chat workspace, a bot's machine), save the change to its shelf here before you call the work done.
3. **No keys, no data.** Never commit a key, password or token. Never commit lead data, screenshots or logs.
4. **New tool, new shelf.** Give it a folder and a row in the table below.
5. **Reusing a tool for another project?** Copy the shelf into that project and adjust the copy. Leave the original alone.

## What's on the shelves

| Shelf | What it does | Where it runs | Where its data lives | In the garage? |
|---|---|---|---|---|
| [lead-engine](lead-engine) | Finds local businesses, checks each website, takes phone screenshots, has a vision model judge the look, finds social pages, then scores and ranks. Since Dec 9, 2026 it also reads each site for emails, profile links and owner names, and looks each business up on the open web. | Cloud computer, `/srv/projects/lead-engine`, nightly job | Corpus HQ table `lead_engine_leads`; screenshots in storage bucket `lead-engine` | Yes. Full code as of Dec 9, 2026 |
| [radix-scripts](radix-scripts) | Owner finder, hidden-website re-check, and the scripts that merge research into the Radix app page and publish it | Cloud computer, `/srv/projects/radix` | Corpus HQ tables `radix_pipeline` and `radix_events` | Yes |
| [instagram-reader](instagram-reader) | Reads a public Instagram profile's name, follower count and last post date with no login. It cannot see the bio or the link in it. | Cloud computer, `/opt/ig-metrics` | Writes a CSV where it is told to | Yes |
| [free-model-router](free-model-router) | One door to free AI models. Tries Google first, then Groq, then OpenRouter, and logs every call. | Two copies: the database function `llm-free`, and a small gateway on the cloud computer | Call log in Corpus HQ table `llm_free_log` | Gateway code: yes. Database function: listed, not copied |
| [groundwork](groundwork) | Give it a business website and it maps the tools and vendors behind it: booking, payments, website platform, email, social profiles. | Database functions `teardown` and `resolve` | Meant to save to table `teardown_runs` | Listed, not copied |
| [scraping-rig](scraping-rig) | Bulk crawler with saved sessions, back-off, polite crawling and local image-reading models. Built by the Grok bot Rig Builder on Oct 21, 2026. | Nowhere. The machine it was built on was replaced | n/a | **No. The code no longer exists** (confirmed by Rig Builder, Dec 9, 2026). The shelf holds a record of what it was |
| [crawler](crawler) | Config-driven Scrapy crawl. `standard` obeys robots.txt and stops a domain that returns 403, 429, or a challenge page. `full_speed` is for a site the owner runs or has permission to crawl. | GitHub Actions hosted runners | Workflow artifacts, and the `crawl-data` branch when a run asks to commit | Yes |
| [research-bots](research-bots) | Nine Grok bots that looked businesses up with Grok's own web search. Paused Nov 24, 2026. | Inside Grok | Their results were merged into the lead data | Method not here. Merge scripts are in lead-engine |

## The older copy

`Sharplifee/lead-engine` holds the Nov 23, 2026 version of the lead engine. This garage replaces it as the place to save.

## Saving back from the cloud computer

The cloud computer has no GitHub sign-in of its own, and the GitHub connector in chat can read but not write. One command, run on the cloud computer, copies the running code for lead-engine, radix-scripts, instagram-reader and the gateway into this garage:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/Sharplifee/garage/main/save-back.sh) "what changed, in a few words"
```

It copies code only, reads the GitHub key from the saved keys list at run time without storing it, and stops without saving if any file looks like it holds a key.
