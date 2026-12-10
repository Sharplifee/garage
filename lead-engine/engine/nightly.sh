#!/bin/bash
# Nightly on the cloud computer: Gemini-judge any screenshots not yet judged by Gemini (stops when the free daily quota is used),
# then rescore everything and push the results to Supabase (table lead_engine_leads + Storage bucket lead-engine).
cd "$(dirname "$(dirname "$(readlink -f "$0")")")"
export LE_HOME="$PWD"; set -a; [ -f .env ] && . ./.env; set +a
mkdir -p logs
{
  echo "=== $(date -Is) nightly start"
  python3 engine/keys.py
  python3 engine/judge_gem.py
  bash engine/rebuild.sh
  python3 engine/sync.py push
  # company cards: site crawl for new leads, owner names, push to the lead table, then publish the app page
  python3 engine/enrich.py crawl && python3 engine/enrich.py clean
  python3 engine/enrich.py owners
  python3 engine/enrich.py push
  # phase B: web-search research (owner, open or closed, profiles, real website); uses the day's free allowance, then stops
  python3 engine/deep.py desc
  python3 engine/deep.py deep 600
  (cd /srv/projects/radix && python3 bake.py radix-mockup radix-review)
  echo "=== $(date -Is) nightly done"
} >> logs/nightly.log 2>&1
