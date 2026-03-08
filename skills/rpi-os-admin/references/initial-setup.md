# Initial Setup — First Boot Checklist

Complete this checklist for every new Raspberry Pi node after flashing Raspberry Pi OS.

## 1. Flash and First Boot

```bash
# Use Raspberry Pi Imager to flash Raspberry Pi OS Lite (64-bit recommended)
# In Imager Advanced Options (gear icon):
#   - Set hostname: pi-hole-pi3-01 (or per node config)
#   - Enable SSH
#   - Set username and password (initial — will harden later)
#   - Configure WiFi only if no ethernet available (prefer wired for DNS servers)
```

## 2. Initial System Update

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt autoremove -y
sudo reboot
```

## 3. Hostname and Locale (via raspi-config)

```bash
sudo raspi-config
```

Configure:
- **System Options → Hostname**: set to node hostname from config
- **Localisation → Locale**: en_US.UTF-8 (or your locale)
- **Localisation → Timezone**: America/New_York (or your timezone)
- **Advanced Options → Expand Filesystem**: ensure full SD card is used
- **Finish** → reboot when prompted

## 4. Static IP Configuration

Option A — `/etc/dhcpcd.conf` (preferred for simplicity):
```
interface eth0
static ip_address=192.168.1.x/24
static routers=192.168.1.1
static domain_name_servers=127.0.0.1
```

Option B — DHCP reservation on router (preferred for clean network management):
- Reserve IP based on Raspberry Pi MAC address in router admin

## 5. SSH Key Setup (Passwordless Login)

On your workstation:
```bash
# Generate key if not exists
ssh-keygen -t ed25519 -C "your-email@example.com"

# Copy public key to Pi
ssh-copy-id -i ~/.ssh/id_ed25519.pub {ssh_user}@{hostname}

# Test
ssh {ssh_user}@{hostname} 'echo SSH OK'
```

## 6. Essential Packages

```bash
sudo apt install -y \
  git \
  curl \
  wget \
  vim \
  htop \
  iotop \
  nethogs \
  net-tools \
  dnsutils \
  ufw \
  fail2ban \
  unattended-upgrades \
  python3 \
  python3-yaml
```

## 7. Create Backup User (nodes with backup_drive)

Only on nodes where `backup_drive` is set in config:

```bash
# Create backup user with no login shell
sudo useradd -r -s /usr/sbin/nologin backup-agent

# Create backup directory
sudo mkdir -p /mnt/backup
sudo chown backup-agent:backup-agent /mnt/backup
```

## 8. Verify Setup

```bash
# Hostname
hostname

# IP address
ip addr show eth0

# SSH from workstation (passwordless)
ssh {ssh_user}@{hostname} 'uptime'

# System resources
free -h && df -h
```
