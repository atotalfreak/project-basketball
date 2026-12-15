#!/bin/bash
# Build a deployable zip of the public site from app/.
#
# Only the files visitors need are included — private bookkeeping
# (data/live logs, state, data/history snapshots) stays out.
#
# Usage:  bash scripts/make_deploy_zip.sh [output.zip]   # default: dist/project-basketball-site.zip
#
# Deploy: drag the zip onto https://app.netlify.com/drop  (Netlify Drop)
#         or upload it in Cloudflare Pages (Direct Upload).
# Re-run after every data update to refresh the public site.

set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="${1:-"$ROOT/dist/project-basketball-site.zip"}"
STAGE="$(mktemp -d "$TMPDIR/pb-site.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT

# public surface only
mkdir -p "$STAGE/site/data"
cp "$ROOT/app/index.html"                    "$STAGE/site/"
cp "$ROOT/app/css/style.css"                 "$STAGE/site/css/" 2>/dev/null || { mkdir -p "$STAGE/site/css"; cp "$ROOT/app/css/style.css" "$STAGE/site/css/"; }
mkdir -p "$STAGE/site/js" "$STAGE/site/assets"
cp "$ROOT"/app/js/*.js                       "$STAGE/site/js/"
cp "$ROOT"/app/assets/*                      "$STAGE/site/assets/"
cp "$ROOT/app/data/data.json"                "$STAGE/site/data/"
cp "$ROOT/app/data/fingerprint.json"         "$STAGE/site/data/"

mkdir -p "$(dirname "$OUT")"
(cd "$STAGE/site" && zip -qr "$OUT" .)
echo "Deploy zip ready: $OUT  ($(du -h "$OUT" | cut -f1))"
echo "Next: drag it onto https://app.netlify.com/drop"
