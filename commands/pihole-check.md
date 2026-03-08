---
allowed-tools:
  - Bash(ssh *)
  - Bash(curl *)
  - Bash(python3 *)
description: Check Pi-hole status and query statistics on all configured nodes
---

Check Pi-hole status and query statistics across all nodes that have `pihole` in their services.

## Steps

1. Load config:

```bash
PARSE_SCRIPT="${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py"
eval $(python3 "$PARSE_SCRIPT" --shell-vars)
# SSH_USER, PRIMARY_HOST, SECONDARY_HOST, WEB_PROTOCOL available

# Get pihole service config (web_path)
eval $(python3 "$PARSE_SCRIPT" --shell-vars --node primary --service pihole)
WEB_PATH="${SVC_WEB_PATH:-/admin}"
```

2. For each node with `pihole` in services (check `--list-nodes` output):

**SSH status check:**
```bash
ssh ${SSH_USER}@${NODE_HOST} '
  echo "=== Pi-hole Status ==="
  pihole status
  echo ""
  echo "=== FTL Service ==="
  systemctl is-active pihole-FTL && echo "FTL: running" || echo "FTL: DOWN"
  echo ""
  echo "=== Recent Blocked Queries (last 5) ==="
  pihole -q --all 2>/dev/null | tail -5 || echo "Query log unavailable"
'
```

**API stats check:**
```bash
# Pi-hole v5 API
curl -sk "${WEB_PROTOCOL}://${NODE_HOST}${WEB_PATH}/api.php?summary" \
  | python3 -c "
import json, sys
d = json.load(sys.stdin)
print(f'Domains blocked: {d.get(\"domains_being_blocked\", \"N/A\")}')
print(f'Queries today:   {d.get(\"dns_queries_today\", \"N/A\")}')
print(f'Blocked today:   {d.get(\"ads_blocked_today\", \"N/A\")} ({d.get(\"ads_percentage_today\", \"0\")}%)')
print(f'Gravity size:    {d.get(\"gravity_last_updated\", {}).get(\"file\", {}).get(\"absolute\", \"N/A\")} entries')
"

# Pi-hole v6 API (if v5 fails)
# curl -sk "${WEB_PROTOCOL}://${NODE_HOST}/api/stats/summary"
```

## Output Format

```
Pi-hole Status Check — 2025-01-15 03:00
================================================================================

pi-hole-pi3-01 (primary)
  Status:         ENABLED (pihole-FTL running)
  Domains blocked: 1,247,832
  Queries today:   3,421
  Blocked today:   892 (26.1%)
  Gravity entries: 1,247,832

pi-hole-pi3-02 (secondary)
  Status:         ENABLED (pihole-FTL running)
  Domains blocked: 1,247,832
  Queries today:   12
  Blocked today:   4 (33.3%)
  Gravity entries: 1,247,832

Gravity Sync:    IN SYNC (both nodes have same gravity count)
================================================================================
```

Note any discrepancies between primary and secondary gravity counts — if they differ,
suggest running `gravity-sync compare` on secondary.
