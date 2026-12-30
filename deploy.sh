#!/usr/bin/env bash
# Put a commit on the public server: ./deploy.sh [commit]   (default: HEAD)
# Only commits that are pushed to main and passed CI. Roll back by naming an older one.
set -euo pipefail

SITE=${CITED_SITE:-cited.austriaeast.cloudapp.azure.com}
HOST=${CITED_HOST:-deploy@$SITE}
KEY=${CITED_SSH_KEY:-$HOME/.ssh/cited_azure}

die() { echo "deploy: $*" >&2; exit 1; }

sha=$(git rev-parse --verify "${1:-HEAD}^{commit}") || die "no such commit"
git fetch -q origin main
git merge-base --is-ancestor "$sha" origin/main || die "$sha is not on origin/main; push it first"

slug=$(git remote get-url origin | sed -E 's#(\.git)?$##; s#.*[:/]([^/:]+/[^/]+)$#\1#')
curl -fsS "https://api.github.com/repos/$slug/commits/$sha/check-runs" | python3 -c '
import json, sys
runs = json.load(sys.stdin)["check_runs"]
bad = [r["name"] for r in runs if r["conclusion"] != "success"]
if not runs:
    sys.exit("deploy: CI has not run for this commit")
if bad:
    sys.exit("deploy: CI has not passed: " + ", ".join(bad))
' || die "not deploying"

echo "== deploying ${sha:0:7} to $HOST"
ssh -i "$KEY" "$HOST" bash -s -- "$sha" <<'REMOTE'
set -euo pipefail
main() {
    cd /srv/cited/app
    [ -f /srv/cited/.env ] || { echo "no /srv/cited/.env; run deploy/set-keys.sh first" >&2; exit 1; }
    git fetch -q origin
    git checkout -q --detach "$1"
    docker network inspect edge > /dev/null 2>&1 || docker network create edge > /dev/null
    deploy/compose.sh build
    deploy/compose.sh up -d --remove-orphans --wait --wait-timeout 600
    deploy/compose.sh exec -T caddy caddy reload --config /etc/caddy/Caddyfile
    # The demo library. Both steps skip what is already there.
    deploy/compose.sh run --rm -T --no-deps backend sh -c 'cited eval fetch && cited eval ingest'
    docker image prune -f > /dev/null
}
main "$@" < /dev/null
REMOTE

curl -fsS --retry 10 --retry-delay 3 --retry-all-errors "https://$SITE/api/health"
echo
echo "== live at https://$SITE"
