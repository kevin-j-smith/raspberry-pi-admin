---
allowed-tools:
  - Bash(ssh *)
  - Bash(python3 *)
description: Trigger Gravity Sync pull from primary to secondary Pi-hole node
---

Trigger a Gravity Sync pull on the secondary node to sync Pi-hole config from primary.

## Steps

1. Load config:

```bash
PARSE_SCRIPT="${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py"
eval $(python3 "$PARSE_SCRIPT" --shell-vars)
# SSH_USER, SECONDARY_HOST available
```

2. Verify secondary has gravity-sync in its services (check `--list-nodes` output first).

3. SSH into secondary and run Gravity Sync:

```bash
ssh ${SSH_USER}@${SECONDARY_HOST} '
  echo "=== Gravity Sync Pull ==="
  gravity-sync pull
  echo ""
  echo "=== Comparing after sync ==="
  gravity-sync compare
  echo ""
  echo "=== Last 5 sync log entries ==="
  gravity-sync logs | tail -10
'
```

## Expected Output

Successful sync:
```
Gravity Sync Pull — pi-hole-pi3-02
================================================================================
[✓] Pulling from pi-hole-pi3-01

[✓] gravity.db updated (1,247,832 entries)
[✓] custom.list synced
[✓] whitelist.db synced
[✓] blacklist.db synced

Comparing after sync:
[✓] No differences found between local and remote

Last sync: 2025-01-15 14:32:01
================================================================================
Sync complete.
```

## If Sync Fails

Common issues and fixes:
- **SSH connection refused**: verify SSH key trust from secondary to primary
  ```bash
  ssh -i ~/.ssh/gravity_sync_ed25519 ${SSH_USER}@${PRIMARY_HOST} 'echo OK'
  ```
- **Permission denied**: check gravity-sync config: `cat /etc/gravity-sync/gravity-sync.conf`
- **FTL not running**: `sudo systemctl start pihole-FTL` on affected node
- **Force sync**: `gravity-sync pull --force` (overwrites all local config)
