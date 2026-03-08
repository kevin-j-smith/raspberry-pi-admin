# Pi-hole Audit & Drift Detection Reference

Guides Claude on audit philosophy, check patterns, and remediation strategies for the
Pi-hole HA cluster. Applied when discussing drift detection, configuration auditing,
idempotent remediation, or the `/pihole-audit` command.

---

## Audit Philosophy

**Dry-run by default.** The `/pihole-audit` command is read-only unless `--fix` is
explicitly passed. Never apply changes without being asked.

**Idempotency first.** Every fix must be safe to re-run. If re-running a fix command
could cause harm (e.g., overwriting SSH config, resetting passwords), do not auto-fix —
report WARN and guide the user to fix manually.

**Check before fix, verify after fix.** In `--fix` mode: re-run the check after applying
the fix and report `[FIXED]` or `[STILL FAILING]`. Never assume the fix worked.

**Separate concerns by blast radius:**
- **FAIL + auto-fix:** Service state (systemctl), firewall rules (ufw allow) — safe, idempotent
- **WARN only (no auto-fix):** SSH config, passwords, Gravity Sync SSH keys, missing binaries
- **WARN only (ops):** Temperature, disk, DNS resolution, systemd unit failures

---

## Check Domains and Ownership

| Domain | Node | Fix Mode |
|--------|------|----------|
| System (hostname, updates) | primary | WARN only |
| UFW (firewall rules) | primary | Auto-fix (ufw allow) |
| Pi-hole (FTL service, gravity DB) | primary | Auto-fix (systemctl) |
| Unbound (recursive DNS, DNSSEC) | primary | Auto-fix (systemctl) |
| Node Exporter (metrics) | primary | Auto-fix (systemctl) |
| Security (SSH config, fail2ban) | primary | WARN only |
| Gravity Sync (HA replication) | primary | WARN only |
| Ops / Health (DNS, temp, disk) | primary | WARN only |

---

## Idempotency Guarantees

### Safe to auto-fix

```bash
# UFW — deduplicates rules automatically
sudo ufw allow 22/tcp
sudo ufw allow 53/tcp && sudo ufw allow 53/udp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# systemctl — no-op if already in target state
sudo systemctl enable pihole-FTL && sudo systemctl start pihole-FTL
sudo systemctl enable unbound && sudo systemctl start unbound
sudo systemctl enable node_exporter && sudo systemctl start node_exporter
```

### Never auto-fix (WARN + manual guidance only)

```bash
# SSH hardening — misconfiguration risks lockout
PermitRootLogin no
PasswordAuthentication no

# Gravity Sync SSH key — requires coordinated setup on both nodes
# Guide: ssh-keygen -t ed25519 -f ~/.ssh/gravity_sync_ed25519
#        ssh-copy-id -i ~/.ssh/gravity_sync_ed25519 smithkj@pi-hole-pi3-02

# Missing binaries — require install procedures
# pihole: curl -sSL https://install.pi-hole.net | bash
# unbound: sudo apt install unbound -y
# node_exporter: requires download + systemd unit creation
# gravity-sync: curl -sSL https://install.gravitysync.app | bash
```

---

## Drift Detection Patterns

### Service drift (most common)
A service is installed but not running or not enabled to start at boot. This happens after
OS upgrades, manual stops, or failed dependency restarts.

```bash
# Detect
systemctl is-active <service>   # active / inactive / failed
systemctl is-enabled <service>  # enabled / disabled

# Remediate (idempotent)
sudo systemctl enable <service> && sudo systemctl start <service>
```

### Firewall drift
UFW rules missing after OS reinstall or manual rule removal. Particularly risky for port
53 (DNS stops working for all clients) and port 443 (web UI unreachable via HTTPS).

```bash
# Detect
sudo ufw status numbered | grep <port>

# Remediate
sudo ufw allow <port>/<protocol>
```

### Configuration drift (Unbound → Pi-hole)
Pi-hole may revert to using public DNS upstream if settings are changed via the web UI
or if Pi-hole is re-installed. Check that custom upstream DNS is set to `127.0.0.1#5335`.

```bash
# Detect
grep -r "127.0.0.1#5335" /etc/pihole/
# or check setupVars.conf
grep "PIHOLE_DNS_" /etc/pihole/setupVars.conf
```

Manual fix: Pi-hole web UI → Settings → DNS → Custom upstream: `127.0.0.1#5335`

### Gravity DB empty
If gravity.db has 0 rows, Pi-hole is not blocking anything. This happens if `pihole -g`
was never run, failed, or the DB was deleted.

```bash
# Detect
sqlite3 /etc/pihole/gravity.db "SELECT COUNT(*) FROM gravity;"

# Remediate
pihole -g
```

---

## DNSSEC Verification

Unbound provides DNSSEC validation. Two tests confirm it is working correctly:

```bash
# Should resolve (valid DNSSEC chain) — result is non-empty
dig pi-hole.net @127.0.0.1 -p 5335 +short

# Should FAIL with SERVFAIL (invalid DNSSEC = Unbound correctly rejecting it)
dig sigfail.verteiltesysteme.net @127.0.0.1 -p 5335
```

If the sigfail test returns results instead of SERVFAIL, DNSSEC validation is broken.
This is a WARN — guide the user to check `/etc/unbound/unbound.conf.d/pi-hole.conf` for
`harden-dnssec-stripped: yes` and restart unbound.

---

## Gravity Sync on Primary Node

Gravity Sync runs on the **secondary** node (pi3-02) and pulls from primary. However, the
primary node must have:
1. The gravity-sync SSH key (`~/.ssh/gravity_sync_ed25519`) authorized in `~/.ssh/authorized_keys`
2. Port 22 open in UFW

When auditing the primary, checking for the key file and key-auth from primary → secondary
provides a rough proxy for HA readiness. For a full Gravity Sync health check, use
`/pihole-sync` on the secondary node.

---

## Remediation Decision Tree

```
Check result
    │
    ├─ PASS → continue
    │
    ├─ WARN → print warning, no action, continue
    │
    └─ FAIL
          │
          ├─ dry-run mode → print FAIL + suggested FIX command, continue
          │
          └─ --fix mode
                  │
                  ├─ has auto-fix → apply fix → re-check → print [FIXED] or [STILL FAILING]
                  │
                  └─ WARN-only domain → print FAIL as WARN, suggest manual steps
```

---

## Manual Remediation Guides

### fail2ban not installed
```bash
sudo apt install fail2ban -y
sudo systemctl enable fail2ban && sudo systemctl start fail2ban
```

### unattended-upgrades not configured
```bash
sudo apt install unattended-upgrades -y
sudo dpkg-reconfigure --priority=low unattended-upgrades
```

### Node Exporter not installed (binary missing)
```bash
# Download latest from GitHub releases and install as systemd service
# See: https://prometheus.io/download/#node_exporter
# After install: sudo systemctl enable node_exporter && sudo systemctl start node_exporter
```
