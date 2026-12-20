#!/bin/bash
# Runs every hour on my Mac (launchd). Once a day, from 9:00, it counts my pull
# requests and deployments and pushes the totals. A failed run is tried again an
# hour later. GitHub Actions then redraws the images.
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/bin:/bin"
cd "$(dirname "$0")/.."

today=$(TZ=Asia/Colombo date +%F)
if [ "${1:-}" != "--now" ]; then
  [ "$(TZ=Asia/Colombo date +%H)" -ge 9 ] || exit 0
  ! git show origin/main:card/pulls.json | grep -q "\"as_of\":\"$today\"" || exit 0
fi

echo "== $(date)"
GH_TOKEN=$(gh auth token --user DelwoA)
export GH_TOKEN
remote() { git -c credential.helper= -c credential.helper='!gh auth git-credential' "$@"; }

# This folder only publishes. Start from what is on GitHub, so a failed push never piles up.
remote fetch --quiet origin main
git reset --quiet --hard origin/main
python3 -B card/collect.py
git add card/pulls.json
if git diff --cached --quiet; then echo "nothing new"; exit 0; fi
# Not my own name: an automatic commit must not add to my contributions or my streak.
git -c user.name="profile-updater" -c user.email="profile-updater@example.invalid" \
  commit --quiet -m "Update pull request and deployment totals"
remote push --quiet origin HEAD:main
echo "pushed totals for $today"
