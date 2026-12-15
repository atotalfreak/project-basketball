#!/bin/bash
# Publish the app/ directory to the gh-pages branch whenever its content
# changed. Runs non-interactively from launchd after each data update, so
# https://atotalfreak.github.io/project-basketball/ always serves fresh data.
#
# Logging: app/data/live/publish.log

set -uo pipefail
cd "$(dirname "$0")/.." || exit 1
LOG="app/data/live/publish.log"
log() { echo "$(date -u '+%FT%TZ') $*" >> "$LOG"; }

git fetch origin gh-pages --quiet 2>>"$LOG" || { log "fetch failed (offline?) — retry next run"; exit 0; }

NEW=$(git rev-parse "HEAD:app" 2>/dev/null) || { log "cannot read app tree"; exit 0; }
if git rev-parse -q --verify origin/gh-pages >/dev/null 2>&1; then
  OLD=$(git rev-parse "origin/gh-pages^{tree}")
  PARENT=$(git rev-parse origin/gh-pages)
else
  OLD=none; PARENT=""
fi

[ "$NEW" = "$OLD" ] && exit 0   # nothing changed since last publish

if [ -n "$PARENT" ]; then
  COMMIT=$(git commit-tree "$NEW" -p "$PARENT" -m "Publish: $(date -u '+%FT%TZ')")
else
  COMMIT=$(git commit-tree "$NEW" -m "Publish: $(date -u '+%FT%TZ')")
fi

if git push origin "$COMMIT:refs/heads/gh-pages" --quiet 2>>"$LOG"; then
  log "published $COMMIT (app tree $NEW)"
else
  log "push failed — will retry next run"
fi
