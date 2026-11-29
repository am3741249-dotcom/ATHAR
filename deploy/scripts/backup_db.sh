#!/usr/bin/env sh
set -eu

BACKUP_DIR="${BACKUP_DIR:-/var/backups/cdp}"
TS="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="${BACKUP_DIR}/smtii_pg_${TS}.sql.gz"

mkdir -p "${BACKUP_DIR}"
pg_dump --clean --if-exists --no-owner --no-privileges -U "${POSTGRES_USER:-cdp}" -d "${POSTGRES_DB:-cyber_defense}" | gzip -9 > "${OUT_FILE}"
sha256sum "${OUT_FILE}" > "${OUT_FILE}.sha256"
echo "Backup created: ${OUT_FILE}"
cat "${OUT_FILE}.sha256"
