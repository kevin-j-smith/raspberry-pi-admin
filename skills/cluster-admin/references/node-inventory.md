# Node Inventory — Reading the rpi_admin Config Schema

## Config Structure

The `rpi_admin` config block in CLAUDE.md defines the complete cluster topology:

```yaml
rpi_admin:
  ssh_user: <username>           # Used for all SSH connections
  web_protocol: http|https       # Pi-hole web UI protocol

  nodes:                         # List of all nodes in the cluster
    - hostname: <fqdn-or-ip>     # Used directly in SSH commands
      role: primary|secondary|<label>
      backup_drive: <path>       # Optional — only on nodes with backup-server service
      services:                  # List of services running on this node
        - name: <service-name>
          <key>: <value>         # Optional per-service config (from YAML anchors)
```

## YAML Anchors

Anchors (`&name`) define reusable config blocks. Aliases (`*name`) reference them.
The merge key (`<<:`) merges the anchor's fields into the current mapping.

Example expansion:
```yaml
# Defined once:
_pihole: &pihole
  web_path: /admin
  ha_sync: gravity-sync

# Used on both nodes:
- name: pihole
  <<: *pihole
# Expands to:
# - name: pihole
#   web_path: /admin
#   ha_sync: gravity-sync
```

Claude understands anchor/alias semantics and can expand them mentally. For bash scripts,
use `parse-config.py` which calls `yaml.safe_load()` to expand anchors natively.

## Reading Node Config Mentally

For each node, resolve its full config:

1. Start with node-level fields: `hostname`, `role`, `backup_drive`
2. For each service in `services[]`:
   - If it's a string: just the service name, no extra config
   - If it's a dict: `name` field + merged fields from YAML anchor

Example mental expansion for ghibli cluster:
```
pi-hole-pi3-01:
  role: primary
  ssh: smithkj@pi-hole-pi3-01
  services:
    - pihole (web_path:/admin, ha_sync:gravity-sync, backup_retention_days:30)
    - unbound (listen_port:5335, dnssec:true)
    - node-exporter

pi-hole-pi3-02:
  role: secondary
  backup_drive: /mnt/backup
  ssh: smithkj@pi-hole-pi3-02
  services:
    - pihole (web_path:/admin, ha_sync:gravity-sync, backup_retention_days:30)
    - unbound (listen_port:5335, dnssec:true)
    - node-exporter
    - gravity-sync
    - backup-server
```

## Using parse-config.py

```bash
# Get all nodes with their roles and services (tab-separated)
python3 parse-config.py --list-nodes
# Output: hostname\trole\tservices-csv

# Get shell vars for the primary node
eval $(python3 parse-config.py --shell-vars --node primary)
echo $PRIMARY_HOST $SSH_USER

# Get shell vars for the secondary node with backup drive
eval $(python3 parse-config.py --shell-vars --node secondary)
echo $SECONDARY_HOST $BACKUP_DRIVE

# Get pihole service config on primary
eval $(python3 parse-config.py --shell-vars --node primary --service pihole)
echo $SVC_WEB_PATH $SVC_HA_SYNC

# Full resolved JSON for scripting
python3 parse-config.py --json | python3 -c "import json,sys; d=json.load(sys.stdin); print(d['nodes'][0]['hostname'])"
```

## Adding a New Node

To extend the cluster with a new node:

```yaml
rpi_admin:
  nodes:
    # ... existing nodes ...
    - hostname: pi-monitoring-01
      role: monitoring
      services:
        - name: prometheus
        - name: grafana
        - name: node-exporter
```

The plugin's commands and skills will automatically include this node in inventory
and health checks without code changes.
