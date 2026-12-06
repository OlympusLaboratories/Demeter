#!/usr/bin/env python3

import argparse
import base64
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import tempfile
import time

HOME = os.path.expanduser("~")
ENV_SCRIPT = os.environ.get("SKILL_ENV",
                            os.path.join(HOME, ".claude", "scripts", "skill-env.sh"))
CLAIM_SCRIPT = os.environ.get("MERGE_CLAIM",
                              os.path.join(HOME, ".claude", "scripts", "merge-claim.sh"))
PUBLISH_SCRIPT = os.environ.get("PUBLISH_ARTIFACT",
                                os.path.join(HOME, ".claude", "scripts",
                                             "publish-artifact.sh"))
CACHE_DIR = os.environ.get("QUEUE_CACHE", os.path.join(HOME, ".claude", "merge-queue"))
GH = os.environ.get("GH", "gh")

ABSENT = 3
EXPIRES = "never"
PURPOSE = "queue"
MARKER = re.compile(r"^\s*\*\*Merge queue:\*\*\s+(https?://\S+)\s*$", re.MULTILINE)
SLUG = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
BLOCK_ID = "merge-queue"
BLOCK_OPEN = '<script type="application/json" id="%s">' % BLOCK_ID
BLOCK_CLOSE = "</script>"
LANDED = 5

STATUSES = ("abandoned", "unknown", "merged", "closed", "conflict", "failing",
            "blocked", "rebased", "merging", "checking", "ready")

STATUS_LABEL = {
    "abandoned": "abandoned",
    "unknown": "unknown",
    "merged": "merged",
    "closed": "closed",
    "conflict": "conflict",
    "failing": "checks failing",
    "blocked": "changes requested",
    "rebased": "rebased, CI re-running",
    "merging": "merging",
    "checking": "checks running",
    "ready": "ready",
}

STATUS_NOTE = {
    "abandoned": "holds the mutex with no queue entry of its own; prune clears it",
    "unknown": "the forge did not answer for this entry",
    "merged": "already merged, so this entry is stale",
    "closed": "closed without merging, so this entry is stale",
    "conflict": "conflicts with the base, so no checks will arrive on this head",
    "failing": "a check finished outside the benign set",
    "blocked": "a blocking review verdict stands against it",
    "rebased": "holds the mutex, merged the base in, and is waiting on that pipeline",
    "merging": "holds the mutex and is landing now",
    "checking": "checks are still running",
    "ready": "ready to merge, waiting its turn",
}

BENIGN = ("SUCCESS", "NEUTRAL", "SKIPPED")

QUERY_HEAD = """query($owner:String!,$repo:String!){
  repository(owner:$owner,name:$repo){
    defaultBranchRef{name}
    pullRequests(states:MERGED,first:%d,orderBy:{field:UPDATED_AT,direction:DESC}){
      nodes{number title url mergedAt}
    }
%s
  }
}
"""

QUERY_FRAGMENT = """fragment entry on PullRequest{
  number title url state merged mergeable mergeStateStatus reviewDecision isDraft
  commits(last:1){nodes{commit{oid committedDate
    statusCheckRollup{contexts(first:100){nodes{__typename
      ... on CheckRun{name status conclusion}
      ... on StatusContext{context state}}}}}}}
}
"""

ICON = ("data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg"
        "%22%20viewBox%3D%220%200%2064%2064%22%3E%3Crect%20width%3D%2264%22%20height"
        "%3D%2264%22%20rx%3D%2214%22%20fill%3D%22%230b0e11%22%2F%3E%3Cg%20transform"
        "%3D%22translate(32%2032)%20scale(0.86)%20translate(-32%20-32)%22%3E%3Cpath"
        "%20d%3D%22M10%2032h44%22%20stroke%3D%22%232f8f5f%22%20stroke-width%3D%224"
        "%22%20stroke-linecap%3D%22round%22%2F%3E%3Ccircle%20cx%3D%2214%22%20cy%3D"
        "%2232%22%20r%3D%227%22%20fill%3D%22%235ef2a0%22%2F%3E%3Ccircle%20cx%3D%2232"
        "%22%20cy%3D%2232%22%20r%3D%227%22%20fill%3D%22%235ef2a0%22%2F%3E%3Ccircle"
        "%20cx%3D%2250%22%20cy%3D%2232%22%20r%3D%227%22%20fill%3D%22%235ef2a0%22%2F"
        "%3E%3C%2Fg%3E%3C%2Fsvg%3E")


class Unreadable(Exception):
    pass


def env_get(key):
    if not os.access(ENV_SCRIPT, os.X_OK):
        return ""
    try:
        done = subprocess.run([ENV_SCRIPT, "get", key], capture_output=True, text=True)
    except OSError:
        return ""
    if done.returncode != 0:
        return ""
    return done.stdout.strip()


def remote_for(slug, remote):
    return remote or "https://github.com/%s.git" % slug


def read_queue(remote, namespace):
    try:
        done = subprocess.run([CLAIM_SCRIPT, "queue", remote, namespace],
                              capture_output=True, text=True)
    except OSError as error:
        raise Unreadable("cannot run %s: %s" % (CLAIM_SCRIPT, error))
    if done.returncode != 0:
        detail = (done.stdout or done.stderr or "").strip().splitlines()
        raise Unreadable(detail[0] if detail else
                         "merge-claim.sh queue exited %d" % done.returncode)
    entries = []
    for line in done.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except ValueError:
            raise Unreadable("merge-claim.sh queue printed a line that is not "
                             "JSON: %s" % line[:120])
    return entries


def gh_graphql(owner, repo, numbers):
    aliases = "\n".join("    p%d: pullRequest(number:%d){...entry}" % (n, n)
                        for n in numbers)
    query = QUERY_HEAD % (LANDED, aliases)
    if numbers:
        query += QUERY_FRAGMENT
    try:
        done = subprocess.run([GH, "api", "graphql", "-f", "query=" + query,
                               "-f", "owner=" + owner, "-f", "repo=" + repo],
                              capture_output=True, text=True)
    except OSError as error:
        raise Unreadable("cannot run %s: %s" % (GH, error))
    body = done.stdout.strip()
    if not body:
        detail = (done.stderr or "").strip().splitlines()
        raise Unreadable(detail[0] if detail else
                         "%s printed no bytes, which is not an empty result" % GH)
    try:
        parsed = json.loads(body)
    except ValueError:
        raise Unreadable("%s printed a reply that is not JSON: %s" % (GH, body[:120]))
    data = (parsed.get("data") or {}).get("repository")
    if not data:
        problems = [item.get("message", "") for item in parsed.get("errors") or []]
        raise Unreadable("; ".join(p for p in problems if p) or
                         "the reply carried no repository")
    absent = set()
    for item in parsed.get("errors") or []:
        path = item.get("path") or []
        if len(path) == 2 and isinstance(path[1], str) and path[1].startswith("p"):
            absent.add(path[1])
    return data, absent


def head_commit(request):
    nodes = ((request.get("commits") or {}).get("nodes") or [])
    return (nodes[0].get("commit") or {}) if nodes else {}


def check_rollup(request):
    rollup = head_commit(request).get("statusCheckRollup") or {}
    return ((rollup.get("contexts") or {}).get("nodes") or [])


def check_counts(request):
    pending = 0
    failed = 0
    for node in check_rollup(request):
        if node.get("__typename") == "CheckRun":
            phase = node.get("status") or ""
            verdict = node.get("conclusion") or ""
        else:
            state = node.get("state") or ""
            phase = "IN_PROGRESS" if state in ("PENDING", "EXPECTED") else "COMPLETED"
            verdict = state
        if phase != "COMPLETED":
            pending += 1
        elif verdict not in BENIGN:
            failed += 1
    return pending, failed


def classify(entry, request):
    if entry.get("abandoned"):
        return "abandoned"
    if request is None:
        return "unknown"
    if request.get("merged"):
        return "merged"
    if (request.get("state") or "") == "CLOSED":
        return "closed"
    if (request.get("mergeable") or "") == "CONFLICTING":
        return "conflict"
    pending, failed = check_counts(request)
    if failed:
        return "failing"
    if (request.get("reviewDecision") or "") == "CHANGES_REQUESTED":
        return "blocked"
    if entry.get("holding"):
        if pending and head_commit(request).get("oid") != entry.get("sha"):
            return "rebased"
        return "checking" if pending else "merging"
    return "checking" if pending else "ready"


def snapshot(slug, remote, namespace):
    owner, repo = slug.split("/", 1)
    entries = read_queue(remote_for(slug, remote), namespace)
    numbers = sorted({entry["pr"] for entry in entries
                      if isinstance(entry.get("pr"), int)})
    data, absent = gh_graphql(owner, repo, numbers)
    nodes = []
    for entry in entries:
        number = entry.get("pr")
        alias = "p%d" % number if isinstance(number, int) else ""
        request = data.get(alias) if alias and alias not in absent else None
        state = classify(entry, request)
        nodes.append({
            "position": entry.get("position"),
            "pr": number,
            "epoch": entry.get("epoch"),
            "sha": (entry.get("sha") or "")[:7],
            "holding": bool(entry.get("holding")),
            "status": state,
            "title": (request or {}).get("title", ""),
            "url": (request or {}).get("url", ""),
            "head": (head_commit(request or {}).get("oid") or "")[:7],
        })
    landed = [{"pr": item.get("number"), "title": item.get("title", ""),
               "url": item.get("url", ""), "at": item.get("mergedAt", "")}
              for item in ((data.get("pullRequests") or {}).get("nodes") or [])]
    return {
        "slug": slug,
        "namespace": namespace,
        "default_branch": (data.get("defaultBranchRef") or {}).get("name", ""),
        "depth": sum(1 for node in nodes
                     if isinstance(node["position"], int) and node["position"] > 0),
        "nodes": nodes,
        "landed": landed,
    }


def digest(document):
    body = dict(document)
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def escape(text):
    return html.escape(str(text or ""), quote=True)


def ago(epoch):
    if not isinstance(epoch, int):
        return ""
    seconds = max(0, int(time.time()) - epoch)
    if seconds < 90:
        return "just now"
    minutes = seconds // 60
    if minutes < 60:
        return "%dm" % minutes
    hours = minutes // 60
    return "%dh" % hours if hours < 36 else "%dd" % (hours // 24)


def node_label(node):
    if node["pr"] is None:
        return "no entry"
    return "#%d" % node["pr"]


def rail_html(nodes):
    if not nodes:
        return ('<p class="empty">Nothing is in the queue. A run joins only once it '
                'is ready to merge.</p>')
    cells = []
    for node in nodes:
        label = escape(node_label(node))
        inner = ('<span class="pr">%s</span>'
                 '<span class="pill">%s</span>' % (label,
                                                   escape(STATUS_LABEL[node["status"]])))
        if node["url"]:
            inner = '<a href="%s">%s</a>' % (escape(node["url"]), inner)
        cells.append('<li class="car s-%s"><span class="dot"></span>%s</li>'
                     % (escape(node["status"]), inner))
    return '<ol class="rail">%s</ol>' % "".join(cells)


def rows_html(nodes):
    rows = []
    for node in nodes:
        label = escape(node_label(node))
        if node["url"]:
            label = '<a href="%s">%s</a>' % (escape(node["url"]), label)
        title = escape(node["title"]) or "<em>no title</em>"
        waited = escape(ago(node["epoch"]))
        head = escape(node["head"] or node["sha"])
        rows.append('<tr class="s-%s">'
                    '<td class="n" data-label="Place">%s</td>'
                    '<td data-label="State"><span class="badge">%s</span></td>'
                    '<td class="ob" data-label="Change request">%s<span class="note">'
                    '%s</span></td>'
                    '<td data-label="Head"><code>%s</code></td>'
                    '<td class="wait" data-label="Waiting">%s</td></tr>'
                    % (escape(node["status"]),
                       escape(node["position"] if node["position"] else "—"),
                       escape(STATUS_LABEL[node["status"]]), label, title, head,
                       waited or "—"))
    return "\n".join(rows)


def landed_html(document):
    if not document["landed"]:
        return ""
    items = []
    for item in document["landed"]:
        label = escape("#%s" % item["pr"])
        if item["url"]:
            label = '<a href="%s">%s</a>' % (escape(item["url"]), label)
        items.append("<li>%s %s</li>" % (label, escape(item["title"])))
    return ('<section class="landed"><h2>Recently landed on %s</h2>'
            '<p class="caveat">The forge\'s own merge history. An entry leaves the '
            'queue when it is released, so this list is not a record of what the '
            'queue carried.</p><ul>%s</ul></section>'
            % (escape(document["default_branch"] or "the default branch"),
               "".join(items)))


def holder_fact(nodes):
    for node in nodes:
        if node["holding"]:
            return "%s holds the mutex" % node_label(node)
    return "nobody holds the mutex"


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<link rel="icon" type="image/svg+xml" href="%(icon)s">
<style>
  :root {
    color-scheme: light dark;
    --bg: #fbfaf8; --fg: #1b1a18; --muted: #605c56; --rule: #ddd8d0; --card: #fff;
    --accent: #7a4e22; --ok: #2f6b3a; --flight: #8a5a12; --skip: #6a6a6a;
    --alarm-fg: #8c2222; --alarm-br: #d98a8a;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #17161a; --fg: #eceaf0; --muted: #a39fab; --rule: #343040; --card: #201e26;
      --accent: #d9a86b; --ok: #7fc08c; --flight: #e0b060; --skip: #8d8a95;
      --alarm-fg: #f0a8a8; --alarm-br: #7d3236;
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
  h2 { font-size: 16px; margin: 28px 0 6px; font-weight: 650; }
  .facts { color: var(--muted); font-size: 14px; margin: 0; }
  code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px;
         background: var(--card); border: 1px solid var(--rule); border-radius: 4px;
         padding: 1px 4px; }
  .meta { color: var(--muted); font-size: 13px; margin: 14px 0 20px; }
  .empty { color: var(--muted); border: 1px solid var(--rule); background: var(--card);
           border-radius: 10px; padding: 14px 16px; margin: 18px 0; }
  .caveat { color: var(--muted); font-size: 13px; margin: 2px 0 10px; }
  ol.rail { list-style: none; display: flex; gap: 0; margin: 20px 0 10px; padding: 0;
            overflow-x: auto; scrollbar-width: thin; }
  .car { flex: 0 0 auto; position: relative; padding: 0 20px 0 0; min-width: 132px; }
  .car .dot { display: block; width: 13px; height: 13px; border-radius: 999px;
              border: 2px solid var(--rule); background: var(--card); margin: 0 0 9px; }
  .car::before { content: ""; position: absolute; left: 6px; right: 0; top: 5px;
                 height: 3px; background: var(--rule); z-index: -1; }
  .car:last-child::before { right: calc(100%% - 7px); }
  .car a { color: inherit; text-decoration: none; display: block; }
  .car .pr { display: block; font-weight: 650; font-size: 15px; }
  .car .pill { display: block; color: var(--muted); font-size: 12.5px; }
  .car.s-merging .dot, .car.s-rebased .dot { border-color: var(--flight);
                                             background: var(--flight); }
  .car.s-ready .dot { border-color: var(--ok); background: var(--ok); }
  .car.s-conflict .dot, .car.s-failing .dot, .car.s-blocked .dot,
  .car.s-abandoned .dot { border-color: var(--alarm-br); background: var(--alarm-br); }
  .car a:focus-visible { outline: 2px solid var(--accent); outline-offset: 3px; }
  .wrap { overflow-x: auto; }
  table { width: 100%%; border-collapse: collapse; font-size: 14px; }
  th, td { text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--rule);
           vertical-align: top; }
  th { font-size: 12px; text-transform: uppercase; letter-spacing: .06em;
       color: var(--muted); font-weight: 650; }
  td.n { color: var(--muted); font-variant-numeric: tabular-nums; width: 2.8em; }
  td.ob { font-weight: 560; }
  .note { display: block; font-weight: 400; color: var(--muted); font-size: 13px; }
  .badge { display: inline-block; font-size: 11.5px; text-transform: uppercase;
           letter-spacing: .05em; font-weight: 650; padding: 2px 7px;
           border-radius: 999px; border: 1px solid currentColor; white-space: nowrap; }
  tr.s-ready .badge { color: var(--ok); }
  tr.s-merging .badge, tr.s-rebased .badge, tr.s-checking .badge { color: var(--flight); }
  tr.s-conflict .badge, tr.s-failing .badge, tr.s-blocked .badge,
  tr.s-abandoned .badge { color: var(--alarm-fg); }
  tr.s-merged .badge, tr.s-closed .badge, tr.s-unknown .badge { color: var(--skip); }
  .landed ul { margin: 0; padding-left: 20px; color: var(--muted); font-size: 14px; }
  .landed li { margin: 0 0 3px; }
  a { color: inherit; text-decoration-color: var(--accent); text-underline-offset: 2px; }
  footer { margin-top: 32px; color: var(--muted); font-size: 13px; }
  .dock { position: fixed; z-index: 30; display: flex; align-items: center; gap: 8px;
          right: calc(14px + env(safe-area-inset-right, 0px));
          bottom: calc(14px + env(safe-area-inset-bottom, 0px)); }
  .dock .ago { background: var(--card); border: 1px solid var(--rule);
               border-radius: 999px; color: var(--muted); font-size: 12.5px;
               padding: 6px 11px; white-space: nowrap;
               box-shadow: 0 1px 3px rgba(0, 0, 0, .14); }
  .dock .ago:empty { display: none; }
  .dock button { min-width: 44px; min-height: 44px; border-radius: 999px;
                 cursor: pointer; background: var(--card); color: var(--fg);
                 border: 1px solid var(--rule); font: 600 14px/1 inherit;
                 padding: 0 16px; box-shadow: 0 2px 8px rgba(0, 0, 0, .18); }
  .dock button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .dock button[aria-busy="true"] { color: var(--muted); }
  @media (max-width: 760px) {
    .wrap { overflow-x: visible; }
    table, tbody, tr, td { display: block; width: 100%%; }
    thead { position: absolute; width: 1px; height: 1px; overflow: hidden;
            clip: rect(0 0 0 0); }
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
  }
  @media print { .dock { display: none; } }
</style>
</head>
<body>
<main>
<header>
  <div class="kicker">Merge queue</div>
  <h1>%(slug)s</h1>
  <p class="facts">%(facts)s</p>
</header>

%(rail)s

<div class="wrap">
<table>
  <thead><tr><th>Place</th><th>State</th><th>Change request</th><th>Head</th>
  <th>Waiting</th></tr></thead>
  <tbody>
%(rows)s
  </tbody>
</table>
</div>

%(landed)s

<p class="meta" id="stamp" data-at="%(at)s">updated %(stamp)s</p>
<footer>Runs rewrite this page as they join, take the mutex, merge the base in and
release. It is only as fresh as its last writer, so the stamp above is the reading
that matters.</footer>
</main>

<div class="dock">
  <span class="ago" id="ago" aria-live="polite"></span>
  <button type="button" id="refresh">Refresh</button>
</div>

<script type="application/json" id="merge-queue">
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
    if (!fresh) { throw new Error("the reply carried no queue"); }
    var block = parsed.getElementById("merge-queue");
    var here = document.getElementById("merge-queue");
    main.innerHTML = fresh.innerHTML;
    if (block && here) { here.textContent = block.textContent; }
    if (parsed.title) { document.title = parsed.title; }
  }

  var busy = false;
  function refresh(manual) {
    if (busy) { return; }
    busy = true;
    button.setAttribute("aria-busy", "true");
    if (manual) { ago.textContent = "checking"; }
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
        busy = false;
        button.removeAttribute("aria-busy");
        if (manual) { location.reload(); return; }
        ago.textContent = "unreachable";
      });
  }

  button.addEventListener("click", function () { refresh(true); });
  paint();
  setInterval(paint, 20000);
  setInterval(function () { refresh(false); }, 60000);
})();
</script>
</body>
</html>
"""


def render(document, stamp=None, at=None):
    if stamp is None:
        stamp = time.strftime("%Y-%m-%d %H:%M:%S %Z")
    if at is None:
        at = int(time.time())
    nodes = document["nodes"]
    facts = ["namespace <code>%s</code>" % escape(document["namespace"])]
    facts.append("%d in the queue" % len(nodes))
    facts.append(escape(holder_fact(nodes)))
    return PAGE % {
        "title": "%s merge queue" % document["slug"],
        "icon": ICON,
        "slug": escape(document["slug"]),
        "facts": " · ".join(facts),
        "rail": rail_html(nodes),
        "rows": rows_html(nodes),
        "landed": landed_html(document),
        "stamp": escape(stamp),
        "at": at,
        "json": json.dumps(document, indent=2).replace("</", "<\\/"),
    }


def cache_path(slug):
    return os.path.join(CACHE_DIR, slug.replace("/", "__") + ".json")


def cached(slug):
    try:
        with open(cache_path(slug), encoding="utf-8") as handle:
            held = json.load(handle)
    except (OSError, ValueError):
        return {}
    return held if isinstance(held, dict) else {}


def remember(slug, url, mark):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(cache_path(slug), "w", encoding="utf-8") as handle:
            json.dump({"url": url, "digest": mark}, handle)
    except OSError:
        pass


def send(slug, page, update):
    command = [PUBLISH_SCRIPT, page, "--purpose", PURPOSE, "--expires", EXPIRES,
               "--title", "%s merge queue" % slug, "--description", "merge queue"]
    if update:
        command += ["--update", update]
    try:
        done = subprocess.run(command, capture_output=True, text=True)
    except OSError as error:
        print("cannot run %s: %s" % (PUBLISH_SCRIPT, error), file=sys.stderr)
        return ABSENT, ""
    if done.stderr:
        sys.stderr.write(done.stderr)
    if done.returncode != 0:
        sys.stdout.write(done.stdout)
        return done.returncode, ""
    url = ""
    for line in done.stdout.splitlines():
        candidate = line.strip()
        if re.match(r"^https?://\S+$", candidate):
            url = candidate
    if not url:
        sys.stdout.write(done.stdout)
        print("the publisher printed no url", file=sys.stderr)
        return 1, ""
    return 0, url


def hash_of(url):
    return url.rstrip("/").rsplit("/", 1)[-1]


def readme_page(slug):
    owner, repo = slug.split("/", 1)
    try:
        done = subprocess.run([GH, "api", "repos/%s/%s/readme" % (owner, repo)],
                              capture_output=True, text=True)
    except OSError as error:
        raise Unreadable("cannot run %s: %s" % (GH, error))
    if done.returncode != 0 or not done.stdout.strip():
        detail = (done.stderr or "").strip().splitlines()
        raise Unreadable(detail[0] if detail else
                         "could not read %s's README" % slug)
    try:
        body = json.loads(done.stdout)
    except ValueError:
        raise Unreadable("%s's README reply is not JSON" % slug)
    raw = body.get("content") or ""
    try:
        text = base64.b64decode(raw).decode("utf-8", "replace")
    except (ValueError, TypeError):
        raise Unreadable("%s's README content did not decode" % slug)
    found = MARKER.findall(text)
    if len(found) > 1:
        raise Unreadable("%s's README carries %d merge-queue links; refusing to "
                         "guess which page is this repository's"
                         % (slug, len(found)))
    return found[0] if found else ""


def namespace_or_absent():
    namespace = env_get("merge_claim_label")
    if not namespace:
        print("merge_claim_label is empty, so this forge serializes merges itself "
              "and there is no queue to show.", file=sys.stderr)
        return None
    return namespace


def write_page(document, out):
    path = out
    if not path:
        handle, path = tempfile.mkstemp(prefix="merge-queue-", suffix=".html")
        os.close(handle)
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(render(document))
    return path


def check_slug(slug):
    if not SLUG.match(slug):
        print("%r is not an owner/name slug" % slug, file=sys.stderr)
        return False
    return True


def cmd_render(args):
    namespace = namespace_or_absent()
    if namespace is None:
        return ABSENT
    if not check_slug(args.slug):
        return 2
    try:
        document = snapshot(args.slug, args.remote, namespace)
    except Unreadable as error:
        print("QUEUE ERROR %s" % error, file=sys.stderr)
        return 1
    print(write_page(document, args.out))
    return 0


def cmd_publish(args):
    namespace = namespace_or_absent()
    if namespace is None:
        return ABSENT
    if not check_slug(args.slug):
        return 2
    page = args.page
    if not page:
        try:
            page = readme_page(args.slug)
        except Unreadable as error:
            print("QUEUE ERROR %s" % error, file=sys.stderr)
            return 1
    if not page:
        print("no merge-queue page for %s: its README names none, and publish "
              "never mints one. run `register %s` to create it."
              % (args.slug, args.slug), file=sys.stderr)
        return ABSENT
    try:
        document = snapshot(args.slug, args.remote, namespace)
    except Unreadable as error:
        print("QUEUE ERROR %s" % error, file=sys.stderr)
        return 1
    mark = digest(document)
    held = cached(args.slug)
    if held.get("url") == page and held.get("digest") == mark:
        print("unchanged: %s" % page)
        return 0
    path = write_page(document, args.out)
    status, url = send(args.slug, path, hash_of(page))
    if not args.out:
        os.unlink(path)
    if status != 0:
        return status
    remember(args.slug, url, mark)
    print("queue_page=%s" % url)
    return 0


def cmd_register(args):
    namespace = namespace_or_absent()
    if namespace is None:
        return ABSENT
    worst = 0
    for slug in args.slugs:
        if not check_slug(slug):
            worst = 2
            continue
        try:
            document = snapshot(slug, args.remote, namespace)
        except Unreadable as error:
            print("QUEUE ERROR %s %s" % (slug, error), file=sys.stderr)
            worst = worst or 1
            continue
        path = write_page(document, "")
        status, url = send(slug, path, "")
        os.unlink(path)
        if status != 0:
            worst = worst or status
            continue
        remember(slug, url, digest(document))
        print("%s -> %s" % (slug, url))
    return worst


RULES = """queue.py - the merge queue is a page, and every write is a whole snapshot.

what it does

  reads merge-claim.sh queue for one repository, asks the forge for every listed
  change request in ONE batched graphql call, derives a status per entry, and
  publishes the whole page. it never reads the previous page back: the store has
  no compare-and-swap, so concurrent writers are last-writer-wins and that is
  only safe because each write is complete.

  the residual that leaves: a slow render that read earlier can land after a
  newer one, so the page can go backwards until the next write.

subcommands

  render <slug>                  write the html and print its path        text
  publish <slug>                 render, then publish over the page the
                                 repository's README names                text
  register <slug>...             create a page per slug and print
                                 `<slug> -> <url>`                        text
  rules                          this text                                text
  help                           usage                                    text

exit status

  0   done, or `unchanged: <url>` when the snapshot matches the last one
      this machine published there
  3   merge_claim_label is empty, so this forge serializes merges itself;
      or publish found no page for the repository, which is an ordinary
      answer and never a reason to mint one
  1   the queue or the forge could not be read
  2   the slug is not owner/name

where the page's identity lives

  the repository's own README, as a `**Merge queue:** <url>` line. that file is
  private on every repository but one, and it is the only place every machine
  can read and the world cannot - a registry tracked in this repository would
  publish every private repository's name beside a public capability url.
  `register` is the only path that creates a page, so a README read that fails
  can never mint a second page for a repository that already has one.

the status ladder, first match wins

  abandoned unknown merged closed conflict failing blocked rebased merging
  checking ready

  merged and closed sit ABOVE conflict because a merged change request reads
  mergeable UNKNOWN - measured. an absent reviewDecision is no verdict rather
  than a blocker. rebased is the holder whose head has moved past its queue
  entry's sha with checks still running, which is the only rung that says why a
  pipeline is running again.

the trap in the batched call

  one alias naming a change request that no longer exists makes gh exit 1 with
  data FULLY POPULATED and every other alias resolved - measured against this
  forge. so the reply is judged by parsing stdout and mapping each errors[].path
  back to its alias, never by the exit status, and that entry reads `unknown`.

environment overrides, for the checker

  SKILL_ENV MERGE_CLAIM PUBLISH_ARTIFACT GH QUEUE_CACHE
"""


def main():
    parent = argparse.ArgumentParser(add_help=False)
    parser = argparse.ArgumentParser(prog="queue.py", add_help=True,
                                     parents=[parent])
    subs = parser.add_subparsers(dest="command")

    one = subs.add_parser("render")
    one.add_argument("slug")
    one.add_argument("--remote", default="")
    one.add_argument("--out", default="")

    two = subs.add_parser("publish")
    two.add_argument("slug")
    two.add_argument("--remote", default="")
    two.add_argument("--page", default="")
    two.add_argument("--out", default="")

    three = subs.add_parser("register")
    three.add_argument("slugs", nargs="+")
    three.add_argument("--remote", default="")

    subs.add_parser("rules")

    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES.strip())
        return 0
    if len(sys.argv) < 2 or sys.argv[1] in ("help", "-h", "--help"):
        parser.print_help()
        print("\nRun `queue.py rules` for what this owns and why.")
        return 0

    args = parser.parse_args()
    if args.command == "render":
        return cmd_render(args)
    if args.command == "publish":
        return cmd_publish(args)
    if args.command == "register":
        return cmd_register(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
