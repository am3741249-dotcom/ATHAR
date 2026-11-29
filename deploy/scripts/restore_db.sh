#!/usr/bin/env sh
set -eu

if [ "$#" -lt 1 ]; then
  echo "Usage: $0 <backup_file.sql.gz>" >&2
  exit 1
fi

BACKUP_FILE="$1"
if [ -f "${BACKUP_FILE}.sha256" ]; then
  sha256sum -c "${BACKUP_FILE}.sha256"
fi

echo "Restoring PostgreSQL database from ${BACKUP_FILE}..."
gunzip -c "${BACKUP_FILE}" | psql -v ON_ERROR_STOP=1 -U "${POSTGRES_USER:-cdp}" -d "${POSTGRES_DB:-cyber_defense}"
echo "Restore complete. Run 'alembic upgrade head' and verify evidence/custody integrity."
