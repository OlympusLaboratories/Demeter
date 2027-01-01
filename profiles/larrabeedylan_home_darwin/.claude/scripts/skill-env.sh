#!/usr/bin/env python3
import json
import os
import re
import subprocess
import sys

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".claude", "environment.json")

DEFAULTS = {
# profile-only: home
    "forge": "github",
# end profile-only
    "api_script": "~/.claude/scripts/github-api.sh",
    "change_request": "pull request",
    "change_request_short": "PR",
# profile-only: home
    "change_request_url_re": r"/pull/(\d+)",
    "review_bots": [],
    "review_job": "",
    "operational_bots": [],
    "iac_bot": "",
    "iac_plan_marker": "",
    "iac_apply_marker": "",
    "artifact_store": "auto",
    "mnemosyne_host": "piserver",
    "mnemosyne_user": "mnemosyne",
    "plan_folder": "PRtifacts/Plans",
    "diagram_folder": "PRtifacts/Diagrams",
    "tasks_folder": "PRtifacts/Tasks",
    "queue_folder": "PRtifacts/Merge Queues",
# end profile-only
    "default_remote": "origin",
    "review_codex_opus": "gpt-6.2-sol high",
    "review_codex_sonnet": "gpt-6-luna high",
# profile-only: home
    "merge_claim_label": "merging",
    "review_provider": "claude" if os.path.exists("/etc/rpi-issue") else "codex",
# end profile-only
    "require_human_approval": False,
    "fix_autopilot": True,
    "fix_branch": "new",
    "fix_diagram": False,
    "fix_ping": "warn",
    "fix_spec": False,
    "fix_approve_plan": False,
# profile-only: home
    "fix_quick_description": True,
    "fix_review": False,
    "fix_merge": True,
# end profile-only
    "fix_max_rounds": 3,
}

LIST_KEYS = ("review_bots", "operational_bots")
HOST_RE = re.compile(r"^(?:[a-z][a-z0-9+.-]*://)?(?:[^@/]+@)?([^/:]+)", re.I)


def apply(merged, raw, keep_empty):
    for key, value in raw.items():
        if key not in DEFAULTS or (keep_empty and key.startswith("fix_")):
            continue
        if isinstance(value, str) and ("REPLACE_ME" in value or not (keep_empty or value.strip())):
            continue
        if value is None:
            continue
        merged[key] = value


def origin_host(remote):
    try:
        done = subprocess.run(["git", "remote", "get-url", remote], capture_output=True,
                              text=True, timeout=10, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return None
    match = HOST_RE.match(done.stdout.strip()) if done.returncode == 0 else None
    return match.group(1).lower() if match else None


def load():
    merged = dict(DEFAULTS)
    try:
        with open(CONFIG_PATH) as handle:
            raw = json.load(handle)
    except OSError:
        return merged, None, None
    except ValueError as error:
        return merged, "%s is not valid JSON: %s" % (CONFIG_PATH, error), None
    if not isinstance(raw, dict):
        return merged, "%s is not a JSON object" % CONFIG_PATH, None
    apply(merged, raw, False)
    by_host = raw.get("by_host")
    if by_host is None:
        return merged, None, None
    if not isinstance(by_host, dict):
        return merged, "%s: by_host is not a JSON object" % CONFIG_PATH, None
    host = origin_host(merged["default_remote"])
    block = by_host.get(host) if host else None
    if block is None:
        return merged, None, None
    if not isinstance(block, dict):
        return merged, "%s: by_host.%s is not a JSON object" % (CONFIG_PATH, host), None
    apply(merged, block, True)
    return merged, None, host


def render(value):
    if isinstance(value, list):
        return "\n".join(str(item) for item in value)
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "json"
    config, problem, host = load()
    if problem:
        print(problem, file=sys.stderr)
    if action == "json":
        print(json.dumps(config, indent=2))
        return 0
    if action == "get":
        if len(sys.argv) < 3:
            print("usage: skill-env.sh get <key>", file=sys.stderr)
            return 2
        key = sys.argv[2]
        if key not in config:
            print("unknown key %s; known keys: %s"
                  % (key, ", ".join(sorted(DEFAULTS))), file=sys.stderr)
            return 2
        value = config[key]
        if key == "api_script":
            value = os.path.expanduser(value)
        if key in LIST_KEYS and not isinstance(value, list):
            value = [value]
        print(render(value))
        return 0
    if action == "check":
        source = CONFIG_PATH if os.path.exists(CONFIG_PATH) else "built-in defaults only"
        print("config: %s" % source)
        if host:
            print("host: %s" % host)
        for key in sorted(config):
            print("  %-22s %s" % (key, render(config[key]).replace("\n", ", ")))
        api = os.path.expanduser(config["api_script"])
        print("api script: %s" % ("found" if os.access(api, os.X_OK) else "MISSING at " + api))
        return 0
    print("usage: skill-env.sh [json | get <key> | check]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
