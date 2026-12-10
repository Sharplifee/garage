# ig-metrics — public Instagram follower count + last post date (no login)

Reads the public profile **embed** page `https://www.instagram.com/<handle>/embed/` (the widget
Instagram serves so websites can embed a profile). It returns a JSON blob with `followers_count`,
`posts_count`, `full_name` and the 6 newest posts (`taken_at_timestamp`, `pinned_for_users`).
`last_post` = newest post that is NOT pinned, as YYYY-MM-DD in America/Denver.

Works from datacenter IPs (tested from the box) where
`/<handle>/` 302s to login and `web_profile_info` returns 404/401. No cookies, sessions or accounts.

Limits
- Bio and external_url are NOT in the embed payload -> always blank.
- If an account turned off embedding (or is private/deactivated) contextJSON is null -> row has
  `error=empty contextJSON`, metrics blank. Do not guess; fill those manually or via a paid API.
- Be gentle: default 4-6 s between requests. Tested 17 sequential requests with no blocking.

Setup (box)
    python3 -m venv /workspace/ig-venv && /workspace/ig-venv/bin/pip install curl_cffi
Run
    /workspace/ig-venv/bin/python /workspace/ig-metrics/ig_metrics.py -f handles.txt -o /workspace/leads/ig_metrics.csv
    /workspace/ig-venv/bin/python /workspace/ig-metrics/ig_metrics.py -o out.csv --append handle1 @handle2 https://instagram.com/handle3
Server (Connor's Ubuntu, /opt/ig-metrics; curl_cffi installed to /opt/ig-metrics/lib, no venv because python3-venv is missing)
    PYTHONPATH=/opt/ig-metrics/lib python3 /opt/ig-metrics/ig_metrics.py -f handles.txt -o out.csv

Output columns: handle,followers,last_post,display_name,bio,external_url,source,checked_at,posts_count,error
