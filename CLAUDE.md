# raspberry-pi-admin

Claude Code plugin for Raspberry Pi OS and Pi-hole home lab cluster administration.
Provides slash commands and skills for managing multi-node Pi-hole HA deployments.

## Plugin Structure

```
commands/          # Slash commands (/pihole-audit, /pihole-backup, etc.)
scripts/           # Shared Python scripts (parse-config.py)
skills/            # Skill definitions (cluster-admin, pihole-sop, rpi-os-admin)
  <skill>/
    SKILL.md       # Skill definition with YAML frontmatter
    references/    # Reference docs linked from SKILL.md
.claude-plugin/
  plugin.json      # Plugin manifest
```

Commands use YAML frontmatter (`description`, `allowed-tools`).
Skills use SKILL.md with frontmatter (`name`, `description`) and a references/ subdir.

## rpi-admin

End users place this config block in their project's CLAUDE.md (or in `.claude/rpi-admin.yaml`).
`parse-config.py` reads it to resolve node hostnames, roles, and service config.

```yaml
rpi_admin:
  ssh_user: pihole
  web_protocol: http

  # YAML anchors define reusable service config (merged with <<: *anchor)
  _pihole: &pihole
    web_path: /admin
    ha_sync: gravity-sync
    backup_retention_days: 30

  _unbound: &unbound
    listen_port: 5335
    dnssec: true

  nodes:
    - hostname: pi-hole-pi3-01
      role: primary
      services:
        - name: pihole
          <<: *pihole
        - name: unbound
          <<: *unbound
        - name: node-exporter

    - hostname: pi-hole-pi3-02
      role: secondary
      backup_drive: /mnt/backup
      services:
        - name: pihole
          <<: *pihole
        - name: unbound
          <<: *unbound
        - name: node-exporter
        - name: gravity-sync
        - name: backup-server
```

## parse-config.py

Lookup order: `.claude/rpi-admin.yaml` → `CLAUDE.md` (`## rpi-admin` block).

```bash
# Shell vars for SSH scripting
eval $(python3 scripts/parse-config.py --shell-vars)
# → SSH_USER, PRIMARY_HOST, SECONDARY_HOST, WEB_PROTOCOL, BACKUP_DRIVE

# Node-specific vars
eval $(python3 scripts/parse-config.py --shell-vars --node primary --service pihole)
# → SVC_WEB_PATH, SVC_HA_SYNC, SVC_BACKUP_RETENTION_DAYS

# Node inventory
python3 scripts/parse-config.py --list-nodes  # hostname\trole\tservices-csv
python3 scripts/parse-config.py --json        # full resolved JSON
```

## Plugin Development

**${CLAUDE_PLUGIN_ROOT}** resolves to this plugin's install directory at runtime.
From commands and skills, reach scripts/ with:
```bash
python3 "${CLAUDE_PLUGIN_ROOT}/../../scripts/parse-config.py"
```

**Adding a command:** Create `commands/<name>.md` with YAML frontmatter:
```yaml
---
description: One-line description shown in command picker
allowed-tools:
  - Bash(ssh *)
  - Bash(python3 *)
---
```

**Adding a skill:** Create `skills/<name>/SKILL.md` with YAML frontmatter:
```yaml
---
name: skill-name
description: >
  Multi-line trigger description.
---
```
Add reference docs to `skills/<name>/references/`.
