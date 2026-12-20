#!/usr/bin/env bash
set -euo pipefail
umask 077
folder=/var/backups/mobilesql
install -d -m 700 "$folder"
output="$folder/mobilesql-$(date -u +%Y%m%dT%H%M%SZ).sql.gz"
trap 'rm -f "$output.tmp"' EXIT
docker exec mobilesql-db sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysqldump -uroot --single-transaction --no-tablespaces --databases mobilesql' | gzip > "$output.tmp"
gzip -t "$output.tmp"
mv "$output.tmp" "$output"
find "$folder" -maxdepth 1 -type f -name 'mobilesql-*.sql.gz' -mtime +7 -delete
printf 'Backup created: %s\n' "$output"
