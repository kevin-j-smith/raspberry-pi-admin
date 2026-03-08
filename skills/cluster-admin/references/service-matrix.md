# Service Matrix — Common Home Pi Cluster Services

## Service Reference Table

| Service Name | Default Port(s) | Protocol | UFW Rule | Dependencies | Notes |
|---|---|---|---|---|---|
| `pihole` | 53, 80, 443 | TCP+UDP (53), TCP | `ufw allow 53/tcp`, `ufw allow 53/udp`, `ufw allow 80`, `ufw allow 443` | lighttpd, pihole-FTL | Core DNS ad-blocking |
| `unbound` | 5335 | TCP+UDP | None (localhost only) | none | Recursive DNS resolver; Pi-hole uses 127.0.0.1#5335 |
| `node-exporter` | 9100 | TCP | `ufw allow 9100/tcp` | none | Prometheus metrics; restrict to monitoring IP if possible |
| `gravity-sync` | 22 (SSH) | TCP | Already open (SSH) | pihole on both nodes, SSH keys | Syncs Pi-hole config from primary to secondary |
| `backup-server` | 22 (rsync/SSH) | TCP | Already open (SSH) | backup_drive mounted, rsync | Receives rsync backups from other nodes |
| `prometheus` | 9090 | TCP | `ufw allow 9090/tcp` | none | Metrics collection server |
| `grafana` | 3000 | TCP | `ufw allow 3000/tcp` | prometheus | Metrics dashboards |
| `homeassistant` | 8123 | TCP | `ufw allow 8123/tcp` | none | Home automation |
| `zigbee2mqtt` | 1883 (MQTT) | TCP | `ufw allow 1883/tcp` | mosquitto | Zigbee device bridge |
| `mosquitto` | 1883, 8883 | TCP | `ufw allow 1883/tcp` | none | MQTT broker |

## Service-to-Systemd Unit Map

| Service | Systemd Unit | Check Command |
|---|---|---|
| pihole | `pihole-FTL` | `systemctl status pihole-FTL` |
| unbound | `unbound` | `systemctl status unbound` |
| node-exporter | `node_exporter` | `systemctl status node_exporter` |
| gravity-sync | cron job | `crontab -l \| grep gravity-sync` |
| prometheus | `prometheus` | `systemctl status prometheus` |
| grafana | `grafana-server` | `systemctl status grafana-server` |

## UFW Configuration by Node Role

### All Nodes (Base Rules)
```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
sudo ufw enable
```

### Node Running pihole
```bash
sudo ufw allow 53/tcp   # DNS
sudo ufw allow 53/udp   # DNS
sudo ufw allow 80/tcp   # Web UI HTTP
sudo ufw allow 443/tcp  # Web UI HTTPS
```

### Node Running node-exporter
```bash
# Option A: open to all (simpler)
sudo ufw allow 9100/tcp

# Option B: restrict to monitoring server (more secure)
sudo ufw allow from 192.168.1.x to any port 9100 proto tcp
```

### Node Running backup-server
```bash
# SSH already allows rsync over SSH
# Verify rsync can connect:
rsync --dry-run -avz -e ssh {ssh_user}@{source}:/etc/pihole/ /mnt/backup/test/
```

## Service Dependencies

```
pihole
  └── lighttpd (web interface)
  └── pihole-FTL (DNS + FTLDNS)
  └── unbound (upstream recursive DNS)

gravity-sync (secondary)
  └── pihole (must exist on both nodes)
  └── SSH key trust (secondary → primary)
  └── cron (auto-sync scheduling)

backup-server (secondary)
  └── backup_drive (must be mounted)
  └── pihole-backup.sh (teleporter export)
  └── rsync (for syncing from primary)
  └── cron (backup scheduling)
```

## Service Health Checks

Quick one-liners per service:
```bash
# pihole
pihole status && echo "DNS OK" || echo "DNS DOWN"

# unbound
dig pi-hole.net @127.0.0.1 -p 5335 +short | head -1

# node-exporter
curl -s http://localhost:9100/metrics | grep -c node_cpu

# gravity-sync (last sync time)
gravity-sync logs | tail -5

# backup-server (last backup)
ls -lt /mnt/backup/pihole/*.tar.gz 2>/dev/null | head -3
```
