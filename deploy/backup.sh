#!/usr/bin/env bash
# Nightly database dump, kept for a week. The library can be rebuilt from the
# repository, so this protects visitors' uploads and the limit counters.
set -euo pipefail

dir=${BACKUP_DIR:-/srv/cited/backups}
file="$dir/cited-$(date -u +%F).dump"
umask 077
"$(dirname "$0")/compose.sh" exec -T db pg_dump -U cited -Fc cited > "$file.part"
mv "$file.part" "$file"
find "$dir" -name 'cited-*.dump' -mtime +6 -delete
