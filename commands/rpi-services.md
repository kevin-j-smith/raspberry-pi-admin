---
allowed-tools:
  - Bash(python3 *)
description: Show which services are running on each node in the cluster
---

Display the complete service inventory across all configured cluster nodes.

## Steps

1. Run `parse-config.py --json` to get the full resolved config (anchors expanded):

```bash
PARSE_SCRIPT="${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py"
python3 "$PARSE_SCRIPT" --json
```

2. Parse the JSON output to build the inventory. Key fields per node:
   - `hostname` — node address
   - `role` — primary / secondary / label
   - `services[]` — list of service objects (each has `name` + optional config fields)
   - `backup_drive` — if present, note it in the Notes column

3. For each node, also run `--list-nodes` for a quick tab-separated view:

```bash
python3 "$PARSE_SCRIPT" --list-nodes
```

## Output Format

Present as a formatted table:

```
Cluster Service Inventory
===========================================================================
Node              Role       Services                              Notes
---------------------------------------------------------------------------
pi-hole-pi3-01   primary    pihole, unbound, node-exporter
pi-hole-pi3-02   secondary  pihole, unbound, node-exporter,       backup: /mnt/backup
                             gravity-sync, backup-server
===========================================================================
Total nodes: 2  |  Total service instances: 8
```

Then list any per-service config details found (e.g., `pihole: web_path=/admin, retention=30d`).

## No SSH Required

This command only reads local config — no SSH connections are made. It shows the
*configured* service topology, not the live running state. Use `/rpi-status` for
live health checks.
