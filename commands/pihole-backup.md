---
allowed-tools:
  - Bash(ssh *)
  - Bash(python3 *)
description: Run Pi-hole backup scripts on the secondary/backup node
---

Run the Pi-hole backup script on the node with `backup-server` in its services.

## Steps

1. Load config:

```bash
PARSE_SCRIPT="${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py"
eval $(python3 "$PARSE_SCRIPT" --shell-vars)
# SSH_USER, SECONDARY_HOST, BACKUP_DRIVE available

# Get retention days from pihole service config
eval $(python3 "$PARSE_SCRIPT" --shell-vars --node secondary --service pihole)
RETENTION_DAYS="${SVC_BACKUP_RETENTION_DAYS:-30}"
```

2. Find the backup node (the one with `backup-server` service and `backup_drive` set).
   Typically this is the secondary node.

3. SSH into the backup node and run the backup script:

```bash
ssh ${SSH_USER}@${SECONDARY_HOST} "
  echo '=== Verifying backup drive is mounted ==='
  mountpoint ${BACKUP_DRIVE} && echo 'Drive mounted OK' || echo 'ERROR: Drive not mounted'
  df -h ${BACKUP_DRIVE}
  echo ''
  echo '=== Running Pi-hole backup ==='
  sudo PIHOLE_BACKUP_DIR=${BACKUP_DRIVE}/pihole \
       PIHOLE_BACKUP_RETENTION=${RETENTION_DAYS} \
       /usr/local/bin/pihole-backup.sh
  echo ''
  echo '=== Recent backups (last 5) ==='
  ls -lth ${BACKUP_DRIVE}/pihole/*.tar.gz 2>/dev/null | head -5 || echo 'No backups found'
  echo ''
  echo '=== Disk space ==='
  df -h ${BACKUP_DRIVE}
"
```

## Expected Output

```
Pi-hole Backup — pi-hole-pi3-02
================================================================================
Verifying backup drive:
  /mnt/backup mounted OK
  Size: 931G  Used: 42G  Avail: 843G

Running Pi-hole backup...
  [2025-01-15 02:00:01] Starting Pi-hole backup → /mnt/backup/pihole/pi-hole-pi3-02-pihole-20250115-020001.tar.gz
  [2025-01-15 02:00:03] Backup saved: ... (248K)
  [2025-01-15 02:00:03] Disk space: 843G available of 931G

Recent backups:
  pi-hole-pi3-02-pihole-20250115-020001.tar.gz   248K  Jan 15 02:00
  pi-hole-pi3-02-pihole-20250114-020001.tar.gz   247K  Jan 14 02:00
  pi-hole-pi3-02-pihole-20250113-020001.tar.gz   247K  Jan 13 02:00
================================================================================
Backup complete.
```

## Troubleshooting

- **Drive not mounted**: `sudo mount -a` on secondary, or check `/etc/fstab` entry
- **Script not found**: deploy script from `skills/pihole-sop/references/backup-scripts.md`
- **Permission denied**: script must be owned by root with mode 755
  ```bash
  sudo chown root:root /usr/local/bin/pihole-backup.sh
  sudo chmod 755 /usr/local/bin/pihole-backup.sh
  ```
