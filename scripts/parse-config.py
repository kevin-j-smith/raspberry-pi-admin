#!/usr/bin/env python3
"""
parse-config.py — Anchor-aware YAML config parser for raspberry-pi-admin plugin.

Searches for ## rpi-admin section in CLAUDE.md (or .claude/rpi-admin.yaml if present),
extracts and resolves YAML (including anchors/aliases), then outputs in requested format.

Usage:
  python3 parse-config.py --shell-vars              # KEY=value pairs for eval
  python3 parse-config.py --shell-vars --node primary
  python3 parse-config.py --shell-vars --node secondary
  python3 parse-config.py --shell-vars --node pi-hole-pi3-01
  python3 parse-config.py --node primary --service pihole --shell-vars
  python3 parse-config.py --json                    # Full resolved config as JSON
  python3 parse-config.py --list-nodes              # hostname<TAB>role<TAB>services
"""

import argparse
import json
import os
import re
import sys


def find_config_file():
    """Search for config in .claude/rpi-admin.yaml first, then CLAUDE.md."""
    cwd = os.getcwd()

    # Check .claude/rpi-admin.yaml first
    yaml_path = os.path.join(cwd, ".claude", "rpi-admin.yaml")
    if os.path.isfile(yaml_path):
        return yaml_path, "yaml"

    # Fall back to CLAUDE.md
    claude_md = os.path.join(cwd, "CLAUDE.md")
    if os.path.isfile(claude_md):
        return claude_md, "claude_md"

    return None, None


def extract_yaml_from_claude_md(path):
    """Extract YAML block following ## rpi-admin heading in CLAUDE.md."""
    with open(path, "r", encoding="utf-8") as f:
        content = f.read()

    # Find ## rpi-admin section
    match = re.search(r"^##\s+rpi-admin\s*$", content, re.MULTILINE)
    if not match:
        return None

    # Find the fenced code block after the heading
    after_heading = content[match.end():]
    block_match = re.search(r"```(?:yaml)?\n(.*?)```", after_heading, re.DOTALL)
    if block_match:
        return block_match.group(1)

    # No fenced block — collect lines until next ## heading or EOF
    lines = []
    for line in after_heading.split("\n"):
        if re.match(r"^##\s+", line):
            break
        lines.append(line)
    raw = "\n".join(lines).strip()
    return raw if raw else None


def load_yaml(yaml_text):
    """Load YAML text, expanding anchors/aliases via yaml.safe_load."""
    try:
        import yaml
    except ImportError:
        print("ERROR: PyYAML not installed. Run: pip3 install pyyaml", file=sys.stderr)
        sys.exit(1)

    try:
        return yaml.safe_load(yaml_text)
    except yaml.YAMLError as e:
        print(f"ERROR: Failed to parse YAML: {e}", file=sys.stderr)
        sys.exit(1)


def get_config():
    """Load and return the resolved rpi_admin config dict."""
    path, kind = find_config_file()
    if path is None:
        print("ERROR: No config found. Expected CLAUDE.md with ## rpi-admin block or .claude/rpi-admin.yaml", file=sys.stderr)
        sys.exit(1)

    if kind == "yaml":
        with open(path, "r", encoding="utf-8") as f:
            yaml_text = f.read()
    else:
        yaml_text = extract_yaml_from_claude_md(path)
        if yaml_text is None:
            print("ERROR: CLAUDE.md found but has no ## rpi-admin section with YAML content", file=sys.stderr)
            sys.exit(1)

    data = load_yaml(yaml_text)
    if data is None or "rpi_admin" not in data:
        print("ERROR: YAML parsed but missing top-level 'rpi_admin' key", file=sys.stderr)
        sys.exit(1)

    return data["rpi_admin"]


def find_node(config, node_selector):
    """Find a node by role or hostname."""
    nodes = config.get("nodes", [])
    for node in nodes:
        if node.get("role") == node_selector or node.get("hostname") == node_selector:
            return node
    return None


def node_services(node):
    """Return list of service name strings for a node."""
    services = node.get("services", [])
    names = []
    for svc in services:
        if isinstance(svc, dict):
            names.append(svc.get("name", ""))
        elif isinstance(svc, str):
            names.append(svc)
    return [n for n in names if n]


def find_service(node, service_name):
    """Find a service config dict on a node by name."""
    for svc in node.get("services", []):
        if isinstance(svc, dict) and svc.get("name") == service_name:
            return svc
        if isinstance(svc, str) and svc == service_name:
            return {"name": svc}
    return None


def emit_shell_vars(config, node=None, service=None):
    """Output shell-sourceable KEY=value pairs."""
    lines = []

    def q(v):
        """Quote a value for shell."""
        return f'"{v}"'

    # Global vars
    ssh_user = config.get("ssh_user", "")
    web_protocol = config.get("web_protocol", "http")
    lines.append(f"SSH_USER={q(ssh_user)}")
    lines.append(f"WEB_PROTOCOL={q(web_protocol)}")

    nodes = config.get("nodes", [])

    # Emit primary/secondary hosts for convenience
    for n in nodes:
        role = n.get("role", "")
        hostname = n.get("hostname", "")
        if role == "primary":
            lines.append(f"PRIMARY_HOST={q(hostname)}")
        elif role == "secondary":
            lines.append(f"SECONDARY_HOST={q(hostname)}")
            backup_drive = n.get("backup_drive", "")
            if backup_drive:
                lines.append(f"BACKUP_DRIVE={q(backup_drive)}")

    if node:
        target = find_node(config, node)
        if target is None:
            print(f"ERROR: Node '{node}' not found in config", file=sys.stderr)
            sys.exit(1)
        lines.append(f"NODE_HOSTNAME={q(target.get('hostname', ''))}")
        lines.append(f"NODE_ROLE={q(target.get('role', ''))}")
        lines.append(f"NODE_SERVICES={q(','.join(node_services(target)))}")
        backup_drive = target.get("backup_drive", "")
        if backup_drive:
            lines.append(f"NODE_BACKUP_DRIVE={q(backup_drive)}")

        if service:
            svc = find_service(target, service)
            if svc is None:
                print(f"ERROR: Service '{service}' not found on node '{node}'", file=sys.stderr)
                sys.exit(1)
            for k, v in svc.items():
                if k != "name":
                    key = f"SVC_{k.upper()}"
                    lines.append(f"{key}={q(v)}")

    print("\n".join(lines))


def emit_json(config):
    """Output full resolved config as JSON."""
    print(json.dumps(config, indent=2, default=str))


def emit_list_nodes(config):
    """Output tab-separated: hostname, role, services (comma-joined)."""
    for node in config.get("nodes", []):
        hostname = node.get("hostname", "")
        role = node.get("role", "")
        services = ",".join(node_services(node))
        print(f"{hostname}\t{role}\t{services}")


def main():
    parser = argparse.ArgumentParser(description="Parse rpi-admin config from CLAUDE.md")
    parser.add_argument("--shell-vars", action="store_true", help="Output shell KEY=value pairs")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Output full config as JSON")
    parser.add_argument("--list-nodes", action="store_true", help="List nodes as TSV: hostname, role, services")
    parser.add_argument("--node", help="Filter to node by role (primary/secondary) or hostname")
    parser.add_argument("--service", help="Filter to a specific service on the selected node")
    args = parser.parse_args()

    if not (args.shell_vars or args.as_json or args.list_nodes):
        parser.print_help()
        sys.exit(0)

    config = get_config()

    if args.as_json:
        emit_json(config)
    elif args.list_nodes:
        emit_list_nodes(config)
    elif args.shell_vars:
        emit_shell_vars(config, node=args.node, service=args.service)


if __name__ == "__main__":
    main()
