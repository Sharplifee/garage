#!/usr/bin/env bash
# Copy this run's JSON Lines and CSV files onto the crawl-data branch.
# The workflow's GITHUB_TOKEN does the push. Refuses to run outside Actions
# so a local shell cannot wipe the working tree.
set -euo pipefail

if [[ "${GITHUB_ACTIONS:-}" != "true" ]]; then
  echo "commit_data.sh runs inside GitHub Actions only."
  exit 1
fi

branch="${CRAWL_DATA_BRANCH:-crawl-data}"
output_dir="${1:-crawler/output}"
repo_root="$(git rev-parse --show-toplevel)"
cd "$repo_root"

if [[ ! -d "$output_dir" ]]; then
  echo "No output directory at $output_dir."
  exit 0
fi

mapfile -t files < <(find "$output_dir" -type f -print)
if [[ ${#files[@]} -eq 0 ]]; then
  echo "No crawl output to commit."
  exit 0
fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cp -a "$output_dir"/. "$tmp/"

git fetch origin "$branch" || true

if git show-ref --verify --quiet "refs/remotes/origin/$branch"; then
  git checkout -B "$branch" "origin/$branch"
else
  git checkout --orphan "$branch"
  git rm -rf --quiet . >/dev/null 2>&1 || true
  git reset --quiet >/dev/null 2>&1 || true
fi

current="$(git branch --show-current)"
if [[ "$current" != "$branch" ]]; then
  echo "Refusing to commit because HEAD is ${current:-detached}, not $branch."
  exit 1
fi

mkdir -p data
if [[ ! -f data/README.md ]]; then
  cat > data/README.md << 'EOF'
# Crawl output

Files written by the GitHub Actions workflow `crawl.yml`. Each run adds one JSON Lines file and one CSV per target. Source code stays on `main`.
EOF
fi

cp -a "$tmp"/. data/

git add data
if git diff --cached --quiet; then
  echo "Crawl output is already on $branch."
  exit 0
fi

git -c user.name="github-actions[bot]" \
  -c user.email="41898282+github-actions[bot]@users.noreply.github.com" \
  commit -m "Add crawl results ${CRAWL_RUN_ID:-manual}"
git push origin "HEAD:${branch}"
