---
allowed-tools:
  - Bash(ssh *)
  - Bash(nslookup *)
  - Bash(python3 *)
description: Guide through a Pi-hole HA failover test — shuts down primary, verifies secondary, restores
---

Run a guided HA failover test to verify the secondary Pi-hole takes over when the primary goes down.

**This test briefly shuts down the primary node.** DNS will continue via the secondary.

## Steps

1. Load config:

```bash
PARSE_SCRIPT="${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py"
eval $(python3 "$PARSE_SCRIPT" --shell-vars)
# SSH_USER, PRIMARY_HOST, SECONDARY_HOST available
```

2. **Step 1 — Pre-flight: Verify secondary is healthy and in sync**

```bash
# Verify secondary DNS works
nslookup google.com ${SECONDARY_HOST}
nslookup doubleclick.net ${SECONDARY_HOST}  # should be blocked (returns 0.0.0.0)

# Check secondary Pi-hole status
ssh ${SSH_USER}@${SECONDARY_HOST} 'pihole status && gravity-sync compare'
```

If secondary has issues, **stop here** and fix before proceeding.

3. **Step 2 — Confirm with user before shutdown**

Display the following warning and ask for explicit confirmation:

```
⚠️  FAILOVER TEST — PRIMARY SHUTDOWN WARNING ⚠️

This will:
  1. Shut down {PRIMARY_HOST} (primary Pi-hole)
  2. Test DNS resolution via {SECONDARY_HOST} only
  3. Require you to manually power the primary back on

The primary node will be OFFLINE until you physically power it back on.
Your network DNS will continue via the secondary Pi-hole.

Type 'confirm' to proceed, or anything else to cancel.
```

Ask the user to type 'confirm' to proceed. Abort if the response is anything other than 'confirm'.

4. **Step 3 — Shut down primary**

```bash
ssh ${SSH_USER}@${PRIMARY_HOST} 'sudo shutdown -h now'
echo "Primary shutdown initiated. Waiting 15 seconds for it to go offline..."
sleep 15
```

5. **Step 4 — Verify secondary serves DNS during outage**

```bash
# DNS resolution via secondary only
echo "Testing DNS via secondary (${SECONDARY_HOST})..."
nslookup google.com ${SECONDARY_HOST}
nslookup github.com ${SECONDARY_HOST}
nslookup doubleclick.net ${SECONDARY_HOST}  # should still be blocked

# Pi-hole stats on secondary (should show query count increasing)
ssh ${SSH_USER}@${SECONDARY_HOST} '
  echo "Secondary Pi-hole status during primary outage:"
  pihole status
  pihole -c 2>/dev/null | head -10 || true
'
```

6. **Step 5 — Document results and prompt for restore**

Report findings:
```
Failover Test Results
================================================================================
Primary ({PRIMARY_HOST}):   OFFLINE (shutdown)
Secondary ({SECONDARY_HOST}): ACTIVE

DNS resolution via secondary:
  google.com    → [IP] ✓
  github.com    → [IP] ✓
  doubleclick.net → 0.0.0.0 ✓ (blocked)

HA Status: PASSING — secondary is serving DNS correctly
================================================================================

ACTION REQUIRED: Power the primary Pi back on manually.

After the primary boots:
  1. Verify it comes back online: ssh {SSH_USER}@{PRIMARY_HOST} 'pihole status'
  2. Check Gravity Sync resumes: ssh {SSH_USER}@{SECONDARY_HOST} 'gravity-sync compare'
  3. Verify router DNS shows both nodes active
```

Remind the user to physically power on the primary node to complete the test.
