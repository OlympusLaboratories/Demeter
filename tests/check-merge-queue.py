#!/usr/bin/env python3

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_discovery import discover, merge_claim_label, vacuous

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.environ.get("QUEUE_SCRIPT",
                        os.path.join(REPO, "tools", "merge-queue", "queue.py"))
CLAIM = "scripts/merge-claim.sh"
NAMESPACE = "merging"
BLOCK = re.compile(r'<script type="application/json" id="merge-queue">(.*?)</script>',
                   re.DOTALL)

CLAUSE = re.compile(r"merge-queue page|merge queue page|queue\.py", re.I)

SECTION_OPEN = re.compile(r"^\s*<!--\s*profile-only:\s*(.+?)\s*-->\s*$")
SECTION_CLOSE = re.compile(r"^\s*<!--\s*end profile-only\s*-->\s*$")

PROSE = ("autopilot/SKILL.md", "pause/SKILL.md", "unpause/SKILL.md")

STUB_GH = '''#!/usr/bin/env python3
import json
import os
import sys

store = os.environ["STUB_DIR"]
args = sys.argv[1:]
with open(os.path.join(store, "gh.argv"), "a", encoding="utf-8") as handle:
    handle.write("\\u001f".join(args) + "\\n")

if args[:2] == ["api", "graphql"]:
    name = "graphql"
elif len(args) >= 2 and args[0] == "api" and args[1].endswith("/readme"):
    name = "readme"
else:
    sys.stderr.write("stub gh: unexpected call\\n")
    sys.exit(9)

body = os.path.join(store, name + ".json")
if not os.path.exists(body):
    sys.stderr.write("stub gh: no %s fixture\\n" % name)
    sys.exit(1)
with open(body, encoding="utf-8") as handle:
    sys.stdout.write(handle.read())
code = os.path.join(store, name + ".exit")
if os.path.exists(code):
    with open(code, encoding="utf-8") as handle:
        sys.exit(int(handle.read().strip() or "0"))
sys.exit(0)
'''

STUB_PUBLISH = '''#!/usr/bin/env python3
import os
import sys

store = os.environ["STUB_DIR"]
with open(os.path.join(store, "publish.argv"), "a", encoding="utf-8") as handle:
    handle.write("\\u001f".join(sys.argv[1:]) + "\\n")
page = [a for a in sys.argv[1:] if a.endswith(".html")]
if page:
    with open(os.path.join(store, "published.html"), "w", encoding="utf-8") as out:
        with open(page[0], encoding="utf-8") as src:
            out.write(src.read())
code = os.path.join(store, "publish.exit")
if os.path.exists(code):
    with open(code, encoding="utf-8") as handle:
        status = int(handle.read().strip() or "0")
    if status:
        sys.exit(status)
hash_file = os.path.join(store, "publish.hash")
mark = "abc123"
if os.path.exists(hash_file):
    with open(hash_file, encoding="utf-8") as handle:
        mark = handle.read().strip()
print("https://store.example/a/%s" % mark)
sys.exit(0)
'''

STUB_ENV = '''#!/usr/bin/env python3
import os
import sys

if len(sys.argv) > 2 and sys.argv[1] == "get":
    if sys.argv[2] == "merge_claim_label":
        print(os.environ.get("STUB_LABEL", "merging"))
        sys.exit(0)
    print("")
    sys.exit(0)
sys.exit(2)
'''

RULES = """check-merge-queue.py - the queue page is a whole snapshot with a derived status.

what it checks

  the SHIPPED tools/merge-queue/queue.py is driven, never read. the queue half
  runs against planted bare repositories through the shipped merge-claim.sh, so
  the order, the holder marking and the abandoned-holder line are the real
  script's answers rather than a fixture's. the forge half and the store are
  stubs, because the property under test is the mapping from forge state to a
  rung, and a live forge cannot be made to hold eleven states to order.

  the status ladder, one case per rung, first match wins

    abandoned unknown merged closed conflict failing blocked rebased merging
    checking ready

  and three precedences asserted by setting BOTH halves at once:

    merged above conflict    a merged change request reads mergeable UNKNOWN on
                             this forge - measured - so a ladder that tested
                             conflict first would report every merged entry as
                             conflicted
    conflict above failing   a conflicted branch gets no pipeline, so a stale
                             failing check must not outrank the cause
    failing above blocked    a red check is actionable where a verdict may be
                             carried forward from an older head

  the batched call's exit-status trap

    one alias naming a change request that no longer exists makes gh exit 1 with
    data FULLY POPULATED and every other alias resolved. the fixture reproduces
    exactly that - exit 1, a null alias, an errors[].path naming it - and the
    entry must read `unknown` while every sibling keeps its own rung. judging
    the call by its exit status instead loses the whole page.

  an unreadable queue is not an empty one

    a remote that cannot be read exits 1 and says so. an empty queue exits 0 and
    renders the empty state. a renderer that confused them would publish "nobody
    is queued" over a real queue it could not see.

  the page

    exactly one merge-queue json block, and it parses
    the script tags balance
    it declares its OWN inline data:image/ icon, so publish-artifact.sh's
      per-purpose injection is a no-op for it
    the timer path does NOT reload on failure. the manual button does. a page
      that reloaded on a failed timer poll would be a reload loop against a
      store that had gone away, which is the one failure mode a self-refreshing
      page can turn into a denial of service against its own host

  the store seam

    every publish sends --purpose queue and --expires never, and never a bare
      --folder: the purpose is the whole of the configuration
    a publish against a known page sends --update <the url's last segment>, so
      the link the user pasted into a README cannot change
    an unchanged snapshot prints `unchanged: <url>` and calls the publisher NOT
      AT ALL, which is what makes a sixty-second watcher hook affordable
    a failed publish does NOT write the cache, so the next call retries rather
      than reporting the stale digest as current
    publish never mints: with no --page and a README naming none it exits 3 and
      says to run register. minting there would give a repository a second page
      while its README still pointed at the first

  the empty-value seam

    an empty merge_claim_label exits 3 and publishes nothing, on every
    subcommand. that is the ordinary answer on a forge that serializes merges
    itself, never a missing capability to work around

  the prose, over the discovered profiles

    the label comes from profile_discovery.merge_claim_label, the one owner of
    that parse, which two sibling checkers read as well - a third copy of it
    here is the drift the one-owner rule exists against, and
    check-profile-literals.py forbids naming the profile instead.

    the profile whose skill-env.sh carries a non-empty merge_claim_label names
    the queue page in all three of autopilot, pause and unpause, and every
    mention sits inside a profile-only section. a profile whose label is empty
    names it in none of them. check-serialized-merge-rule.py owns the same
    property for the merge-claim prose as a whole; this file owns it for the
    page, because the page's clauses were added separately and would regress
    separately.
"""


def git(*args, cwd=None):
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=cwd)


def write(path, text, executable=False):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    if executable:
        os.chmod(path, 0o755)


def plant(base):
    origin = os.path.join(base, "origin.git")
    git("init", "-q", "--bare", origin)
    work = os.path.join(base, "work")
    git("init", "-q", work)
    git("config", "user.email", "a@x", cwd=work)
    git("config", "user.name", "a", cwd=work)
    git("remote", "add", "origin", origin, cwd=work)
    shas = []
    for text in ("one", "two"):
        with open(os.path.join(work, "f"), "a", encoding="utf-8") as handle:
            handle.write(text + "\n")
        git("add", "f", cwd=work)
        git("commit", "-q", "-m", text, cwd=work)
        shas.append(git("rev-parse", "HEAD", cwd=work).stdout.strip())
    git("push", "-q", "origin", "HEAD:refs/heads/main", cwd=work)
    return origin, work, shas


def stubs(base, label="merging"):
    store = os.path.join(base, "stub")
    os.makedirs(store, exist_ok=True)
    gh = os.path.join(store, "gh")
    publish = os.path.join(store, "publish-artifact.sh")
    env = os.path.join(store, "skill-env.sh")
    write(gh, STUB_GH, True)
    write(publish, STUB_PUBLISH, True)
    write(env, STUB_ENV, True)
    environment = dict(os.environ)
    environment.update({
        "STUB_DIR": store,
        "STUB_LABEL": label,
        "GH": gh,
        "PUBLISH_ARTIFACT": publish,
        "SKILL_ENV": env,
        "MERGE_CLAIM": os.environ.get("MERGE_CLAIM_UNDER_TEST", ""),
        "QUEUE_CACHE": os.path.join(base, "cache"),
    })
    return store, environment


def request(number, sha, **over):
    body = {
        "number": number,
        "title": "change %d" % number,
        "url": "https://forge.example/x/y/pull/%d" % number,
        "state": "OPEN",
        "merged": False,
        "mergeable": "MERGEABLE",
        "mergeStateStatus": "CLEAN",
        "reviewDecision": None,
        "isDraft": False,
        "commits": {"nodes": [{"commit": {
            "oid": sha,
            "committedDate": "2026-12-01T00:00:00Z",
            "statusCheckRollup": {"contexts": {"nodes": [
                {"__typename": "CheckRun", "name": "build",
                 "status": "COMPLETED", "conclusion": "SUCCESS"}]}},
        }}]},
    }
    body.update(over)
    return body


def pending_check():
    return {"contexts": {"nodes": [
        {"__typename": "CheckRun", "name": "build",
         "status": "IN_PROGRESS", "conclusion": None}]}}


def failed_check():
    return {"contexts": {"nodes": [
        {"__typename": "CheckRun", "name": "build",
         "status": "COMPLETED", "conclusion": "FAILURE"}]}}


def with_checks(body, rollup):
    body["commits"]["nodes"][0]["commit"]["statusCheckRollup"] = rollup
    return body


def fixture(store, requests, errors=(), status=0, default="main"):
    data = {
        "defaultBranchRef": {"name": default},
        "pullRequests": {"nodes": [
            {"number": 7, "title": "landed earlier",
             "url": "https://forge.example/x/y/pull/7",
             "mergedAt": "2026-11-30T00:00:00Z"}]},
    }
    for alias, body in requests.items():
        data[alias] = body
    payload = {"data": {"repository": data}}
    if errors:
        payload["errors"] = list(errors)
    write(os.path.join(store, "graphql.json"), json.dumps(payload))
    write(os.path.join(store, "graphql.exit"), str(status))


def render(environment, base, slug, origin):
    out = os.path.join(base, "page.html")
    done = subprocess.run([SCRIPT, "render", slug, "--remote", origin,
                           "--out", out], capture_output=True, text=True,
                          env=environment)
    return done, out


def block_of(problems, label, path):
    try:
        with open(path, encoding="utf-8") as handle:
            page = handle.read()
    except OSError as error:
        problems.append("%s: the page was not written: %s" % (label, error))
        return None, ""
    found = BLOCK.findall(page)
    if len(found) != 1:
        problems.append("%s: the page carries %d merge-queue block(s); expected "
                        "exactly 1" % (label, len(found)))
        return None, page
    try:
        return json.loads(found[0]), page
    except ValueError as error:
        problems.append("%s: the merge-queue block is not valid JSON: %s"
                        % (label, error))
        return None, page


def status_of(document, number):
    for node in document["nodes"]:
        if node["pr"] == number:
            return node["status"]
    return ""


def argv_lines(store, name):
    path = os.path.join(store, name)
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as handle:
        return [line.rstrip("\n").split("\u001f") for line in handle if line.strip()]


def forget(store, name):
    path = os.path.join(store, name)
    if os.path.exists(path):
        os.unlink(path)


def check_ladder(problems, base, merge_claim):
    origin, work, shas = plant(base)
    store, environment = stubs(base)
    environment["MERGE_CLAIM"] = merge_claim

    for number, sha in ((1, shas[0]), (2, shas[1])):
        done = subprocess.run([merge_claim, "enqueue", origin, NAMESPACE,
                               str(number), sha], capture_output=True, text=True,
                              cwd=work)
        if done.returncode != 0:
            problems.append("ladder: could not plant entry %d: %s"
                            % (number, done.stdout.strip() or done.stderr.strip()))
            return 0
    took = subprocess.run([merge_claim, "acquire", origin, NAMESPACE, "1"],
                          capture_output=True, text=True, cwd=work)
    if took.returncode != 0:
        problems.append("ladder: could not take the mutex: %s"
                        % (took.stdout.strip() or took.stderr.strip()))
        return 0

    held = shas[0]
    other = shas[1]
    moved = "f" * 40

    cases = (
        ("ready", 2, {"p1": request(1, held), "p2": request(2, other)}, (), 0),
        ("checking", 2,
         {"p1": request(1, held),
          "p2": with_checks(request(2, other), pending_check())}, (), 0),
        ("merging", 1, {"p1": request(1, held), "p2": request(2, other)}, (), 0),
        ("rebased", 1,
         {"p1": with_checks(request(1, moved), pending_check()),
          "p2": request(2, other)}, (), 0),
        ("blocked", 2,
         {"p1": request(1, held),
          "p2": request(2, other, reviewDecision="CHANGES_REQUESTED")}, (), 0),
        ("failing", 2,
         {"p1": request(1, held),
          "p2": with_checks(request(2, other), failed_check())}, (), 0),
        ("conflict", 2,
         {"p1": request(1, held),
          "p2": request(2, other, mergeable="CONFLICTING")}, (), 0),
        ("closed", 2,
         {"p1": request(1, held), "p2": request(2, other, state="CLOSED")}, (), 0),
        ("merged", 2,
         {"p1": request(1, held), "p2": request(2, other, merged=True)}, (), 0),
        ("unknown", 2,
         {"p1": request(1, held), "p2": None},
         ({"type": "NOT_FOUND", "path": ["repository", "p2"],
           "message": "Could not resolve to a PullRequest with the number of 2."},),
         1),
    )

    checked = 0
    for name, number, requests, errors, status in cases:
        fixture(store, requests, errors, status)
        done, out = render(environment, base, "x/y", origin)
        if done.returncode != 0:
            problems.append("ladder %s: render exited %d: %s"
                            % (name, done.returncode, done.stderr.strip()[:200]))
            continue
        document, page = block_of(problems, "ladder %s" % name, out)
        if document is None:
            continue
        checked += 1
        got = status_of(document, number)
        if got != name:
            problems.append("ladder %s: change request %d reads %r, expected %r"
                            % (name, number, got, name))
        if name == "unknown" and status_of(document, 1) != "merging":
            problems.append("ladder unknown: the sibling alias lost its rung, so "
                            "the whole page was judged by gh's exit status")

    precedences = (
        ("merged over conflict", 2, "merged",
         request(2, other, merged=True, mergeable="CONFLICTING")),
        ("conflict over failing", 2, "conflict",
         with_checks(request(2, other, mergeable="CONFLICTING"), failed_check())),
        ("failing over blocked", 2, "failing",
         with_checks(request(2, other, reviewDecision="CHANGES_REQUESTED"),
                     failed_check())),
    )
    for name, number, want, body in precedences:
        fixture(store, {"p1": request(1, held), "p2": body})
        done, out = render(environment, base, "x/y", origin)
        document, page = block_of(problems, "precedence %s" % name, out)
        if document is None:
            continue
        checked += 1
        got = status_of(document, number)
        if got != want:
            problems.append("precedence %s: reads %r, expected %r"
                            % (name, got, want))

    fixture(store, {"p1": request(1, held), "p2": request(2, other)})
    done, out = render(environment, base, "x/y", origin)
    document, page = block_of(problems, "order", out)
    if document is not None:
        checked += 1
        places = [(node["position"], node["pr"]) for node in document["nodes"]]
        if places != [(1, 1), (2, 2)]:
            problems.append("order: the page lists %r rather than the queue's own "
                            "order" % (places,))
        holders = [node["pr"] for node in document["nodes"] if node["holding"]]
        if holders != [1]:
            problems.append("order: the page marks %r as holding, expected [1]"
                            % (holders,))
        checked += check_page(problems, "page", page)

    subprocess.run([merge_claim, "release", origin, NAMESPACE, "2"],
                   capture_output=True, text=True, cwd=work)
    fixture(store, {"p1": request(1, held)})
    done, out = render(environment, base, "x/y", origin)
    document, _ = block_of(problems, "abandoned", out)
    if document is not None:
        checked += 1

    subprocess.run([merge_claim, "release", origin, NAMESPACE, "1"],
                   capture_output=True, text=True, cwd=work)
    git("push", "-q", "origin",
        "%s:refs/claims/%s/holder" % (held, NAMESPACE), cwd=work)
    fixture(store, {})
    done, out = render(environment, base, "x/y", origin)
    document, _ = block_of(problems, "abandoned holder", out)
    if document is not None:
        checked += 1
        states = [node["status"] for node in document["nodes"]]
        if states != ["abandoned"]:
            problems.append("abandoned holder: the page reads %r, expected "
                            "['abandoned']" % (states,))

    git("push", "-q", "origin", "--delete",
        "refs/claims/%s/holder" % NAMESPACE, cwd=work)
    fixture(store, {})
    done, out = render(environment, base, "x/y", origin)
    if done.returncode != 0:
        problems.append("empty: an empty queue exited %d rather than rendering "
                        "the empty state" % done.returncode)
    else:
        document, page = block_of(problems, "empty", out)
        if document is not None:
            checked += 1
            if document["nodes"]:
                problems.append("empty: the page lists %d node(s) for an empty "
                                "queue" % len(document["nodes"]))
            if "Nothing is in the queue" not in page:
                problems.append("empty: the page does not say the queue is empty, "
                                "so an empty queue renders as a blank table")

    done, _ = render(environment, base, "x/y",
                     os.path.join(base, "no-such-origin.git"))
    if done.returncode != 1:
        problems.append("unreadable: a remote that cannot be read exited %d, "
                        "expected 1 - an unreadable queue read as empty would "
                        "publish 'nobody is queued' over a real queue"
                        % done.returncode)
    elif "QUEUE ERROR" not in done.stderr:
        problems.append("unreadable: the refusal does not name itself QUEUE "
                        "ERROR: %s" % done.stderr.strip()[:160])
    else:
        checked += 1

    return checked


def check_page(problems, label, page):
    checked = 0
    opens = len(re.findall(r"<script\b", page))
    closes = len(re.findall(r"</script\s*>", page))
    if opens != closes:
        problems.append("%s: %d <script> against %d </script>; the page's own "
                        "json block would swallow the rest of it"
                        % (label, opens, closes))
    else:
        checked += 1
    if not re.search(r'<link[^>]+rel="icon"[^>]+href="data:image/', page):
        problems.append("%s: the page declares no inline data:image/ icon of its "
                        "own, so it depends on publish-artifact.sh injecting one"
                        % label)
    else:
        checked += 1
    timer = re.search(r"setInterval\(function \(\) \{ refresh\(false\); \}",
                      page)
    if not timer:
        problems.append("%s: no timer poll calls refresh with manual false, so "
                        "the page either does not poll or polls on the manual "
                        "path" % label)
    else:
        checked += 1
    guard = re.search(r"if \(manual\) \{ location\.reload\(\); return; \}", page)
    if not guard:
        problems.append("%s: the catch does not gate location.reload on the "
                        "manual flag, so a failed timer poll is a reload loop"
                        % label)
    else:
        checked += 1
    return checked


def check_store(problems, base, merge_claim):
    origin, work, shas = plant(base)
    store, environment = stubs(base)
    environment["MERGE_CLAIM"] = merge_claim
    done = subprocess.run([merge_claim, "enqueue", origin, NAMESPACE, "1",
                           shas[0]], capture_output=True, text=True, cwd=work)
    if done.returncode != 0:
        problems.append("store: could not plant an entry: %s"
                        % (done.stdout.strip() or done.stderr.strip()))
        return 0
    fixture(store, {"p1": request(1, shas[0])})
    checked = 0

    page = "https://store.example/a/abc123"
    write(os.path.join(store, "publish.hash"), "abc123")
    done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin,
                           "--page", page], capture_output=True, text=True,
                          env=environment)
    if done.returncode != 0:
        problems.append("store: publish exited %d: %s"
                        % (done.returncode, done.stderr.strip()[:200]))
        return checked
    calls = argv_lines(store, "publish.argv")
    if len(calls) != 1:
        problems.append("store: publish made %d publisher call(s); expected 1"
                        % len(calls))
        return checked
    sent = calls[0]
    for flag, value in (("--purpose", "queue"), ("--expires", "never"),
                        ("--update", "abc123")):
        if flag not in sent or sent[sent.index(flag) + 1] != value:
            problems.append("store: the publisher argv does not carry %s %s: %r"
                            % (flag, value, sent))
        else:
            checked += 1
    if "--folder" in sent:
        problems.append("store: the publisher argv names --folder; --purpose is "
                        "the whole of the configuration and a folder of its own "
                        "would be refused by the store: %r" % (sent,))
    else:
        checked += 1

    forget(store, "publish.argv")
    done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin,
                           "--page", page], capture_output=True, text=True,
                          env=environment)
    if done.returncode != 0:
        problems.append("store: the second publish exited %d" % done.returncode)
    elif not done.stdout.startswith("unchanged:"):
        problems.append("store: an unchanged snapshot printed %r rather than "
                        "unchanged:" % done.stdout.strip()[:120])
    elif argv_lines(store, "publish.argv"):
        problems.append("store: an unchanged snapshot still called the "
                        "publisher, so a sixty-second watcher hook publishes "
                        "every poll")
    else:
        checked += 1

    forget(store, "publish.argv")
    write(os.path.join(store, "publish.exit"), "1")
    fixture(store, {"p1": with_checks(request(1, shas[0]), pending_check())})
    done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin,
                           "--page", page], capture_output=True, text=True,
                          env=environment)
    if done.returncode == 0:
        problems.append("store: a failed publish exited 0")
    else:
        checked += 1
    forget(store, "publish.exit")
    forget(store, "publish.argv")
    done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin,
                           "--page", page], capture_output=True, text=True,
                          env=environment)
    if done.stdout.startswith("unchanged:"):
        problems.append("store: a failed publish wrote the cache, so the retry "
                        "reported the unpublished snapshot as current")
    else:
        checked += 1

    forget(store, "publish.argv")
    write(os.path.join(store, "readme.json"),
          json.dumps({"content": ""}))
    done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin],
                          capture_output=True, text=True, env=environment)
    if done.returncode != 3:
        problems.append("store: publish with no page exited %d, expected 3 - an "
                        "ordinary answer, and minting there would give a "
                        "repository a second page" % done.returncode)
    elif argv_lines(store, "publish.argv"):
        problems.append("store: publish minted a page for a repository whose "
                        "README names none")
    else:
        checked += 1

    import base64 as b64
    write(os.path.join(store, "readme.json"), json.dumps({
        "content": b64.b64encode(
            b"# x\n\n**Merge queue:** https://store.example/a/zzz999\n").decode()}))
    forget(store, "publish.argv")
    write(os.path.join(store, "publish.hash"), "zzz999")
    done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin],
                          capture_output=True, text=True, env=environment)
    calls = argv_lines(store, "publish.argv")
    if done.returncode != 0 or not calls:
        problems.append("store: publish did not resolve the page from the "
                        "README: exit %d %s"
                        % (done.returncode, done.stderr.strip()[:160]))
    elif "--update" not in calls[0] or \
            calls[0][calls[0].index("--update") + 1] != "zzz999":
        problems.append("store: the README-resolved page did not become the "
                        "--update hash: %r" % (calls[0],))
    else:
        checked += 1

    return checked


def check_absent(problems, base, merge_claim):
    origin, work, shas = plant(base)
    store, environment = stubs(base, label="")
    environment["MERGE_CLAIM"] = merge_claim
    fixture(store, {})
    checked = 0
    for args in (["render", "x/y", "--remote", origin],
                 ["publish", "x/y", "--remote", origin, "--page",
                  "https://store.example/a/abc123"],
                 ["register", "x/y", "--remote", origin]):
        forget(store, "publish.argv")
        done = subprocess.run([SCRIPT, *args], capture_output=True, text=True,
                              env=environment)
        if done.returncode != 3:
            problems.append("absent: %s exited %d with an empty "
                            "merge_claim_label, expected 3" % (args[0],
                                                               done.returncode))
        elif argv_lines(store, "publish.argv"):
            problems.append("absent: %s published with an empty "
                            "merge_claim_label" % args[0])
        else:
            checked += 1
    return checked


def marked_spans(lines):
    spans = []
    start = None
    for index, line in enumerate(lines):
        if SECTION_OPEN.match(line):
            start = index
        elif SECTION_CLOSE.match(line) and start is not None:
            spans.append((start, index))
            start = None
    return spans


def inside(spans, index):
    return any(low <= index <= high for low, high in spans)


def check_prose(problems, profile, label):
    checked = 0
    for name in PROSE:
        where = "%s/%s" % (profile, name)
        path = os.path.join(REPO, "profiles", profile, ".claude", "skills", name)
        try:
            with open(path, encoding="utf-8") as handle:
                lines = handle.read().split("\n")
        except OSError as error:
            problems.append("%s: cannot read it: %s" % (where, error))
            continue
        hits = [index for index, line in enumerate(lines) if CLAUSE.search(line)]
        if not label:
            if hits:
                problems.append("%s: merge_claim_label is empty here, so this "
                                "forge serializes merges itself, and the file "
                                "still names the queue page on line(s) %s"
                                % (where, ", ".join(str(h + 1) for h in hits)))
            else:
                checked += 1
            continue
        if not hits:
            problems.append("%s: merge_claim_label is %r here and the file names "
                            "the queue page nowhere, so nothing tells the run to "
                            "keep it current" % (where, label))
            continue
        spans = marked_spans(lines)
        loose = [index + 1 for index in hits if not inside(spans, index)]
        if loose:
            problems.append("%s: the queue page is named outside every "
                            "profile-only section on line(s) %s, so it would "
                            "reach a profile whose forge serializes merges "
                            "itself" % (where, ", ".join(str(l) for l in loose)))
        else:
            checked += 1
    return checked


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES.strip())
        return 0

    problems = []
    profiles = discover("skills", "scripts")
    if not profiles:
        print("1 problem(s):")
        print("  " + vacuous("skills", "scripts"))
        return 1

    if not os.access(SCRIPT, os.X_OK):
        print("1 problem(s):")
        print("  %s is not executable" % SCRIPT)
        return 1

    checked = 0
    labelled = []
    for profile in profiles:
        try:
            label = merge_claim_label(profile)
        except ValueError as error:
            problems.append("%s, so which half of the prose this profile owes "
                            "cannot be derived" % error)
            continue
        if label:
            labelled.append(profile)
        checked += check_prose(problems, profile, label)

    if not labelled:
        problems.append("no discovered profile carries a non-empty "
                        "merge_claim_label, so every prose assertion above is "
                        "the empty case and the page is named nowhere")

    merge_claim = ""
    for profile in profiles:
        candidate = os.path.join(REPO, "profiles", profile, ".claude", CLAIM)
        if os.access(candidate, os.X_OK):
            merge_claim = candidate
            break
    if not merge_claim:
        problems.append("no discovered profile ships an executable %s, so the "
                        "queue half cannot be driven at all" % CLAIM)
    else:
        base = tempfile.mkdtemp(prefix="check-merge-queue-")
        try:
            for name, stage in (("ladder", check_ladder),
                                ("store", check_store),
                                ("absent", check_absent)):
                room = os.path.join(base, name)
                os.makedirs(room, exist_ok=True)
                checked += stage(problems, room, merge_claim)
        finally:
            shutil.rmtree(base, ignore_errors=True)

    if problems:
        print("%d problem(s):" % len(problems))
        for problem in problems:
            print("  %s" % problem)
        return 1

    print("ok: %d assertion(s); the page is named in %s and in no other "
          "discovered profile" % (checked, ", ".join(labelled)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
