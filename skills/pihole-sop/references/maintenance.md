# Pi-hole Maintenance Reference

## Maintenance Schedule

| Frequency | Task | Command | Node |
|---|---|---|---|
| Daily (cron) | Gravity update | `pihole -g` | primary |
| Daily (cron) | Backup | `pihole-backup.sh` | secondary |
| Weekly | Pi-hole update | `pihole -up` | primary, then sync |
| Weekly | Gravity Sync verify | `gravity-sync compare` | secondary |
| Monthly | System packages | `apt full-upgrade` | all nodes |
| Monthly | Verify backup integrity | `tar -tzf <backup>` | secondary |
| Monthly | SMART drive check | `smartctl -H /dev/sda` | nodes with backup_drive |
| Quarterly | Review blocklists | Web UI → Adlists | primary |
| Quarterly | Update root hints | `unbound-anchor` | all with unbound |

---

## 1. Pi-hole Updates

Always update primary first, then sync to secondary via Gravity Sync:

```bash
# On primary node
pihole -up

# Verify after update
pihole status
pihole -v

# On secondary — trigger sync
gravity-sync pull

# Verify secondary is current
gravity-sync compare
pihole -v  # versions should match (or be acceptable difference)
```

If Pi-hole update changes the database schema, Gravity Sync may need a force pull:
```bash
gravity-sync pull --force
```

---

## 2. Gravity Refresh

Update blocklist databases (gravity) manually:
```bash
# On primary node
pihole -g

# Monitor progress
pihole -t  # tail log during update

# Gravity auto-sync will propagate to secondary within 15 minutes
# Force immediate sync:
# On secondary:
gravity-sync pull
```

---

## 3. System Package Updates

Run on each node:
```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt autoremove -y
sudo apt autoclean

# Check if reboot needed
[ -f /var/run/reboot-required ] && echo "REBOOT REQUIRED" || echo "No reboot needed"

# If reboot needed (schedule during low-traffic window):
sudo reboot
```

Update all nodes in sequence — primary first so secondary can cover DNS during primary reboot:
1. Update and reboot primary
2. Verify secondary is serving DNS
3. Update and reboot secondary
4. Verify primary is back up, run `gravity-sync compare`

---

## 4. Log Management

```bash
# Pi-hole log file rotation (built-in)
# Logs rotate automatically via logrotate config

# Flush Pi-hole query log (if disk space is low)
pihole -f

# Check Pi-hole log size
du -sh /var/log/pihole/

# Manually rotate logs
sudo logrotate -f /etc/logrotate.d/pihole

# View recent blocked queries
pihole -t  # live tail
pihole -q example.com  # query history for a domain
pihole -g  # refresh with latest data
```

Log retention configuration: `/etc/pihole/pihole.toml` (Pi-hole v6+):
```toml
[files.log]
ftl = "/var/log/pihole/FTL.log"
dnsmasq = "/var/log/pihole/pihole.log"
```

---

## 5. Backup Retention Cleanup

```bash
# View backup files with sizes
ls -lth /mnt/backup/pihole/

# Remove backups older than 30 days manually
find /mnt/backup/pihole/ -name "*.tar.gz" -mtime +30 -ls  # preview
find /mnt/backup/pihole/ -name "*.tar.gz" -mtime +30 -delete  # delete

# Disk usage summary
df -h /mnt/backup
du -sh /mnt/backup/*/
```

---

## 6. Unbound Maintenance

```bash
# Update root hints (every 6-12 months)
sudo wget -O /var/lib/unbound/root.hints https://www.internic.net/domain/named.root
sudo systemctl restart unbound

# Update trust anchor
sudo unbound-anchor -a /var/lib/unbound/root.key

# Check Unbound stats
sudo unbound-control stats_noreset | grep total

# Flush Unbound cache
sudo unbound-control flush_zone .
```

---

## 7. Blocklist Maintenance

Periodically review and update blocklists:

```bash
# Check current blocklist stats
pihole -c
# or: curl http://localhost/admin/api.php?summaryRaw | python3 -m json.tool

# Review enabled adlists in database
sudo sqlite3 /etc/pihole/gravity.db "SELECT * FROM adlist WHERE enabled=1;"

# Force gravity update after adding/removing lists
pihole -g

# Whitelist a falsely blocked domain
pihole -w example.com

# Blacklist a domain manually
pihole -b malicious-site.com

# Remove from whitelist/blacklist
pihole -wl example.com   # whitelist remove
pihole -bl malicious.com # blacklist remove
```

---

## 8. Health Check After Maintenance

Run after any maintenance operation:
```bash
# Pi-hole status
pihole status

# DNS resolution
nslookup google.com 127.0.0.1
nslookup doubleclick.net 127.0.0.1  # should be blocked

# Temperature and resources
vcgencmd measure_temp
free -h
df -h

# Service status
systemctl status pihole-FTL unbound 2>/dev/null

# Check Pi-hole web UI
curl -s http://localhost/admin/ | grep -c "Pi-hole"
```
