# Secondary Pi-hole + Gravity Sync HA Setup

## Overview

The HA setup consists of:
- **Primary node**: authoritative Pi-hole config, manages blocklists
- **Secondary node**: mirrors primary config via Gravity Sync, acts as DNS fallback
- **Router**: configured with both node IPs as DNS 1 and DNS 2

## 1. Secondary Pi-hole Install

Must match primary configuration exactly — especially admin password.

```bash
# SSH into secondary node
ssh {ssh_user}@{secondary_hostname}

# Install Pi-hole (same process as primary)
curl -sSL https://install.pi-hole.net | bash

# CRITICAL: Set the SAME admin password as primary
pihole -a -p

# Install Unbound (if secondary has unbound in services)
sudo apt install unbound -y
# Copy same /etc/unbound/unbound.conf.d/pi-hole.conf from primary
# Then:
sudo systemctl restart unbound && sudo systemctl enable unbound

# Point Pi-hole to Unbound
# Settings → DNS → Custom: 127.0.0.1#5335
```

Verify secondary works independently before setting up Gravity Sync:
```bash
nslookup google.com 127.0.0.1
nslookup doubleclick.net 127.0.0.1  # should be blocked
```

## 2. SSH Key Setup (Secondary → Primary)

Gravity Sync requires passwordless SSH from secondary to primary.

```bash
# On secondary node:
# Generate SSH key for Gravity Sync
ssh-keygen -t ed25519 -C "gravity-sync@{secondary_hostname}" -f ~/.ssh/gravity_sync_ed25519 -N ""

# Copy public key to primary node
ssh-copy-id -i ~/.ssh/gravity_sync_ed25519.pub {ssh_user}@{primary_hostname}

# Test passwordless connection
ssh -i ~/.ssh/gravity_sync_ed25519 {ssh_user}@{primary_hostname} 'echo SSH OK'
```

## 3. Install Gravity Sync

On secondary node only:
```bash
curl -sSL https://install.gravitysync.app | bash
```

## 4. Configure Gravity Sync

```bash
# Run configuration wizard
gravity-sync config
```

Required settings:
- **Remote host**: {primary_hostname}
- **Remote user**: {ssh_user}
- **SSH key**: `~/.ssh/gravity_sync_ed25519` (path to key created above)
- **Pi-hole directory**: `/etc/pihole` (default)

This creates `/etc/gravity-sync/gravity-sync.conf`.

Verify config:
```bash
cat /etc/gravity-sync/gravity-sync.conf
```

## 5. Initial Sync

```bash
# Pull all config from primary to secondary
gravity-sync pull

# Compare — should show no differences after successful pull
gravity-sync compare
```

Expected output after successful pull:
```
[i] Comparing Local Pi-hole Gravity to Remote
[✓] No differences found between local and remote
```

## 6. Automate Gravity Sync

```bash
# Set up automatic sync (default: every 15 minutes)
gravity-sync automate

# Verify cron job was created
crontab -l | grep gravity-sync

# Manual sync commands
gravity-sync pull    # pull changes from primary
gravity-sync push    # push local changes to primary (use carefully)
gravity-sync compare # show differences without syncing
gravity-sync logs    # view sync history
```

## 7. Router DNS Configuration

Set both nodes as DNS servers in router DHCP settings:
- **DNS Server 1**: {primary_ip} (primary Pi-hole)
- **DNS Server 2**: {secondary_ip} (secondary Pi-hole — fallback)

Clients automatically fail over to secondary if primary is unreachable.

## 8. HA Verification

Test that both nodes serve DNS independently:
```bash
# From workstation — test primary
nslookup google.com {primary_ip}
nslookup doubleclick.net {primary_ip}  # should be blocked

# Test secondary
nslookup google.com {secondary_ip}
nslookup doubleclick.net {secondary_ip}  # should also be blocked

# Simulate primary failure (carefully)
ssh {ssh_user}@{primary_ip} 'sudo systemctl stop pihole-FTL'
nslookup google.com {secondary_ip}  # secondary should respond
ssh {ssh_user}@{primary_ip} 'sudo systemctl start pihole-FTL'
```

## 9. Gravity Sync Troubleshooting

```bash
# View recent sync log
gravity-sync logs

# Force manual sync
gravity-sync pull

# Check if SSH key works
ssh -i ~/.ssh/gravity_sync_ed25519 {ssh_user}@{primary_hostname} 'pihole status'

# Re-run configuration if needed
gravity-sync config

# Check cron is running
systemctl status cron
crontab -l
```

Common issues:
- **SSH key permission error**: `chmod 600 ~/.ssh/gravity_sync_ed25519`
- **Pi-hole password mismatch**: both nodes must have identical admin password
- **FTL not running**: `sudo systemctl start pihole-FTL` on affected node
