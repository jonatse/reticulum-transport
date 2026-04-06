#!/usr/bin/env bash
# commit_and_push.sh for reticulum-transport
set -euo pipefail
msg="${1:-}" 
if [ -z "$msg" ]; then
  echo "Usage: $0 \"commit message\""
  exit 2
fi
git add -A
if git diff --cached --quiet; then
  echo "No changes to commit. Exiting."
  exit 0
fi
git commit -m "$msg"
git push origin HEAD
echo "Pushed to origin."