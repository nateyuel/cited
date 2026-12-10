#!/usr/bin/env bash
# `docker compose` for the server: the production file and the server's env file.
set -euo pipefail
export ENV_FILE=${ENV_FILE:-/srv/cited/.env}
exec docker compose -f "$(dirname "$0")/../docker-compose.prod.yml" --env-file "$ENV_FILE" "$@"
