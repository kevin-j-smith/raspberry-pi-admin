---
allowed-tools:
  - Bash(ssh *)
  - Bash(python3 *)
description: Update Pi-hole on primary node then sync to secondary via Gravity Sync
---

Update Pi-hole on the primary node, then trigger Gravity Sync to propagate changes to secondary.

## Steps

1. Load config:

```bash
PARSE_SCRIPT="${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py"
eval $(python3 "$PARSE_SCRIPT" --shell-vars)
# SSH_USER, PRIMARY_HOST, SECONDARY_HOST available
```

2. Update Pi-hole on primary:

```bash
ssh ${SSH_USER}@${PRIMARY_HOST} '
  echo "=== Current versions ==="
  pihole -v
  echo ""
  echo "=== Updating Pi-hole ==="
  pihole -up
  echo ""
  echo "=== Versions after update ==="
  pihole -v
  echo ""
  echo "=== Post-update status ==="
  pihole status
'
```

3. After primary update succeeds, sync to secondary:

```bash
ssh ${SSH_USER}@${SECONDARY_HOST} '
  echo "=== Gravity Sync pull (propagate update) ==="
  gravity-sync pull
  echo ""
  echo "=== Secondary versions ==="
  pihole -v
  echo ""
  echo "=== Secondary status ==="
  pihole status
  echo ""
  echo "=== Gravity comparison ==="
  gravity-sync compare
'
```

## Expected Output

```
Pi-hole Update — 2025-01-15
================================================================================

Step 1: Updating primary (pi-hole-pi3-01)
  Before: Pi-hole v5.17.1, FTL v5.25.1, Admin v5.20.1
  [✓] Updating Pi-hole...
  [✓] Updating FTL...
  [✓] Updating Admin interface...
  After:  Pi-hole v5.18.0, FTL v5.26.0, Admin v5.21.0
  Status: ENABLED

Step 2: Gravity Sync to secondary (pi-hole-pi3-02)
  [✓] Pull from primary succeeded
  [✓] No differences found between local and remote
  Secondary: Pi-hole v5.18.0 ✓

================================================================================
Update complete. Both nodes running v5.18.0.
```

## If Update Fails

- **Pi-hole update error**: check internet connectivity and DNS resolution on primary
- **Secondary sync fails**: run `/pihole-sync` to retry
- **FTL crash after update**: `sudo systemctl restart pihole-FTL`
- **Rollback**: Pi-hole doesn't have a built-in rollback — restore from backup if needed
  (use `/pihole-backup` before updates for safety)
