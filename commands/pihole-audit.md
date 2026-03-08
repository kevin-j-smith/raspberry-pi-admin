---
description: Audit pi-hole-pi3-01 configuration and operational status. Detects drift
  from desired state. Use --fix to apply idempotent remediations for FAIL items.
allowed-tools:
  - Bash(ssh *)
  - Bash(python3 *)
---

You are auditing the primary Pi-hole node (pi-hole-pi3-01) for configuration completeness
and operational health. Run all checks via SSH. Print a [PASS] / [WARN] / [FAIL] result
for every check. At the end, print a summary and overall verdict.

## Arguments: $ARGUMENTS
- (empty or --dry-run): Read-only drift detection. No changes made to the node.
- --fix: Apply idempotent remediations for FAIL items. Confirm intent before applying
  each fix, then re-check to confirm the fix worked.

---

## Step 1 — Load Config

```bash
eval $(python3 "${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py" --shell-vars)
# Provides: SSH_USER, PRIMARY_HOST, SECONDARY_HOST, WEB_PROTOCOL, BACKUP_DRIVE
```

SSH_USER and PRIMARY_HOST are used for all subsequent SSH commands.

---

## Step 2 — SSH Reachability (fast-fail)

```bash
ssh -o ConnectTimeout=5 -o BatchMode=yes ${SSH_USER}@${PRIMARY_HOST} 'echo OK'
```

If this fails, print:
```
[FAIL] SSH unreachable — cannot continue audit
```
Stop here. Do not proceed with further checks.

---

## Step 3 — Run Checks by Domain

For each check below, run the SSH command, evaluate the output against the expected
condition, and print one of:
- `[PASS] <description>`
- `[WARN] <description> — <detail>`
- `[FAIL] <description> — <detail>  →  FIX: <fix command>`

In `--fix` mode: for every FAIL that has a FIX command, apply it via SSH, then re-run
the check and print `[FIXED]` or `[STILL FAILING]`.

### Domain 1 — System

```bash
# Hostname
ssh ${SSH_USER}@${PRIMARY_HOST} 'hostname'
# Expected: pi-hole-pi3-01

# Security package updates pending
ssh ${SSH_USER}@${PRIMARY_HOST} 'apt list --upgradable 2>/dev/null | grep -c "security" || echo 0'
# Expected: 0 (PASS), 1-5 (WARN), >5 (WARN with count)
```

No auto-fix for system domain (WARN only).

### Domain 2 — UFW

```bash
# UFW enabled
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo ufw status | head -1'
# Expected: "Status: active"

# Required ports open
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo ufw status numbered'
# Check for: 22/tcp, 53/tcp, 53/udp, 80/tcp, 443/tcp
```

For each missing port, FAIL with fix:
```bash
# Fix examples (idempotent — UFW deduplicates rules):
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo ufw allow 22/tcp'
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo ufw allow 53/tcp'
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo ufw allow 53/udp'
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo ufw allow 80/tcp'
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo ufw allow 443/tcp'
```

### Domain 3 — Pi-hole

```bash
# Installed
ssh ${SSH_USER}@${PRIMARY_HOST} 'which pihole && pihole version 2>/dev/null | head -1'

# pihole-FTL service active and enabled
ssh ${SSH_USER}@${PRIMARY_HOST} 'systemctl is-active pihole-FTL && systemctl is-enabled pihole-FTL'
# Expected: active / enabled

# Web UI responds HTTP 200
ssh ${SSH_USER}@${PRIMARY_HOST} 'curl -sk -o /dev/null -w "%{http_code}" http://localhost/admin/'
# Expected: 200

# Gravity DB has entries (blocklist compiled)
ssh ${SSH_USER}@${PRIMARY_HOST} 'sqlite3 /etc/pihole/gravity.db "SELECT COUNT(*) FROM gravity;" 2>/dev/null'
# Expected: > 0
```

Fix for service not active/enabled:
```bash
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo systemctl enable pihole-FTL && sudo systemctl start pihole-FTL'
```

### Domain 4 — Unbound

```bash
# Installed
ssh ${SSH_USER}@${PRIMARY_HOST} 'which unbound && unbound -V 2>&1 | head -1'

# Service active and enabled
ssh ${SSH_USER}@${PRIMARY_HOST} 'systemctl is-active unbound && systemctl is-enabled unbound'

# Listening on 127.0.0.1:5335
ssh ${SSH_USER}@${PRIMARY_HOST} 'ss -ulnp | grep :5335'

# DNSSEC pass test (should resolve)
ssh ${SSH_USER}@${PRIMARY_HOST} 'dig pi-hole.net @127.0.0.1 -p 5335 +short | head -1'
# Expected: non-empty result

# DNSSEC fail test (should return SERVFAIL = working correctly)
ssh ${SSH_USER}@${PRIMARY_HOST} 'dig sigfail.verteiltesysteme.net @127.0.0.1 -p 5335 | grep -c "SERVFAIL"'
# Expected: 1

# Pi-hole points to Unbound (custom upstream DNS)
ssh ${SSH_USER}@${PRIMARY_HOST} 'grep -r "127.0.0.1#5335\|127.0.0.1:5335" /etc/pihole/ 2>/dev/null | grep -v "^$" | head -1'
# Expected: non-empty (custom upstream configured)
```

Fix for service not active/enabled:
```bash
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo systemctl enable unbound && sudo systemctl start unbound'
```

No auto-fix for missing binary or DNSSEC config (WARN — requires manual install/config).

### Domain 5 — Node Exporter

```bash
# Binary present
ssh ${SSH_USER}@${PRIMARY_HOST} 'test -f /usr/local/bin/node_exporter && echo present || echo missing'

# Service active and enabled
ssh ${SSH_USER}@${PRIMARY_HOST} 'systemctl is-active node_exporter && systemctl is-enabled node_exporter'

# Metrics endpoint responds
ssh ${SSH_USER}@${PRIMARY_HOST} 'curl -s -o /dev/null -w "%{http_code}" http://localhost:9100/metrics'
# Expected: 200
```

Fix for service not active/enabled (binary must exist first):
```bash
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo systemctl enable node_exporter && sudo systemctl start node_exporter'
```

No auto-fix if binary missing (WARN — requires manual install).

### Domain 6 — Security

```bash
# PermitRootLogin disabled
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo sshd -T 2>/dev/null | grep "^permitrootlogin"'
# Expected: permitrootlogin no

# PasswordAuthentication disabled
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo sshd -T 2>/dev/null | grep "^passwordauthentication"'
# Expected: passwordauthentication no

# fail2ban active and enabled
ssh ${SSH_USER}@${PRIMARY_HOST} 'systemctl is-active fail2ban && systemctl is-enabled fail2ban'

# unattended-upgrades installed and configured
ssh ${SSH_USER}@${PRIMARY_HOST} 'dpkg -l unattended-upgrades 2>/dev/null | grep -c "^ii"'
# Expected: 1
ssh ${SSH_USER}@${PRIMARY_HOST} 'test -f /etc/apt/apt.conf.d/20auto-upgrades && echo configured || echo missing'
```

All security domain results are WARN only — no auto-fix to prevent accidental lockout.

### Domain 7 — Gravity Sync

```bash
# gravity-sync binary present
ssh ${SSH_USER}@${PRIMARY_HOST} 'which gravity-sync 2>/dev/null || echo missing'

# Config exists on primary (gravity-sync is managed from secondary, but key may be here)
ssh ${SSH_USER}@${PRIMARY_HOST} 'test -f /etc/gravity-sync/gravity-sync.conf && echo present || echo missing'

# SSH key to secondary present (gravity-sync uses this on secondary to reach primary)
ssh ${SSH_USER}@${PRIMARY_HOST} 'test -f ~/.ssh/gravity_sync_ed25519 && echo present || echo missing'

# Key-based auth to secondary works (run from primary)
ssh ${SSH_USER}@${PRIMARY_HOST} "ssh -o BatchMode=yes -o ConnectTimeout=5 -i ~/.ssh/gravity_sync_ed25519 ${SSH_USER}@${SECONDARY_HOST} 'echo OK' 2>&1"
# Expected: OK
```

All Gravity Sync results are WARN only — no auto-fix (requires manual SSH key setup).

### Domain 8 — Ops / Health

```bash
# DNS resolves google.com
ssh ${SSH_USER}@${PRIMARY_HOST} 'dig google.com @127.0.0.1 +short | head -1'
# Expected: non-empty IP address

# Ad domain blocked (returns 0.0.0.0 or NXDOMAIN)
ssh ${SSH_USER}@${PRIMARY_HOST} 'dig doubleclick.net @127.0.0.1 +short | head -1'
# Expected: 0.0.0.0 or empty (blocked)

# CPU temp below 70C
ssh ${SSH_USER}@${PRIMARY_HOST} "vcgencmd measure_temp 2>/dev/null || cat /sys/class/thermal/thermal_zone0/temp 2>/dev/null | awk '{printf \"temp=%.1fC\", \$1/1000}'"
# Expected: value < 70.0C (WARN if >= 70C)

# Disk usage below 80%
ssh ${SSH_USER}@${PRIMARY_HOST} "df / | awk 'NR==2 {print \$5}'"
# Expected: < 80% (WARN if >= 80%)

# No systemd errors at boot (WARN level)
ssh ${SSH_USER}@${PRIMARY_HOST} 'systemctl --failed --no-legend | wc -l'
# Expected: 0 (WARN if > 0, list the failed units)
```

All ops/health results are WARN only — no auto-fix.

---

## Step 4 — Summary

After all checks, print:

```
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 pi-hole-pi3-01 Audit Summary
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
 PASS: N   WARN: N   FAIL: N
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

Then print one of:
- All PASS: `pi-hole-pi3-01 is fully configured and operational.`
- Only WARNs: `Non-critical drift detected. Review warnings above.`
- Any FAILs (dry-run): `Configuration drift detected. Run /pihole-audit --fix to remediate.`
- Any FAILs (--fix mode): `Remediation complete. Re-run /pihole-audit to verify remaining issues.`

Exit with:
- 0 if all PASS (or only WARN)
- 1 if any FAIL remains after this run
