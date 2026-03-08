# Backup Scripts Reference

Scripts are deployed on the node with `backup-server` in its services list (typically the
secondary node). The backup_drive path comes from node config (e.g., `/mnt/backup`).

All scripts are parameterized — they read environment variables or accept arguments, so they
work for any cluster config without modification.

---

## 1. pihole-backup.sh

Backs up Pi-hole configuration using the built-in teleporter export.

Deploy to: `/usr/local/bin/pihole-backup.sh`

```bash
#!/usr/bin/env bash
# pihole-backup.sh — Pi-hole config backup via teleporter
# Usage: pihole-backup.sh [--backup-dir /mnt/backup] [--retention-days 30]

set -euo pipefail

BACKUP_DIR="${PIHOLE_BACKUP_DIR:-/mnt/backup/pihole}"
RETENTION_DAYS="${PIHOLE_BACKUP_RETENTION:-30}"
DATE=$(date +%Y%m%d-%H%M%S)
HOSTNAME=$(hostname)
BACKUP_FILE="${BACKUP_DIR}/${HOSTNAME}-pihole-${DATE}.tar.gz"
LOG_FILE="/var/log/pihole-backup.log"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE"; }

# Parse args
while [[ $# -gt 0 ]]; do
  case $1 in
    --backup-dir) BACKUP_DIR="$2"; shift 2 ;;
    --retention-days) RETENTION_DAYS="$2"; shift 2 ;;
    *) echo "Unknown arg: $1"; exit 1 ;;
  esac
done

log "Starting Pi-hole backup → ${BACKUP_FILE}"

# Ensure backup directory exists and is mounted
if ! mountpoint -q "$(dirname "$BACKUP_DIR")" && [ "$(dirname "$BACKUP_DIR")" != "/" ]; then
  log "ERROR: Backup drive not mounted at $(dirname "$BACKUP_DIR")"
  exit 1
fi

mkdir -p "$BACKUP_DIR"

# Export Pi-hole config via teleporter
TELEPORTER_TMP=$(mktemp -d)
trap 'rm -rf "$TELEPORTER_TMP"' EXIT

pihole -a -t "$TELEPORTER_TMP"
TELEPORTER_FILE=$(ls "$TELEPORTER_TMP"/pi-hole-*.tar.gz 2>/dev/null | head -1)

if [ -z "$TELEPORTER_FILE" ]; then
  log "ERROR: Teleporter export failed — no file created"
  exit 1
fi

# Move to backup location
mv "$TELEPORTER_FILE" "$BACKUP_FILE"
log "Backup saved: ${BACKUP_FILE} ($(du -sh "$BACKUP_FILE" | cut -f1))"

# Prune old backups
DELETED=$(find "$BACKUP_DIR" -name "${HOSTNAME}-pihole-*.tar.gz" -mtime +${RETENTION_DAYS} -delete -print | wc -l)
[ "$DELETED" -gt 0 ] && log "Pruned ${DELETED} backup(s) older than ${RETENTION_DAYS} days"

# Report disk space
log "Disk space: $(df -h "$BACKUP_DIR" | tail -1 | awk '{print $4 " available of " $2}')"

log "Backup complete"
```

```bash
# Deploy
sudo install -m 755 pihole-backup.sh /usr/local/bin/pihole-backup.sh

# Test run
sudo /usr/local/bin/pihole-backup.sh

# Cron entry (daily at 2am)
echo "0 2 * * * root PIHOLE_BACKUP_DIR=/mnt/backup/pihole /usr/local/bin/pihole-backup.sh" \
  | sudo tee /etc/cron.d/pihole-backup
```

---

## 2. cluster-backup.sh

Orchestrates backup across the cluster — runs pihole-backup locally and triggers rsync
to pull Pi-hole data from the primary node.

Deploy to: `/usr/local/bin/cluster-backup.sh`

```bash
#!/usr/bin/env bash
# cluster-backup.sh — Full cluster backup orchestration
# Reads SSH_USER and PRIMARY_HOST from environment or args

set -euo pipefail

SSH_USER="${PIHOLE_SSH_USER:-pi}"
PRIMARY_HOST="${PIHOLE_PRIMARY_HOST:?ERROR: PIHOLE_PRIMARY_HOST must be set}"
BACKUP_DIR="${PIHOLE_BACKUP_DIR:-/mnt/backup}"
LOG_FILE="/var/log/cluster-backup.log"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE"; }

log "=== Cluster backup started ==="

# Step 1: Local Pi-hole backup (this node)
log "Step 1: Local Pi-hole backup"
PIHOLE_BACKUP_DIR="${BACKUP_DIR}/pihole" /usr/local/bin/pihole-backup.sh

# Step 2: Rsync Pi-hole data from primary
log "Step 2: Rsync from primary (${SSH_USER}@${PRIMARY_HOST})"
/usr/local/bin/rsync-primary.sh

# Step 3: Report cluster disk usage
log "Step 3: Disk summary"
df -h "$BACKUP_DIR" >> "$LOG_FILE"
du -sh "${BACKUP_DIR}"/*/  2>/dev/null | sort -h >> "$LOG_FILE"

log "=== Cluster backup complete ==="
```

```bash
# Cron entry (weekly on Sundays at 3am)
echo "0 3 * * 0 root PIHOLE_SSH_USER=smithkj PIHOLE_PRIMARY_HOST=pi-hole-pi3-01 PIHOLE_BACKUP_DIR=/mnt/backup /usr/local/bin/cluster-backup.sh" \
  | sudo tee /etc/cron.d/cluster-backup
```

---

## 3. rsync-primary.sh

Rsync Pi-hole data (gravity DB, custom lists) from the primary node to the backup drive.

Deploy to: `/usr/local/bin/rsync-primary.sh`

```bash
#!/usr/bin/env bash
# rsync-primary.sh — Rsync Pi-hole data from primary node
# Environment: SSH_USER, PRIMARY_HOST, BACKUP_DIR

set -euo pipefail

SSH_USER="${PIHOLE_SSH_USER:-pi}"
PRIMARY_HOST="${PIHOLE_PRIMARY_HOST:?ERROR: PIHOLE_PRIMARY_HOST must be set}"
BACKUP_DIR="${PIHOLE_BACKUP_DIR:-/mnt/backup}/primary-sync"
LOG_FILE="/var/log/rsync-primary.log"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" | tee -a "$LOG_FILE"; }

mkdir -p "$BACKUP_DIR"

log "Rsyncing Pi-hole data from ${SSH_USER}@${PRIMARY_HOST}"

rsync -avz --delete \
  --exclude "*.log" \
  --exclude "pihole-*.tar.gz" \
  -e "ssh -o StrictHostKeyChecking=no" \
  "${SSH_USER}@${PRIMARY_HOST}:/etc/pihole/" \
  "${BACKUP_DIR}/etc-pihole/"

rsync -avz --delete \
  -e "ssh -o StrictHostKeyChecking=no" \
  "${SSH_USER}@${PRIMARY_HOST}:/etc/dnsmasq.d/" \
  "${BACKUP_DIR}/dnsmasq.d/"

SYNCED=$(du -sh "$BACKUP_DIR" | cut -f1)
log "Rsync complete. Total synced data: ${SYNCED}"
```

---

## 4. Cron Schedule Summary

| Script | Schedule | Node | Purpose |
|---|---|---|---|
| `pihole-backup.sh` | Daily @ 2:00am | secondary (backup-server) | Pi-hole teleporter export |
| `cluster-backup.sh` | Weekly Sun @ 3:00am | secondary (backup-server) | Full cluster orchestration |
| `rsync-primary.sh` | Called by cluster-backup | secondary (backup-server) | Mirror primary Pi-hole data |

---

## 5. Verify Backups

```bash
# List recent backups
ls -lth /mnt/backup/pihole/ | head -10

# Check backup log
tail -30 /var/log/pihole-backup.log

# Verify backup archive is valid
tar -tzf /mnt/backup/pihole/pi-hole-pi3-02-pihole-*.tar.gz | head

# Disk space
df -h /mnt/backup
```

---

## 6. Restore from Backup

```bash
# In Pi-hole web UI: Settings → Teleporter → Restore
# Select backup .tar.gz file from /mnt/backup/pihole/

# Or via API:
curl -X POST \
  -H "Authorization: Bearer $(pihole -a -g)" \
  -F "file=@/mnt/backup/pihole/pi-hole-pi3-01-pihole-20250101-020000.tar.gz" \
  http://localhost/admin/api.php?teleporter
```
