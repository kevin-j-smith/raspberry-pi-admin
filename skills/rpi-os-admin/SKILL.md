---
name: rpi-os-admin
description: >
  Raspberry Pi OS administration. Use when managing any Raspberry Pi node, performing
  system setup, health checks, security hardening, or monitoring. Applies to all nodes
  listed in the rpi-admin config block.
---

# rpi-os-admin — Raspberry Pi OS Administration Skill

Applies to **all nodes** in the cluster regardless of which services they run.

## 1. Loading Config

Read `CLAUDE.md` in the current working directory. Find the `## rpi-admin` section and
extract the YAML block. Expand YAML anchors/aliases semantically to resolve each node's
full configuration. Build a mental node inventory:

```
hostname → { role, services[], backup_drive?, ... }
ssh_user → used for all SSH connections
web_protocol → http or https
```

**SSH pattern:** `ssh {ssh_user}@{hostname}` for each node.

For commands that need resolved values in bash scripts, use:
```bash
PLUGIN_SCRIPTS="${CLAUDE_PLUGIN_ROOT}/../../scripts"  # adjust relative path as needed
eval $(python3 "$PLUGIN_SCRIPTS/parse-config.py" --shell-vars)
# SSH_USER, PRIMARY_HOST, SECONDARY_HOST, BACKUP_DRIVE now available
```

---

## 2. Initial Setup

See `references/initial-setup.md` for the complete first-boot checklist.

Key steps:
- `sudo apt update && sudo apt full-upgrade -y`
- `sudo raspi-config` → hostname, locale, timezone, expand filesystem
- Create SSH key pair; add `~/.ssh/authorized_keys` for passwordless login
- Create backup user (if node has `backup_drive` in config)
- Set static IP in `/etc/dhcpcd.conf` or DHCP reservation on router

---

## 3. Health Checks

Run these on each node to assess health:

```bash
# CPU temperature
vcgencmd measure_temp

# Memory
free -h

# Disk usage
df -h

# Recent errors (priority 3 = errors)
journalctl -p 3 -xb --no-pager | tail -20

# System uptime and load
uptime

# Failed systemd units
systemctl --failed
```

---

## 4. Security Hardening

See `references/security-hardening.md` for full config snippets.

Key hardening steps:
- Disable root SSH login: `PermitRootLogin no` in `/etc/ssh/sshd_config`
- Disable password auth: `PasswordAuthentication no`
- Enable UFW firewall with service-aware rules (ports vary by node's service list)
- Install and configure `fail2ban`
- Enable `unattended-upgrades` for security patches

**UFW port map by service:**
| Service | Ports to allow |
|---|---|
| pihole | 53 (tcp/udp), 80, 443 |
| unbound | 5335 (localhost only) |
| node-exporter | 9100 |
| gravity-sync | SSH (22) already open |
| backup-server | 22 (SSH/rsync) |

Always `sudo ufw enable` and `sudo ufw status verbose` to verify.

---

## 5. System Monitoring

See `references/system-monitoring.md` for Node Exporter systemd unit template.

**Tools:**
```bash
# Interactive process monitor
htop

# Disk I/O monitor
iotop

# Network bandwidth monitor
nethogs

# Check all service status
systemctl status pihole-FTL unbound node_exporter gravity-sync 2>/dev/null

# SMART health for external drives (nodes with backup_drive)
sudo smartctl -a /dev/sda
```

**Node Exporter** (port 9100) — check metrics endpoint:
```bash
curl http://localhost:9100/metrics | head -20
```

---

## 6. Networking

```bash
# Show IP addresses
ip addr show

# Show listening ports
ss -tulpn

# Connectivity test
ping -c 3 1.1.1.1

# DNS resolution test
nslookup google.com 127.0.0.1
```

---

## 7. Drive Management (nodes with `backup_drive`)

When the node config includes `backup_drive: /mnt/backup`:

```bash
# List block devices
lsblk

# Identify drive UUID
sudo blkid

# Format drive (destructive — confirm first)
sudo mkfs.ext4 /dev/sdb1

# Mount entry in /etc/fstab (use nofail to prevent boot failure if drive absent)
UUID=<uuid> /mnt/backup ext4 defaults,nofail,x-systemd.device-timeout=5 0 2

# Verify mount
sudo mount -a && df -h /mnt/backup

# SMART health check
sudo smartctl -a /dev/sdb
```

---

## 8. Service-Aware Advice

When advising on a specific node, always check its `services` list from config:
- Nodes running `pihole`: ensure port 53 is open in UFW, pihole-FTL service is active
- Nodes running `node-exporter`: ensure port 9100 is open, service is running
- Nodes running `gravity-sync`: SSH key trust to primary must be established
- Nodes running `backup-server`: check backup_drive is mounted, cron jobs active

---

## References

- `references/initial-setup.md` — Complete first-boot checklist with all commands
- `references/security-hardening.md` — SSH config, UFW rules, fail2ban, unattended-upgrades
- `references/system-monitoring.md` — Node Exporter systemd template, SMART setup
