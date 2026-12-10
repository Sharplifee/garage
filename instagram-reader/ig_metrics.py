#!/usr/bin/env python3
"""ig_metrics.py - public Instagram profile metrics via the official profile EMBED page.

No login, no cookies, no accounts. Reads https://www.instagram.com/<handle>/embed/ (the public
widget Instagram serves for embedding a profile on websites), which contains a JSON blob with
followers_count, posts_count, full_name and the 6 most recent posts (with taken_at timestamps and
pinned_for_users). last_post = newest post whose pinned_for_users is empty.

Usage:
  python ig_metrics.py handle1 handle2 ...            # print CSV to stdout
  python ig_metrics.py -f handles.txt -o out.csv      # one handle per line (@ / URLs ok)
  python ig_metrics.py -o out.csv --append handleX    # append rows, keep existing
Options: --delay SECONDS (default 4, plus jitter)
"""
import argparse, csv, json, os, random, re, sys, time
from datetime import datetime, timezone
try:
    from zoneinfo import ZoneInfo
    TZ = ZoneInfo("America/Denver")
except Exception:
    TZ = timezone.utc
from curl_cffi import requests

FIELDS = ["handle","followers","last_post","display_name","bio","external_url","source","checked_at","posts_count","error"]

def norm(h):
    h = h.strip()
    m = re.search(r"instagram\.com/([A-Za-z0-9._]+)", h)
    if m: h = m.group(1)
    return h.lstrip("@").strip("/").lower()

def fetch(handle, session):
    url = f"https://www.instagram.com/{handle}/embed/"
    r = session.get(url, impersonate="chrome", timeout=30, allow_redirects=False)
    row = {k: "" for k in FIELDS}
    row.update(handle=handle, source=url, checked_at=datetime.now(TZ).strftime("%Y-%m-%d %H:%M %Z"))
    if r.status_code != 200:
        row["error"] = f"HTTP {r.status_code} {r.headers.get('location','')}".strip(); return row
    t = r.text
    k = '"contextJSON":'
    i = t.find(k)
    if i < 0:
        row["error"] = "no contextJSON (private, missing, or embed blocked)"; return row
    s, _ = json.JSONDecoder().raw_decode(t[i+len(k):])
    if not s:
        row["error"] = "empty contextJSON (account private/unavailable?)"; return row
    c = json.loads(s).get("context", {})
    if (c.get("username") or "").lower() != handle:
        row["error"] = f"username mismatch: {c.get('username')}"; return row
    row["display_name"] = c.get("full_name", "")
    if c.get("followers_count") is not None: row["followers"] = int(c["followers_count"])
    if c.get("posts_count") is not None: row["posts_count"] = int(c["posts_count"])
    ts = []
    for m in c.get("graphql_media") or []:
        sm = m.get("shortcode_media", {})
        if (sm.get("owner") or {}).get("username", "").lower() not in ("", handle): continue
        if sm.get("pinned_for_users"): continue
        if sm.get("taken_at_timestamp"): ts.append(int(sm["taken_at_timestamp"]))
    if ts:
        row["last_post"] = datetime.fromtimestamp(max(ts), TZ).strftime("%Y-%m-%d")
    elif row["posts_count"] == 0:
        row["error"] = "no posts"
    else:
        row["error"] = "no unpinned posts in embed"
    return row

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("handles", nargs="*")
    ap.add_argument("-f", "--file")
    ap.add_argument("-o", "--out")
    ap.add_argument("--append", action="store_true")
    ap.add_argument("--delay", type=float, default=4.0)
    a = ap.parse_args()
    hs = list(a.handles)
    if a.file: hs += [l for l in open(a.file) if l.strip() and not l.startswith("#")]
    hs = list(dict.fromkeys(norm(h) for h in hs))
    out = open(a.out, "a" if a.append else "w", newline="") if a.out else sys.stdout
    w = csv.DictWriter(out, fieldnames=FIELDS)
    if not (a.append and a.out and os.path.getsize(a.out) > 0): w.writeheader()
    s = requests.Session()
    for n, h in enumerate(hs):
        if n: time.sleep(a.delay + random.uniform(0, 2))
        try: row = fetch(h, s)
        except Exception as e:
            row = {k: "" for k in FIELDS}; row.update(handle=h, error=repr(e)[:200])
        w.writerow(row); out.flush()
        print(f"{h}: followers={row['followers']} last_post={row['last_post']} {row['error']}", file=sys.stderr)

if __name__ == "__main__":
    main()
