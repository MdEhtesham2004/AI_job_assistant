#!/bin/sh
# Off-site backups (improvements roadmap #1): copies the daily backups to Google Drive,
# encrypted by rclone (remote "gdrive-crypt" on top of "gdrive"), and keeps
# OFFSITE_KEEP_DAYS days there. Runs in the `offsite` service of docker-compose.prod.yml;
# its rclone config (with the Google token) lives in ./rclone on the VM — never in git.
# One-off:  docker compose -f docker-compose.prod.yml exec offsite /scripts/offsite.sh once
set -u

REMOTE="${OFFSITE_REMOTE:-gdrive-crypt:}"
KEEP_DAYS="${OFFSITE_KEEP_DAYS:-30}"
INTERVAL="${OFFSITE_INTERVAL_SECONDS:-3600}"

upload_once() {
    # --min-age: skip an archive the backup job may still be writing.
    rclone copy /backups "$REMOTE" --include 'db_*.dump' --include 'files_*.tar.gz' \
        --min-age 5m --log-level NOTICE || return 1
    rclone delete "$REMOTE" --min-age "${KEEP_DAYS}d" --log-level NOTICE || return 1
    count="$(rclone lsf "$REMOTE" --include 'db_*.dump' | wc -l)"
    echo "offsite $(date -u +%Y-%m-%dT%H:%M:%SZ): ${count} database backups in Google Drive"
}

configured() {
    rclone listremotes 2>/dev/null | grep -qx "${REMOTE%%:*}:"
}

if [ "${1:-loop}" = "once" ]; then
    configured || { echo "offsite: remote ${REMOTE%%:*} is not configured"; exit 1; }
    upload_once
    exit $?
fi

# Hourly: new backups are uploaded within the hour; files already there are skipped.
while true; do
    if configured; then
        upload_once || echo "offsite upload FAILED"
    else
        echo "offsite: remote ${REMOTE%%:*} not configured yet — see the VM deployment log"
    fi
    sleep "$INTERVAL"
done
