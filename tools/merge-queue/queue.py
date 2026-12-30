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
import urllib.parse

HOME = os.path.expanduser("~")
ENV_SCRIPT = os.environ.get("SKILL_ENV",
                            os.path.join(HOME, ".claude", "scripts", "skill-env.sh"))
CLAIM_SCRIPT = os.environ.get("MERGE_CLAIM",
                              os.path.join(HOME, ".claude", "scripts", "merge-claim.sh"))
PUBLISH_SCRIPT = os.environ.get("PUBLISH_ARTIFACT",
                                os.path.join(HOME, ".claude", "scripts",
                                             "publish-artifact.sh"))
if os.environ.get("PAGE_KIT"):
    KIT_DIRS = [os.environ["PAGE_KIT"]]
else:
    KIT_DIRS = [os.path.join(HOME, ".claude", "scripts"),
                os.environ.get("PAGE_KIT_FALLBACK",
                               os.path.dirname(os.path.realpath(PUBLISH_SCRIPT)))]
sys.path[:0] = KIT_DIRS
try:
    import pagekit
except ImportError:
    pagekit = None
CACHE_DIR = os.environ.get("QUEUE_CACHE", os.path.join(HOME, ".claude", "merge-queue"))
GH = os.environ.get("GH", "gh")
TIMEOUT = int(os.environ.get("QUEUE_TIMEOUT", "60"))

ABSENT = 3
BROKEN = 4
EXPIRES = "never"
PURPOSE = "queue"
MARKER = re.compile(r"^[ \t]*(?:[-*+][ \t]+)?\*\*Merge queue:\*\*[ \t]+(\S.*?)[ \t]*$",
                    re.MULTILINE)
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
URL = re.compile(r"https?://[^\s<>()\[\]]+")
TRAILING = ".,;:!?'\""
SLUG = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
ALIAS = re.compile(r"^p\d+$")
LANDED = 5
LANDED_FETCH = 40
CHECKS = 100

STATUS_LABEL = {
    "abandoned": "holder with no entry",
    "unknown": "unknown",
    "merged": "merged",
    "closed": "closed",
    "conflict": "conflict",
    "failing": "checks failing",
    "blocked": "changes requested",
    "draft": "draft",
    "rebased": "rebased, CI re-running",
    "behind": "behind its base",
    "merging": "merging",
    "checking": "checks running",
    "ready": "ready",
}

STATUS_TONE = {
    "abandoned": "alarm",
    "unknown": "idle",
    "merged": "ok",
    "closed": "skip",
    "conflict": "alarm",
    "failing": "alarm",
    "blocked": "alarm",
    "draft": "skip",
    "rebased": "flight",
    "behind": "flight",
    "merging": "flight",
    "checking": "flight",
    "ready": "ok",
}

BENIGN = ("SUCCESS", "NEUTRAL", "SKIPPED")

QUERY_HEAD = """query($owner:String!,$repo:String!){
  repository(owner:$owner,name:$repo){
    defaultBranchRef{name}
    pullRequests(states:MERGED,first:%d,orderBy:{field:UPDATED_AT,direction:DESC}){
      nodes{number title url mergedAt baseRefName}
    }
%s
  }
}
"""

QUERY_FRAGMENT = """fragment entry on PullRequest{
  number title url state merged mergeable mergeStateStatus reviewDecision isDraft
  commits(last:1){nodes{commit{oid
    statusCheckRollup{contexts(first:%d){totalCount nodes{__typename
      ... on CheckRun{name status conclusion}
      ... on StatusContext{context state}}}}}}}
}
""" % CHECKS

class Unreadable(Exception):
    pass


def env_get(key):
    if not os.path.exists(ENV_SCRIPT):
        raise Unreadable("%s is not installed" % ENV_SCRIPT)
    if not os.access(ENV_SCRIPT, os.X_OK):
        raise Unreadable("%s is not executable" % ENV_SCRIPT)
    try:
        done = subprocess.run([ENV_SCRIPT, "get", key], capture_output=True,
                              text=True, timeout=TIMEOUT,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as error:
        raise Unreadable("cannot run %s: %s" % (ENV_SCRIPT, error))
    if done.returncode != 0:
        raise Unreadable("%s get %s exited %d" % (ENV_SCRIPT, key, done.returncode))
    return done.stdout.strip()


def remote_for(slug, remote):
    return remote or "https://github.com/%s.git" % slug


def read_queue(remote, namespace):
    try:
        done = subprocess.run([CLAIM_SCRIPT, "queue", remote, namespace],
                              capture_output=True, text=True, timeout=TIMEOUT,
                              stdin=subprocess.DEVNULL,
                              env=dict(os.environ, GIT_TERMINAL_PROMPT="0"))
    except (OSError, subprocess.SubprocessError) as error:
        raise Unreadable("cannot run %s: %s" % (CLAIM_SCRIPT, error))
    if done.returncode != 0:
        said = " ".join((done.stderr or done.stdout).split())
        raise Unreadable("could not read the queue: %s"
                         % (said or "merge-claim.sh queue exited %d"
                            % done.returncode))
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
    query = QUERY_HEAD % (LANDED_FETCH, aliases)
    if numbers:
        query += QUERY_FRAGMENT
    try:
        done = subprocess.run([GH, "api", "graphql", "-f", "query=" + query,
                               "-f", "owner=" + owner, "-f", "repo=" + repo],
                              capture_output=True, text=True, timeout=TIMEOUT,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as error:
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
        if len(path) >= 2 and isinstance(path[1], str) and ALIAS.match(path[1]):
            absent.add(path[1])
    return data, absent


def head_commit(request):
    nodes = ((request.get("commits") or {}).get("nodes") or [])
    return ((nodes[0] or {}).get("commit") or {}) if nodes else {}


def check_rollup(request):
    rollup = head_commit(request).get("statusCheckRollup") or {}
    return (rollup.get("contexts") or {})


def check_counts(request):
    pending = 0
    failed = 0
    nodes = [node for node in (check_rollup(request).get("nodes") or []) if node]
    for node in nodes:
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
    return pending, failed, bool(head_commit(request))


def check_totals(request):
    contexts = check_rollup(request)
    read = len([node for node in (contexts.get("nodes") or []) if node])
    total = contexts.get("totalCount")
    return read, total if isinstance(total, int) else read


def classify(entry, request):
    if entry.get("abandoned"):
        return "abandoned"
    if request is None:
        return "unknown"
    if request.get("merged"):
        return "merged"
    if (request.get("state") or "") == "CLOSED":
        return "closed"
    merge_state = request.get("mergeStateStatus") or ""
    if (request.get("mergeable") or "") == "CONFLICTING" or merge_state == "DIRTY":
        return "conflict"
    pending, failed, answered = check_counts(request)
    if not answered:
        return "unknown"
    if failed:
        return "failing"
    if (request.get("reviewDecision") or "") == "CHANGES_REQUESTED":
        return "blocked"
    if request.get("isDraft"):
        return "draft"
    if entry.get("holding"):
        if pending and head_commit(request).get("oid") != entry.get("sha"):
            return "rebased"
        if pending:
            return "checking"
        return "behind" if merge_state == "BEHIND" else "merging"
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
        read, total = check_totals(request or {})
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
            "checks_read": read,
            "checks_total": total,
        })
    branch = (data.get("defaultBranchRef") or {}).get("name", "")
    merged = [item for item
              in ((data.get("pullRequests") or {}).get("nodes") or []) if item]
    if branch:
        merged = [item for item in merged if item.get("baseRefName") == branch]
    merged.sort(key=lambda item: item.get("mergedAt") or "", reverse=True)
    landed = [{"pr": item.get("number"), "title": item.get("title", ""),
               "url": item.get("url", ""), "at": item.get("mergedAt", "")}
              for item in merged[:LANDED]]
    return {
        "slug": slug,
        "namespace": namespace,
        "default_branch": branch,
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


def waited(epoch):
    if not isinstance(epoch, int):
        return ""
    try:
        moment = time.gmtime(epoch)
    except (OverflowError, OSError, ValueError):
        return ""
    return '<time datetime="%s" data-age="%d">%s</time>' % (
        time.strftime("%Y-%m-%dT%H:%M:%SZ", moment), epoch,
        time.strftime("since %Y-%m-%d %H:%M UTC", moment))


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
        tone = STATUS_TONE[node["status"]]
        inner = ('<span class="pr">%s</span>%s'
                 % (label, pagekit.chip(tone, STATUS_LABEL[node["status"]])))
        if node["url"]:
            inner = '<a href="%s">%s</a>' % (escape(node["url"]), inner)
        cells.append('<li class="car s-%s k-%s">%s%s</li>'
                     % (escape(node["status"]), tone,
                        pagekit.node(node["position"] or "·"), inner))
    return '<ol class="rail">%s</ol>' % "".join(cells)


def clipped_checks(node):
    total = node.get("checks_total") or 0
    read = node.get("checks_read") or 0
    if total <= read:
        return ""
    return ('<span class="trunc">%d of %d checks read</span>'
            % (read, total))


def rows_html(nodes):
    rows = []
    for node in nodes:
        label = escape(node_label(node))
        if node["url"]:
            label = '<a href="%s">%s</a>' % (escape(node["url"]), label)
        title = escape(node["title"]) or "<em>no title</em>"
        since = waited(node["epoch"])
        head = escape(node["head"] or node["sha"])
        rows.append('<tr class="s-%s">'
                    '<td class="n" data-label="Place">%s</td>'
                    '<td data-label="State">%s%s</td>'
                    '<td class="ob" data-label="Change request">%s'
                    '<span class="subject">%s</span></td>'
                    '<td data-label="Head"><code>%s</code></td>'
                    '<td class="wait" data-label="Waiting">%s</td></tr>'
                    % (escape(node["status"]),
                       escape(node["position"] if node["position"] else "—"),
                       pagekit.chip(STATUS_TONE[node["status"]],
                                    STATUS_LABEL[node["status"]]),
                       clipped_checks(node), label, title, head, since or "—"))
    return "\n".join(rows)


def landed_html(document):
    if not document["landed"]:
        return ""
    items = []
    for item in document["landed"]:
        label = escape("#%s" % item["pr"])
        if item["url"]:
            label = '<a href="%s">%s</a>' % (escape(item["url"]), label)
        when = escape((item["at"] or "")[:10])
        items.append('<li>%s %s<span class="when">%s</span></li>'
                     % (label, escape(item["title"]), when))
    return ('<section class="landed"><h2>Recently landed on %s</h2>'
            '<p class="caveat">The forge\'s own merge history. An entry leaves the '
            'queue when it is released, so this list is not a record of what the '
            'queue carried.</p><ul>%s</ul></section>'
            % (escape(document["default_branch"] or "the default branch"),
               "".join(items)))


def holder_fact(nodes):
    for node in nodes:
        if not node["holding"]:
            continue
        if node["pr"] is None:
            return "an unmatched holder ref holds the mutex"
        return "#%d holds the mutex" % node["pr"]
    return "nobody holds the mutex"


def render(document, stamp=None, at=None):
    at = int(time.time()) if at is None else at
    if stamp is None:
        stamp = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(at))
    nodes = document["nodes"]
    facts = ["namespace <code>%s</code>" % escape(document["namespace"])]
    facts.append("%d in the queue" % document["depth"])
    facts.append(escape(holder_fact(nodes)))
    body = "\n".join([
        '<div class="head">',
        "  <h1>%s</h1>" % escape(document["slug"]),
        '  <p class="facts">%s</p>' % " · ".join(facts),
        "</div>",
        rail_html(nodes),
        '<div class="wrap">',
        "<table>",
        "  <thead><tr><th>Place</th><th>State</th><th>Change request</th><th>Head</th>"
        "<th>Waiting</th></tr></thead>",
        "  <tbody>",
        rows_html(nodes),
        "  </tbody>",
        "</table>",
        "</div>",
        landed_html(document),
        '<p class="meta" id="stamp" data-at="%d">updated <time datetime="%s" '
        'data-local>%s</time></p>' % (at, time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                       time.gmtime(at)), escape(stamp)),
        "<footer>Runs and watchers rewrite this page as the queue moves. A snapshot "
        "that matches the last one written here is not published again, so the stamp "
        "above is when the queue last changed, not when anything last looked.</footer>",
    ])
    return pagekit.page("queue", "%s merge queue" % document["slug"], body,
                        [("merge-queue", json.dumps(document, indent=2, sort_keys=True)
                          .replace("<", "\\u003c"))])


def cache_path(slug):
    return os.path.join(CACHE_DIR,
                        urllib.parse.quote(slug, safe="") + ".json")


def cached(slug):
    try:
        with open(cache_path(slug), encoding="utf-8") as handle:
            held = json.load(handle)
    except (OSError, ValueError):
        return {}
    return held if isinstance(held, dict) else {}


def remember(slug, page, mark):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(cache_path(slug), "w", encoding="utf-8") as handle:
            json.dump({"url": page, "digest": mark}, handle)
    except OSError:
        pass


def send(slug, page, update):
    command = [PUBLISH_SCRIPT, page, "--purpose", PURPOSE, "--expires", EXPIRES,
               "--title", "%s merge queue" % slug, "--description", "merge queue"]
    if update:
        command += ["--update", update]
    try:
        done = subprocess.run(command, capture_output=True, text=True,
                              timeout=TIMEOUT, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as error:
        print("cannot run %s: %s" % (PUBLISH_SCRIPT, error), file=sys.stderr)
        return BROKEN, ""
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


def clean_url(url):
    return url.strip().rstrip(TRAILING)


def hash_of(url):
    return clean_url(url).rstrip("/").rsplit("/", 1)[-1]


def unfenced(text):
    kept = []
    fence = ""
    for line in text.split("\n"):
        found = FENCE.match(line)
        run, rest = found.groups() if found else ("", "")
        if fence:
            if run[:1] == fence[0] and len(run) >= len(fence) and not rest.strip():
                fence = ""
        elif run and not (run[0] == "`" and "`" in rest):
            fence = run
        else:
            kept.append(line)
    return "\n".join(kept)


def readme_text(slug):
    owner, repo = slug.split("/", 1)
    try:
        done = subprocess.run([GH, "api", "repos/%s/%s/readme" % (owner, repo)],
                              capture_output=True, text=True, timeout=TIMEOUT,
                              stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as error:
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
        return base64.b64decode(raw).decode("utf-8", "replace")
    except (ValueError, TypeError):
        raise Unreadable("%s's README content did not decode" % slug)


def readme_page(slug, text):
    lines = MARKER.findall(unfenced(text))
    if len(lines) > 1:
        raise Unreadable("%s's README carries %d **Merge queue:** lines outside "
                         "fenced code blocks; refusing to guess which page is "
                         "this repository's"
                         % (slug, len(lines)))
    if not lines:
        return ""
    found = URL.search(lines[0])
    if not found:
        raise Unreadable("%s's README has a **Merge queue:** line with no http(s) "
                         "url on it: %s" % (slug, lines[0][:120]))
    return clean_url(found.group(0))


def resolve_namespace():
    try:
        namespace = env_get("merge_claim_label")
    except Unreadable as error:
        print("QUEUE ERROR %s. that is a broken install on this machine, not a "
              "forge with a merge queue of its own, so the page is worth "
              "retrying" % error, file=sys.stderr)
        return "", BROKEN
    if not namespace:
        print("merge_claim_label is empty, so this forge serializes merges itself "
              "and there is no queue to show.", file=sys.stderr)
        return "", ABSENT
    return namespace, 0


def write_page(document, out, at=None):
    body = render(document, at=at)
    path = out
    if not path:
        handle, path = tempfile.mkstemp(prefix="merge-queue-", suffix=".html")
        os.close(handle)
    with open(path, "w", encoding="utf-8") as stream:
        stream.write(body)
    return path


def check_slug(slug):
    if not SLUG.match(slug):
        print("%r is not an owner/name slug" % slug, file=sys.stderr)
        return False
    return True


def kit_missing():
    if pagekit is not None:
        return 0
    print("QUEUE ERROR pagekit.py is not in %s. the page's markup and styles live "
          "there; re-run install.sh to link it, or set PAGE_KIT to the directory "
          "holding it" % " or ".join(KIT_DIRS), file=sys.stderr)
    return BROKEN


def cmd_render(args):
    namespace, code = resolve_namespace()
    if code:
        return code
    if kit_missing():
        return BROKEN
    if not check_slug(args.slug):
        return 2
    try:
        document = snapshot(args.slug, args.remote, namespace)
    except Unreadable as error:
        print("QUEUE ERROR %s" % error, file=sys.stderr)
        return 1
    print(write_page(document, args.out, args.at))
    return 0


def cmd_publish(args):
    namespace, code = resolve_namespace()
    if code:
        return code
    if kit_missing():
        return BROKEN
    if not check_slug(args.slug):
        return 2
    page = clean_url(args.page)
    if not page:
        try:
            page = readme_page(args.slug, readme_text(args.slug))
        except Unreadable as error:
            print("QUEUE ERROR %s" % error, file=sys.stderr)
            return 1
    if not page:
        print("no merge-queue page for %s: no `**Merge queue:** <url>` line "
              "outside a fenced code block in its README, and publish never "
              "mints one. check that line's spelling, and that it is not inside "
              "a fence, before concluding the page does not exist: minting a "
              "second page for a repository cannot be undone."
              % args.slug, file=sys.stderr)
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
    remember(args.slug, page, mark)
    print("queue_page=%s" % url)
    return 0


def cmd_register(args):
    namespace, code = resolve_namespace()
    if code:
        return code
    if kit_missing():
        return BROKEN
    worst = 0
    seen = set()
    for slug in args.slugs:
        if not check_slug(slug):
            worst = 2
            continue
        if slug in seen:
            print("%s is named twice; register creates one page per slug and the "
                  "store has no delete" % slug, file=sys.stderr)
            worst = worst or 1
            continue
        seen.add(slug)
        try:
            text = readme_text(slug)
            standing = readme_page(slug, text)
        except Unreadable as error:
            print("QUEUE ERROR %s cannot be registered because its README could "
                  "not be read, so whether it already has a page is unknown. the "
                  "README is where the url goes, so add one first: %s"
                  % (slug, error), file=sys.stderr)
            worst = worst or 1
            continue
        if standing:
            print("%s already has a merge-queue page at %s; registering would "
                  "mint a second one and the store has no delete"
                  % (slug, standing), file=sys.stderr)
            worst = worst or 1
            continue
        fenced = [line for line in MARKER.findall(text) if URL.search(line)]
        if fenced:
            print("%s's README carries a **Merge queue:** url inside a fenced code "
                  "block: %s. if that is this repository's page, move the line out "
                  "of the fence; registering would mint a second one and the store "
                  "has no delete" % (slug, fenced[0][:120]), file=sys.stderr)
            worst = worst or 1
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
  4   a script this depends on is missing, unreadable or could not be run:
      skill-env.sh or publish-artifact.sh. a BROKEN INSTALL, never a forge
      that serializes merges itself - the two read identically at 3, and a
      caller that drops the page on 3 would drop it for good
  1   the queue or the forge could not be read
  2   the slug is not owner/name

where the page's identity lives

  the repository's own README, as a `**Merge queue:** <url>` line. that file is
  private on every repository but one, and it is the only place every machine
  can read and the world cannot - a registry tracked in this repository would
  publish every private repository's name beside a public capability url.
  `register` is the only path that creates a page, so a README read that fails
  can never mint a second page for a repository that already has one. register
  reads the README FIRST and refuses a repository that already names a page,
  refuses a slug it was handed twice, and refuses when the README cannot be read
  at all - the store has no delete, so an unprovable absence is not an absence.

  the line is matched loosely, because a formatting choice must never be
  answered by minting a second page: a `- ` list prefix, an autolink <url>, a
  markdown link, and trailing punctuation or a trailing ` (public)` all resolve
  to the same page. MORE THAN ONE such LINE is still refused rather than
  resolved. trailing punctuation is stripped from the url itself, so a sentence
  ending in a full stop cannot send `--update <hash>.`, which is not an
  artifact.

  a line inside a fenced code block is not a marker: it is the format being
  documented, and counting it refused every publish for a README that shows
  the format beside its own line. fences follow CommonMark - ``` or ~~~, three
  or more, indented at most three spaces, an info string on the opener only,
  closed by a bare run of the same character at least as long, and an
  unclosed fence runs to the end of the file. a README whose only marker is
  fenced names no page, so publish exits 3. register still refuses a fenced
  line that carries a url, because a real line pasted into a fence would
  otherwise mint a second page.

the status ladder, first match wins

  abandoned unknown merged closed conflict failing blocked draft rebased behind
  merging checking ready

  merged and closed sit ABOVE conflict because a merged change request reads
  mergeable UNKNOWN - measured. an absent reviewDecision is no verdict rather
  than a blocker. rebased is the holder whose head has moved past the one it was
  enqueued on with checks still running, which is the only rung that says why a
  pipeline is running again. behind is the holder whose checks are green and
  whose mergeStateStatus is BEHIND: it is not landing, it has a base to merge
  in first. mergeStateStatus BEHIND is read for the HOLDER ONLY - every waiting
  entry goes BEHIND the moment the one ahead merges, so a rung for it would
  turn the whole queue amber in the healthy state. DIRTY folds into conflict,
  and UNKNOWN or an absent field says nothing.

  `abandoned` is the ref state, not a verdict on the run: merge-claim.sh reads
  the queue and the holder in two ls-remote calls, and re-reads the queue after
  the holder whenever the first read lacks the holder's sha, so a run that
  enqueues and acquires between the first two reads is listed as holding. only
  a holder absent from both queue reads is abandoned - the same resolution
  prune uses, so the page and the pruner agree. the badge reads `holder with no
  entry` and advises nothing.

the trap in the batched call

  one alias naming a change request that no longer exists makes gh exit 1 with
  data FULLY POPULATED and every other alias resolved - measured against this
  forge. so the reply is judged by parsing stdout and mapping each errors[].path
  back to its alias, never by the exit status, and that entry reads `unknown`.

  an errors[].path reaching INTO an alias counts too, not only the alias itself.
  graphql nulls the failing field and leaves the alias a populated dict, so a
  path of ["repository","p11","commits",...] with a null statusCheckRollup used
  to render `merging` - "holds the mutex and is landing now" - on a reply that
  carried no check data. any path whose second element is an alias makes that
  entry `unknown`, and a nulled list element is skipped rather than dereferenced.

  contexts are read %d at a time. the page prints `<read> of <total> checks read`
  on any entry the forge truncated, because check 101 cannot make an entry fail
  and a silent cap reads as a clean pipeline.

the recently-landed section is sorted here, not by the forge

  PullRequestOrderField has no MERGED_AT, so the query over-fetches in
  UPDATED_AT order, drops every merge whose baseRefName is not the default
  branch, sorts on mergedAt and keeps the newest five. without the sort a
  request merged months ago that picked up a comment displaced one merged an
  hour ago; without the filter a stack member merged into another member's
  branch was listed under the default branch's own heading, which this
  account's autopilot produces on every stack.

  the residual: a burst of activity on more than the fetched page of older
  merges can still push a recent one out of the window. the rendered merge date
  is what lets a reader see it.

every subprocess is bounded

  skill-env.sh, merge-claim.sh, gh and publish-artifact.sh each run under
  QUEUE_TIMEOUT seconds with stdin closed, and merge-claim.sh runs with
  GIT_TERMINAL_PROMPT=0: it shells out to git ls-remote, and a credential helper
  with no token blocks on a prompt forever. the watcher calls publish inline in
  its poll loop, where one stalled child stops it reporting anything at all.

the page is a pure function of the snapshot and its instant

  the markup and the styles come from pagekit.py, shared with the run
  checklist and the plan page. PAGE_KIT names its directory outright; unset,
  ~/.claude/scripts is tried, then the directory publish-artifact.sh resolves
  to through its symlink (PAGE_KIT_FALLBACK overrides that second place). a
  missing kit is exit 4 rather than a page in some other style. no relative time is written into the html: each
  row carries its epoch and the browser ages it, so `render --at <epoch>` gives
  the same bytes for the same snapshot on any machine, locale or time zone.

environment overrides, for the checker

  SKILL_ENV MERGE_CLAIM PUBLISH_ARTIFACT GH QUEUE_CACHE QUEUE_TIMEOUT PAGE_KIT
  PAGE_KIT_FALLBACK
""" % CHECKS


def main():
    parent = argparse.ArgumentParser(add_help=False)
    parser = argparse.ArgumentParser(prog="queue.py", add_help=True,
                                     parents=[parent])
    subs = parser.add_subparsers(dest="command")

    one = subs.add_parser("render")
    one.add_argument("slug")
    one.add_argument("--remote", default="")
    one.add_argument("--out", default="")
    one.add_argument("--at", type=int, default=None)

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
