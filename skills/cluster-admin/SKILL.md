---
name: cluster-admin
description: >
  Multi-node Raspberry Pi cluster administration. Use when managing the cluster as a
  whole — showing node inventory, understanding which services run where, or coordinating
  cross-node operations.
---

# cluster-admin — Multi-Node Cluster Administration Skill

## 1. Loading Config

Read `CLAUDE.md` → `## rpi-admin` YAML block. Build a complete node inventory:

```
rpi_admin:
  ssh_user      → used for all SSH connections
  web_protocol  → http or https
  nodes[]       → list of node objects:
    hostname    → FQDN or IP
    role        → primary | secondary | <label>
    services[]  → list of service objects (name + per-service config)
    backup_drive → optional mount path (e.g. /mnt/backup)
```

Expand YAML anchors/aliases (`<<: *anchor`) mentally to get each node's full service config.

For bash/command operations:
```bash
# List all nodes with roles and services
python3 "${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py" --list-nodes

# Full resolved JSON
python3 "${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py" --json

# Shell vars for scripting
eval $(python3 "${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py" --shell-vars)
```

---

## 2. Node Inventory Display

When asked to show the cluster topology, produce a table like:

| Hostname | Role | Services | Notes |
|---|---|---|---|
| pi-hole-pi3-01 | primary | pihole, unbound, node-exporter | |
| pi-hole-pi3-02 | secondary | pihole, unbound, node-exporter, gravity-sync, backup-server | backup_drive: /mnt/backup |

Pull values from the resolved config — never hard-code.

See `references/node-inventory.md` for guidance on reading the config schema.

---

## 3. Service-Aware Cross-Node Operations

When targeting nodes by service:
```python
# Pseudocode — mentally filter nodes by service
nodes_with_pihole = [n for n in nodes if "pihole" in n.services]
nodes_with_backup = [n for n in nodes if "backup-server" in n.services]
backup_node = next(n for n in nodes if n.backup_drive)
```

See `references/service-matrix.md` for common service port/dependency map.

---

## 4. Cluster Health Check

Run across all nodes in sequence:
```bash
for node in $(python3 "${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py" --list-nodes | cut -f1); do
  echo "=== $node ==="
  ssh ${SSH_USER}@${node} '
    echo "Temp: $(vcgencmd measure_temp)"
    echo "Uptime: $(uptime -p)"
    free -h | grep Mem
    df -h / | tail -1
    systemctl --failed --no-legend
  '
done
```

---

## 5. SSH Key Distribution

For HA tools like Gravity Sync, secondary must trust primary via SSH keys (passwordless):

```bash
# On secondary: generate key if not exists
ssh-keygen -t ed25519 -C "gravity-sync@secondary" -f ~/.ssh/gravity_sync_ed25519

# Copy public key to primary
ssh-copy-id -i ~/.ssh/gravity_sync_ed25519.pub ${SSH_USER}@${PRIMARY_HOST}

# Test passwordless auth
ssh -i ~/.ssh/gravity_sync_ed25519 ${SSH_USER}@${PRIMARY_HOST} 'echo OK'
```

---

## 6. Adding New Nodes or Services

To add a new node to the cluster:
1. Add an entry to the `nodes` list in CLAUDE.md `## rpi-admin` block
2. Specify `hostname`, `role`, and `services` list
3. Use YAML anchors for shared service configs (e.g., `<<: *pihole`)
4. Run `/rpi-services` to verify the new node appears in inventory

To add a new service to an existing node:
1. Add the service name (and optional config) to the node's `services` list
2. Update UFW rules on that node to open required ports
3. Add service-specific setup steps as needed

---

## References

- `references/node-inventory.md` — How to read and interpret the rpi_admin config schema
- `references/service-matrix.md` — Common home Pi services: ports, dependencies, UFW rules
