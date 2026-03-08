---
name: pihole-sop
description: >
  Pi-hole setup and operations SOP. Use when installing, configuring, updating, troubleshooting,
  or auditing Pi-hole. Covers primary/secondary HA setup with Gravity Sync, Unbound recursive
  DNS, PADD, backup scripts, maintenance procedures, and drift detection/remediation. Only
  applies to nodes with 'pihole' in their services list.
---

# pihole-sop — Pi-hole Standard Operating Procedures

Applies only to nodes where `services` includes `pihole`.

## 1. Loading Config

Read `CLAUDE.md` → `## rpi-admin` YAML block. Identify nodes with `pihole` in services:
- **Primary node**: role = `primary`, has pihole service
- **Secondary node**: role = `secondary`, has pihole service
- **Per-service config**: `web_path`, `ha_sync`, `backup_retention_days` from pihole service config

Resolve YAML anchors mentally: `<<: *pihole` merges shared pihole defaults into each node.

For bash commands use `parse-config.py` to get resolved values:
```bash
eval $(python3 "${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py" --shell-vars)
# PRIMARY_HOST, SECONDARY_HOST, SSH_USER, WEB_PROTOCOL, BACKUP_DRIVE available
```

---

## 2. Primary Node: Pi-hole Install

See `references/primary-install.md` for the complete install checklist.

```bash
# Install Pi-hole (run on primary node)
curl -sSL https://install.pi-hole.net | bash
```

During install wizard:
- Interface: eth0 (wired preferred for DNS server)
- Upstream DNS: 127.0.0.1#5335 (Unbound — set after install if not shown)
- Install web interface: Yes
- Install lighttpd: Yes
- Log queries: Yes
- Privacy level: 0 (log everything) or per preference

After install:
```bash
# Set admin password
pihole -a -p

# Verify Pi-hole is running
pihole status
pihole -c  # PADD-style summary
```

---

## 3. Blocklists

After install, add curated blocklists via web UI → Group Management → Adlists:

| List | URL |
|---|---|
| Steven Black (Unified) | `https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts` |
| OISD Big | `https://big.oisd.nl/domainswild` |

```bash
# Update gravity (download + compile blocklists)
pihole -g

# Schedule weekly gravity updates in cron
echo "0 3 * * 0 root pihole -g" | sudo tee /etc/cron.d/pihole-gravity-weekly
```

---

## 4. Unbound Recursive DNS

Install on any node with `unbound` in services. Configures Pi-hole to use Unbound at
`127.0.0.1#5335` instead of upstream public DNS.

See `references/primary-install.md` for full Unbound config file.

```bash
# Install Unbound
sudo apt install unbound -y

# Config file: /etc/unbound/unbound.conf.d/pi-hole.conf
# (see primary-install.md for full content)

# Set Pi-hole to use Unbound
# Settings → DNS → Custom upstream DNS: 127.0.0.1#5335
# Uncheck all other upstream DNS providers

# Verify DNSSEC
dig pi-hole.net @127.0.0.1 -p 5335
dig sigfail.verteiltesysteme.net @127.0.0.1 -p 5335  # should fail = DNSSEC working
```

---

## 5. PADD (Pi-hole At A Glance Dashboard)

Terminal dashboard for Pi-hole stats on the local display or SSH session.

```bash
# Install PADD
cd ~
wget -O padd.sh https://install.padd.sh
chmod +x padd.sh

# Run manually
./padd.sh

# Auto-start on SSH login (optional) — add to ~/.bashrc:
# if [ "$TERM" = "xterm-256color" ]; then ~/padd.sh; fi
```

---

## 6. Secondary Node: Pi-hole Install

Secondary must match primary config exactly (especially admin password) for Gravity Sync.

```bash
# Run same install on secondary node
curl -sSL https://install.pi-hole.net | bash

# Set SAME admin password as primary (required for Gravity Sync)
pihole -a -p

# Set upstream DNS to Unbound (if unbound in secondary services)
# Settings → DNS → Custom: 127.0.0.1#5335
```

---

## 7. Gravity Sync HA Setup

See `references/secondary-ha.md` for complete setup instructions.

```bash
# On secondary node: install Gravity Sync
curl -sSL https://install.gravitysync.app | bash

# Configure (creates /etc/gravity-sync/gravity-sync.conf)
gravity-sync config

# Key fields in config:
# REMOTE_HOST=<primary_hostname>
# REMOTE_USER=<ssh_user>
# SSH key must be set up (secondary → primary, passwordless)

# Initial sync (pull from primary)
gravity-sync pull

# Verify sync
gravity-sync compare

# Schedule auto-sync (every 15 minutes)
gravity-sync automate
```

---

## 8. Router Configuration

Set both Pi-hole nodes as DNS servers on the router:
- **DNS 1 (Primary):** IP address of primary node
- **DNS 2 (Fallback):** IP address of secondary node

This ensures DNS failover: if primary is down, clients automatically use secondary.

---

## 9. Backup Scripts

See `references/backup-scripts.md` for full parameterized script content.

Key scripts deployed on the node with `backup-server` in services:
- `/usr/local/bin/pihole-backup.sh` — backs up Pi-hole config via teleporter
- `/usr/local/bin/cluster-backup.sh` — orchestrates full cluster backup
- `/usr/local/bin/rsync-primary.sh` — rsync Pi-hole data from primary

Backup cron on secondary (example):
```cron
0 2 * * *   root /usr/local/bin/pihole-backup.sh
0 3 * * 0   root /usr/local/bin/cluster-backup.sh
```

---

## 10. Maintenance Schedule

See `references/maintenance.md` for full maintenance procedures.

| Frequency | Task | Command |
|---|---|---|
| Daily | Gravity check (via cron) | `pihole -g` |
| Weekly | Pi-hole update | `pihole -up` |
| Weekly | Gravity Sync verify | `gravity-sync compare` |
| Monthly | System packages | `sudo apt update && sudo apt full-upgrade -y` |
| Monthly | Verify backups | Check backup_drive, test restore |
| As needed | Log rotation check | `pihole -f` (flush logs) |

---

## References

- `references/primary-install.md` — Install + config checklist with exact commands and Unbound config
- `references/secondary-ha.md` — HA pairing, Gravity Sync setup and verification
- `references/backup-scripts.md` — Full parameterized script content + cron schedules
- `references/maintenance.md` — Update commands, log rotation, retention policy
- `references/audit-drift.md` — Audit philosophy, check patterns, idempotency guarantees, and remediation strategies
