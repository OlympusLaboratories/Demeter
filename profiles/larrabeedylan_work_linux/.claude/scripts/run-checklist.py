#!/usr/bin/env python3

import argparse
import glob
import html
import json
import os
import re
import shlex
import subprocess
import sys
import time
import urllib.error
import urllib.request

STATES = ("pending", "in-flight", "done", "skipped")
OPEN_STATES = ("pending", "in-flight")
PLAN_ITEM = "plan"
PLAN_DEPENDENT = ("implement", "commit", "describe", "open")
GATE_CLEARED = ("done", "skipped")
GATE_STARTED = ("in-flight", "done")
LEDGER_ITEM = "ledger"
LEDGER_DEPENDENT = ("merge", "ready")
BASECHECK_ITEM = "basecheck"
BASECHECK_DEPENDENT = ("apply", "merge", "ready")
ITEM_FIELDS = ("id", "obligation", "skill", "target", "waiting_on", "state", "note",
               "link", "stage", "blocker_from", "actor", "after")
ACTORS = ("", "user")
USER = "user"
SETTABLE_ITEM_FIELDS = ("actor", "after")
RECONCILE_AUTHOR = "reconcile"
BLOCKER_NONE = "nothing; the gates are clear"
BLOCKER_CONFLICT = ("a conflict with the base to be resolved; nothing further will"
                    " be checked on this head until it is")
BLOCKER_BEHIND = ("the base to be merged in; the forge refuses the merge while the"
                  " branch is behind it")
BLOCKER_MERGEABILITY = ("the forge to finish computing mergeability; it cannot yet"
                        " say whether this conflicts")
STAGE_FIELDS = ("id", "label", "branch", "change_request", "after", "slug", "path")
RUN_FIELDS = ("title", "repo", "branch", "ticket", "plan_page", "queue_page",
              "change_request", "url", "hash")

BLOCK_ID = "checklist"
BLOCK_OPEN = '<script type="application/json" id="%s">' % BLOCK_ID
BLOCK_CLOSE = "</script>"

PUBLISH_SCRIPT = os.environ.get(
    "PUBLISH_ARTIFACT",
    os.path.join(os.path.expanduser("~"), ".claude", "scripts", "publish-artifact.sh"),
)
ABSENT = 3
EXPIRES = "30d"
OPENER = os.environ.get("RUN_CHECKLIST_OPENER")
OPEN_TIMEOUT = 15

SESSIONS = os.path.join(os.path.expanduser("~"), ".claude", "notify-state", "sessions")
SESSION_KEYS = ("CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID")

PROJECTS = os.environ.get(
    "CLAUDE_PROJECTS",
    os.path.join(os.path.expanduser("~"), ".claude", "projects"),
)
WORKFLOW_HANDLE = re.compile(r"\bworkflow\s+(wf_[A-Za-z0-9][A-Za-z0-9-]*)",
                             re.IGNORECASE)

STATE_LABEL = {
    "pending": "pending",
    "in-flight": "in flight",
    "done": "done",
    "skipped": "skipped",
}


def item(ident, obligation, skill="", target="", waiting_on="", state="pending", note="",
         link="", stage="", blocker_from="", actor="", after=""):
    return {
        "id": ident,
        "obligation": obligation,
        "skill": skill,
        "target": target,
        "waiting_on": waiting_on,
        "state": state,
        "note": note,
        "link": link,
        "stage": stage,
        "blocker_from": blocker_from,
        "actor": actor,
        "after": after,
    }


def stage(ident, label, branch="", change_request="", after="", slug="", path=""):
    return {
        "id": ident,
        "label": label,
        "branch": branch,
        "change_request": change_request,
        "after": after,
        "slug": slug,
        "path": path,
    }


def base_id(ident):
    return ident.split("@", 1)[0]


def id_suffix(ident):
    head, sep, tail = ident.partition("@")
    return sep + tail if sep else ""


def after_ids(entry):
    return [part.strip() for part in (entry.get("after") or "").split(",")
            if part.strip()]


def request_items(options, branch, suffix, belongs_to):
    request = "the %s" % (options.request_name or "change request")

    def member(ident, obligation, skill="", target=""):
        return item(ident + suffix, obligation, skill, target, stage=belongs_to)

    items = [
        member("implement", "Implement the change", "", branch),
        member("commit", "Commit with a generated message", "commit-msg", branch),
        member("describe", "Write the change description", "changes-description", branch),
        member("open", "Push and open %s" % request, "autopilot", branch),
        member("link", "Send the user %s's link" % request, "ping", "the user"),
        member("pipeline", "Drive the pipeline green", "autopilot", request),
    ]
    if options.review and not belongs_to:
        items.append(member("review", "Review the diff with the swarm",
                            "review-code", branch))
    items.append(member("threads", "Clear every review thread", "fix-feedback", request))
    if options.claim and options.merge:
        items.append(member("claim", "Take the repository's merge claim",
                            "autopilot", request))
    items.append(member("basecheck",
                        "Account for every change that landed on the base since this "
                        "branch was cut", "autopilot", branch))
    if options.iac and options.merge:
        items.append(member("apply", "Apply the infrastructure plan before the merge",
                            "autopilot", request))
    if options.diagram:
        items.append(member("diagram", "Attach the call-flow diagram",
                            "changes-diagram", request))
    items.append(member("ledger", "Publish the decision record in the description",
                        "autopilot", request))
    if options.merge:
        items.append(member("merge", "Merge %s" % request, "autopilot", request))
    elif options.iac:
        items.append(member("ready",
                            "Hand over %s with its plan unapplied and unmerged"
                            % request, "autopilot", request))
    else:
        items.append(member("ready", "Hand over a ready %s without merging" % request,
                            "autopilot", request))
    return items


def stack_labels(options):
    return [part.strip() for part in (options.stack or "").split("|") if part.strip()]


def slug(text):
    words = [word for word in re.split(r"[^a-z0-9]+", text.lower()) if word]
    return "-".join(words[:5])


def member_branch(branch, index, label):
    tail = slug(label)
    return "%s/%02d%s" % (branch.rstrip("/"), index, "-" + tail if tail else "")


def template(options):
    branch = options.branch or "<branch>"
    labels = stack_labels(options)
    if labels and options.branch_mode == "default":
        raise ValueError("--stack needs a change request per member, "
                         "which --branch-mode default never opens")

    items = [
        item("arm", "Arm the session's notifications", "ping", "this session"),
        item("plan", "Get the plan approved by the user", "AskUserQuestion",
             options.ticket or "the problem statement"),
    ]
    stages = []

    if options.branch_mode == "default":
        items.append(item("implement", "Implement the change", "", branch))
        items.append(item("commit", "Commit with a generated message",
                          "commit-msg", branch))
        items.append(item("describe", "Write the change description",
                          "changes-description", branch))
        if options.diagram:
            items.append(item("diagram", "Draw and publish the call-flow diagram",
                              "changes-diagram", branch))
        if options.review:
            items.append(item("review", "Review the diff with the swarm",
                              "review-code", branch))
        items.append(item("push", "Push the default branch", "autopilot", branch))
        items.append(item("verify", "Verify the change reached production", "autopilot",
                          "the deploy target"))
    elif not labels:
        items.extend(request_items(options, branch, "", ""))
        items.append(item("verify", "Verify the change reached production", "autopilot",
                          "the deploy target"))
    else:
        if options.review:
            items.append(item("review", "Review every branch in the stack with the swarm",
                              "review-code", "the whole stack"))
        for index, label in enumerate(labels, start=1):
            ident = "%d" % index
            here = member_branch(branch, index, label)
            stages.append(stage(ident, label, here, "",
                                "%d" % (index - 1) if index > 1 else ""))
            items.extend(request_items(options, here, "@" + ident, ident))
            if options.merge and index > 1:
                for entry in items:
                    if entry["id"] == "merge@" + ident:
                        entry["after"] = "merge@%d" % (index - 1)
            items.append(item("verify@" + ident, "Verify the change reached production",
                              "autopilot", "the deploy target", stage=ident))

    items.append(item("close", "Report what happened and send the closing ping",
                      "ping", "the user"))

    return {
        "run": {
            "title": options.title or (options.ticket or "Fix run"),
            "repo": options.repo or "",
            "branch": options.branch or "",
            "ticket": options.ticket or "",
            "plan_page": "",
            "change_request": "",
            "url": "",
            "hash": "",
        },
        "stages": stages,
        "items": items,
    }


def canonical(document, path):
    if not isinstance(document, dict):
        raise ValueError("%s is not a JSON object" % path)

    run_raw = document.get("run", {})
    if not isinstance(run_raw, dict):
        raise ValueError("%s: run is not an object" % path)
    run = {}
    for field in RUN_FIELDS:
        value = run_raw.get(field, "")
        if value is None:
            value = ""
        if not isinstance(value, str):
            raise ValueError("%s: run.%s is not a string" % (path, field))
        run[field] = value

    stages_raw = document.get("stages", [])
    if stages_raw is None:
        stages_raw = []
    if not isinstance(stages_raw, list):
        raise ValueError("%s: stages is not a list" % path)

    stages = []
    declared = []
    for index, entry in enumerate(stages_raw):
        where = "%s: stage %d" % (path, index + 1)
        if not isinstance(entry, dict):
            raise ValueError("%s is not an object" % where)
        clean = {}
        for field in STAGE_FIELDS:
            value = entry.get(field, "")
            if value is None:
                value = ""
            if not isinstance(value, str):
                raise ValueError("%s: %s is not a string" % (where, field))
            clean[field] = value.strip()
        if not clean["id"]:
            raise ValueError("%s has no id" % where)
        if clean["id"] in declared:
            raise ValueError("%s repeats the id %s" % (where, clean["id"]))
        if not clean["label"]:
            raise ValueError("%s (%s) has no label" % (where, clean["id"]))
        if clean["after"] and clean["after"] not in declared:
            raise ValueError("%s (%s) comes after %s, which is not an earlier stage"
                             % (where, clean["id"], clean["after"]))
        declared.append(clean["id"])
        stages.append(clean)

    items_raw = document.get("items")
    if not isinstance(items_raw, list) or not items_raw:
        raise ValueError("%s: items is missing or empty" % path)

    items = []
    seen = set()
    for index, entry in enumerate(items_raw):
        where = "%s: item %d" % (path, index + 1)
        if not isinstance(entry, dict):
            raise ValueError("%s is not an object" % where)
        clean = {}
        for field in ITEM_FIELDS:
            value = entry.get(field, "")
            if value is None:
                value = ""
            if not isinstance(value, str):
                raise ValueError("%s: %s is not a string" % (where, field))
            clean[field] = value.strip()

        if not clean["id"]:
            raise ValueError("%s has no id" % where)
        if clean["id"] in seen:
            raise ValueError("%s repeats the id %s" % (where, clean["id"]))
        seen.add(clean["id"])
        if not clean["obligation"]:
            raise ValueError("%s (%s) has no obligation" % (where, clean["id"]))
        if clean["state"] not in STATES:
            raise ValueError("%s (%s) has state %r, not one of %s"
                             % (where, clean["id"], clean["state"], ", ".join(STATES)))
        if clean["state"] == "skipped" and not clean["note"]:
            raise ValueError("%s (%s) is skipped with no reason" % (where, clean["id"]))
        if clean["state"] == "in-flight" and not clean["waiting_on"]:
            raise ValueError("%s (%s) is in flight and waiting on nothing"
                             % (where, clean["id"]))
        if clean["stage"] and clean["stage"] not in declared:
            raise ValueError("%s (%s) belongs to stage %s, which is not declared"
                             % (where, clean["id"], clean["stage"]))
        if clean["actor"] not in ACTORS:
            raise ValueError("%s (%s) has actor %r, not empty (the agent) or %s"
                             % (where, clean["id"], clean["actor"], USER))
        waits = after_ids(clean)
        for earlier in waits:
            if earlier == clean["id"] or earlier not in seen:
                raise ValueError("%s (%s) comes after %s, which is not an earlier item"
                                 % (where, clean["id"], earlier))
        clean["after"] = ",".join(waits)
        items.append(clean)

    return {"run": run, "stages": stages, "items": items}


def finished_workflow(waiting_on):
    handles = WORKFLOW_HANDLE.findall(waiting_on or "")
    if not handles:
        return ""
    for handle in handles:
        if not next(glob.iglob(os.path.join(PROJECTS, "*", "*", "workflows",
                                            handle + ".json")), None):
            return ""
    return ", ".join(handles)


def dead_items(items):
    found = []
    for entry in items:
        if entry["state"] != "in-flight":
            continue
        handle = finished_workflow(entry["waiting_on"])
        if handle:
            found.append((entry, handle))
    return found


def finished_clause(dead):
    return "; ".join("%s says it is waiting on %s, which has finished"
                     % (entry["obligation"], handle) for entry, handle in dead)


def standing(items):
    outstanding = [entry for entry in items if entry["state"] in OPEN_STATES]
    if not outstanding:
        return "complete", "Every item is done or skipped.", []
    dead = dead_items(items)
    gone = {id(entry) for entry, _ in dead}
    live = [entry for entry in items
            if entry["state"] == "in-flight" and id(entry) not in gone]
    if live:
        sentence = "Waiting on %s." % "; ".join(
            "%s — %s" % (entry["obligation"], entry["waiting_on"]) for entry in live
        )
        if dead:
            sentence += " Stale: %s." % finished_clause(dead)
        return "armed", sentence, live
    plural = "" if len(outstanding) == 1 else "s"
    if dead:
        return ("stalled",
                "%d item%s outstanding and nothing is in flight: %s."
                % (len(outstanding), plural, finished_clause(dead)),
                [])
    return ("stalled",
            "%d item%s outstanding and nothing is in flight."
            % (len(outstanding), plural),
            [])


def session_id():
    for key in SESSION_KEYS:
        value = os.environ.get(key)
        if value:
            return value
    return ""


def session_state_path(ident):
    safe = re.sub(r"[^A-Za-z0-9_-]", "-", ident or "unknown")[:80]
    return os.path.join(SESSIONS, safe + ".json")


def page_key(run):
    for field in ("hash", "url", "branch"):
        value = str(run.get(field) or "").strip()
        if value:
            return value
    return "unpublished"


def tracked_pages(marker):
    if not isinstance(marker, dict):
        return {}
    if isinstance(marker.get("open"), list):
        return {page_key(marker): dict(marker)}
    return {str(key): dict(value) for key, value in marker.items()
            if isinstance(value, dict)}


def unpublished_twin(page, branch):
    return (not str(page.get("hash") or "").strip()
            and not str(page.get("url") or "").strip()
            and str(page.get("branch") or "") == branch)


def mark_outstanding(document):
    ident = session_id()
    if not ident:
        return False
    items = document["items"]
    verdict, _, in_flight = standing(items)
    path = session_state_path(ident)
    state = {}
    if os.path.exists(path):
        try:
            with open(path) as handle:
                state = json.load(handle)
        except (OSError, ValueError):
            state = {}
    if not isinstance(state, dict):
        state = {}

    run = document["run"]
    branch = run.get("branch", "")
    pages = tracked_pages(state.get("checklist_pending"))
    key = page_key(run)
    for other in [name for name in pages if name != key]:
        if unpublished_twin(pages[other], branch):
            pages.pop(other)

    if verdict == "complete":
        pages.pop(key, None)
    else:
        branches = []
        for name in ([branch]
                     + [entry.get("branch", "") for entry in document["stages"]]):
            if name and name not in branches:
                branches.append(name)
        open_ids = [entry["id"] for entry in items
                    if entry["state"] in OPEN_STATES]
        flight_on = dict((entry["id"], entry["waiting_on"]) for entry in items
                         if entry["state"] == "in-flight")
        before = pages.get(key) or {}
        settled = (before.get("open") == open_ids
                   and before.get("in_flight_on") == flight_on
                   and before.get("verdict") == verdict)
        stops = before.get("stops") if settled else 0
        pages[key] = {
            "url": run.get("url", ""),
            "hash": run.get("hash", ""),
            "branch": branch,
            "branches": branches,
            "at": time.time(),
            "stops": stops if isinstance(stops, int) else 0,
            "verdict": verdict,
            "open": open_ids,
            "in_flight": [entry["id"] for entry in in_flight],
            "in_flight_on": flight_on,
            "next": (next_up(items) or {}).get("id", ""),
            "yours": [entry["id"] for entry in yours(items)],
        }
        if settled and before.get("held") is not None:
            pages[key]["held"] = before["held"]

    if pages:
        state["checklist_pending"] = pages
    else:
        state.pop("checklist_pending", None)
        state.pop("checklist_forked", None)
    try:
        os.makedirs(SESSIONS, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as handle:
            json.dump(state, handle, indent=2, sort_keys=True)
        os.replace(tmp, path)
    except OSError:
        return False
    return True


def dump(document):
    text = json.dumps(document, indent=2, sort_keys=True)
    return text.replace("<", "\\u003c")


def read_document(path):
    if path == "-":
        raw = sys.stdin.read()
        label = "stdin"
    else:
        with open(path, encoding="utf-8") as handle:
            raw = handle.read()
        label = path
    try:
        parsed = json.loads(raw)
    except ValueError as error:
        raise ValueError("%s is not valid JSON: %s" % (label, error))
    return canonical(parsed, label)


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "run-checklist"})
    with urllib.request.urlopen(request, timeout=20) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, "replace")


def source(location):
    if not re.match(r"^https?://", location):
        with open(location, encoding="utf-8") as handle:
            return handle.read(), location
    body = fetch(location)
    if BLOCK_OPEN in body:
        return body, location
    framed = re.search(r'<iframe[^>]*\bsrc="(https?://[^"]+)"', body)
    if not framed:
        return body, location
    inner = framed.group(1)
    return fetch(inner), inner


def extract(location):
    page, page_path = source(location)
    found = page.count(BLOCK_OPEN)
    if found < 1:
        raise ValueError("%s carries no %s block" % (page_path, BLOCK_ID))
    if found > 1:
        raise ValueError(
            "%s carries %d %s blocks; refusing to guess which is the run's own"
            % (page_path, found, BLOCK_ID))
    start = page.find(BLOCK_OPEN) + len(BLOCK_OPEN)
    end = page.find(BLOCK_CLOSE, start)
    if end < 0:
        raise ValueError("%s has an unterminated %s block" % (page_path, BLOCK_ID))
    try:
        parsed = json.loads(page[start:end])
    except ValueError as error:
        raise ValueError("%s: the %s block is not valid JSON: %s"
                         % (page_path, BLOCK_ID, error))
    return canonical(parsed, page_path)


def escape(text):
    return html.escape(text, quote=True)


def link_fact(url, label=""):
    if re.match(r"^https?://", url):
        return '<a href="%s">%s</a>' % (escape(url), escape(label or url))
    return "%s %s" % (escape(label), escape(url)) if label else escape(url)


DERIVED_LINK = {
    "plan": "plan_page",
    "implement": "plan_page",
    "claim": "queue_page",
    "open": "change_request",
    "link": "change_request",
    "pipeline": "change_request",
    "threads": "change_request",
    "apply": "change_request",
    "diagram": "change_request",
    "merge": "change_request",
    "ready": "change_request",
    "ledger": "change_request",
}

REQUEST_NUMBER = re.compile(
    r"/([^/]+/[^/]+)/(?:-/)?(?:pull|pulls|merge_requests|pull-requests)/(\d+)")


def item_link(entry, run, stages=None):
    target = entry.get("link")
    if not target:
        field = DERIVED_LINK.get(base_id(entry["id"]), "")
        owner = (stages or {}).get(entry.get("stage") or "")
        if field == "change_request" and owner:
            target = owner.get("change_request", "")
        elif field:
            target = run.get(field, "")
    return target if re.match(r"^https?://", target or "") else ""


def request_fact(url):
    if not re.match(r"^https?://", url):
        return escape(url)
    found = REQUEST_NUMBER.search(url)
    label = "%s#%s" % (found.group(1), found.group(2)) if found else url
    return '<a href="%s">%s</a>' % (escape(url), escape(label))


def stage_row(owner, by_stage):
    facts = []
    if owner.get("slug"):
        facts.append("repo %s" % escape(owner["slug"]))
    if owner["branch"]:
        facts.append("branch <code>%s</code>" % escape(owner["branch"]))
    if owner["change_request"]:
        facts.append(request_fact(owner["change_request"]))
    if owner["after"]:
        earlier = by_stage.get(owner["after"])
        facts.append("after %s" % escape(earlier["label"] if earlier
                                         else owner["after"]))
    else:
        facts.append("first to merge")
    return ('<tr class="stagerow"><td class="stagecell" colspan="6">'
            '<span class="slabel">%s</span>'
            '<span class="smeta">%s</span></td></tr>'
            % (escape(owner["label"]), " · ".join(facts)))


def next_html(items):
    if not any(entry["state"] in OPEN_STATES for entry in items):
        return ""
    upcoming = next_up(items)
    parts = ["Next for the agent: %s" % (escape(upcoming["obligation"]) if upcoming
                                         else "nothing is ready")]
    owed = yours(items)
    if owed:
        parts.append("Waiting on you: %s" % escape("; ".join(
            entry["obligation"] for entry in owed)))
    return '<p class="next">%s</p>' % " · ".join(parts)


def render(document, stamp=None):
    run = document["run"]
    items = document["items"]
    verdict, sentence, _ = standing(items)
    if stamp is None:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S %Z")

    counts = {state: 0 for state in STATES}
    for entry in items:
        counts[entry["state"]] += 1
    tally = " · ".join("%d %s" % (counts[state], STATE_LABEL[state])
                       for state in STATES if counts[state])

    facts = []
    if run["repo"]:
        facts.append("repo %s" % escape(run["repo"]))
    if run["branch"]:
        facts.append("branch <code>%s</code>" % escape(run["branch"]))
    if run["ticket"]:
        facts.append("ticket %s" % escape(run["ticket"]))
    if run["plan_page"]:
        facts.append(link_fact(run["plan_page"], "plan"))
    if run["change_request"]:
        facts.append(request_fact(run["change_request"]))

    by_stage = {entry["id"]: entry for entry in document.get("stages", [])}
    if by_stage:
        facts.append("%d in the stack" % len(by_stage))

    by_id = {entry["id"]: entry for entry in items}
    rows = []
    standing_stage = None
    for index, entry in enumerate(items, start=1):
        if entry.get("stage", "") != standing_stage:
            standing_stage = entry.get("stage", "")
            owner = by_stage.get(standing_stage)
            if owner:
                rows.append(stage_row(owner, by_stage))
        waiting = escape(entry["waiting_on"])
        blockers = [by_id[ident] for ident in after_ids(entry)
                    if ident in by_id and by_id[ident]["state"] in OPEN_STATES]
        if not waiting and entry["state"] == "pending" and blockers:
            waiting = "after %s" % escape("; ".join(other["obligation"]
                                                    for other in blockers))
        if not waiting:
            waiting = "<em>nothing</em>" if entry["state"] in OPEN_STATES else "—"
        if entry.get("actor") == USER:
            doer = "<strong>you</strong>"
        elif entry["skill"]:
            doer = "<code>%s</code>" % escape(entry["skill"])
        else:
            doer = "—"
        detail = escape(entry["note"]) if entry["note"] else ""
        obligation = escape(entry["obligation"])
        destination = item_link(entry, run, by_stage)
        if destination:
            obligation = '<a href="%s">%s</a>' % (escape(destination), obligation)
        rows.append(
            "<tr class=\"s-%s\">"
            "<td class=\"n\">%d</td>"
            "<td data-label=\"State\"><span class=\"badge\">%s</span></td>"
            "<td class=\"ob\" data-label=\"Obligation\">%s%s</td>"
            "<td data-label=\"Skill\">%s</td>"
            "<td data-label=\"Applies to\">%s</td>"
            "<td class=\"wait\" data-label=\"Waiting on\">%s</td>"
            "</tr>" % (
                entry["state"],
                index,
                escape(STATE_LABEL[entry["state"]]),
                obligation,
                ('<span class="note">%s</span>' % detail) if detail else "",
                doer,
                escape(entry["target"]) if entry["target"] else "—",
                waiting,
            )
        )

    return PAGE % {
        "title": escape(run["title"] or "Run checklist"),
        "facts": " · ".join(facts) if facts else "no run identity recorded",
        "verdict": verdict,
        "verdict_label": {"armed": "Armed",
                          "stalled": "Nothing armed",
                          "complete": "Complete"}[verdict],
        "sentence": escape(sentence),
        "next": next_html(items),
        "tally": escape(tally),
        "stamp": escape(stamp),
        "at": "%d" % time.time(),
        "icon": ICON,
        "rows": "\n".join(rows),
        "json": dump(document),
    }


ICON = (
    "data:image/svg+xml,"
    "%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20viewBox%3D%220%200%2064"
    "%2064%22%3E%3Crect%20width%3D%2264%22%20height%3D%2264%22%20rx%3D%2214%22%20fill%3D%22"
    "%230b0e11%22%2F%3E%3Cg%20transform%3D%22translate(32%2032)%20scale(0.86)%20"
    "translate(-32%20-32)%22%3E%3Cpath%20d%3D%22M13%2022l5%205%209-10M13%2042l5%205%209-10"
    "%22%20fill%3D%22none%22%20stroke%3D%22%235ef2a0%22%20stroke-width%3D%224.5%22%20"
    "stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%2F%3E%3Cpath%20d%3D%22M35"
    "%2022h17M35%2042h17%22%20stroke%3D%22%232f8f5f%22%20stroke-width%3D%224.5%22%20"
    "stroke-linecap%3D%22round%22%2F%3E%3C%2Fg%3E%3C%2Fsvg%3E"
)


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#0b0e11">
<link rel="icon" type="image/svg+xml" href="%(icon)s">
<title>%(title)s</title>
<style>
  :root {
    color-scheme: light dark;
    --bg: #fbfaf8; --fg: #1b1a18; --muted: #605c56; --rule: #ddd8d0; --card: #fff;
    --accent: #7a4e22; --ok: #2f6b3a; --flight: #8a5a12; --skip: #6a6a6a;
    --alarm-bg: #fdecec; --alarm-br: #d98a8a; --alarm-fg: #8c2222;
    --armed-bg: #eef5ee; --armed-br: #9dc0a3;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #17161a; --fg: #eceaf0; --muted: #a39fab; --rule: #343040; --card: #201e26;
      --accent: #d9a86b; --ok: #7fc08c; --flight: #e0b060; --skip: #8d8a95;
      --alarm-bg: #33191b; --alarm-br: #7d3236; --alarm-fg: #f0a8a8;
      --armed-bg: #1c2a1e; --armed-br: #3f6245;
    }
  }
  * { box-sizing: border-box; }
  body {
    margin: 0; background: var(--bg); color: var(--fg);
    padding: 0 16px calc(84px + env(safe-area-inset-bottom, 0px));
    font: 15px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, Helvetica, Arial, sans-serif;
  }
  main { max-width: 940px; margin: 0 auto; }
  header { padding: 32px 0 14px; }
  .kicker { font-size: 12.5px; letter-spacing: .09em; text-transform: uppercase;
            color: var(--accent); font-weight: 650; }
  h1 { font-size: 24px; line-height: 1.26; margin: 8px 0 8px; font-weight: 650; }
  .facts { color: var(--muted); font-size: 14px; margin: 0; }
  .facts code { font-size: 13px; }
  code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px;
         background: var(--card); border: 1px solid var(--rule); border-radius: 4px; padding: 1px 4px; }
  .state { border-radius: 8px; border: 1px solid var(--rule); background: var(--card);
           padding: 13px 16px; margin: 18px 0 8px; }
  .state .head { font-weight: 680; font-size: 15.5px; }
  .state p { margin: 4px 0 0; font-size: 14px; }
  .state p.next { font-weight: 600; }
  .state.stalled { background: var(--alarm-bg); border-color: var(--alarm-br); }
  .state.stalled .head { color: var(--alarm-fg); }
  .state.armed { background: var(--armed-bg); border-color: var(--armed-br); }
  .meta { color: var(--muted); font-size: 13px; margin: 0 0 20px; }
  .wrap { overflow-x: auto; }
  table { width: 100%%; border-collapse: collapse; font-size: 14px; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--rule);
           vertical-align: top; }
  th { font-size: 12px; text-transform: uppercase; letter-spacing: .06em;
       color: var(--muted); font-weight: 650; }
  td.n { color: var(--muted); font-variant-numeric: tabular-nums; width: 2.2em; }
  td.ob { font-weight: 560; }
  .note { display: block; font-weight: 400; color: var(--muted); font-size: 13px; }
  .badge { display: inline-block; font-size: 11.5px; text-transform: uppercase;
           letter-spacing: .05em; font-weight: 650; padding: 2px 7px; border-radius: 999px;
           border: 1px solid currentColor; white-space: nowrap; }
  tr.s-done .badge { color: var(--ok); }
  @media (max-width: 760px) {
    .wrap { overflow-x: visible; }
    table, tbody, tr, td { display: block; width: 100%%; }
    thead { position: absolute; width: 1px; height: 1px; overflow: hidden; clip: rect(0 0 0 0); }
    tr { border: 1px solid var(--rule); border-radius: 10px; padding: 10px 12px 4px;
         margin: 0 0 12px; position: relative; }
    td { border: 0; padding: 3px 0 7px 0; overflow-wrap: anywhere; }
    td::before { content: attr(data-label); display: block; font-size: 11px;
                 text-transform: uppercase; letter-spacing: .06em; color: var(--muted);
                 font-weight: 650; margin: 0 0 2px; }
    td.n { position: absolute; top: 10px; right: 12px; width: auto; padding: 0;
           font-size: 12px; }
    td.n::before { content: none; }
    td[data-label="State"]::before { content: none; }
    td.wait { border-top: 1px solid var(--rule); padding-top: 7px; }
    tr.stagerow { border: 0; border-radius: 0; padding: 0; margin: 18px 0 10px; }
    td.stagecell { border-bottom: 0; padding: 0; }
    td.stagecell::before { content: none; }
  }
  tr.s-in-flight .badge { color: var(--flight); }
  tr.s-skipped .badge { color: var(--skip); }
  tr.s-pending .badge { color: var(--muted); }
  tr.s-done td.ob, tr.s-skipped td.ob { color: var(--muted); font-weight: 400; }
  footer { margin-top: 32px; color: var(--muted); font-size: 13px; }
  td.stagecell { border-bottom: 1px solid var(--rule); padding: 20px 10px 7px; }
  tr.stagerow:first-child td.stagecell { padding-top: 6px; }
  .slabel { display: block; font-weight: 680; font-size: 15px; }
  .smeta { display: block; color: var(--muted); font-size: 13px; margin-top: 2px; }
  a { color: inherit; text-decoration-color: var(--accent); text-underline-offset: 2px; }
  td.ob a { text-decoration-thickness: 1px; }
  .dock { position: fixed; z-index: 30; display: flex; align-items: center; gap: 8px;
          right: calc(14px + env(safe-area-inset-right, 0px));
          bottom: calc(14px + env(safe-area-inset-bottom, 0px)); }
  .dock .ago { background: var(--card); border: 1px solid var(--rule); border-radius: 999px;
               color: var(--muted); font-size: 12.5px; padding: 6px 11px; white-space: nowrap;
               box-shadow: 0 1px 3px rgba(0, 0, 0, .14); }
  .dock .ago:empty { display: none; }
  .dock button { min-width: 44px; min-height: 44px; border-radius: 999px; cursor: pointer;
                 background: var(--card); color: var(--fg); border: 1px solid var(--rule);
                 font: 600 14px/1 inherit; padding: 0 16px;
                 box-shadow: 0 2px 8px rgba(0, 0, 0, .18); }
  .dock button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .dock button[aria-busy="true"] { color: var(--muted); }
  @media (prefers-reduced-motion: no-preference) {
    .dock button { transition: transform .12s ease; }
    .dock button:active { transform: scale(.96); }
  }
  @media print { .dock { display: none; } }
</style>
</head>
<body>
<main>
<header>
  <div class="kicker">Run checklist</div>
  <h1>%(title)s</h1>
  <p class="facts">%(facts)s</p>
</header>

<div class="state %(verdict)s">
  <div class="head">%(verdict_label)s</div>
  <p>%(sentence)s</p>
  %(next)s
</div>
<p class="meta" id="stamp" data-at="%(at)s">%(tally)s · updated %(stamp)s</p>

<div class="wrap">
<table>
  <thead><tr><th></th><th>State</th><th>Obligation</th><th>Skill</th><th>Applies to</th><th>Waiting on</th></tr></thead>
  <tbody>
%(rows)s
  </tbody>
</table>
</div>

<footer>The run rewrites this page in place at every step boundary. Refresh keeps your place on the page.</footer>
</main>

<div class="dock">
  <span class="ago" id="ago" aria-live="polite"></span>
  <button type="button" id="refresh">Refresh</button>
</div>

<script type="application/json" id="checklist">
%(json)s
</script>
<script>
(function () {
  var main = document.querySelector("main");
  var button = document.getElementById("refresh");
  var ago = document.getElementById("ago");
  if (!main || !button || !ago) { return; }

  function since() {
    var stamp = document.getElementById("stamp");
    var at = stamp ? parseFloat(stamp.getAttribute("data-at")) : NaN;
    if (!isFinite(at)) { return ""; }
    var seconds = Math.max(0, Date.now() / 1000 - at);
    if (seconds < 50) { return "just now"; }
    var minutes = Math.round(seconds / 60);
    if (minutes < 60) { return minutes + "m ago"; }
    var hours = Math.round(minutes / 60);
    if (hours < 36) { return hours + "h ago"; }
    return Math.round(hours / 24) + "d ago";
  }

  function paint() { ago.textContent = since(); }

  function swap(text) {
    var parsed = new DOMParser().parseFromString(text, "text/html");
    var fresh = parsed.querySelector("main");
    if (!fresh) { throw new Error("the reply carried no checklist"); }
    var block = parsed.getElementById("checklist");
    var here = document.getElementById("checklist");
    main.innerHTML = fresh.innerHTML;
    if (block && here) { here.textContent = block.textContent; }
    if (parsed.title) { document.title = parsed.title; }
  }

  var busy = false;
  function refresh() {
    if (busy) { return; }
    busy = true;
    button.setAttribute("aria-busy", "true");
    ago.textContent = "checking";
    fetch(location.href, { cache: "no-store", credentials: "same-origin" })
      .then(function (reply) {
        if (!reply.ok) { throw new Error("the store answered " + reply.status); }
        return reply.text();
      })
      .then(function (text) {
        swap(text);
        busy = false;
        button.removeAttribute("aria-busy");
        paint();
      })
      .catch(function () {
        location.reload();
      });
  }

  button.addEventListener("click", refresh);
  paint();
  setInterval(paint, 20000);
})();
</script>
</body>
</html>
"""


def write(path, text):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def seedable_ids():
    known = set()
    for mode in ("new", "default"):
        everything = argparse.Namespace(
            title="", repo="", branch="", ticket="", request_name="", branch_mode=mode,
            stack="", review=True, diagram=True, merge=True, iac=True, claim=True)
        known.update(base_id(entry["id"]) for entry in template(everything)["items"])
    return known


def carry(fresh, old):
    for field in RUN_FIELDS:
        if not fresh["run"][field]:
            fresh["run"][field] = old["run"][field]

    stages = {entry["id"]: entry for entry in fresh["stages"]}
    missing = [entry["id"] for entry in old["stages"] if entry["id"] not in stages]
    if missing:
        raise ValueError("the carried page declares stage %s and this template does "
                         "not, so every item in it would be dropped; pass --stack with "
                         "the same members" % ", ".join(missing))
    for entry in old["stages"]:
        for field in STAGE_FIELDS:
            if entry[field]:
                stages[entry["id"]][field] = entry[field]

    seeded = seedable_ids()
    items = fresh["items"]
    by_id = {entry["id"]: entry for entry in items}
    pending = []
    for entry in old["items"]:
        if entry["id"] in by_id:
            target = by_id[entry["id"]]
            for field in ("state", "note", "waiting_on", "blocker_from"):
                target[field] = entry[field]
            for field in ("link", "actor", "after"):
                if entry[field]:
                    target[field] = entry[field]
            at = items.index(target)
            items[at:at] = pending
            pending = []
        elif base_id(entry["id"]) not in seeded:
            pending.append(dict(entry))
        elif entry["state"] != "pending":
            print("carry: dropped %s, which was %s, because this template does not "
                  "seed it" % (entry["id"], entry["state"]), file=sys.stderr)
    at = next((index for index, entry in enumerate(items) if entry["id"] == "close"),
              len(items))
    items[at:at] = pending

    position = {entry["id"]: index for index, entry in enumerate(items)}
    for entry in items:
        kept = [ident for ident in after_ids(entry)
                if ident in position and position[ident] < position[entry["id"]]]
        for dropped in [ident for ident in after_ids(entry) if ident not in kept]:
            print("carry: %s no longer waits on %s, which this template does not "
                  "seed before it" % (entry["id"], dropped), file=sys.stderr)
        entry["after"] = ",".join(kept)
    return fresh


def cmd_template(args):
    document = template(args)
    if args.carry:
        document = carry(canonical(document, "template"), read_document(args.carry))
    sys.stdout.write(dump(canonical(document, "template")) + "\n")
    return 0


def cmd_render(args):
    document = read_document(args.items)
    write(args.out, render(document, stamp=args.stamp))
    print(args.out)
    return 0


def cmd_items(args):
    sys.stdout.write(dump(extract(args.page)) + "\n")
    return 0


def send(document, page, update, stamp):
    run = document["run"]
    write(page, render(document, stamp=stamp))
    command = [PUBLISH_SCRIPT, page, "--purpose", "tasks", "--expires", EXPIRES,
               "--title", run["title"] or "Run checklist",
               "--description", "run checklist"]
    if update:
        command += ["--update", update]

    try:
        finished = subprocess.run(command, capture_output=True, text=True)
    except OSError as error:
        print("cannot run %s: %s" % (PUBLISH_SCRIPT, error), file=sys.stderr)
        return ABSENT, ""

    if finished.stderr:
        sys.stderr.write(finished.stderr)
    if finished.returncode != 0:
        sys.stdout.write(finished.stdout)
        return finished.returncode, ""

    url = ""
    for line in finished.stdout.splitlines():
        candidate = line.strip()
        if re.match(r"^https?://\S+$", candidate):
            url = candidate
    if not url:
        sys.stdout.write(finished.stdout)
        print("the publisher printed no url", file=sys.stderr)
        return 1, ""
    return 0, url


def opener():
    if OPENER is not None:
        return shlex.split(OPENER)
    if sys.platform == "darwin":
        return ["open"]
    browser = shlex.split(os.environ.get("BROWSER", "").split(os.pathsep)[0])
    if browser:
        return browser
    if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"):
        return ["xdg-open"]
    return []


def open_in_browser(url):
    try:
        command = opener()
    except ValueError as error:
        print("could not read the browser command: %s; the page is %s" % (error, url),
              file=sys.stderr)
        return
    if not command:
        print("no browser to open on this machine; the page is %s" % url, file=sys.stderr)
        return
    try:
        finished = subprocess.run(command + [url], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                  text=True, timeout=OPEN_TIMEOUT)
    except (OSError, subprocess.SubprocessError) as error:
        print("could not open %s with %s: %s" % (url, command[0], error), file=sys.stderr)
        return
    if finished.returncode != 0:
        print("could not open %s with %s: exit %d %s" % (
            url, command[0], finished.returncode, finished.stderr.strip()), file=sys.stderr)
        return
    print("opened %s in the browser" % url, file=sys.stderr)


def publish(document, items_path, update, out, stamp):
    run = document["run"]
    minted = not (run["url"] or update)
    page = out or os.path.join(
        os.environ.get("TMPDIR", "/tmp"), "run-checklist-%d.html" % os.getpid())

    status, url = send(document, page, update or run["hash"], stamp)
    if status != 0:
        print("page=%s" % page)
        return status

    digest = url.rstrip("/").rsplit("/", 1)[-1]
    if run["url"] != url or run["hash"] != digest:
        run["url"] = url
        run["hash"] = digest
        if items_path and items_path != "-":
            write(items_path, dump(document) + "\n")
            print("recorded the page identity in %s" % items_path)
        status, url = send(document, page, digest, stamp)
        if status != 0:
            print("published, but the page does not carry its own identity: "
                  "url=%s hash=%s page=%s" % (run["url"], digest, page), file=sys.stderr)
            return status

    if minted:
        open_in_browser(run["url"])
    print("url=%s" % run["url"])
    print("hash=%s" % run["hash"])
    print("page=%s" % page)
    return 0


def cmd_open(args):
    open_in_browser(args.url)
    return 0


def cmd_publish(args):
    document = read_document(args.items)
    status = publish(document, args.items, args.update, args.out, args.stamp)
    mark_outstanding(document)
    return status


PLAN_REFUSED = (
    "the plan gate is not waivable by the size of the change: plan is %s, so"
    " %s cannot be in flight or done. Tick plan=done once the user has"
    " approved the plan, or plan=skipped:<reason> to record that the user"
    " waived it - a reason is required and lands on the page. Either can go"
    " in this same command."
)


def plan_refusals(items):
    plan = [entry for entry in items if base_id(entry["id"]) == PLAN_ITEM]
    if not plan or any(entry["state"] in GATE_CLEARED for entry in plan):
        return []
    started = [entry for entry in items
               if base_id(entry["id"]) in PLAN_DEPENDENT
               and entry["state"] in GATE_STARTED]
    if not started:
        return []
    return [([entry["id"] for entry in started], PLAN_REFUSED % (
        plan[0]["state"],
        ", ".join("%s=%s" % (entry["id"], entry["state"]) for entry in started)))]


LEDGER_REFUSED = (
    "the decision record reaches a reader only while the change request is"
    " open: %s is pending, so %s cannot be in flight or done. Tick %s=done"
    " once the fold is in the description, or %s=skipped:<reason> when the"
    " ledger is empty - a reason is required and lands on the page. Either"
    " can go in this same command."
)


def ledger_refusals(items):
    by_id = {entry["id"]: entry for entry in items}
    found = []
    for entry in items:
        if base_id(entry["id"]) not in LEDGER_DEPENDENT:
            continue
        if entry["state"] not in GATE_STARTED:
            continue
        ledger = by_id.get(LEDGER_ITEM + id_suffix(entry["id"]))
        if ledger is None or ledger["state"] in GATE_CLEARED:
            continue
        found.append(([entry["id"]], LEDGER_REFUSED % (
            ledger["id"], "%s=%s" % (entry["id"], entry["state"]),
            ledger["id"], ledger["id"])))
    return found


BASECHECK_REFUSED = (
    "a branch that went green against a base it no longer lands on was never"
    " tested against the tree it will land on: %s is pending, so %s cannot be"
    " in flight or done. Tick %s=done once every commit that landed since this"
    " branch was cut has been accounted for, or %s=skipped:<reason> when"
    " nothing landed - a reason is required and lands on the page. Either can"
    " go in this same command."
)


def basecheck_refusals(items):
    by_id = {entry["id"]: entry for entry in items}
    found = []
    for entry in items:
        if base_id(entry["id"]) not in BASECHECK_DEPENDENT:
            continue
        if entry["state"] not in GATE_STARTED:
            continue
        guard = by_id.get(BASECHECK_ITEM + id_suffix(entry["id"]))
        if guard is None or guard["state"] in GATE_CLEARED:
            continue
        found.append(([entry["id"]], BASECHECK_REFUSED % (
            guard["id"], "%s=%s" % (entry["id"], entry["state"]),
            guard["id"], guard["id"])))
    return found


SEQUENCE_REFUSED = (
    "the run checklist orders %s after %s, so %s cannot be in flight or done"
    " while %s still open. Finish it first, skip it with a reason if it is no"
    " longer owed, or change the order with --run %s:after=<ids> if the"
    " recorded order is wrong. Either can go in this same command."
)


def sequence_refusals(items):
    by_id = {entry["id"]: entry for entry in items}
    found = []
    for entry in items:
        if entry["state"] not in GATE_STARTED:
            continue
        open_ids = [ident for ident in after_ids(entry)
                    if ident in by_id and by_id[ident]["state"] not in GATE_CLEARED]
        if not open_ids:
            continue
        found.append(([entry["id"]], SEQUENCE_REFUSED % (
            entry["id"], ", ".join(after_ids(entry)),
            "%s=%s" % (entry["id"], entry["state"]),
            " and ".join(open_ids) + (" is" if len(open_ids) == 1 else " are"),
            entry["id"])))
    return found


def refusals(items):
    return (plan_refusals(items) + ledger_refusals(items)
            + basecheck_refusals(items) + sequence_refusals(items))


def ready(items, entry):
    if entry["state"] != "pending":
        return False
    entry["state"] = "in-flight"
    try:
        return not any(entry["id"] in ids for ids, _ in refusals(items))
    finally:
        entry["state"] = "pending"


def next_up(items):
    for entry in items:
        if entry.get("actor") != USER and ready(items, entry):
            return entry
    return None


def yours(items):
    return [entry for entry in items if entry.get("actor") == USER
            and (entry["state"] == "in-flight" or ready(items, entry))]


def next_line(items):
    upcoming = next_up(items)
    said = ("next: %s (%s)" % (upcoming["id"], upcoming["obligation"]) if upcoming
            else "next: nothing is ready for the agent")
    owed = yours(items)
    if owed:
        said += " · waiting on you: %s" % "; ".join(
            "%s (%s)" % (entry["id"], entry["obligation"]) for entry in owed)
    return said


def apply_ticks(document, ticks):
    by_id = {entry["id"]: entry for entry in document["items"]}
    for tick in ticks:
        if "=" not in tick:
            raise ValueError("%r is not <id>=<state>[:<text>]" % tick)
        ident, _, rest = tick.partition("=")
        state, _, text = rest.partition(":")
        ident, state, text = ident.strip(), state.strip(), text.strip()
        if ident not in by_id:
            raise ValueError("no item %r; the page has %s"
                             % (ident, ", ".join(sorted(by_id))))
        if state not in STATES:
            raise ValueError("%s: state %r is not one of %s"
                             % (ident, state, ", ".join(STATES)))
        entry = by_id[ident]
        if state != entry["state"]:
            entry["note"] = ""
        entry["state"] = state
        if state == "in-flight":
            if text:
                entry["waiting_on"] = text
                entry["blocker_from"] = ""
        else:
            entry["waiting_on"] = ""
            entry["blocker_from"] = ""
            if text:
                entry["note"] = text
    found = refusals(document["items"])
    if found:
        raise ValueError(found[0][1])
    return document


OBSERVABLE = ("arm", "open", "implement", "commit", "describe",
              "pipeline", "threads", "ledger", "merge")

LEDGER_MARK = "Relevant Decisions"


def git_out(repo, *args):
    try:
        done = subprocess.run(("git", "-C", repo) + args,
                              capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def default_branch(repo):
    head = git_out(repo, "symbolic-ref", "refs/remotes/origin/HEAD")
    if head:
        return head.rsplit("/", 1)[-1]
    for name in ("main", "master"):
        if git_out(repo, "rev-parse", "--verify", "--quiet", "origin/" + name):
            return name
    return "main"


def branch_commits(repo, branch, base):
    if not (repo and branch):
        return None
    for ref in ("origin/%s" % base, base):
        if git_out(repo, "rev-parse", "--verify", "--quiet", ref) is None:
            continue
        count = git_out(repo, "rev-list", "--count", "%s..%s" % (ref, branch))
        if count is not None and count.isdigit():
            return int(count)
    return None


def session_armed():
    ident = session_id()
    if not ident:
        return None
    path = session_state_path(ident)
    if not os.path.exists(path):
        return False
    try:
        with open(path) as handle:
            state = json.load(handle)
    except (OSError, ValueError):
        return None
    return bool(isinstance(state, dict) and state.get("armed_at"))


def observed_local(repo, branch, base, body, armed):
    ticks = {}

    def discharged(ident, finished):
        if finished:
            ticks[ident] = ("done", "", None)

    discharged("arm", armed)

    commits = branch_commits(repo, branch, base)
    discharged("commit", bool(commits))
    discharged("implement", bool(commits))

    if body is not None:
        prose = "\n".join(line for line in body.splitlines()
                          if not line.strip().startswith("**Run checklist:**")).strip()
        discharged("describe", bool(prose))
        discharged("ledger", LEDGER_MARK in body)

    return ticks


def observed(forge):
    if not forge.get("url"):
        return {}
    merged = str(forge.get("merged", "")).lower() == "true"
    state = (forge.get("state") or "").upper()
    decision = (forge.get("review") or "NONE").upper()
    unresolved = int(forge.get("unresolved") or 0)
    pending = int(forge.get("checks_pending") or 0)
    failed = int(forge.get("checks_failed") or 0)
    total = int(forge.get("checks_total") or 0)
    mergeability = (forge.get("mergeable") or "").upper()
    conflicted = mergeability == "CONFLICTING"
    recomputing = mergeability == "UNKNOWN"
    behind = (forge.get("merge_state") or "").upper() == "BEHIND"

    ticks = {}
    if forge.get("url"):
        ticks["open"] = ("done", "", None)

    if merged:
        ticks["merge"] = ("done", "", None)
        ticks["pipeline"] = ("done", "", None)
    elif state == "CLOSED":
        ticks["merge"] = ("skipped", "the change request was closed without merging", None)
    elif conflicted:
        ticks["pipeline"] = ("in-flight", BLOCKER_CONFLICT, None)
    elif total == 0:
        ticks["pipeline"] = ("in-flight", "the forge has reported no checks yet", None)
    elif pending:
        ticks["pipeline"] = ("in-flight",
                             "%d of %d check(s) still running" % (pending, total), None)
    elif failed:
        ticks["pipeline"] = ("in-flight", "%d check(s) failed" % failed, None)
    else:
        ticks["pipeline"] = ("done", "", None)

    if not merged:
        if decision == "CHANGES_REQUESTED":
            ticks["threads"] = ("in-flight", "the reviewer requested changes", None)
        elif unresolved:
            ticks["threads"] = ("in-flight", "%d unresolved thread(s)" % unresolved, None)
        elif decision == "APPROVED":
            ticks["threads"] = ("done", "", None)

    if not merged and state and state != "CLOSED":
        if conflicted:
            blocker = BLOCKER_CONFLICT
        elif behind:
            blocker = BLOCKER_BEHIND
        elif pending or failed or total == 0:
            blocker = "a green pipeline"
        elif decision == "CHANGES_REQUESTED" or unresolved:
            blocker = "a clean review"
        elif recomputing:
            blocker = BLOCKER_MERGEABILITY
        elif decision == "APPROVED":
            blocker = BLOCKER_NONE
        else:
            blocker = "a review verdict"
        ticks["merge"] = ("in-flight", blocker, "in-flight")
    return ticks


def locate(document, stage, ident):
    shared = None
    for entry in document["items"]:
        if base_id(entry["id"]) != ident:
            continue
        where = entry.get("stage", "")
        if where == stage:
            return entry
        if not where and shared is None:
            shared = entry
    return shared


def would_clobber_named_blocker(waiting, entry):
    if waiting != BLOCKER_NONE:
        return False
    return entry.get("blocker_from", "") != RECONCILE_AUTHOR


def reconcile(document, forge, local=None, stage=""):
    seen = dict(observed(forge))
    seen.update(local or {})
    changed = []
    for ident, (state, text, only_when) in seen.items():
        entry = locate(document, stage, ident)
        if entry is None or ident not in OBSERVABLE:
            continue
        if entry["state"] == "skipped":
            continue
        if only_when and entry["state"] != only_when:
            continue
        waiting = text if state == "in-flight" else ""
        note = "" if state == "in-flight" else text
        author = RECONCILE_AUTHOR if waiting else ""
        if entry["state"] == state:
            if entry.get("waiting_on", "") == waiting:
                continue
            if would_clobber_named_blocker(waiting, entry):
                continue
            entry["waiting_on"] = waiting
            entry["blocker_from"] = author
            entry["note"] = note
            changed.append("%s~%s" % (entry["id"], state))
            continue
        entry["state"] = state
        entry["waiting_on"] = waiting
        entry["blocker_from"] = author
        entry["note"] = note
        changed.append("%s=%s" % (entry["id"], state))
    return changed


def cmd_reconcile(args):
    document = read_document(args.items)
    member = None
    if args.stage:
        for entry in document["stages"]:
            if entry["id"] == args.stage:
                member = entry
                break
        if member is None:
            print("no stage %r; the page has %s"
                  % (args.stage, ", ".join(entry["id"] for entry in document["stages"])
                     or "none"), file=sys.stderr)
            return 2
    owner = member or document["run"]
    recorded = (owner.get("change_request") or "").strip()
    given = (args.url or "").strip()
    if given and recorded and given.rstrip("/") != recorded.rstrip("/"):
        print("this checklist is for %s, not %s; refusing to write another change "
              "request's state onto it" % (recorded, given), file=sys.stderr)
        return 2
    if not recorded and not given:
        forge = {}
    else:
        forge = {
            "url": given or recorded,
            "state": args.state,
            "merged": args.merged,
            "review": args.review,
            "unresolved": args.unresolved,
            "checks_pending": args.checks_pending,
            "checks_failed": args.checks_failed,
            "mergeable": args.mergeable,
            "merge_state": args.merge_state,
            "checks_total": args.checks_total,
        }
    repo = args.repo or (os.path.expanduser(member["path"])
                         if member and member.get("path") else os.getcwd())
    base = args.default_branch or default_branch(repo)
    body = None
    if args.body_file:
        try:
            with open(args.body_file) as handle:
                body = handle.read()
        except OSError:
            body = None
    local = observed_local(repo, owner.get("branch", ""), base, body, session_armed())
    changed = reconcile(document, forge, local, args.stage)
    document = canonical(document, args.items)
    write(args.items, dump(document) + "\n")
    mark_outstanding(document)
    verdict, sentence, _ = standing(document["items"])
    if not changed:
        print("unchanged: %s" % sentence)
        return 0
    print("%s: %s (%s)" % (verdict, sentence, ", ".join(changed)))
    print(next_line(document["items"]))
    if not args.publish:
        return 0
    return publish(document, args.items, args.update, args.out, args.stamp)


def apply_run_fields(document, assignments):
    for assignment in assignments:
        if "=" not in assignment:
            raise ValueError("%r is not <field>=<value> or <stage>:<field>=<value>"
                             % assignment)
        field, _, value = assignment.partition("=")
        field, value = field.strip(), value.strip()
        if ":" in field:
            ident, _, field = field.partition(":")
            ident, field = ident.strip(), field.strip()
            known = [entry["id"] for entry in document["stages"]]
            items = [entry["id"] for entry in document["items"]]
            if ident not in known and ident in items:
                if field not in SETTABLE_ITEM_FIELDS:
                    raise ValueError("no settable item field %r; an item takes %s"
                                     % (field, ", ".join(SETTABLE_ITEM_FIELDS)))
                document["items"][items.index(ident)][field] = value
                continue
            if ident not in known:
                raise ValueError("no stage or item %r; the page has stages %s"
                                 % (ident, ", ".join(known) or "none"))
            if field not in STAGE_FIELDS:
                raise ValueError("no stage field %r; a stage has %s"
                                 % (field, ", ".join(STAGE_FIELDS)))
            document["stages"][known.index(ident)][field] = value
            continue
        if field not in RUN_FIELDS:
            raise ValueError("no run field %r; the page has %s"
                             % (field, ", ".join(RUN_FIELDS)))
        document["run"][field] = value
    return document


def cmd_tick(args):
    document = read_document(args.items)
    apply_run_fields(document, args.run)
    apply_ticks(document, args.tick)
    document = canonical(document, args.items)
    write(args.items, dump(document) + "\n")
    verdict, sentence, _ = standing(document["items"])
    mark_outstanding(document)
    print("%s: %s" % (verdict, sentence))
    print(next_line(document["items"]))
    if not args.publish:
        return 0
    return publish(document, args.items, args.update, args.out, args.stamp)


ADD_REFUSED_ID = re.compile(r"[\s:=,]")


def cmd_add(args):
    document = read_document(args.items)
    items = document["items"]
    ident = args.id.strip()
    known = [entry["id"] for entry in items]
    stages = [entry["id"] for entry in document["stages"]]
    if not ident or ADD_REFUSED_ID.search(ident):
        raise ValueError("%r is not a usable id; an id carries no whitespace, "
                         "':', '=' or ','" % args.id)
    if ident in known:
        raise ValueError("the page already has an item %r" % ident)
    if ident in stages:
        raise ValueError("%r is a stage id; --run %s:<field> would be ambiguous"
                         % (ident, ident))
    blocks = [part.strip() for part in args.blocks.split(",") if part.strip()]
    for other in blocks + ([args.before] if args.before else []):
        if other not in known:
            raise ValueError("no item %r; the page has %s"
                             % (other, ", ".join(known)))
    if args.before:
        at = known.index(args.before)
    elif blocks:
        at = min(known.index(other) for other in blocks)
    elif "close" in known:
        at = known.index("close")
    else:
        at = len(items)
    belongs = args.stage
    if not belongs and 0 < at < len(items) and items[at - 1]["stage"] == items[at]["stage"]:
        belongs = items[at]["stage"]
    items.insert(at, item(ident, args.obligation, args.skill, args.target,
                          stage=belongs, actor=USER if args.actor == "user" else "",
                          after=args.after))
    for entry in items:
        if entry["id"] in blocks:
            entry["after"] = ",".join(after_ids(entry) + [ident])
    document = canonical(document, args.items)
    write(args.items, dump(document) + "\n")
    verdict, sentence, _ = standing(document["items"])
    mark_outstanding(document)
    print("%s: %s" % (verdict, sentence))
    print(next_line(document["items"]))
    if not args.publish:
        return 0
    return publish(document, args.items, args.update, args.out, args.stamp)


def cmd_arm(args):
    document = read_document(args.items)
    verdict, sentence, _ = standing(document["items"])
    where = document["run"].get("url") or "an unpublished checklist"

    if not session_id():
        print("no session id in the environment: the marker was not written",
              file=sys.stderr)
        print("%s: %s" % (verdict, sentence))
        return 0
    if not mark_outstanding(document):
        print("could not write the session state: the marker was not written",
              file=sys.stderr)
        return 1

    if verdict == "complete":
        print("dropped the marker for %s: %s" % (where, sentence))
        return 0

    open_ids = [entry["id"] for entry in document["items"]
                if entry["state"] in OPEN_STATES]
    print("armed the gate on %s" % where)
    print("%s: %s" % (verdict, sentence))
    print("%d open: %s" % (len(open_ids), ", ".join(open_ids)))
    print(next_line(document["items"]))
    return 0


def cmd_rules(args):
    print(RULES.strip())
    print()
    print("states: %s" % ", ".join(STATES))
    print("item fields: %s" % ", ".join(ITEM_FIELDS))
    print("stage fields: %s" % ", ".join(STAGE_FIELDS))
    print("run fields: %s" % ", ".join(RUN_FIELDS))
    print("publisher: %s --purpose tasks" % PUBLISH_SCRIPT)
    return 0


RULES = """
run-checklist.py — the run's obligations as a page it can read back.

  template    print a seed document, shaped by the run's resolved flags
  tick        set item states and publish, in ONE command - the step-boundary call
  add         put a step the template does not seed into the run's order
  render      write the page from a document
  publish     render, then publish or update through publish-artifact.sh;
              the first publish of a page opens it in the browser
  open        open a url in the browser - for a page the Artifact tool published
  items       print the document embedded in a rendered page, local or published
  arm         rewrite the session's gate marker from the items file, no publish
  rules       this

  tick items.json commit=done describe=in-flight:'the panel' --publish
  add items.json grant 'Grant the deploy role' --actor user --blocks merge@2

what it guarantees, and what each one is written against:

  tick exists because a page the run has to remember to rewrite is a page that
  goes stale: read-edit-publish is three steps and it was skipped through a
  push, a change request and a review verdict on the very run that built this.
  one command, run in the same batch as the step it records, is the fix

  tick refuses an id the page does not have, so a typo is an error rather than
  a silent no-op that leaves the item behind

  tick refuses to put implement, commit, describe or open in flight or done
  while plan is still pending, because the plan gate is armed only by
  complying with it: a run that never publishes a plan sets no gate marker
  for the Stop hook to hold on, and standing() reads an in-flight item whose
  waiting_on names nothing checkable as healthy, so plan can sit open for a
  whole run behind a watcher whose per-poll reconcile keeps resetting the
  staleness count. a run judged a
  one-line change too small for a plan and shipped it, which is the judgement
  this refusal takes away. the way through is plan=done, or
  plan=skipped:<reason> - and canonical already requires that reason, so a
  waiver lands on the page the user reads rather than being taken silently.
  both can go in the same command as the tick they unblock, which is the
  shape the fix skills already prescribe, and reconcile writes item states
  directly rather than through this path, so a watcher is never wedged by it

  tick refuses to put merge or ready in flight or done while the paired
  ledger item is still pending, because the decision record reaches a reader
  only while the change request is open: the merge closes it and the branch
  delete finishes the job, so a fold written afterwards has been delivered to
  nobody. the way through is ledger=done once the fold is in the description,
  or ledger=skipped:<reason> for a run that made no unreviewed calls - the
  state Step 11.4 owes that item anyway. the ledger item is paired by SUFFIX,
  so a stack's merge@2 is gated by ledger@2 and never by another member's,
  each member owning its own record and its own merge. this refusal shares
  apply_ticks with the plan gate for the same reason: reconcile writes states
  directly, so a watcher reporting a merge that genuinely happened cannot be
  wedged by a refusal it has no way to answer

  the ledger item sits ahead of merge and ready in the seeded order, because
  a page listing the record after the merge describes an order the run no
  longer follows - the same reason the diagram item sits where it does

  tick refuses to put apply, merge or ready in flight or done while the paired
  basecheck item is still pending, because a branch that went green against a
  base it no longer lands on was never tested against the tree it will land
  on. git does not close this: merge-tree reports a conflict for same-line and
  adjacent-line overlap and reports CLEAN for two branches editing one file 33
  lines apart, and for two branches editing different files where one breaks
  the other's contract - measured on git 2.54.0. so the signal git cannot
  produce is owed a deliberate look, and this is the refusal that makes it
  owed rather than suggested. the way through is basecheck=done once every
  commit that landed since the branch was cut has been accounted for, or
  basecheck=skipped:<reason> when nothing landed. it is paired by SUFFIX for
  the ledger's reason - a stack's merge@2 answers to basecheck@2 and never to
  another member's, each member landing on its own base

  apply is in that set because on an infrastructure run the apply IS the
  landing: it mutates real resources at a step before the merge, so a gate
  that caught only the merge would fire after the infrastructure had already
  moved. basecheck therefore sits ahead of apply in the seeded order, not just
  ahead of merge - a page listing a gate after the thing it gates describes an
  order the run cannot follow

  basecheck is NOT derived, and that is the one thing about it worth writing
  down, because the obvious reading is that it should be. the trigger looks
  like pure local git, which is one of reconcile's four sources - but what git
  reports is a COUNT, and the count's meaning depends entirely on when it was
  read and whether the ref was fresh. reconcile controls neither. a branch cut
  from a freshly fetched base reads zero at the start of every run, so a
  derived waiver recorded on the watcher's first poll is both permanent (a
  skipped item is never revived) and false by the time the merge comes round;
  an unfetched origin ref reads zero whatever has landed; and merging the base
  in - which the merge sequence itself prescribes - moves the merge-base and
  returns the count to zero with the item still owed. all four were
  reproduced. so this joins plan, review, apply, verify and close as an item
  only the run can discharge, for the reason those have: a signal that is not
  solid is worse derived than left manual

  the claim item is seeded by --claim on a MERGING run only, and it is the one
  item that exists so a run can say it is waiting rather than working. where
  the forge does not serialize merges itself the run provides the property
  with a repository label, and a run that finds another change request holding
  it has to wait - which it could not express, because every move led to the
  same place. merge=in-flight is refused while basecheck is pending, basecheck
  is LEGITIMATELY pending there (the deciding base read happens under the
  claim, which this run does not hold), and a note on a pending item leaves
  standing() reporting stalled. so the page read as an alarm on a run doing
  exactly what the merge sequence prescribes, through most of a run that
  queued behind two holders in turn

  claim is therefore in neither BASECHECK_DEPENDENT nor OBSERVABLE, and both
  omissions are the mechanism rather than an oversight. not basecheck-
  dependent, so claim=in-flight:<who holds it> is accepted with basecheck
  still open and standing() reads the run as armed with the blocker named -
  while merge, apply and ready stay refused, so the base gate is untouched and
  the stall verdict is not blunted for anything else. not observable, because
  the claim is a forge LABEL and reconcile reads state, review decision,
  unresolved threads and per-check conclusions: nothing it can see mentions
  the label, so its derived "nothing; the gates are clear" would be true of
  its own four sources and false of the run, and it would overwrite the
  blocker on every poll. deriving it would also cost one more API call per
  poll, against the no-extra-API-call property --checklist was built on

  the omission from OBSERVABLE is belt and braces rather than the load-bearing
  half, and the distinction matters to whoever adds a derived blocker next.
  that tuple FILTERS the ids observed() emits, and observed() emits no claim
  fact at all, so either omission on its own already leaves a recorded blocker
  intact - measured by breaking each separately.

  there is a THIRD guard in front of both of them, and it is not this item's:
  would_clobber_named_blocker refuses to write BLOCKER_NONE over a blocker
  whose blocker_from is not reconcile's own, and apply_ticks leaves that field
  empty on a hand tick. so for the no-op blocker specifically, a hand-recorded
  claim survives even with both omissions above broken - measured. what is
  still caught by breaking them is a derived claim fact whose blocker NAMES a
  condition, which is the shape a derived conflict blocker on merge would
  take, and that is the mutation the test pins. the general protection for a
  hand-written blocker belongs to would_clobber_named_blocker and is tested
  with it; what these two omissions buy this item is that reconcile has no
  claim fact to write at all, which is the stronger property and the one that
  does not depend on a blocker string

  claim is seeded only alongside merge for apply's reason: --merge false holds
  the apply as well as the merge, so such a run takes no claim, and an item it
  would have to skip on every run is a gate that fires on correct behaviour

  tick clears waiting_on when an item leaves in-flight, so a finished item
  cannot keep advertising a blocker that is gone

  tick clears the note on any state CHANGE unless new text replaces it, so a
  skip reason cannot outlive the skip - an item un-skipped by an amendment
  (--diagram true arriving late) would otherwise read as pending while still
  carrying "not needed". A re-tick of the SAME state keeps its note, so
  annotating an item twice is not destructive

  publish records the page's url and hash into BOTH the items file and the
  page itself, which costs a second write on the first publish only. without
  it the published page embeds an empty identity, so recovering a document
  with `items <url>` - the documented /unpause route - loses the hash and the
  next publish mints a new link, which is the one thing the design forbids

  every field reaching the page is escaped, waiting_on included. that field is
  rendered for a done or skipped item too, and when it was the one unescaped
  path a crafted value could close the table and open a SECOND checklist block
  ahead of the real one - whereupon `items` returned the forged obligations and
  the run believed them, since it is told to trust the page over its context

  extract refuses a page carrying more than one checklist block rather than
  taking the first, so a forged block is a loud error and not a silent swap

  change_request and plan_page are only rendered as links when they are
  http(s); anything else is printed as text, so a javascript: value cannot
  become a clickable link on a page that is published public

  an item links to the artefact it is about, so the page is a way in rather
  than a status board: plan and implement reach the plan page, and every item
  naming the change request reaches it. the url is derived from the run
  fields, so nothing has to remember to set it, and an item's own link field
  overrides the derived one - which is what a stack needs, where the items
  do not share one change request. the http(s) rule above governs both

  a numbered change request is shown as owner/repo#number rather than as a
  bare url, because the raw link wraps over two lines on the phone the page
  is read on. a url the pattern does not recognise is printed whole

  the page refreshes itself without reloading: the control fetches the page's
  own url and swaps the body in place, so the scroll position survives by
  construction rather than by saving it. browser storage is deliberately not
  used - this page is served cross-origin inside the store's frame, where
  safari may refuse it outright - and a fetch that throws falls back to a
  plain reload, which is the case when the page is opened from a file

  the page declares its own icon as a data uri. the store reads the first one
  out of the html and re-emits it for the wrapper and the manifest, so a page
  that declares none wears whatever icon the origin last installed. an
  external icon file cannot be used: the page must stay self-contained

  plan_page carries the plan artifact's url through the run, because the items
  file is the only state that already survives both the hand-off to autopilot
  and a pause - the change request's description is written from it, not from
  whatever is still in the context window

  queue_page carries the repository's merge queue page, and the claim item
  derives its link from it. the page is the REPOSITORY's rather than the run's,
  so it is recorded here only once this run is actually in the queue: an item
  linking to a page the run has no place on sends the reader somewhere its own
  change request does not appear

  every item carries an obligation, the skill that discharges it, what it
  applies to, what it is waiting on, and one of exactly four states

  an unknown state is an error, never a blank badge - a typo in a state must
  not render as a page that looks fine

  a skipped item with no reason is an error - "skipped" alone records that an
  obligation was dropped and nothing about why

  an in-flight item waiting on nothing is an error - that pairing is the exact
  claim the page exists to make checkable

  the template is shaped by the resolved flags, so the page can neither list a
  diagram the run will not draw nor omit a merge it will perform

  --iac without --merge carries no apply item at all, because --merge false
  holds the apply as well as the merge: an item the run is forbidden to
  discharge would sit pending to the end, report a finished run as incomplete
  and wedge the Stop gate. the ready item says the plan is unapplied instead

  the items are in the order the run discharges them, and the diagram comes
  before the merge: autopilot draws it at Step 8b, because the merge deletes
  the branch and the worktree that changes-diagram derives its base from

  a run needing several change requests in order declares a stage per member
  with --stack, and the page then carries the thing a flat list cannot say:
  which branch each member is on, which change request it became, and which
  member it merges after. a stack was previously tracked in a side file no
  page ever read, so the checklist described one member and said nothing
  about the others

  only --stack suffixes the item ids, as open@2, and the ordinary template is
  byte-for-byte what it always was. that is deliberate rather than tidy: the
  gate's own tests look items up by their bare id, and more to the point a
  run with one change request should not pay in readability for a shape it is
  not using

  a stage's items are matched on the BASE id, so the forge signals keep
  working per member: reconcile --stage 2 writes that member's open,
  pipeline, threads and merge, refuses a url disagreeing with the change
  request that member recorded, and reads commit and implement from that
  member's own branch. one watcher runs per change request, so without the
  stage every member would write onto the same items

  a stage falls back to the shared items for anything it does not own, which
  is how arm stays one obligation across a whole stack rather than one per
  member

  the swarm is one item for the whole stack, never one per member, because
  running one per member is how a stack spends four figures of agents in five
  minutes. the merge, the verify and the deploy ARE per member - every merge
  to the default branch fires its own deploy, so an intermediate failure is a
  real failure and needs its own item to be visible

  "nothing armed" is computed from the items, never asserted: outstanding work
  with no item in flight renders as an alarm, which is what makes autopilot's
  rule checkable rather than aspirational

  an in-flight item waiting on a workflow that has finished does not count as
  armed. the workflow's state file is written once, when it ends, so the file
  existing is positive evidence the thing is dead - absent is unknown and
  changes nothing, which is why a waiting_on naming a Monitor is left alone
  rather than guessed at. the item is NOT promoted: a finished workflow does
  not mean its findings were worked, so the obligation stays in-flight and
  only stops counting toward "armed"

  only "workflow <id>" counts as the thing an item awaits, and EVERY handle in
  that waiting_on must have a state file. waiting_on is prose a human writes,
  so a line that merely mentions a finished run ("reworking the findings from
  wf_x") is not an item waiting on it, and an item still waiting on one live
  workflow is not dead because a sibling handle ended. both directions were
  false holds on correct runs

  the verdict answers "will anything wake this run", so a dead item beside a
  live one is still armed - a live sibling genuinely wakes the run. whether an
  obligation was DROPPED is a different question, and in_flight_on carries
  every in-flight item's waiting_on, dead ones included, so the Stop hook
  re-judges them itself and holds on any handle it can prove has finished.
  conflating the two is what let a dead swarm hide behind the pipeline item
  autopilot ticks beside it

  a write that changes nothing keeps the stop count and the spent hold. the
  watcher reconciles every 60s, so counting a no-op poll as a write made the
  three-turn-end staleness path unreachable for the rest of a run - and
  resetting the hold on one would re-arm it every poll instead

  every render carries an updated-at stamp, so a refresh proves the page is
  live rather than a frozen copy. it carries the same instant as a number
  too, which the page ages into "7m ago" - the absolute stamp alone does not
  answer the question a refresh is asking

  render then items round-trips byte-for-byte, so re-reading the artifact hands
  the run its obligations as data rather than prose to parse

  items takes the published url as readily as a local file, and follows the
  store's own wrapper to the raw page by reading the iframe it serves - the raw
  host is discovered, never hardcoded, because it differs per machine

  the page is self-contained - no network assets - so it still renders from the
  filesystem on a machine with no store

  exit 3 from publish means this machine has no self-hosted store, passed
  through from publish-artifact.sh unchanged

  every publish expires the page, so the store does not accumulate one
  checklist per run forever - a finished run's page is a record worth keeping
  for a while and clutter after that

  reconcile sets the items whose truth is observable, so the page stops
  depending on the run remembering to tick:

    from the forge      open, pipeline, threads, merge
    from local git      commit, implement - a commit on the branch that is not
                        on the default branch
    from the body       describe (prose beyond the checklist link), ledger (the
                        decision fold)
    from session state  arm (armed_at is present)

  reconcile never touches plan, review, claim, basecheck, apply, verify or
  close - no signal for those is solid, and deriving one badly is worse than
  leaving it manual. claim and apply are also seeded only on a merging run, so
  on --merge false there is no item to derive. claim is the sharpest of them:
  its subject is a label none of reconcile's four sources reports, so a
  derived blocker there would assert the gates are clear from an absence of
  forge-visible blockers and overwrite the one fact the run knows and the
  watcher does not. basecheck looks like the exception and is not: the
  count git reports is observable, the moment it was taken is not, and a zero
  read at the start of a run becomes a permanent false waiver by the merge

  every local signal only ever promotes: it ticks an item done when it can see
  the obligation discharged, and says nothing when it cannot. absence is not
  evidence - a merged branch has no commits ahead of its base, and armed_at is
  cleared by /ping off long after the ping was sent, so a two-way signal would
  un-tick finished work and wedge the gate on obligations nobody can re-do

  a skipped item is never revived, so a deliberate skip survives every pass

  an owned item's blocker is refreshed on every pass, not only when it reaches
  a terminal state, so a stale note cannot outlive what it described

  reconcile marks the blocker it writes as its own in blocker_from, and will
  not write "nothing; the gates are clear" over a blocker it does not own. that
  string is the one derived blocker asserting a negative, and the claim a run
  waits on behind the merging label is invisible to every field reconcile
  reads - so writing it over a named blocker reports a blocked run as clear.
  any blocker naming a real condition still refreshes a human's, which is what
  keeps a PAUSED long after the pause from outliving it, and a blocker
  reconcile owns is always replaced by its own later reading. an absent
  blocker_from reads as NOT reconcile's, since an absent provenance is
  unknown rather than a match

  a conflict with the base is reported on pipeline as well as on merge, because
  those are its two separate consequences and only one of them is visible when
  it happens. merge is pending for the whole window a conflict occurs in and
  the merge tick carries only_when=in-flight, so the merge half lands at the
  merge gate and the pipeline half is what reaches the page on an ordinary run.
  promoting merge instead is not available: standing() reads any in-flight item
  as healthy, so a merge promoted at pipeline time would mask a stalled run

  the pipeline half sits AHEAD of the whole check-count ladder rather than
  inside its zero-check arm, which is the one thing a first draft got wrong.
  gated on total == 0 it reached the page only while the forge had reported
  nothing, and the ordinary ordering is the other one: checks go green, the
  base then advances, and the forge flips mergeable on an unchanged head whose
  check runs are already recorded against it. so the conflict had a home for
  the first few seconds of a request and none afterwards - the silent absence
  this whole signal exists to remove. a conflicted head's green checks are also
  stale by construction where the pipeline runs against a merge commit, since
  that commit cannot be created while the branch conflicts, so reporting
  pipeline as in-flight there is honest rather than merely louder

  the merge blocker is the other consequence and sits ahead of "a green
  pipeline", with BEHIND beneath it since the forge refuses that merge too

  only CONFLICTING is read as a conflict. UNKNOWN is the ordinary first answer
  after every push, so reading it as one would report a conflict on almost
  every run - but it may not fall through to "nothing; the gates are clear"
  either, which is the one derived blocker that asserts a negative. an UNKNOWN
  arriving one poll after a conflict would otherwise overwrite the conflict
  blocker with it and report a branch that cannot merge as clear to merge, the
  write being permitted because the blocker it replaces is reconcile's own. so
  UNKNOWN takes a rung of its own, above the no-op and below every real
  condition, naming what is actually true: the forge has been asked and has
  not answered yet. an ABSENT field is a different thing and says nothing at
  all - no caller supplied it, so the ladder is left exactly as it was and
  every caller that passes no mergeability still reaches the no-op

  the conflict blocker is written through the same path as every other derived
  one, so blocker_from marks it as reconcile's. that is what lets it clear: the
  guard above refuses "nothing; the gates are clear" over a blocker reconcile
  does not own, so a conflict blocker written with no author would show the
  conflict and then never clear once it was resolved

  a conflict is reported and never held. resolving one is an ordinary push, so
  refusing the merge tick over it would fire on a run doing the right thing

  reconcile refuses a url that disagrees with the recorded change request, and
  derives nothing from the forge when no change request is recorded - the facts
  must belong to this checklist

  the marker carries the run's branch, so notify.py's Stop gate can see a
  session that has moved to a second branch. a branch that publishes nothing
  writes nothing, so without it the gate has nothing to hold on and the first
  page describes a run that no longer exists

  it carries every STAGE's branch beside it, because a stack moves between
  its members by design and holding the turn each time would make the gate
  something to switch off. a branch no tracked page claims still holds,
  which is the case the gate is for

  the marker holds ONE RECORD PER PAGE, keyed by the page's identity - its
  hash, else its url, else its branch. a run driving several change requests
  publishes a page each, and a single slot made whichever page wrote last
  the session's whole truth: the fork gate then held a correct run, and
  every other page's staleness became untrackable, since each write resets
  the stop count and a watcher polling one page kept the slot fresh forever.
  unioning the branches into one record was the smaller fix and was rejected
  for that second reason - it buys silence on the false hold by leaving the
  stale-page gate permanently reset

  a page with no identity yet is replaced rather than duplicated when the
  same branch's page is published: a publish that found no artifact store
  still marks the run, keyed by branch, and the url it later earns must not
  strand that first record with an open list nobody can tick

  a publish records the url it reached in the items file BEFORE rewriting the
  page to carry its own identity, because that second write is a separate
  round trip that can fail on its own. the url is already live by then, so
  losing it costs twice: the marker keys the page by a digest the items file
  does not have, and the next publish has no hash to --update, so it mints a
  second page and the link in the change request freezes

  a tracked page can be dropped on its own with notify.py --checklist-clear
  --page <url|branch> --force, since the marker now holds several and a
  forced clear would otherwise disarm the gate for every page at once

  every write rebuilds its own page's record from scratch, so the gate's
  spent-fork record lives in checklist_forked BESIDE the marker rather than
  inside any record - a field inside one is wiped by every publish, tick,
  reconcile and arm to that page, which turns "hold once" into "hold at every
  turn end". it is dropped only with the marker itself, when the last page's
  items are all done or skipped

  arm is the way back from notify.py --checklist-clear --force. it rewrites the
  marker from the items file alone - no render, no publish, no network - through
  the same mark_outstanding() every write uses, so there is one definition of
  the marker rather than a second one that can disagree with it. nothing else
  re-armed the gate except the next publish or tick, which is precisely the
  action a stalled run is failing to take

  the page carries a whole cross-repo sequence, so the order does not live in
  the agent's context. a run that spans several repositories, or waits on the
  user part way, used to hold that order in prose and memory, and a compaction
  or a pause dropped it

  a stage names its own repository: slug is the forge's owner/name, which the
  watcher takes before any change request exists, and path is the local main
  checkout, written ~-relative because the page is public. the default branch
  is not stored, since it is read from the path. reconcile --stage reads its
  git facts from that path when --repo is not given, so a watcher armed from
  outside every checkout still reads the right repository. claim, basecheck
  and ledger were already one per stage, which is what a member in another
  repository needs: its own merge queue and its own base

  an item's after names the earlier items it waits for, and tick refuses to
  put it in flight or done while any of them is still open. it must name an
  EARLIER item, the stage after's rule, so a cycle cannot be written down. it
  is a separate field from the stage's after on purpose: that one means
  "merges after", and stack members are built in parallel, so reading it as
  "cannot start until" would refuse every correct stack. like the other gates
  it sits in apply_ticks, so reconcile is never wedged by it

  a stack seeds merge@N after merge@N-1, which turns autopilot's "never merge a
  member before its predecessor" from prose into a refusal. a member that
  waits on a deploy rather than a merge says so with
  --run merge@2:after=verify@1

  an item's actor is empty for the agent or "user" for a step only the user
  can take. the page shows "you" in place of the skill, so "waiting on me" is
  visible from the page alone

  "next" is the first item the agent owns that tick would accept in flight
  right now, judged by the same refusals tick applies, so the page, the tick
  output and the marker can never disagree with the gate. it is informational:
  standing() and its three verdicts are unchanged, a document with user items
  reads exactly as it would without them, and no hold is added. a user item
  that is in flight, or pending with nothing ahead of it, is listed as waiting
  on the user

  add puts a step the template does not seed into the order: a user step, a
  step in another repository, anything the plan found. it goes before
  --before, else before the first item it --blocks, else before close, and
  joins the stage it lands inside. --blocks writes the new id into those
  items' after. an id that is a stage id, or carries whitespace, ':', '=' or
  ',', is refused, because --run <id>:<field> and after could not tell it apart

  template --carry <items> re-seeds without losing the sequence. a re-seed was
  a fresh document, so the --iac and branch-mode escalations un-ticked
  everything and dropped every added step unless the run carried them by
  hand. --carry keeps the run fields the new flags leave empty, every stage
  field, each shared item's state, note, blocker, link, actor and after, and
  every item the template could never seed, placed where it stood. an item
  the new flags no longer seed is dropped, which is what the flags mean, with
  a line on stderr naming it when it had been started, and a dependency on it
  is dropped with a line naming that too. a page whose stages the new template
  does not declare is refused rather than carried: a re-seed that forgot
  --stack would otherwise drop every member's items in silence
"""


def main():
    parser = argparse.ArgumentParser(
        description="Render and publish a fix/autopilot run's checklist.")
    sub = parser.add_subparsers(dest="command")

    seed = sub.add_parser("template", help="print a seed document on stdout")
    seed.add_argument("--title", default="")
    seed.add_argument("--repo", default="")
    seed.add_argument("--branch", default="")
    seed.add_argument("--ticket", default="")
    seed.add_argument("--request-name", default="",
                      help="this machine's change_request, e.g. pull request")
    seed.add_argument("--branch-mode", choices=("new", "default"), default="new")
    seed.add_argument("--stack", default="",
                      help="pipe-separated member labels, in merge order, for a run "
                           "that needs several change requests")
    seed.add_argument("--review", action="store_true")
    seed.add_argument("--diagram", action="store_true")
    seed.add_argument("--merge", action="store_true")
    seed.add_argument("--iac", action="store_true")
    seed.add_argument("--claim", action="store_true",
                      help="this machine serializes merges with a forge label, so the "
                           "run owes the claim an item of its own")
    seed.add_argument("--carry", default="",
                      help="an existing items file whose run fields, stages, ticks and "
                           "added items this re-seed keeps")
    seed.set_defaults(func=cmd_template)

    page = sub.add_parser("render", help="write the page from a document")
    page.add_argument("items")
    page.add_argument("out")
    page.add_argument("--stamp", default=None)
    page.set_defaults(func=cmd_render)

    back = sub.add_parser("items", help="print the document embedded in a page")
    back.add_argument("page", help="a rendered file, or the published page's url")
    back.set_defaults(func=cmd_items)

    send = sub.add_parser("publish", help="render, then publish or update in place")
    send.add_argument("items")
    send.add_argument("--update", default="")
    send.add_argument("--out", default="")
    send.add_argument("--stamp", default=None)
    send.set_defaults(func=cmd_publish)

    show = sub.add_parser("open", help="open a published page in the browser")
    show.add_argument("url")
    show.set_defaults(func=cmd_open)

    mark = sub.add_parser(
        "tick", help="set item states and publish the page, in one command")
    mark.add_argument("items")
    mark.add_argument("tick", nargs="+", metavar="ID=STATE[:TEXT]",
                      help="TEXT is what it waits on for in-flight, else the note")
    mark.add_argument("--run", action="append", default=[], metavar="FIELD=VALUE",
                      help="set a run field, e.g. --run change_request=<url>, a "
                           "stage's with --run 2:change_request=<url>, or an item's "
                           "after or actor with --run merge@2:after=verify@1")
    mark.add_argument("--publish", action="store_true",
                      help="also write the page, as an update against the recorded hash")
    mark.add_argument("--update", default="")
    mark.add_argument("--out", default="")
    mark.add_argument("--stamp", default=None)
    mark.set_defaults(func=cmd_tick)

    grow = sub.add_parser(
        "add", help="add a step the template does not seed, in the run's order")
    grow.add_argument("items")
    grow.add_argument("id")
    grow.add_argument("obligation")
    grow.add_argument("--actor", choices=("agent", "user"), default="agent",
                      help="user for a step only the user can take")
    grow.add_argument("--after", default="",
                      help="comma-separated earlier item ids this step waits for")
    grow.add_argument("--blocks", default="",
                      help="comma-separated later item ids that wait for this step")
    grow.add_argument("--before", default="",
                      help="the item to insert ahead of (default: the first it "
                           "blocks, else close)")
    grow.add_argument("--stage", default="")
    grow.add_argument("--skill", default="")
    grow.add_argument("--target", default="")
    grow.add_argument("--publish", action="store_true")
    grow.add_argument("--update", default="")
    grow.add_argument("--out", default="")
    grow.add_argument("--stamp", default=None)
    grow.set_defaults(func=cmd_add)

    sync = sub.add_parser(
        "reconcile",
        help="set the forge-observable items from what the forge reports")
    sync.add_argument("items")
    sync.add_argument("--stage", default="",
                      help="which stack member these facts belong to")
    sync.add_argument("--url", default="")
    sync.add_argument("--state", default="")
    sync.add_argument("--merged", default="false")
    sync.add_argument("--review", default="NONE")
    sync.add_argument("--unresolved", default="0")
    sync.add_argument("--checks-pending", dest="checks_pending", default="0")
    sync.add_argument("--checks-failed", dest="checks_failed", default="0")
    sync.add_argument("--checks-total", dest="checks_total", default="0")
    sync.add_argument("--mergeable", default="",
                      help="the forge's mergeability; only CONFLICTING is acted on")
    sync.add_argument("--merge-state", dest="merge_state", default="",
                      help="the forge's merge state; only BEHIND is acted on")
    sync.add_argument("--body-file", dest="body_file", default="",
                      help="a file holding the change request body")
    sync.add_argument("--repo", default="",
                      help="the repository to read git facts from (default: the "
                           "stage's path, else cwd)")
    sync.add_argument("--default-branch", dest="default_branch", default="")
    sync.add_argument("--publish", action="store_true")
    sync.add_argument("--update", default="")
    sync.add_argument("--out", default="")
    sync.add_argument("--stamp", default=None)
    sync.set_defaults(func=cmd_reconcile)

    again = sub.add_parser(
        "arm", help="rewrite the session's gate marker from the items file")
    again.add_argument("items")
    again.set_defaults(func=cmd_arm)

    rules = sub.add_parser("rules", help="print what this script guarantees")
    rules.set_defaults(func=cmd_rules)

    args = parser.parse_args()
    if not getattr(args, "func", None):
        parser.print_help(sys.stderr)
        return 2
    try:
        return args.func(args)
    except (OSError, ValueError, urllib.error.URLError) as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
