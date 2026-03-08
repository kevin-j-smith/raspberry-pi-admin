# Primary Pi-hole Install — Complete Checklist

## Prerequisites

- Raspberry Pi OS Lite installed (see rpi-os-admin initial-setup.md)
- Static IP configured
- SSH access established
- Node has `pihole` in its services list (role: primary)

## 1. Install Pi-hole

```bash
curl -sSL https://install.pi-hole.net | bash
```

**Installer wizard responses:**
1. Network interface: `eth0` (wired — required for reliable DNS)
2. Upstream DNS: select `Custom` → enter `127.0.0.1#5335` (Unbound — configure after)
   - Or temporarily use `1.1.1.1` and update after Unbound is set up
3. Block lists: keep default (Steven Black) — add more via web UI later
4. Install web interface: `Yes`
5. Install lighttpd: `Yes`
6. Log queries: `Yes`
7. Privacy level: `0` (show all) for home lab

```bash
# After install — set admin password
pihole -a -p

# Verify installation
pihole status
pihole -v   # check Pi-hole, FTL, and web versions
```

## 2. Install and Configure Unbound

Unbound provides recursive DNS resolution, eliminating reliance on upstream DNS providers.

```bash
sudo apt install unbound -y
```

Create `/etc/unbound/unbound.conf.d/pi-hole.conf`:
```
server:
    # Logging (set to 0 for production)
    verbosity: 0

    # Interface and port
    interface: 127.0.0.1
    port: 5335
    do-ip4: yes
    do-udp: yes
    do-tcp: yes

    # IPv6 (disable if not used)
    do-ip6: no

    # Root hints — updated via unbound-anchor
    root-hints: "/var/lib/unbound/root.hints"

    # Trust anchor for DNSSEC
    auto-trust-anchor-file: "/var/lib/unbound/root.key"

    # Harden against DNS spoofing
    harden-glue: yes
    harden-dnssec-stripped: yes
    use-caps-for-id: no

    # Cache settings
    cache-min-ttl: 0
    cache-max-ttl: 86400

    # Privacy settings
    hide-identity: yes
    hide-version: yes

    # Performance
    prefetch: yes
    num-threads: 1
    so-rcvbuf: 1m

    # Access control (localhost only)
    access-control: 127.0.0.1/32 allow

    # Private address ranges (prevent DNS rebinding attacks)
    private-address: 192.168.0.0/16
    private-address: 10.0.0.0/8
    private-address: 172.16.0.0/12
    private-address: 100.64.0.0/10
    private-address: fd00::/8
    private-address: fe80::/10
```

```bash
# Download current root hints
sudo wget -O /var/lib/unbound/root.hints https://www.internic.net/domain/named.root

# Restart Unbound
sudo systemctl restart unbound
sudo systemctl enable unbound
sudo systemctl status unbound

# Test Unbound DNS resolution
dig pi-hole.net @127.0.0.1 -p 5335

# Test DNSSEC (should return SERVFAIL = DNSSEC working)
dig sigfail.verteiltesysteme.net @127.0.0.1 -p 5335
```

## 3. Point Pi-hole to Unbound

In Pi-hole web UI: **Settings → DNS**
- Uncheck all upstream DNS providers
- Custom DNS (IPv4): `127.0.0.1#5335`
- Enable DNSSEC: `Yes`
- Save

Or via command line:
```bash
pihole -a setdns 127.0.0.1#5335
```

## 4. Add Blocklists

Via web UI: **Group Management → Adlists**

| Name | URL |
|---|---|
| Steven Black (Unified) | `https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts` |
| OISD Big | `https://big.oisd.nl/domainswild` |
| Hagezi Normal | `https://cdn.jsdelivr.net/gh/hagezi/dns-blocklists@latest/adblock/normal.txt` |

```bash
# Update gravity after adding lists
pihole -g

# Check blocklist count
pihole -c  # or check web UI dashboard
```

## 5. Web Interface HTTPS

If `web_protocol: https` in config:
```bash
# Install certbot or use self-signed cert
# For self-signed (simplest for home lab):
sudo openssl req -x509 -nodes -days 3650 -newkey rsa:2048 \
  -keyout /etc/ssl/private/pihole.key \
  -out /etc/ssl/certs/pihole.crt \
  -subj "/CN=$(hostname)/O=Homelab/C=US"

# Configure lighttpd for HTTPS (see Pi-hole docs for full config)
```

## 6. Verification

```bash
# Pi-hole status
pihole status

# DNS resolution test
nslookup google.com 127.0.0.1
nslookup doubleclick.net 127.0.0.1  # should be blocked (returns 0.0.0.0)

# Web UI accessible
curl -s http://localhost/admin/ | grep -i "pi-hole"

# Unbound running
systemctl is-active unbound

# FTL service running
systemctl is-active pihole-FTL
```
