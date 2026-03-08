# Security Hardening Reference

## 1. SSH Hardening

Edit `/etc/ssh/sshd_config`:
```
PermitRootLogin no
PasswordAuthentication no
PubkeyAuthentication yes
AuthorizedKeysFile .ssh/authorized_keys
X11Forwarding no
MaxAuthTries 3
LoginGraceTime 20
```

Apply changes:
```bash
sudo systemctl restart sshd

# Verify current SSH config
sudo sshd -T | grep -E "permitrootlogin|passwordauthentication|pubkeyauth"
```

## 2. UFW Firewall

Install and configure UFW with service-aware rules. Base rules apply to all nodes;
additional rules depend on which services the node runs.

```bash
# Install UFW
sudo apt install ufw -y

# Base rules (all nodes)
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh          # port 22

# Pi-hole rules (nodes with pihole service)
sudo ufw allow 53/tcp       # DNS
sudo ufw allow 53/udp       # DNS
sudo ufw allow 80/tcp       # Pi-hole web UI (HTTP)
sudo ufw allow 443/tcp      # Pi-hole web UI (HTTPS)

# Node Exporter (nodes with node-exporter service)
# Restrict to monitoring server IP if possible
sudo ufw allow 9100/tcp     # Prometheus metrics

# Enable UFW
sudo ufw enable

# Verify
sudo ufw status verbose
```

**Note:** Unbound port 5335 should NOT be opened in UFW — it only listens on localhost
(`127.0.0.1`), accessible only by Pi-hole on the same node.

## 3. fail2ban

```bash
sudo apt install fail2ban -y

# Create local jail config (never edit jail.conf directly)
sudo tee /etc/fail2ban/jail.local <<'EOF'
[DEFAULT]
bantime  = 3600
findtime = 600
maxretry = 5

[sshd]
enabled = true
port    = ssh
logpath = %(sshd_log)s
backend = %(sshd_backend)s
EOF

sudo systemctl enable fail2ban
sudo systemctl restart fail2ban

# Check status
sudo fail2ban-client status
sudo fail2ban-client status sshd
```

## 4. Unattended Upgrades (Security Patches)

```bash
sudo apt install unattended-upgrades -y

# Enable
sudo dpkg-reconfigure --priority=low unattended-upgrades
# Select: Yes

# Configure in /etc/apt/apt.conf.d/50unattended-upgrades
# Verify security upgrades line is uncommented:
#   "origin=Debian,codename=${distro_codename}-security,label=Debian-Security";

# Optionally enable auto-reboot for kernel updates (late night)
sudo tee /etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
EOF

# Test run
sudo unattended-upgrades --dry-run --debug
```

## 5. Disable Unused Services

```bash
# List enabled services
systemctl list-unit-files --state=enabled

# Common services to disable on a Pi DNS server:
sudo systemctl disable bluetooth
sudo systemctl disable hciuart  # if no Bluetooth needed

# Verify only needed services are running
systemctl list-units --type=service --state=running
```

## 6. Security Audit Checklist

Run periodically:
```bash
# Check for failed login attempts
sudo grep "Failed password" /var/log/auth.log | tail -20
sudo grep "Invalid user" /var/log/auth.log | tail -20

# Check banned IPs
sudo fail2ban-client status sshd

# Check open ports
sudo ss -tulpn

# Check running processes as root
ps aux | grep root

# Check cron jobs
sudo crontab -l
crontab -l
ls /etc/cron.d/
```
