#!/bin/bash
# Save the cloud computer's running tool code back to the garage.
# Code only. It stops without saving if it finds anything that looks like a key.
# Run on the cloud computer:
#   bash <(curl -fsSL https://raw.githubusercontent.com/Sharplifee/garage/main/save-back.sh) "what changed, in a few words"
set -euo pipefail
MSG="${1:-Save back from the cloud computer}"
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
set -a; . /srv/projects/lead-engine/.env; set +a
T=$(python3 - <<'PY'
import os,json,re,urllib.request
k=os.environ['LE_SB_SECRET']
r=json.load(urllib.request.urlopen(urllib.request.Request('https://lbvaosyfikkpvcwksiph.supabase.co/rest/v1/credentials_registry?id=eq.137&select=value',headers={'apikey':k,'Authorization':'Bearer '+k}),timeout=30))
m=re.search(r'(ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})',r[0]['value'] or '')
print(m.group(1) if m else '')
PY
)
[ -n "$T" ] || { echo "No usable GitHub key in the saved keys list (row 137)."; exit 1; }
AUTH=$(printf 'x-access-token:%s' "$T" | base64 -w0)
git clone -q https://github.com/Sharplifee/garage.git "$W/g"
cd "$W/g"
cpdir() { src=$1; dst=$2; shift 2; mkdir -p "$dst"; for pat in "$@"; do for f in "$src"/$pat; do if [ -f "$f" ]; then cp "$f" "$dst/"; fi; done; done; }
cpdir /srv/projects/lead-engine        lead-engine        README.md .gitignore
cpdir /srv/projects/lead-engine/engine lead-engine/engine '*.py' '*.sh'
cpdir /srv/projects/lead-engine/enrich lead-engine/enrich '*.sh'
cpdir /srv/projects/radix              radix-scripts      '*.py'
cpdir /opt/ig-metrics                  instagram-reader   ig_metrics.py
cpdir /srv/projects/llm-gateway        free-model-router/cloud-computer-gateway server.js
git add -A
if git diff --cached --quiet; then echo "Nothing changed. The garage already matches the cloud computer."; exit 0; fi
KEYS='eyJ[A-Za-z0-9_-]{20,}|sb_secret_[A-Za-z0-9_]{8,}|gh[pous]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AIza[0-9A-Za-z_-]{20,}|AQ\.[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9_-]{20,}|apify_api_[A-Za-z0-9]{10,}|gsk_[A-Za-z0-9]{20,}|xai-[A-Za-z0-9]{20,}|hf_[A-Za-z0-9]{20,}|sbp_[A-Za-z0-9]{20,}|PRIVATE[ ]KEY-----'
if git grep -nIlE "$KEYS" --cached; then echo "STOPPED: the files listed above look like they hold a key. Nothing was saved. Take the key out and run again."; exit 1; fi
echo "Changed files:"; git diff --cached --name-status
git -c user.name=Sharplifee -c user.email=sharplifee@users.noreply.github.com commit -q -m "$MSG"
git -c http.extraheader="Authorization: Basic $AUTH" push -q origin main
echo "Saved to the garage: $(git log --oneline -1)"
