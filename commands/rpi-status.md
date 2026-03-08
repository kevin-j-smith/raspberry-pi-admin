---
allowed-tools:
  - Bash(ssh *)
  - Bash(python3 *)
description: Check health of all Raspberry Pi nodes configured in rpi-admin CLAUDE.md block
---

Run a health check across all configured Raspberry Pi nodes.

## Steps

1. Use `parse-config.py --list-nodes` to get all nodes dynamically from the CLAUDE.md config:

```bash
PARSE_SCRIPT="${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py"
python3 "$PARSE_SCRIPT" --list-nodes
```

This outputs tab-separated lines: `hostname\trole\tservices-csv`

2. Also get global SSH user:

```bash
eval $(python3 "$PARSE_SCRIPT" --shell-vars)
# SSH_USER is now set
```

3. For each node returned by `--list-nodes`, SSH in and collect:

```bash
ssh ${SSH_USER}@${NODE_HOSTNAME} '
  echo "=== HEALTH ==="
  echo "Hostname: $(hostname)"
  echo "Temp: $(vcgencmd measure_temp 2>/dev/null || echo N/A)"
  echo "Uptime: $(uptime -p)"
  free -h | awk "/^Mem:/ {print \"Memory: \" \$3 \" used of \" \$2}"
  df -h / | awk "NR==2 {print \"Disk (/): \" \$3 \" used of \" \$2 \" (\" \$5 \" full)\"}"
  echo "=== SERVICES ==="
  systemctl is-active pihole-FTL 2>/dev/null && echo "pihole-FTL: active" || true
  systemctl is-active unbound 2>/dev/null && echo "unbound: active" || true
  systemctl is-active node_exporter 2>/dev/null && echo "node-exporter: active" || true
  echo "=== ERRORS (last 3) ==="
  journalctl -p 3 -xb --no-pager -n 3 2>/dev/null | tail -5 || echo "none"
'
```

4. For nodes with `pihole` in their services list, also run:

```bash
ssh ${SSH_USER}@${NODE_HOSTNAME} 'pihole status 2>/dev/null | head -5'
```

## Output Format

Present results as a per-node summary table:

```
Node              Role       Temp    Memory     Disk      Status
---------------------------------------------------------------------------
pi-hole-pi3-01   primary    52.1C   234M/1GB   4.2G/28G  pihole:OK unbound:OK
pi-hole-pi3-02   secondary  48.3C   198M/1GB   5.1G/28G  pihole:OK unbound:OK gravity-sync:OK
```

Then list any errors or warnings found per node below the table.
