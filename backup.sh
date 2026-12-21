#!/bin/sh
# Backup harian: SQLite online backup + arsip foto, simpan 14 hari terakhir.
# Jalankan dari root repo: sh backup.sh   (taruh di cron harian VPS)
set -eu
cd "$(dirname "$0")"
OUT="$(pwd)/backups"
mkdir -p "$OUT"
STAMP="$(date +%F)"
docker compose exec -T perspic python - "$STAMP" <<'PY'
import sqlite3, sys
stamp = sys.argv[1]
src = sqlite3.connect("/data/rekap.db")
dst = sqlite3.connect(f"/data/backup-{stamp}.db")
with dst:
    src.backup(dst)
dst.close(); src.close()
PY
docker compose cp "perspic:/data/backup-$STAMP.db" "$OUT/rekap-$STAMP.db"
docker compose exec -T perspic sh -c "rm -f /data/backup-$STAMP.db; tar -C /data -czf - uploads" > "$OUT/uploads-$STAMP.tar.gz"
find "$OUT" -name 'rekap-*.db' -mtime +14 -delete
find "$OUT" -name 'uploads-*.tar.gz' -mtime +14 -delete
echo "backup selesai: $OUT/rekap-$STAMP.db"
