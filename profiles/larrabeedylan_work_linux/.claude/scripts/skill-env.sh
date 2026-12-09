#!/usr/bin/env python3
import json
import os
import sys

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".claude", "environment.json")

DEFAULTS = {
# profile-only: work
    "forge": "gitlab",
# end profile-only
    "api_script": "~/.claude/scripts/gitlab-api.sh",
    "change_request": "merge request",
    "change_request_short": "MR",
# profile-only: work
    "change_request_url_re": r"/-/merge_requests/(\d+)",
    "review_bots": ["griddy-bot", "gemini-mr-reviewer"],
    "review_job": "ai-review",
    "operational_bots": ["gridmatic-atlantis"],
    "iac_bot": "gridmatic-atlantis",
    "iac_plan_marker": "Ran Plan for dir:",
    "iac_apply_marker": "Apply complete!",
    "artifact_store": "claude",
    "mnemosyne_host": "",
    "mnemosyne_user": "",
    "plan_folder": "",
    "diagram_folder": "",
    "tasks_folder": "",
    "queue_folder": "",
# end profile-only
    "default_remote": "origin",
# profile-only: work
    "merge_claim_label": "",
# end profile-only
    "require_human_approval": False,
    "fix_autopilot": True,
    "fix_branch": "new",
    "fix_diagram": False,
# profile-only: work
    "fix_quick_description": False,
    "fix_review": True,
    "fix_merge": False,
# end profile-only
    "fix_max_rounds": 3,
}

LIST_KEYS = ("review_bots", "operational_bots")


def load():
    merged = dict(DEFAULTS)
    try:
        with open(CONFIG_PATH) as handle:
            raw = json.load(handle)
    except OSError:
        return merged, None
    except ValueError as error:
        return merged, "%s is not valid JSON: %s" % (CONFIG_PATH, error)
    if not isinstance(raw, dict):
        return merged, "%s is not a JSON object" % CONFIG_PATH
    for key, value in raw.items():
        if key not in DEFAULTS:
            continue
        if isinstance(value, str) and ("REPLACE_ME" in value or not value.strip()):
            continue
        if value is None:
            continue
        merged[key] = value
    return merged, None


def render(value):
    if isinstance(value, list):
        return "\n".join(str(item) for item in value)
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def main():
    action = sys.argv[1] if len(sys.argv) > 1 else "json"
    config, problem = load()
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
        if key in LIST_KEYS and not isinstance(value, list):
            value = [value]
        print(render(value))
        return 0
    if action == "check":
        source = CONFIG_PATH if os.path.exists(CONFIG_PATH) else "built-in defaults only"
        print("config: %s" % source)
        for key in sorted(config):
            print("  %-22s %s" % (key, render(config[key]).replace("\n", ", ")))
        api = os.path.expanduser(config["api_script"])
        print("api script: %s" % ("found" if os.access(api, os.X_OK) else "MISSING at " + api))
        return 0
    print("usage: skill-env.sh [json | get <key> | check]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
