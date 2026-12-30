#!/usr/bin/env python3

import base64
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.parse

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

FENCE = re.compile(r"^\s*(?:```|~~~)")
SECTION_OPEN = re.compile(r"^\s*<!--\s*profile-only:\s*(.+?)\s*-->\s*$")
SECTION_CLOSE = re.compile(r"^\s*<!--\s*end profile-only\s*-->\s*$")

HOSTILE = "fix <!--<script>alert(1)</script> parsing"

PROSE = ("autopilot", "pause", "unpause")

STUB_GH = '''#!/usr/bin/env python3
import json
import os
import re
import sys

store = os.environ["STUB_DIR"]
args = sys.argv[1:]
with open(os.path.join(store, "gh.argv"), "a", encoding="utf-8") as handle:
    handle.write("\\u001f".join(a.replace("\\n", "\\\\n") for a in args) + "\\n")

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
    text = handle.read()

if name == "graphql":
    query = "".join(a for a in args if a.startswith("query="))
    want = re.search(r"pullRequests\\(states:MERGED,first:(\\d+)", query)
    if not want:
        sys.stderr.write("stub gh: the query names no merged-request page size\\n")
        sys.exit(9)
    payload = json.loads(text)
    page = payload["data"]["repository"].get("pullRequests") or {}
    page["nodes"] = (page.get("nodes") or [])[:int(want.group(1))]
    text = json.dumps(payload)

sys.stdout.write(text)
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
echo_file = os.path.join(store, "publish.echo")
if os.path.exists(echo_file):
    with open(echo_file, encoding="utf-8") as handle:
        print(handle.read().strip())
    sys.exit(0)
hash_file = os.path.join(store, "publish.hash")
mark = "abc123"
if os.path.exists(hash_file):
    with open(hash_file, encoding="utf-8") as handle:
        mark = handle.read().strip()
print("https://store.example/a/%s" % mark)
sys.exit(0)
'''

STUB_CLAIM = '''#!/usr/bin/env python3
import os
import sys
import time

if os.environ.get("GIT_TERMINAL_PROMPT") != "0":
    sys.stderr.write("stub merge-claim: GIT_TERMINAL_PROMPT is %r\\n"
                     % os.environ.get("GIT_TERMINAL_PROMPT"))
    sys.exit(7)
if os.environ.get("STUB_SLEEP"):
    time.sleep(float(os.environ["STUB_SLEEP"]))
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

    abandoned unknown merged closed conflict failing blocked draft rebased
    behind merging checking ready

  checking has TWO cases, because the holder's is the one that exercises the
  sha comparison behind `rebased`: a holder with pending checks AT THE HEAD
  IT WAS ENQUEUED ON must read `checks running`, and dropping the comparison
  turned that into `rebased, CI re-running` on a run waiting for its first pipeline.
  merge-claim.sh emits full 40-character shas, so the comparison is live.

  behind has a second case too: it is the HOLDER'S rung only. every waiting
  entry goes BEHIND the moment the one ahead of it merges, so a rung reaching
  the whole queue would paint it amber in the healthy state.

  a partial reply is not an optimistic one

    graphql nulls a nullable list element, and nulls the failing field while
    leaving its alias a populated dict. so: a null commits node, a null
    statusCheckRollup, a null check context, and an errors[].path reaching
    INTO an alias are each driven. the last one is the sharp case - a holder
    with no check data read `merging`, "holds the mutex and is landing now",
    on a reply the forge never answered for.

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

    a remote that cannot be read exits 1 and opens with git's own error, inside
    watch.sh's 200-character cut. an empty queue exits 0 and
    renders the empty state. a renderer that confused them would publish "nobody
    is queued" over a real queue it could not see.

  ONE batched graphql call per render

    the stub records every gh argv, and the design's headline property is that
    the forge is asked once however long the queue is. a per-entry call beside
    the batched one is invisible to every other assertion here.

  the page

    exactly one merge-queue json block, and it parses
    the json block carries NO RAW `<`. counting <script> against </script> was
      the wrong measurement: the title `fix <!--<script>alert(1)</script>` puts
      the tokenizer into script-data-double-escaped state, where the page's own
      </script> is text - so the real page counts 3 against 2 and is SAFE,
      while a page that swallowed its own </body> and </html> can balance. a
      merged request with such a title reaches the block through `landed` and
      stays there. escaping `</` alone does not stop it; escaping `<` does
    it declares its OWN inline data:image/ icon, so publish-artifact.sh's
      per-purpose injection is a no-op for it
    the timer path does NOT reload on failure. the manual button does. a page
      that reloaded on a failed timer poll would be a reload loop against a
      store that had gone away, which is the one failure mode a self-refreshing
      page can turn into a denial of service against its own host
    the catch body holds EXACTLY ONE location.reload(). a presence check passes
      a second, unconditional one sitting above the guard, which is the reload
      loop with the guard still in place
    the recently-landed section: five entries, newest MERGE first, and only the
      default branch's own merges. PullRequestOrderField has no MERGED_AT, so
      UPDATED_AT order puts a request merged in January but commented since
      ahead of one merged yesterday, and with no baseRefName filter a stack
      member merged into another member's branch is listed under the default
      branch's heading. the merge date is rendered, because nothing else on the
      page could contradict either bug. the stub TRUNCATES the history to the
      `first:N` the query asks for, so a query that fails to over-fetch cannot
      be rescued by the fixture handing back rows it never requested
    a null element in the merge history is skipped rather than dereferenced
    a truncated check list says so. contexts are read 100 at a time, and check
      101 cannot make an entry `failing`, so a silent cap reads as green
    the facts line on a wedged queue: an unmatched holder ref has position 0,
      so it is not "1 in the queue", and the holder line must not read "no
      entry holds the mutex" - the mutex IS held, and it is blocking every
      merge

  the store seam

    every publish sends --purpose queue and --expires never, and never a bare
      --folder: the purpose is the whole of the configuration
    a publish against a known page sends --update <the url's last segment>, so
      the link the user pasted into a README cannot change
    an unchanged snapshot prints `unchanged: <url>` and calls the publisher NOT
      AT ALL, which is what makes a sixty-second watcher hook affordable
    suppression survives a store that CANONICALISES the url it echoes. the stub
      echoes `<page>/` back, and the cache must still match: keyed on the
      publisher's reply rather than the page asked for, a trailing slash, a
      scheme rewrite or a redirect target silently and permanently retires
      suppression, and a stub that echoes its input verbatim cannot tell
    a failed publish does NOT write the cache: the cache FILE is read byte for
      byte before and after, because inferring it from a later `unchanged:`
      passes while the digest is written too early - the url recorded on a
      failure is "" and never matches, so the retry happens for the wrong reason
    publish never mints: with no --page and a README naming none it exits 3 and
      does NOT tell the operator to run register. minting there would give a
      repository a second page while its README still pointed at the first, and
      the likelier cause is the marker line's spelling

  the README's marker line

    seven forms resolve to one page: bare, an autolink <url> several editors
    produce on their own, a `- ` list prefix, a markdown link either way round,
    a trailing ` (public)`, and a trailing full stop. each must publish with
    --update <the hash, clean>: a strict match answers a formatting choice with
    exit 3 and a nudge toward the one irreversible outcome, and `<url>.` used to
    match and send a hash with a full stop on it, which is not an artifact.

    TWO marker lines are refused. a README that cannot be read AT ALL is
    refused, which is not the same answer as a README naming no page.

    a line inside a fenced code block is not a marker. each fenced case puts
    a decoy with a DIFFERENT url in the fence and the real line outside it, so
    a parser that hides the wrong line sends the wrong --update rather than
    passing. the CommonMark rules each have a case a plain open/close toggle
    gets wrong: a shorter run, a tilde run or a run with an info string inside
    a backtick fence does not close it, a longer run does, a four-space indent
    opens no fence, and triple backticks with more backticks after them are
    inline code. an unclosed fence runs to the end of the file. a README whose
    only marker is fenced exits 3, and two lines around a closed fence are
    still refused.

    register still refuses a fenced line that carries a url: a real line
    pasted into a fence is still a page, and the store has no delete. a fenced
    placeholder with no url does not block it.

    register reads the README FIRST: it refuses a repository that already names
    a page, and refuses a slug handed to it twice in one invocation. register is
    the only path that can create a page, so it is the only path that can
    create a second one, and nothing guarded it.

  a broken install is not a forge with a queue of its own

    an absent or non-executable skill-env.sh, and a publish-artifact.sh that
    cannot be run, each exit 4. at 3 they are indistinguishable from an empty
    merge_claim_label, and watch.sh answers 3 by dropping --queue for the rest
    of the watch - two wrong diagnoses and no retry for a chmod. a publisher
    that RUNS and exits 3 still passes through as 3.

  every child process is bounded

    merge-claim.sh is run with GIT_TERMINAL_PROMPT=0, and a stub that never
    returns is cut off by QUEUE_TIMEOUT and read as an unreadable queue. both
    are driven, because watch.sh calls publish inline in its poll loop with no
    timeout of its own: one stalled child stops the watcher reporting anything,
    and silence there cannot be told from still-running.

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
    names it in none of them. every .md file in each skill's folder is read. check-serialized-merge-rule.py owns the same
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
            "statusCheckRollup": {"contexts": {"totalCount": 1, "nodes": [
                {"__typename": "CheckRun", "name": "build",
                 "status": "COMPLETED", "conclusion": "SUCCESS"}]}},
        }}]},
    }
    body.update(over)
    return body


def pending_check():
    return {"contexts": {"totalCount": 1, "nodes": [
        {"__typename": "CheckRun", "name": "build",
         "status": "IN_PROGRESS", "conclusion": None}]}}


def failed_check():
    return {"contexts": {"totalCount": 1, "nodes": [
        {"__typename": "CheckRun", "name": "build",
         "status": "COMPLETED", "conclusion": "FAILURE"}]}}


def clipped_check():
    return {"contexts": {"totalCount": 137, "nodes": [
        {"__typename": "CheckRun", "name": "build",
         "status": "COMPLETED", "conclusion": "SUCCESS"}]}}


def with_checks(body, rollup):
    body["commits"]["nodes"][0]["commit"]["statusCheckRollup"] = rollup
    return body


def nulled(body, where):
    commit = body["commits"]["nodes"][0]["commit"]
    if where == "commits":
        body["commits"]["nodes"] = [None]
    elif where == "rollup":
        commit["statusCheckRollup"] = None
    else:
        commit["statusCheckRollup"]["contexts"]["nodes"] = [None]
    return body


def landed(number, title, at, base="main"):
    return {"number": number, "title": title,
            "url": "https://forge.example/x/y/pull/%d" % number,
            "mergedAt": at, "baseRefName": base}


HISTORY = (
    landed(7, "landed earlier", "2026-11-30T00:00:00Z"),
)


def fixture(store, requests, errors=(), status=0, default="main",
            history=HISTORY):
    data = {
        "defaultBranchRef": {"name": default},
        "pullRequests": {"nodes": list(history)},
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
    if os.path.exists(out):
        os.unlink(out)
    forget(environment["STUB_DIR"], "gh.argv")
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


def one_batched_call(problems, label, store):
    calls = argv_lines(store, "gh.argv")
    graphql = [call for call in calls if call[:2] == ["api", "graphql"]]
    if len(graphql) == 1:
        return 1
    problems.append("%s: the render made %d `gh api graphql` call(s); ONE batched "
                    "call per render is the design's headline property and a "
                    "per-entry call scales with the queue"
                    % (label, len(graphql)))
    return 0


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

    deep = ({"type": "SERVICE_UNAVAILABLE",
             "path": ["repository", "p1", "commits", "nodes", 0, "commit",
                      "statusCheckRollup"],
             "message": "Something went wrong while executing your query."},)

    cases = (
        ("ready", 2, "ready",
         {"p1": request(1, held), "p2": request(2, other)}, (), 0),
        ("checking", 2, "checking",
         {"p1": request(1, held),
          "p2": with_checks(request(2, other), pending_check())}, (), 0),
        ("merging", 1, "merging",
         {"p1": request(1, held), "p2": request(2, other)}, (), 0),
        ("checking holder", 1, "checking",
         {"p1": with_checks(request(1, held), pending_check()),
          "p2": request(2, other)}, (), 0),
        ("rebased", 1, "rebased",
         {"p1": with_checks(request(1, moved), pending_check()),
          "p2": request(2, other)}, (), 0),
        ("behind", 1, "behind",
         {"p1": request(1, held, mergeStateStatus="BEHIND"),
          "p2": request(2, other)}, (), 0),
        ("behind is the holder's rung only", 2, "ready",
         {"p1": request(1, held),
          "p2": request(2, other, mergeStateStatus="BEHIND")}, (), 0),
        ("draft", 2, "draft",
         {"p1": request(1, held), "p2": request(2, other, isDraft=True)}, (), 0),
        ("blocked", 2, "blocked",
         {"p1": request(1, held),
          "p2": request(2, other, reviewDecision="CHANGES_REQUESTED")}, (), 0),
        ("failing", 2, "failing",
         {"p1": request(1, held),
          "p2": with_checks(request(2, other), failed_check())}, (), 0),
        ("conflict", 2, "conflict",
         {"p1": request(1, held),
          "p2": request(2, other, mergeable="CONFLICTING")}, (), 0),
        ("conflict from a DIRTY merge state", 2, "conflict",
         {"p1": request(1, held),
          "p2": request(2, other, mergeable="UNKNOWN",
                        mergeStateStatus="DIRTY")}, (), 0),
        ("closed", 2, "closed",
         {"p1": request(1, held), "p2": request(2, other, state="CLOSED")},
         (), 0),
        ("merged", 2, "merged",
         {"p1": request(1, held), "p2": request(2, other, merged=True)}, (), 0),
        ("unknown", 2, "unknown",
         {"p1": request(1, held), "p2": None},
         ({"type": "NOT_FOUND", "path": ["repository", "p2"],
           "message": "Could not resolve to a PullRequest with the number of 2."},),
         1),
        ("a nulled commits node is not an answer", 2, "unknown",
         {"p1": request(1, held), "p2": nulled(request(2, other), "commits")},
         (), 0),
        ("a nulled rollup is no checks", 2, "ready",
         {"p1": request(1, held), "p2": nulled(request(2, other), "rollup")},
         (), 0),
        ("a nulled check context is skipped", 2, "ready",
         {"p1": request(1, held), "p2": nulled(request(2, other), "contexts")},
         (), 0),
        ("an error reaching into an alias voids it", 1, "unknown",
         {"p1": nulled(request(1, held), "rollup"), "p2": request(2, other)},
         deep, 0),
    )

    checked = 0
    for name, number, want, requests, errors, status in cases:
        fixture(store, requests, errors, status)
        done, out = render(environment, base, "x/y", origin)
        if done.returncode != 0:
            problems.append("ladder %s: render exited %d: %s"
                            % (name, done.returncode, done.stderr.strip()[:200]))
            continue
        checked += one_batched_call(problems, "ladder %s" % name, store)
        document, page = block_of(problems, "ladder %s" % name, out)
        if document is None:
            continue
        checked += 1
        got = status_of(document, number)
        if got != want:
            problems.append("ladder %s: change request %d reads %r, expected %r"
                            % (name, number, got, want))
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
        if done.returncode != 0:
            problems.append("precedence %s: render exited %d: %s"
                            % (name, done.returncode, done.stderr.strip()[:200]))
            continue
        document, page = block_of(problems, "precedence %s" % name, out)
        if document is None:
            continue
        checked += 1
        got = status_of(document, number)
        if got != want:
            problems.append("precedence %s: reads %r, expected %r"
                            % (name, got, want))

    fixture(store,
            {"p1": request(1, held),
             "p2": with_checks(request(2, other, title=HOSTILE),
                               clipped_check())},
            history=(landed(9, "merged an hour ago", "2026-12-05T23:00:00Z"),
                     landed(7, "merged long ago, commented since",
                            "2026-01-02T00:00:00Z"),
                     landed(8, "merged into a stack member",
                            "2026-12-06T00:00:00Z", base="feature/one"),
                     None,
                     landed(6, "older", "2026-12-04T00:00:00Z"),
                     landed(5, "older still", "2026-12-03T00:00:00Z"),
                     landed(4, "older again", "2026-12-02T00:00:00Z"),
                     landed(3, "oldest kept", "2026-12-01T00:00:00Z")))
    done, out = render(environment, base, "x/y", origin)
    if done.returncode != 0:
        problems.append("order: render exited %d: %s"
                        % (done.returncode, done.stderr.strip()[:200]))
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
        checked += check_landed(problems, document, page)
        checked += check_clipped(problems, document, page)

    subprocess.run([merge_claim, "release", origin, NAMESPACE, "2"],
                   capture_output=True, text=True, cwd=work)
    fixture(store, {"p1": request(1, held)})
    done, out = render(environment, base, "x/y", origin)
    if done.returncode != 0:
        problems.append("released: render exited %d after entry 2 left the "
                        "queue: %s" % (done.returncode, done.stderr.strip()[:200]))
    else:
        document, _ = block_of(problems, "released", out)
        if document is not None:
            checked += 1
            places = [(node["position"], node["pr"]) for node in document["nodes"]]
            if places != [(1, 1)]:
                problems.append("released: the page lists %r after entry 2 was "
                                "released, expected [(1, 1)]" % (places,))

    subprocess.run([merge_claim, "release", origin, NAMESPACE, "1"],
                   capture_output=True, text=True, cwd=work)
    git("push", "-q", "origin",
        "%s:refs/claims/%s/holder" % (held, NAMESPACE), cwd=work)
    fixture(store, {})
    done, out = render(environment, base, "x/y", origin)
    if done.returncode != 0:
        problems.append("unmatched holder: render exited %d: %s"
                        % (done.returncode, done.stderr.strip()[:200]))
    else:
        document, page = block_of(problems, "unmatched holder", out)
        if document is not None:
            checked += 1
            states = [node["status"] for node in document["nodes"]]
            if states != ["abandoned"]:
                problems.append("unmatched holder: the page reads %r, expected "
                                "['abandoned']" % (states,))
            checked += check_wedged(problems, page)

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
    elif "could not read the queue: fatal: " not in done.stderr:
        problems.append("unreadable: the refusal does not carry git's own error "
                        "first, where watch.sh's 200-character cut keeps it: %s"
                        % done.stderr.strip()[:160])
    else:
        checked += 1

    return checked


def check_page(problems, label, page):
    checked = 0
    found = BLOCK.findall(page)
    if not found:
        problems.append("%s: the page carries no merge-queue json block" % label)
    elif "<" in found[0]:
        raw = sorted({line.strip()[:80] for line in found[0].split("\n")
                      if "<" in line})
        problems.append("%s: the json block carries a raw `<`, so a title holding "
                        "`<!--<script>` puts the tokenizer into "
                        "script-data-double-escaped state and the page's own "
                        "</script>, </body> and </html> become text - the refresh "
                        "timer, the button and the freshness dock all die: %s"
                        % (label, "; ".join(raw[:3])))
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
    catch = re.search(r"\.catch\(function \(\) \{(.*?)\n\s*\}\);", page, re.DOTALL)
    if not catch:
        problems.append("%s: the refresh path declares no catch, so a failed "
                        "fetch is an unhandled rejection" % label)
    else:
        reloads = len(re.findall(r"location\.reload\(", catch.group(1)))
        if reloads != 1:
            problems.append("%s: the catch body calls location.reload() %d "
                            "time(s); exactly 1 is the manual-only path, and a "
                            "second one above the guard is a reload loop against "
                            "a store that has gone away" % (label, reloads))
        else:
            checked += 1
    return checked


LANDED_SECTION = re.compile(r'<section class="landed">.*?</section>', re.DOTALL)


def check_landed(problems, document, page):
    checked = 0
    order = [item["pr"] for item in document["landed"]]
    if order != [9, 6, 5, 4, 3]:
        problems.append("landed: the page lists %r. expected [9, 6, 5, 4, 3]: "
                        "five, newest MERGE first, and only the default branch's "
                        "own merges. #8 merged into a stack member's branch, and "
                        "#7 merged in January with activity since - UPDATED_AT "
                        "order alone puts #7 in and drops #3" % (order,))
    else:
        checked += 1
    section = LANDED_SECTION.search(page)
    if not section:
        problems.append("landed: the page renders no recently-landed section at "
                        "all, so a reader cannot see what the queue let through")
        return checked
    body = section.group(0)
    missing = [pr for pr in (9, 6, 5, 4, 3) if "pull/%d" % pr not in body]
    if missing:
        problems.append("landed: the rendered section links none of %r, so the "
                        "section the README promises is not on the page" % missing)
    elif "pull/8" in body:
        problems.append("landed: the rendered section links #8, which merged into "
                        "a stack member's branch rather than the default one")
    elif "2026-12-05" not in body:
        problems.append("landed: the rendered section carries no merge date, so a "
                        "reader cannot tell whether 'recently' is true")
    else:
        checked += 1
    return checked


def check_clipped(problems, document, page):
    node = [item for item in document["nodes"] if item["pr"] == 2]
    if not node or node[0].get("checks_total") != 137:
        problems.append("clipped checks: the json block does not record how many "
                        "checks the forge holds against how many it sent: %r"
                        % (node[0] if node else None))
        return 0
    if "1 of 137 checks read" not in page:
        problems.append("clipped checks: the page does not say the check list was "
                        "truncated, so check 101 cannot make the entry fail and a "
                        "silent cap reads as a clean pipeline")
        return 0
    return 1


def check_wedged(problems, page):
    facts = re.search(r'<p class="facts">(.*?)</p>', page, re.DOTALL)
    if not facts:
        problems.append("wedged: the page carries no facts line")
        return 0
    line = facts.group(1)
    if "1 in the queue" in line:
        problems.append("wedged: the facts line counts the unmatched holder as a "
                        "queue entry (%r); its position is 0 and the queue is "
                        "empty" % line.strip())
        return 0
    if "0 in the queue" not in line:
        problems.append("wedged: the facts line does not count the queue as "
                        "empty: %r" % line.strip())
        return 0
    for wrong in ("no entry holds the mutex", "nobody holds the mutex"):
        if wrong in line:
            problems.append("wedged: the facts line says %r while a holder ref is "
                            "blocking every merge; a reader parses that as nobody "
                            "holding it" % wrong)
            return 0
    if "holder" not in line or "holds the mutex" not in line:
        problems.append("wedged: the facts line does not say the mutex is held: "
                        "%r" % line.strip())
        return 0
    return 1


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

    cache = os.path.join(base, "cache", urllib.parse.quote("x/y", safe="")
                         + ".json")
    before = read_bytes(cache)
    if before is None:
        problems.append("store: a successful publish wrote no cache entry at %s, "
                        "so suppression can never fire and the watcher publishes "
                        "every poll" % cache)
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
    if read_bytes(cache) != before:
        problems.append("store: a failed publish rewrote the cache at %s, so the "
                        "retry would report the unpublished snapshot as current. "
                        "the digest is only the truth once the store has it"
                        % cache)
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
    readme(store, "# x\n\nno link here\n")
    done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin],
                          capture_output=True, text=True, env=environment)
    if done.returncode != 3:
        problems.append("store: publish with no page exited %d, expected 3 - an "
                        "ordinary answer, and minting there would give a "
                        "repository a second page" % done.returncode)
    elif argv_lines(store, "publish.argv"):
        problems.append("store: publish minted a page for a repository whose "
                        "README names none")
    elif "register" in done.stderr:
        problems.append("store: the no-page message tells the operator to run "
                        "register: %r. the likelier cause is the marker line's "
                        "spelling, and register is the one irreversible answer"
                        % done.stderr.strip()[:200])
    else:
        checked += 1

    shutil.rmtree(os.path.join(base, "cache"), ignore_errors=True)
    write(os.path.join(store, "publish.echo"), page + "/")
    fixture(store, {"p1": request(1, shas[0], title="canonicalised echo")})
    first = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin,
                            "--page", page], capture_output=True, text=True,
                           env=environment)
    forget(store, "publish.argv")
    second = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin,
                             "--page", page], capture_output=True, text=True,
                            env=environment)
    if first.returncode != 0 or second.returncode != 0:
        problems.append("store: a store that echoes a canonicalised url broke "
                        "publish outright: %d then %d"
                        % (first.returncode, second.returncode))
    elif not second.stdout.startswith("unchanged:") or \
            argv_lines(store, "publish.argv"):
        problems.append("store: the store echoed back `<page>/` and suppression "
                        "stopped firing, so every poll publishes. the cache must "
                        "be keyed on the page that was ASKED FOR - any "
                        "canonicalisation by the store, a trailing slash, a "
                        "scheme rewrite or a redirect target, otherwise retires "
                        "the one property that makes a 60-second hook affordable")
    else:
        checked += 1
    forget(store, "publish.echo")

    return checked


def read_bytes(path):
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError:
        return None


def readme(store, text):
    write(os.path.join(store, "readme.json"), json.dumps(
        {"content": base64.b64encode(text.encode()).decode()}))


LINK = "https://store.example/a/zzz999"

FORMS = (
    ("bare", "**Merge queue:** %s" % LINK, "zzz999"),
    ("autolink", "**Merge queue:** <%s>" % LINK, "zzz999"),
    ("list item", "- **Merge queue:** %s" % LINK, "zzz999"),
    ("markdown link", "**Merge queue:** [the queue](%s)" % LINK, "zzz999"),
    ("self-titled markdown link",
     "**Merge queue:** [%s](%s)" % (LINK, LINK), "zzz999"),
    ("trailing note", "**Merge queue:** %s (public)" % LINK, "zzz999"),
    ("trailing full stop", "**Merge queue:** %s." % LINK, "zzz999"),
)

REAL = "**Merge queue:** %s" % LINK
DECOY = "**Merge queue:** https://store.example/a/aaa111"

FENCED = (
    ("a backtick fence", "```\n%s\n```\n\n%s" % (DECOY, REAL), (0, "zzz999")),
    ("a tilde fence", "~~~\n%s\n~~~\n\n%s" % (DECOY, REAL), (0, "zzz999")),
    ("an info string on the opener", "```bash\n%s\n```\n\n%s" % (DECOY, REAL),
     (0, "zzz999")),
    ("a fence indented three spaces", "   ```\n%s\n   ```\n\n%s" % (DECOY, REAL),
     (0, "zzz999")),
    ("a four-space indent opens no fence", "    ```\n%s" % REAL, (0, "zzz999")),
    ("a shorter run inside a longer fence",
     "````\n```\n%s\n```\n````\n\n%s" % (DECOY, REAL), (0, "zzz999")),
    ("a tilde run inside a backtick fence",
     "```\n~~~\n%s\n```\n\n%s" % (DECOY, REAL), (0, "zzz999")),
    ("an info string does not close a fence",
     "```\n```bash\n%s\n```\n\n%s" % (DECOY, REAL), (0, "zzz999")),
    ("a longer run closes a fence", "```\n%s\n`````\n\n%s" % (DECOY, REAL),
     (0, "zzz999")),
    ("inline backticks open no fence", "```x``` is code\n\n%s" % REAL,
     (0, "zzz999")),
    ("an unclosed fence runs to the end", "%s\n\n```\n%s" % (REAL, DECOY),
     (0, "zzz999")),
    ("only a fenced line names no page", "```\n%s\n```" % REAL, (3, None)),
    ("two lines outside a closed fence",
     "%s\n\n```\nexample\n```\n\n%s" % (REAL, DECOY), (1, None)),
)


def check_readme(problems, base, merge_claim):
    origin, work, shas = plant(base)
    store, environment = stubs(base)
    environment["MERGE_CLAIM"] = merge_claim
    done = subprocess.run([merge_claim, "enqueue", origin, NAMESPACE, "1",
                           shas[0]], capture_output=True, text=True, cwd=work)
    if done.returncode != 0:
        problems.append("readme: could not plant an entry: %s"
                        % (done.stdout.strip() or done.stderr.strip()))
        return 0
    write(os.path.join(store, "publish.hash"), "zzz999")
    checked = 0

    for name, line, want in FORMS:
        fixture(store, {"p1": request(1, shas[0], title="form %s" % name)})
        readme(store, "# x\n\n%s\n\nmore prose\n" % line)
        forget(store, "publish.argv")
        shutil.rmtree(os.path.join(base, "cache"), ignore_errors=True)
        done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin],
                              capture_output=True, text=True, env=environment)
        calls = argv_lines(store, "publish.argv")
        if done.returncode != 0 or not calls:
            problems.append("readme %s: publish exited %d and made %d publisher "
                            "call(s) on a line a person would write without "
                            "thinking: %s. exit 3 here routes the operator into "
                            "minting a second page, which cannot be undone"
                            % (name, done.returncode, len(calls),
                               done.stderr.strip()[:160]))
            continue
        sent = calls[0]
        if "--update" not in sent or sent[sent.index("--update") + 1] != want:
            problems.append("readme %s: the resolved page sent --update %r, "
                            "expected %r - a hash with punctuation on it is not "
                            "an artifact"
                            % (name, sent[sent.index("--update") + 1]
                               if "--update" in sent else None, want))
        else:
            checked += 1

    fixture(store, {"p1": request(1, shas[0])})
    readme(store, "# x\n\n**Merge queue:** %s\n\n**Merge queue:** %s\n"
                  % (LINK, "https://store.example/a/aaa111"))
    forget(store, "publish.argv")
    done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin],
                          capture_output=True, text=True, env=environment)
    if done.returncode != 1 or argv_lines(store, "publish.argv"):
        problems.append("readme two markers: publish exited %d and made %d "
                        "publisher call(s). two marker lines must be refused "
                        "rather than resolved by taking the first: nothing "
                        "reconciles two pages and the store has no delete"
                        % (done.returncode, len(argv_lines(store,
                                                           "publish.argv"))))
    else:
        checked += 1

    for name, text, want in FENCED:
        fixture(store, {"p1": request(1, shas[0], title="fenced %s" % name)})
        readme(store, "# x\n\n%s\n" % text)
        forget(store, "publish.argv")
        shutil.rmtree(os.path.join(base, "cache"), ignore_errors=True)
        done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin],
                              capture_output=True, text=True, env=environment)
        calls = argv_lines(store, "publish.argv")
        sent = calls[0] if calls else []
        got = (done.returncode,
               sent[sent.index("--update") + 1] if "--update" in sent else None)
        if got != want:
            problems.append("readme %s: publish answered (exit, --update) %r, "
                            "expected %r. a line inside a fenced code block "
                            "documents the format and is not a page, and a fence "
                            "parsed wrongly either refuses a README with one real "
                            "line or hides that line: %s"
                            % (name, got, want, done.stderr.strip()[:160]))
        else:
            checked += 1

    forget(store, "publish.argv")
    forget(store, "readme.json")
    done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin],
                          capture_output=True, text=True, env=environment)
    if done.returncode != 1 or argv_lines(store, "publish.argv"):
        problems.append("readme unreadable: a README that could not be read at "
                        "all exited %d and made %d publisher call(s), expected 1 "
                        "and 0. an unreadable README is not a README naming no "
                        "page" % (done.returncode,
                                  len(argv_lines(store, "publish.argv"))))
    else:
        checked += 1

    readme(store, "# x\n\n**Merge queue:** %s\n" % LINK)
    forget(store, "publish.argv")
    done = subprocess.run([SCRIPT, "register", "x/y", "--remote", origin],
                          capture_output=True, text=True, env=environment)
    if done.returncode == 0 or argv_lines(store, "publish.argv"):
        problems.append("register over a live page: register exited %d and made "
                        "%d publisher call(s). register is the only path that can "
                        "create a page, so it is the only path that can create a "
                        "SECOND one for a repository whose README already names "
                        "its first" % (done.returncode,
                                       len(argv_lines(store, "publish.argv"))))
    else:
        checked += 1

    readme(store, "# x\n\n```\n%s\n```\n" % REAL)
    forget(store, "publish.argv")
    done = subprocess.run([SCRIPT, "register", "x/y", "--remote", origin],
                          capture_output=True, text=True, env=environment)
    if done.returncode == 0 or argv_lines(store, "publish.argv"):
        problems.append("register over a fenced url: register exited %d and made "
                        "%d publisher call(s). publish reads a fenced line as no "
                        "page, but a real line pasted into a fence is still a "
                        "page, and the store has no delete"
                        % (done.returncode, len(argv_lines(store, "publish.argv"))))
    else:
        checked += 1

    readme(store, "# x\n\n```\n**Merge queue:** <the url register printed>\n```\n")
    forget(store, "publish.argv")
    done = subprocess.run([SCRIPT, "register", "x/y", "--remote", origin],
                          capture_output=True, text=True, env=environment)
    if done.returncode != 0 or len(argv_lines(store, "publish.argv")) != 1:
        problems.append("register beside a fenced placeholder: register exited %d "
                        "and made %d publisher call(s), expected 0 and 1. a fenced "
                        "line with no url documents the format and names no page"
                        % (done.returncode, len(argv_lines(store, "publish.argv"))))
    else:
        checked += 1

    readme(store, "# x\n\nno link here\n")
    forget(store, "publish.argv")
    done = subprocess.run([SCRIPT, "register", "x/y", "x/y", "--remote", origin],
                          capture_output=True, text=True, env=environment)
    calls = argv_lines(store, "publish.argv")
    if len(calls) != 1:
        problems.append("register twice in one run: the same slug named twice "
                        "made %d publisher call(s), expected 1. the store has no "
                        "delete, so the second page is permanent" % len(calls))
    else:
        checked += 1

    return checked


def check_broken(problems, base, merge_claim):
    origin, work, shas = plant(base)
    store, environment = stubs(base)
    environment["MERGE_CLAIM"] = merge_claim
    fixture(store, {})
    readme(store, "# x\n\n**Merge queue:** %s\n" % LINK)
    checked = 0

    broken = dict(environment, SKILL_ENV=os.path.join(base, "no-such-env.sh"))
    done = subprocess.run([SCRIPT, "render", "x/y", "--remote", origin],
                          capture_output=True, text=True, env=broken)
    if done.returncode != 4:
        problems.append("broken install: an absent skill-env.sh exited %d, "
                        "expected 4. at 3 it is indistinguishable from a forge "
                        "that serializes merges itself, and watch.sh answers 3 by "
                        "retiring the page for the rest of the watch"
                        % done.returncode)
    elif "merge_claim_label is empty" in done.stderr:
        problems.append("broken install: an absent skill-env.sh is reported with "
                        "the empty-label message, which says this forge "
                        "serializes merges itself: %r"
                        % done.stderr.strip()[:200])
    elif "no-such-env.sh" not in done.stderr:
        problems.append("broken install: the refusal does not name the script it "
                        "could not run: %r" % done.stderr.strip()[:200])
    else:
        checked += 1

    dull = os.path.join(store, "not-executable.sh")
    write(dull, STUB_ENV)
    os.chmod(dull, 0o644)
    done = subprocess.run([SCRIPT, "render", "x/y", "--remote", origin],
                          capture_output=True, text=True,
                          env=dict(environment, SKILL_ENV=dull))
    if done.returncode != 4:
        problems.append("broken install: a non-executable skill-env.sh exited "
                        "%d, expected 4" % done.returncode)
    else:
        checked += 1

    forget(store, "publish.argv")
    done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin,
                           "--page", LINK], capture_output=True, text=True,
                          env=dict(environment, PUBLISH_ARTIFACT=os.path.join(
                              base, "no-such-publisher.sh")))
    if done.returncode != 4:
        problems.append("broken install: an absent publish-artifact.sh exited "
                        "%d, expected 4. a publisher that RUNS and exits 3 is "
                        "'no store here'; one that cannot be run at all is this "
                        "machine's install" % done.returncode)
    else:
        checked += 1

    write(os.path.join(store, "publish.exit"), "3")
    forget(store, "publish.argv")
    done = subprocess.run([SCRIPT, "publish", "x/y", "--remote", origin,
                           "--page", LINK], capture_output=True, text=True,
                          env=environment)
    if done.returncode != 3:
        problems.append("broken install: a publisher that ran and exited 3 was "
                        "reported as %d; 'no artifact store on this machine' is "
                        "an ordinary answer and must stay 3" % done.returncode)
    else:
        checked += 1
    forget(store, "publish.exit")

    claim = os.path.join(store, "stub-merge-claim.sh")
    write(claim, STUB_CLAIM, True)
    quiet = dict(environment, MERGE_CLAIM=claim, GIT_TERMINAL_PROMPT="1")
    done = subprocess.run([SCRIPT, "render", "x/y", "--remote", origin],
                          capture_output=True, text=True, env=quiet)
    if done.returncode != 0:
        problems.append("terminal prompt: merge-claim.sh saw %s rather than "
                        "GIT_TERMINAL_PROMPT=0. it shells out to git ls-remote, "
                        "where a credential helper with no token waits on a "
                        "prompt forever and nothing above it has a timeout"
                        % (done.stderr.strip()[:160] or "exit %d"
                           % done.returncode))
    else:
        checked += 1

    slow = dict(quiet, STUB_SLEEP="30", QUEUE_TIMEOUT="1")
    try:
        done = subprocess.run([SCRIPT, "render", "x/y", "--remote", origin],
                              capture_output=True, text=True, env=slow,
                              timeout=20)
    except subprocess.TimeoutExpired:
        problems.append("timeout: a merge-claim.sh that never returns was not "
                        "cut off by QUEUE_TIMEOUT. watch.sh calls publish inline "
                        "in its poll loop with no timeout of its own, so one "
                        "stalled child stops it reporting anything - and silence "
                        "here cannot be told from still-running")
    else:
        if done.returncode != 1:
            problems.append("timeout: a stalled merge-claim.sh exited %d, "
                            "expected 1 - an unreadable queue, not a traceback "
                            "and not a page" % done.returncode)
        elif "QUEUE ERROR" not in done.stderr:
            problems.append("timeout: the refusal does not name itself QUEUE "
                            "ERROR: %r" % done.stderr.strip()[:160])
        else:
            checked += 1

    return checked


KIT_REFUSAL = "QUEUE ERROR pagekit.py is not in"


def check_kit(problems, base, merge_claim):
    origin, work, shas = plant(base)
    store, environment = stubs(base)
    environment["MERGE_CLAIM"] = merge_claim
    fixture(store, {})
    readme(store, "# x\n\n**Merge queue:** %s\n" % LINK)
    checked = 0

    empty, home, kit, real, linked = (os.path.join(base, name) for name in
                                      ("empty", "home", "kit", "real", "linked"))
    for directory in (empty, home, kit, real, linked):
        os.makedirs(directory, exist_ok=True)
    source = os.path.join(environment["PAGE_KIT"], "pagekit.py")
    shutil.copy(source, kit)
    shutil.copy(source, real)
    shutil.copy(environment["PUBLISH_ARTIFACT"], real)
    os.symlink(os.path.join(real, "publish-artifact.sh"),
               os.path.join(linked, "publish-artifact.sh"))

    unset = {key: value for key, value in environment.items()
             if key not in ("PAGE_KIT", "PAGE_KIT_FALLBACK")}
    unset["HOME"] = home
    every = (["render", "x/y", "--remote", origin],
             ["publish", "x/y", "--remote", origin, "--page", LINK],
             ["register", "x/y", "--remote", origin])

    refused = (
        ("PAGE_KIT naming an empty directory", dict(environment, PAGE_KIT=empty)),
        ("PAGE_KIT naming an empty directory, with a kit in the fallback",
         dict(environment, PAGE_KIT=empty, PAGE_KIT_FALLBACK=kit)),
        ("no PAGE_KIT, an empty fallback and no kit under HOME",
         dict(unset, PAGE_KIT_FALLBACK=empty)),
    )
    for label, environ in refused:
        for args in every:
            forget(store, "publish.argv")
            done = subprocess.run([SCRIPT, *args], capture_output=True,
                                  text=True, env=environ)
            if done.returncode != 4:
                problems.append("kit: %s, %s exited %d, expected 4: %s"
                                % (label, args[0], done.returncode,
                                   done.stderr.strip()[:200]))
            elif KIT_REFUSAL not in done.stderr:
                problems.append("kit: %s, %s does not say %r: %r"
                                % (label, args[0], KIT_REFUSAL,
                                   done.stderr.strip()[:200]))
            elif argv_lines(store, "publish.argv"):
                problems.append("kit: %s, %s published with no kit"
                                % (label, args[0]))
            else:
                checked += 1

    found = (
        ("no PAGE_KIT, the fallback holding a kit",
         dict(unset, PAGE_KIT_FALLBACK=kit)),
        ("no PAGE_KIT and no fallback, publish-artifact.sh a symlink into the "
         "directory holding the kit",
         dict(unset, PUBLISH_ARTIFACT=os.path.join(linked, "publish-artifact.sh"))),
    )
    for label, environ in found:
        out = os.path.join(base, "kit.html")
        done = subprocess.run([SCRIPT, "render", "x/y", "--remote", origin,
                               "--out", out], capture_output=True, text=True,
                              env=environ)
        if done.returncode != 0:
            problems.append("kit: %s, render exited %d, expected 0: %s"
                            % (label, done.returncode, done.stderr.strip()[:200]))
        elif "--ok-bg" not in (read_bytes(out) or b"").decode("utf-8", "replace"):
            problems.append("kit: %s, render wrote a page without the kit's "
                            "styles" % label)
        else:
            checked += 1
    return checked


def check_overflow(problems, base, merge_claim):
    origin, work, shas = plant(base)
    store, environment = stubs(base)
    environment["MERGE_CLAIM"] = merge_claim
    stamps = ((5, shas[0], 10 ** 20, "10**20"), (6, shas[1], 10 ** 18, "10**18"))
    for number, sha, stamp, label in stamps:
        pushed = git("push", "-q", origin, "%s:refs/claims/%s/q/%d-%d"
                     % (sha, NAMESPACE, stamp, number), cwd=work)
        if pushed.returncode != 0:
            problems.append("overflow: could not plant a claim stamped %s: %s"
                            % (label, pushed.stderr.strip()))
            return 0
    fixture(store, {"p%d" % number: request(number, sha) for number, sha, _, _ in stamps})
    done, out = render(environment, base, "x/y", origin)
    page = (read_bytes(out) or b"").decode("utf-8", "replace")
    if done.returncode != 0 or "Traceback" in done.stderr:
        problems.append("overflow: claims stamped 10**20 and 10**18 exited %d: %s"
                        % (done.returncode, done.stderr.strip()[-300:]))
        return 0
    checked = 0
    for number, _, _, label in stamps:
        row = re.search(r'<tr class="s-[^"]*">(?:(?!</tr>).)*#%d(?:(?!</tr>).)*</tr>'
                        % number, page, re.DOTALL)
        if not row:
            problems.append("overflow: the page has no row for the claim stamped %s"
                            % label)
            continue
        if ('data-label="Waiting">—</td>' not in row.group(0)
                or "<time" in row.group(0) or "since" in row.group(0)):
            problems.append("overflow: the row for a claim stamped %s shows "
                            "wait text: %r" % (label, row.group(0)[-200:]))
            continue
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


def fenced_mask(lines):
    mask = [False] * len(lines)
    inside = False
    for index, line in enumerate(lines):
        if FENCE.match(line):
            mask[index] = True
            inside = not inside
            continue
        mask[index] = inside
    return mask


def marked_spans(lines):
    mask = fenced_mask(lines)
    spans = []
    start = None
    for index, line in enumerate(lines):
        if mask[index]:
            continue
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
        folder = os.path.join(REPO, "profiles", profile, ".claude", "skills", name)
        paths = sorted(glob.glob(os.path.join(folder, "*.md")))
        if not paths:
            problems.append("%s: no .md file in %s" % (where, folder))
            continue
        named, loose = [], []
        for path in paths:
            try:
                with open(path, encoding="utf-8") as handle:
                    lines = handle.read().split("\n")
            except (OSError, UnicodeDecodeError) as error:
                problems.append("%s: cannot read %s: %s" % (where, os.path.basename(path), error))
                continue
            spans = marked_spans(lines)
            for index, line in enumerate(lines):
                if CLAUSE.search(line):
                    at = "%s:%d" % (os.path.basename(path), index + 1)
                    named.append(at)
                    if not inside(spans, index):
                        loose.append(at)
        if not label and named:
            problems.append("%s: merge_claim_label is empty here, so this "
                            "forge serializes merges itself, and the skill "
                            "still names the queue page at %s"
                            % (where, ", ".join(named)))
        elif label and not named:
            problems.append("%s: merge_claim_label is %r here and the skill names "
                            "the queue page nowhere, so nothing tells the run to "
                            "keep it current" % (where, label))
        elif label and loose:
            problems.append("%s: the queue page is named outside every "
                            "profile-only section at %s, so it would "
                            "reach a profile whose forge serializes merges "
                            "itself" % (where, ", ".join(loose)))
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
            os.environ["PAGE_KIT"] = os.path.dirname(candidate)
            break
    if not merge_claim:
        problems.append("no discovered profile ships an executable %s, so the "
                        "queue half cannot be driven at all" % CLAIM)
    else:
        base = tempfile.mkdtemp(prefix="check-merge-queue-")
        try:
            for name, stage in (("ladder", check_ladder),
                                ("store", check_store),
                                ("readme", check_readme),
                                ("broken", check_broken),
                                ("kit", check_kit),
                                ("overflow", check_overflow),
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
