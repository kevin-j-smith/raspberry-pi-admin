# System Monitoring Reference

## 1. Real-Time Monitoring Tools

```bash
# CPU, memory, process monitor
htop

# Disk I/O monitor
sudo iotop -o  # -o shows only active processes

# Network bandwidth per process
sudo nethogs eth0

# Temperature (Pi-specific)
vcgencmd measure_temp
watch -n 2 vcgencmd measure_temp  # refresh every 2 seconds

# System load and uptime
uptime
cat /proc/loadavg
```

## 2. Node Exporter (Prometheus Metrics)

Node Exporter exposes system metrics on port 9100 for Prometheus scraping.

### Install

```bash
# Download latest Node Exporter (check https://github.com/prometheus/node_exporter/releases)
NODE_EXPORTER_VERSION="1.8.2"
ARCH="arm64"  # use armv7 for 32-bit Pi OS

wget "https://github.com/prometheus/node_exporter/releases/download/v${NODE_EXPORTER_VERSION}/node_exporter-${NODE_EXPORTER_VERSION}.linux-${ARCH}.tar.gz"
tar xzf node_exporter-*.tar.gz
sudo mv node_exporter-*/node_exporter /usr/local/bin/
sudo chmod +x /usr/local/bin/node_exporter

# Create dedicated user
sudo useradd -r -s /bin/false node_exporter
```

### Systemd Service Unit

Create `/etc/systemd/system/node_exporter.service`:

```ini
[Unit]
Description=Prometheus Node Exporter
After=network.target

[Service]
Type=simple
User=node_exporter
Group=node_exporter
ExecStart=/usr/local/bin/node_exporter \
    --collector.systemd \
    --collector.processes
Restart=on-failure
RestartSec=5s
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable node_exporter
sudo systemctl start node_exporter

# Verify
sudo systemctl status node_exporter
curl http://localhost:9100/metrics | grep node_cpu
```

## 3. Log Monitoring

```bash
# System errors (priority 3 = errors and above)
journalctl -p 3 -xb --no-pager

# Follow live system logs
journalctl -f

# Pi-hole logs
pihole -t   # tail FTL log
cat /var/log/pihole/pihole.log | tail -50

# Unbound logs
sudo journalctl -u unbound -f

# Auth log (SSH attempts)
sudo tail -f /var/log/auth.log

# UFW firewall log
sudo tail -f /var/log/ufw.log
```

## 4. SMART Monitoring for External Drives

For nodes with `backup_drive` in config:

```bash
# Install smartmontools
sudo apt install smartmontools -y

# Quick health check
sudo smartctl -H /dev/sda
# Should show: SMART overall-health self-assessment test result: PASSED

# Full SMART attributes
sudo smartctl -a /dev/sda

# Run short self-test (takes ~2 minutes)
sudo smartctl -t short /dev/sda
sudo smartctl -l selftest /dev/sda  # view results

# Enable automatic SMART monitoring daemon
sudo systemctl enable smartd
sudo systemctl start smartd
```

Configure `/etc/smartd.conf` for automated monitoring:
```
# Monitor sda, run short test weekly, email on failure
/dev/sda -a -o on -S on -s (S/../.././02|L/../../6/03) -m root
```

## 5. Health Check Script

Quick one-liner to run on any node:
```bash
echo "=== $(hostname) ===" && \
echo "Temp: $(vcgencmd measure_temp)" && \
echo "Uptime: $(uptime -p)" && \
free -h | grep Mem && \
df -h / && \
systemctl --failed --no-legend | head -5
```

## 6. Alerts (Optional)

For proactive alerting without a full monitoring stack:

```bash
# Simple temperature alert script (add to cron)
TEMP=$(vcgencmd measure_temp | grep -oP '[\d.]+')
if (( $(echo "$TEMP > 75" | bc -l) )); then
  echo "WARNING: $(hostname) temp is ${TEMP}C" | mail -s "Pi Temp Alert" root
fi
```
