#!/usr/bin/env python3

import fcntl
import glob
import http.server
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, unreadable_skills, vacuous

PROFILES = discover("scripts")
SKILL_PROFILES = discover("skills")
CALLER_PROFILES = discover("scripts", "skills")

RULES = """
run-checklist.py, checked over every profile copy:

  rules                                       exits 0 and names every state
  template                                    a valid document, arming first
  template                                    carries the link item ping discharges
  template --review / --diagram / --merge     gate the review, diagram and merge items
  template --diagram                          the diagram sits after the apply gate and
                                              before the merge, and before the ready
                                              hand-over when there is no merge
  template --merge absent                     a "ready, not merged" item instead
  template --iac without --merge              no apply item, and the ready item says the
                                              plan is unapplied - --merge false holds the
                                              apply as well as the merge
  template --claim --merge                    the claim item sits ahead of the base check,
                                              and ahead of the apply on an --iac run
  template --claim without --merge            no claim item - a run that never merges takes
                                              no claim, and an item it would always skip is
                                              a gate that fires on correct behaviour
  template --merge without --claim            no claim item either - the machines whose
                                              forge serializes merges itself owe nothing
  template --branch-mode default --claim      no claim item - no change request to label
  tick claim=in-flight while basecheck is     exits 0, and the page then reads armed with
  pending                                     the blocker named. this is the whole point:
                                              basecheck is LEGITIMATELY pending under the
                                              merge sequence, so claim is deliberately not
                                              BASECHECK_DEPENDENT
  tick merge=in-flight while basecheck is     still exits non-zero, with the claim item in
  pending, with claim in flight               flight - the base gate is not relaxed by the
                                              new item, only sidestepped by it
  a run with nothing in flight                still reads stalled, claim item or not - the
                                              stall detector is the property that must
                                              survive this change
  a NOTED pending claim                       still reads stalled - a note on a pending item
                                              was the move that did not work, and teaching
                                              standing() to read it was the rejected fix
  reconcile with the forge gates clear        leaves a manually recorded claim blocker
                                              alone, and the pass really did read them
                                              clear. claim is absent from OBSERVABLE and
                                              observed() emits no claim fact, and either
                                              alone already leaves the blocker intact -
                                              that tuple only FILTERS the ids observed()
                                              emits - so this asserts the behaviour and
                                              not either omission. a THIRD guard sits in
                                              front of both and is not this item's:
                                              would_clobber_named_blocker keeps
                                              BLOCKER_NONE off a blocker reconcile does
                                              not own, so for that string a hand tick
                                              survives both omissions being broken.
                                              measured. what breaking them does still
                                              catch is a derived claim fact whose blocker
                                              NAMES a condition, the shape a derived
                                              conflict blocker on merge would take
  template --branch-mode default              no change request, no merge, no ledger item
  template --request-name                     this machine's word reaches every item
  tick <id>=<state>                           rewrites the items file in place
  tick <id>=in-flight:<text>                  sets what it is waiting on
  tick <id>=done after in-flight              clears waiting_on
  tick <id>=skipped:<reason>                   sets the note
  tick <id>=pending after skipped             clears the stale skip reason
  tick <id>=in-flight after skipped           clears the stale skip reason
  tick <id>=<same state> with no text         keeps the note it already had
  tick <id>=<new state>:<text>                replaces the note
  tick with an id the page lacks              exits non-zero, names the ids it has
  tick with a state that is not one of four   exits non-zero
  tick implement/commit/describe/open while   exits non-zero, names plan, and leaves
    plan is still pending                     the items file untouched
  tick <gated>@<stage> while plan is pending  exits non-zero - a stack's suffixed item
                                              is gated by the one shared plan item
  tick pipeline while plan is pending         exits 0 - the refusal is the plan's
                                              dependents and not an ordering rule
  tick plan=done <gated>=in-flight            exits 0 in ONE command, the shape the
                                              fix skills prescribe
  tick plan=skipped:<reason> <gated>=...      exits 0 - a waiver the user gave is
                                              recorded on the page, never assumed
  template --merge / --merge absent           the ledger item sits ahead of the merge,
                                              and ahead of the ready hand-over
  tick merge/ready while the ledger is        exits non-zero, names the ledger, and
    still pending                             leaves the items file untouched
  tick ledger=done merge=in-flight            exits 0 in ONE command, and so does
                                              ledger=skipped:<reason> for an empty one
  tick merge@2 while ledger@2 is pending      exits non-zero - a stack's record is
                                              paired by suffix, so clearing ledger@2
                                              never releases merge@1
  tick pipeline while the ledger is pending   exits 0 - the refusal is the record's
                                              dependents and not an ordering rule
  template --merge / --merge absent           the basecheck item sits ahead of the
                                              merge, and ahead of the ready hand-over
  tick apply/merge/ready while basecheck      exits non-zero, names basecheck, and
    is still pending                          leaves the items file untouched
  tick merge while basecheck is in-flight     exits non-zero too - a check that has
                                              not answered has not cleared the gate
  template --iac --merge                      the basecheck item sits ahead of the
                                              apply, because the apply is the landing
  tick basecheck=done merge=in-flight         exits 0 in ONE command, and so does
                                              basecheck=skipped:<reason> when nothing
                                              landed on the base
  tick merge@2 while basecheck@2 is pending   exits non-zero - a stack's base check is
                                              paired by suffix, so clearing basecheck@2
                                              never releases merge@1
  tick pipeline while basecheck is pending    exits 0 - the same reason the record's
                                              refusal is not an ordering rule
  template --branch-mode default              seeds no basecheck, because a run that
                                              lands nothing has no base to re-check
  tick --run <field>=<value>                  sets a run field
  tick --run with an unknown field            exits non-zero
  tick --publish                              publishes as an update
  publish, tick, add and reconcile --at       each passes --at to the page it publishes
  publish                                     records url and hash into the items file
  24 ticks of one file at once                each exits 0 and is kept, and a reader never
                                              sees invalid JSON
  a tick while publish, tick --publish or     exits 0 and is kept beside the new identity,
    reconcile --publish mints the page        so none of them holds the lock as it uploads
  tick, add, record and reconcile while       each waits, and keeps both its own change and
    another writer holds the lock             that writer's
  tick through a symlink                      waits on the lock of the link's target, and the
                                              link stays a link
  a write                                     keeps the mode of the file it replaces, gives a
                                              new file the umask's mode, leaves the lock file's
                                              content alone, and leaves no temporary file, not
                                              even when the replace fails
  render then items                           round-trips byte for byte
  an unknown state                            exits non-zero
  a skipped item with no reason               exits non-zero
  an in-flight item waiting on nothing        exits non-zero
  a repeated item id                          exits non-zero
  an item with no obligation                  exits non-zero
  items missing or empty                      exits non-zero
  a page with no checklist block              exits non-zero
  items <url> serving the page directly       round-trips
  items <url> serving the store's wrapper     follows the iframe to the raw page
  items <url> that 404s                       exits non-zero
  items <an items file>                       exits non-zero, carrying the message
                                              autopilot Step 4b quotes
  every item pending                          the page says nothing is armed
  the page icon                               matches publish-artifact.sh ICON_TASKS
  one item in flight                          the page says what it is waiting on
  in flight on a finished workflow            the page says nothing is armed
  that, beside a live Monitor                 stays armed, and reports the stale one
  in flight on an unfindable handle           stays armed - absence is not evidence
  in flight on a Monitor                      stays armed - nothing can observe one
  one finished handle among several           stays armed - the item still waits
  a handle only mentioned in the prose        stays armed - "workflow <id>" is the form
  every item done or skipped                  the page says complete
  a "</script>" in an item                    is escaped, and still round-trips
  an obligation carrying HTML                 is escaped in the table
  waiting_on carrying HTML, item done         is escaped in the table
  waiting_on carrying HTML, item skipped      is escaped in the table
  waiting_on forging a checklist block        does not become the items `items` returns
  a page with two checklist blocks            exits non-zero rather than taking the first
  change_request that is not http(s)          renders as text, never as an href
  change_request that is http(s)              renders as an href
  plan_page that is not http(s)               renders as text, never as an href
  plan_page that is http(s)                   renders as an href
  either field, however rendered              appears once in the facts, never
                                              duplicated by a shared helper
  tick --run plan_page=<url>                  sets it, and it survives the page
  tick --run queue_page=<url>                 sets it, and it survives the page
  tick --run implementer=<agent ID>           sets it, and a later one replaces it and
                                              keeps the plan item's state and note
  implementer, on the rendered page           is blank, so the ID is never published
  implementer, on a page that carries one     is blank in what `items` returns
  an implementer recorded while reconcile     survives in the items file, beside what
  runs git                                    reconcile observed
  a claim item, queue_page recorded           links to the merge queue page
  a claim item, hostile queue_page            is not a link at all
  every render                                carries the updated-at stamp
  the page                                    loads nothing over the network
  publish, no store                           passes exit 3 through unchanged, and prints a
                                              next= line naming run-checklist.py record
  publish, no store, url recorded             next= names a republish to that url
  publish, first time                         next= names the arming ping with the url
  record <items> <url>                        writes url and hash, opens the page once,
                                              names the arming ping, and leaves one marker
                                              record for the page, keyed by its hash
  record of the same url again                exits 0 and opens nothing
  run.store                                   auto after publish, claude after a record
                                              that finds it empty, also a second one, and
                                              every later write hands it to the publisher
                                              as ARTIFACT_STORE. an empty one hands nothing
  record of another url, or not http(s)       exits non-zero and keeps the recorded url
  tick --run plan_page=<new url>, plan open   calls notify.py --gate-pending once with it;
                                              the same url, or plan=done in the same
                                              command, calls nothing
  publish, store present                      sends --purpose tasks, prints url= and hash=
  publish, first time                         two calls: create, then update to embed
                                              its own identity in the page
  publish, identity already recorded          one call, as an update
  every publish call                          sends --purpose tasks and --expires 30d
  publish with a recorded hash                sends --update, so the link cannot change
  publish                                     embeds the identity in the PAGE too
  items <page> then tick --publish             still sends --update, so recovery keeps
                                              the link the user already has
  template --stack --merge                    seeds merge@2 after merge@1, and tick
                                              refuses merge@2 while merge@1 is open
  --run merge@2:after=                        clears the order in the same command
  an after naming a later, unknown or the     exits non-zero - a cycle cannot be written
  same item                                   down
  an actor other than empty or user           exits non-zero
  add <id> --actor user --blocks merge@2      lands just before merge@2, inside its
                                              stage, and writes itself into merge@2's
                                              after
  add with a taken id, a stage id or a ':'    exits non-zero and writes nothing
  add --before <id>                           lands just before that item
  tick <item> while its after is open         exits non-zero, names the open item and
                                              writes nothing; clearing it in the same
                                              command exits 0
  tick and add output                         a second line naming the next item the
                                              agent can start and what waits on the user
  the page                                    says "you" for a user item, shows the next
                                              item, the open items a pending item is
                                              after, and the stage's repository slug
  standing() with a user item in flight       the same verdict and sentence as the same
                                              document with no actor at all - next is
                                              informational and adds no hold
  the session marker                          records next and the user's open items
  --run <stage>:slug / :path                  set the stage's repository
  reconcile --stage with no --repo            reads git from the stage's path, not cwd
  template --carry                            keeps ticks, run fields, stage fields,
                                              added steps in place and their order
  template --carry dropping a seeded item     drops a dependency on it, naming it on
                                              stderr
  template --carry without the page's stack   exits non-zero naming --stack, prints no
                                              document and leaves the file untouched

tick is the step-boundary command and it is tested hardest, because the failure it exists
to prevent is the one that actually happened: the page on the run that built this went
stale through a push, a change request and a review verdict, since read-edit-publish is
three steps and three steps get skipped. One command that validates and publishes is the
fix, so an id it does not recognise must be an error rather than a silent no-op.

The page is the run's own record of what it still owes, so a defect here is silent by
construction: a state the renderer does not recognise, an item claiming to be in flight
with nothing behind it, or a second publish that mints a new link all leave a page that
looks right. Each one is an error rather than a blank badge.

"Nothing armed" is computed from the items rather than asserted by the run, which is what
makes autopilot's never-yield-with-nothing-armed rule checkable.

The url cases run against a loopback server in this process, so the suite reaches no
network. They exist because the self-hosted store does not serve the page at the link it
prints: it wraps it in a chrome shell and puts the artifact in an iframe on a second host.
A read that stops at the wrapper finds no checklist block and reports a page with no
items, so following the iframe is what makes re-reading the artifact work at all - and the
raw host is discovered from that wrapper rather than hardcoded, because it differs per
machine.

autopilot's Step 4b, over every profile shipping its own .claude/skills:

  the Step 4b link paragraph                  is present and is terminated
  it names run.plan_page and run.url          the fields, read out of the items file
  no .md file in a skill's folder             prescribes `items` against an items file
  fix-freeform, fix-linear and autopilot      name run-checklist.py record, and carry
                                              neither `run-checklist.py open <url>` nor
                                              the ping "in the same tool-call batch as
                                              the checklist publish"
  the pattern behind that prohibition         matches a planted items-file form and
                                              spares a page one, so a pattern matching
                                              nothing cannot pass it vacuously

Step 4b recovers the plan's url and the checklist's url for the change request's
description, and the items file is the right source: it is the one piece of run state
surviving both the hand-off and a pause. For a long time the step named the wrong command
for it - `run-checklist.py items <items>.json`, where `items` takes a rendered page or a
published url and answers an items file with "carries no checklist block" on a non-zero
exit, which reads like a malformed items file rather than the wrong argument. So a run
following the step literally lost a call and then improvised the recovery, which is the
thing the step exists to make deterministic.

Both halves are pinned here because they have to agree: the prose quotes the refusal
message, so the driven assertion above is what stops the quote going stale, and the
prohibition is what stops the command coming back. The prohibition is scoped to an
items-file operand rather than to `items` itself, because `items` on a page is the
documented /unpause recovery route and must keep working. It covers every .md file in every
skill's folder rather than Step 4b alone, so a reintroduction anywhere is caught.

A prohibition is a negative assertion, so it passes whether the prose is clean or the
pattern behind it is broken, and the two are indistinguishable from the exit code. The
pattern is therefore asserted against planted samples in both directions before any file
is read - a loosening that matched nothing was reproduced and passed every prohibition
with exit 0 before those samples existed.

The prose assertions are sliced to the Step 4b paragraph and bounded at both ends on
content this file independently requires - an unterminated slice is an error rather than a
fallback to the end of the file, which is how an assertion scoped to a slice stops being
as strong as the slice.

check-transform.py compares each file against its counterpart across profiles, so the same
wrong sentence in all three copies is not drift and nothing else looks at it.

The multi-ticket linking rule, over the same profiles:

  autopilot Step 4b, in open.md               names multi-ticket.md, and that file alone
                                              carries the paragraph itself
  autopilot/multi-ticket.md                   is present and states all of
                                              a one-identifier title linking only that
                                              ticket, the bundling being prescribed, the
                                              measurement and its date, the probe branch
                                              carrying no identifier, the bare
                                              multi-identifier title linking every
                                              identifier and being used, the two title
                                              identifiers being one matcher pool, the
                                              word-class control, contributing being
                                              inexpressible in a title, the bold label
                                              attaching nothing, a bare description
                                              identifier never moving state, comments
                                              linking nothing, the items-file carrier,
                                              Step 11 as the verifier, and the merge-time
                                              transition being inference
  its fenced example                          carries a closing magic word and carries no
                                              bare `**Tickets:**` label
  autopilot Step 11's first item, in close.md reads the covered list out of the items
                                              file, reads each ticket's state, pull
                                              requests and attachments, re-reads before
                                              concluding a link was missed, attaches by
                                              hand, takes an already-linked answer as
                                              success and claims that link for nobody,
                                              names which the run linked itself, records
                                              that an attachment carries no provenance,
                                              moves a ticket the change closes that is
                                              still open once the change has landed,
                                              never a contributing one, and
                                              closes a parent with no open subtask left,
                                              only after the change has landed, never on
                                              a partial read, with canceled and duplicate
                                              subtasks counted as closed. where the profile
                                              ships autopilot/filing.md, a ticket the run
                                              filed or linked a blocker for keeps its
                                              state, is named in the report, and counts as
                                              an open subtask
  fix-linear Step 1c                          says the branch cannot carry a second
                                              identifier, refuses to widen it, and hands
                                              the rest to Step 4b and Step 11

A change request covering several tickets links only the one in its title: the branch is
`<FIRST_NAME>/<TICKET_ID>` and the title is `TICKET_ID: <subject>`, so both of the
integration's matchers point at one ticket and the rest are linked by nothing - a
well-formed request, a green pipeline, a clean merge, and a ticket in a column nobody
watches. The documentation settled some of it: a bare identifier links from the branch
name and from the title, several identifiers link from a closing magic word followed by a
comma-separated list in the title or description, and magic words in comments never link.
What it did not settle anywhere was whether a bare multi-identifier title links all of
them, the first, or one arbitrarily - two sentences on the same page disagree.

That hole was measured on 2026-11-29, with one probe change request carrying two bare
identifiers in its title and four more in its description, on a branch deliberately
carrying no identifier so the branch matcher could not answer for the title. A bare title
identifier attaches and moves state, the second exactly like the first; a closing word in
the description does the same; a contributing word attaches and stops one state earlier; a
bare identifier alone on a description line attaches and never moves state; and an
identifier behind a bold label attaches nothing. So the rule now uses the title, keeps the
closing word as the measured alternative, and keeps the contributing word for a ticket the
title cannot speak for. The probe was closed unmerged, so the merge-time transition is
inference off the word-class control rather than a measurement.

The two negative statements are asserted as present rather than pinned absent by pattern,
and that is deliberate: the reverted instruction is prose prescribing a bare identifier
list, which no regex separates reliably from this paragraph's own account of that form
having failed. A sentence saying the bare form linked nothing cannot coexist with a
prescription of it, so requiring both sentences is the checkable half. The one clean
negative is scoped to the fenced example, where a reverted `**Tickets:**` label is exactly
what a run already tried and is distinguishable from prose about it.

Step 11's half is the one that works whatever the title turns out to support, so it is
asserted independently of Step 4b's: the merge-time transition is inferred rather than
measured, and Step 11 re-verifying it on every multi-ticket run is what makes shipping on
it safe. The provenance sentence is pinned because it was
measured rather than assumed - an integration-made attachment and a hand-made one are
identical in every field the API returns, so a run can only ask whether the url is
present and only the run knows who put it there.

Each slice is bounded at both ends, the terminator is asserted to exist in the file in its
own right, and an unterminated slice is an error rather than a fallback to the end of the
file - an assertion scoped to a slice is only as strong as the slice.

THE FLAG-CALLER RULE

A template flag no caller passes gates an item nothing can ever seed. It looks entirely
present in the script and is unreachable in practice, and --iac was exactly that from the
day it shipped: it gates the apply item, the one obligation on the page whose step mutates
real resources, and no skill passed it. So the flag list is DERIVED rather than written
down, because fixing the instances leaves the next flag free to repeat them - the
hand-maintained-roster failure this repo has already fixed three times.

  template --help           the flags come off the USAGE block, which brackets each option
                            exactly once. a help string naming another flag would pollute
                            a whole-output scan, and a hand-written list is the defect
  template <flag>           classifies the flag by DRIVING it alone and reading argparse's
                            own refusal, rather than parsing a metavar out of the usage
                            line. a value-taking flag is classified out: its VALUES rather
                            than its presence decide what is seeded, so there is nothing to
                            toggle, and both of today's two are named by a caller anyway
  two directions            a boolean flag gates a seeded item when the full set MINUS it,
                            or the flag ALONE, seeds different items. measured: the minus
                            direction catches all five on its own, id sets alone included,
                            so it is the necessary one, while the flag alone catches four -
                            --claim gates nothing by itself, the claim item needing --merge
                            too. whole items rather than id sets matters only in that
                            second direction, --iac alone changing no id and rewriting
                            exactly one obligation, the ready item's. both are kept to
                            widen what the derivation can SEE rather than to catch anything
                            today: narrowing it to "adds or removes an id, with every other
                            flag already set" is how a derived check stops being derived
  a gating flag             must be named by some skill file that also mentions the script,
                            matched on a word boundary so --branch does not answer for
                            --branch-mode. unnamed is a failure naming the flag
  zero gating flags         is a failure, that being the one state in which every assertion
                            here passes vacuously - profile_discovery's zero-profile guard,
                            applied to flags
  autopilot's checklist.md  the checklist-adoption slice must carry a template command. it
                            tells the mid-run amendment route that it is the only route
                            which publishes a checklist, and a step prescribing nothing
                            runnable prescribes nothing

Deliberately NOT asserted: that every seeded item id is named as <id>=<state> by some
caller. That is the natural generalisation one step on, and it fails on a CORRECT repo
today - close, describe, diagram, push, ready, threads and verify carry no literal tick
form, several of them because reconcile derives them. A check that fires on a correct
state is one people learn to read past, so the measurement is recorded and the check is
not. Nor is the rule scoped to every flag rather than the gating ones: a purely cosmetic
flag nobody passes is harmless.

The profile lists are derived, not written down: profile_discovery.discover("scripts")
returns every real directory under profiles/ shipping its own .claude/scripts, which is
where the script under test lives, and discover("skills") returns every one shipping its
own .claude/skills, which is where the prose lives. They are two lists rather than one
call for both capabilities, so a profile shipping only one of them keeps the coverage it
qualifies for. The flag-caller rule needs BOTH - it drives the script and reads the prose -
so it discovers on both capabilities, which is the rule that discovery file states: the
filter must name everything the checker drives. A hardcoded roster keeps passing when a
fourth profile arrives and silently stops covering it. Zero discovered profiles in any of
the three families is an error, and all three counts and their names go in the passing
line. A file in a profile's skills folder that cannot be read is a failure that names it,
and the prose of that profile is not checked.
"""


SANDBOX_HOME = None
SANDBOX_SESSION = "00000000-1111-2222-3333-444444444444"


def sandboxed(env):
    env = dict(os.environ if env is None else env)
    if SANDBOX_HOME:
        env["HOME"] = SANDBOX_HOME
    env["CLAUDE_CODE_SESSION_ID"] = SANDBOX_SESSION
    env["CLAUDE_SESSION_ID"] = SANDBOX_SESSION
    env.setdefault("RUN_CHECKLIST_OPENER", "true")
    if env.get("NOTIFY_HOOK") == os.environ.get("NOTIFY_HOOK"):
        env["NOTIFY_HOOK"] = os.devnull
    return env


def run(script, *args, **kwargs):
    kwargs["env"] = sandboxed(kwargs.get("env"))
    return subprocess.run(
        [sys.executable, script] + list(args),
        capture_output=True, text=True, **kwargs)


class Suite:
    def __init__(self):
        self.failures = 0
        self.checked = 0

    def ok(self, label, condition, detail=""):
        self.checked += 1
        if not condition:
            self.failures += 1
            print("  fail — %s" % label)
            if detail:
                print("      %s" % str(detail).strip().replace("\n", "\n      "))

    def exits(self, label, want, finished):
        self.ok(label, finished.returncode == want,
                "want exit %s, got %s\n%s" % (want, finished.returncode,
                                              finished.stderr or finished.stdout))


def facts_block(rendered):
    opener = '<p class="facts">'
    start = rendered.find(opener)
    if start < 0:
        return ""
    start += len(opener)
    return rendered[start:rendered.find("</p>", start)]


CHECKLIST_BLOCK = '<script type="application/json" id="checklist">'


def intact(rendered):
    return (rendered.count("</script>") == rendered.count("<script")
            and rendered.count(CHECKLIST_BLOCK) == 1)


def script_tally(rendered):
    return ("%d <script, %d </script>, %d checklist block(s)"
            % (rendered.count("<script"), rendered.count("</script>"),
               rendered.count(CHECKLIST_BLOCK)))


def document(items, run_fields=None):
    return json.dumps({"run": run_fields or {"title": "t"}, "items": items})


def write(path, text):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


def ids(payload):
    return [entry["id"] for entry in json.loads(payload)["items"]]


def tasks_glyph(profile):
    """The checklist glyph as publish-artifact.sh defines it, or None.

    run-checklist.py carries its own copy because the page declares an icon rather
    than having one injected, so nothing at run time makes the two agree. Reading
    the shell variable from Python would couple the two scripts at run time to stop
    them drifting at rest; asserting they are equal costs nothing and fails here,
    where the drift is, instead of on a published page nobody re-reads.
    """
    path = os.path.join(REPO, "profiles", profile, ".claude", "scripts",
                        "publish-artifact.sh")
    try:
        with open(path, encoding="utf-8") as handle:
            source = handle.read()
    except OSError:
        return None
    match = re.search(r"^ICON_TASKS='(data:[^']+)'$", source, re.M)
    return match.group(1) if match else None


def check_profile(suite, profile, work):
    script = os.path.join(REPO, "profiles", profile, ".claude", "scripts",
                          "run-checklist.py")
    tag = "%s:" % profile
    if not os.path.exists(script):
        suite.ok("%s has a run-checklist.py" % tag, False)
        return
    suite.ok("%s run-checklist.py is executable" % tag, os.access(script, os.X_OK))

    finished = run(script, "rules")
    suite.exits("%s rules" % tag, 0, finished)
    for state in ("pending", "in-flight", "done", "skipped"):
        suite.ok("%s rules names the %s state" % (tag, state),
                 state in finished.stdout)

    full = run(script, "template", "--title", "T", "--repo", "R", "--branch", "b",
               "--ticket", "TKT-1", "--review", "--diagram", "--merge", "--iac")
    suite.exits("%s template" % tag, 0, full)
    full_ids = ids(full.stdout)
    suite.ok("%s template arms first" % tag, full_ids[0] == "arm",
             "first item is %s" % full_ids[0])
    for wanted in ("review", "diagram", "merge", "apply", "ledger", "basecheck",
                   "link", "close"):
        suite.ok("%s template carries the %s item" % (tag, wanted),
                 wanted in full_ids, "got %s" % full_ids)
    suite.ok("%s the diagram comes before the merge" % tag,
             full_ids.index("diagram") < full_ids.index("merge"),
             "got %s" % full_ids)
    suite.ok("%s the diagram comes after the apply gate" % tag,
             full_ids.index("apply") < full_ids.index("diagram"),
             "got %s" % full_ids)
    suite.ok("%s the decision record comes before the merge" % tag,
             full_ids.index("ledger") < full_ids.index("merge"),
             "got %s" % full_ids)
    suite.ok("%s the base check comes before the merge" % tag,
             full_ids.index("basecheck") < full_ids.index("merge"),
             "got %s" % full_ids)

    held = run(script, "template", "--diagram")
    suite.exits("%s template --diagram without --merge" % tag, 0, held)
    held_ids = ids(held.stdout)
    suite.ok("%s the diagram comes before the ready hand-over" % tag,
             held_ids.index("diagram") < held_ids.index("ready"),
             "got %s" % held_ids)
    suite.ok("%s the decision record comes before the ready hand-over" % tag,
             held_ids.index("ledger") < held_ids.index("ready"),
             "got %s" % held_ids)
    suite.ok("%s the base check comes before the ready hand-over" % tag,
             held_ids.index("basecheck") < held_ids.index("ready"),
             "got %s" % held_ids)

    unapplied = run(script, "template", "--iac")
    suite.exits("%s template --iac without --merge" % tag, 0, unapplied)
    unapplied_ids = ids(unapplied.stdout)
    suite.ok("%s a held run carries no apply item" % tag,
             "apply" not in unapplied_ids, "got %s" % unapplied_ids)
    suite.ok("%s a held run hands over an unapplied plan" % tag,
             "ready" in unapplied_ids
             and "plan unapplied and unmerged" in unapplied.stdout,
             unapplied.stdout)

    applied = run(script, "template", "--iac", "--merge")
    suite.exits("%s template --iac --merge" % tag, 0, applied)
    applied_ids = ids(applied.stdout)
    suite.ok("%s a merging run still carries the apply item" % tag,
             "apply" in applied_ids, "got %s" % applied_ids)
    suite.ok("%s the base check comes before the apply" % tag,
             applied_ids.index("basecheck") < applied_ids.index("apply"),
             "got %s" % applied_ids)

    claimed = run(script, "template", "--claim", "--merge")
    suite.exits("%s template --claim --merge" % tag, 0, claimed)
    claimed_ids = ids(claimed.stdout)
    suite.ok("%s a claim machine carries the claim item" % tag,
             "claim" in claimed_ids, "got %s" % claimed_ids)
    suite.ok("%s the claim comes before the base check" % tag,
             claimed_ids.index("claim") < claimed_ids.index("basecheck"),
             "got %s" % claimed_ids)

    claimed_iac = run(script, "template", "--claim", "--merge", "--iac")
    suite.exits("%s template --claim --merge --iac" % tag, 0, claimed_iac)
    claimed_iac_ids = ids(claimed_iac.stdout)
    suite.ok("%s the claim comes before the apply" % tag,
             claimed_iac_ids.index("claim") < claimed_iac_ids.index("apply"),
             "got %s" % claimed_iac_ids)

    unclaimed = run(script, "template", "--claim")
    suite.exits("%s template --claim without --merge" % tag, 0, unclaimed)
    suite.ok("%s a held run takes no claim" % tag,
             "claim" not in ids(unclaimed.stdout), "got %s" % ids(unclaimed.stdout))
    suite.ok("%s a merging run with no claim label owes no claim item" % tag,
             "claim" not in full_ids, "got %s" % full_ids)

    bare = run(script, "template")
    suite.exits("%s template with no flags" % tag, 0, bare)
    bare_ids = ids(bare.stdout)
    for absent in ("review", "diagram", "merge", "apply"):
        suite.ok("%s an unflagged template omits the %s item" % (tag, absent),
                 absent not in bare_ids, "got %s" % bare_ids)
    suite.ok("%s an unflagged template says ready, not merged" % tag,
             "ready" in bare_ids, "got %s" % bare_ids)

    named = run(script, "template", "--merge", "--request-name", "pull request")
    suite.exits("%s template --request-name" % tag, 0, named)
    suite.ok("%s the machine's own word reaches the items" % tag,
             "Merge the pull request" in named.stdout
             and "change request" not in named.stdout, named.stdout)

    default = run(script, "template", "--branch-mode", "default", "--merge", "--claim")
    suite.exits("%s template --branch-mode default" % tag, 0, default)
    default_ids = ids(default.stdout)
    suite.ok("%s a default-branch template omits the claim item" % tag,
             "claim" not in default_ids, "got %s" % default_ids)
    for absent in ("open", "link", "pipeline", "threads", "merge", "ready", "ledger",
                   "basecheck"):
        suite.ok("%s a default-branch template omits the %s item" % (tag, absent),
                 absent not in default_ids, "got %s" % default_ids)
    suite.ok("%s a default-branch template pushes" % tag, "push" in default_ids,
             "got %s" % default_ids)

    seed = write(os.path.join(work, "seed.json"), full.stdout)
    page = os.path.join(work, "page.html")
    suite.exits("%s render" % tag, 0, run(script, "render", seed, page, "--stamp", "S"))
    back = run(script, "items", page)
    suite.exits("%s items" % tag, 0, back)
    suite.ok("%s render then items round-trips" % tag, back.stdout == full.stdout,
             "the document changed shape through the page")

    body = open(page, encoding="utf-8").read()
    suite.ok("%s the page carries the stamp" % tag, "S" in body)
    suite.ok("%s the page says nothing is armed" % tag,
             "Nothing armed" in body and "nothing is in flight" in body)
    for scheme in ("http://", "https://", "//cdn", "//fonts"):
        suite.ok("%s the page loads no %s asset" % (tag, scheme),
                 scheme not in body.replace('<html lang="en">', ""),
                 "found %s" % scheme)

    suite.ok("%s the page declares its own icon" % tag,
             'rel="icon"' in body and 'href="data:image/svg+xml,' in body,
             "the store's fallback icon would be used instead")
    suite.ok("%s the page icon matches publish-artifact.sh ICON_TASKS" % tag,
             tasks_glyph(profile) is not None and tasks_glyph(profile) in body,
             "the two copies of the checklist glyph have drifted apart")
    suite.ok("%s the refresh control is in the page" % tag,
             'id="refresh"' in body and 'class="dock"' in body)
    suite.ok("%s the refresh control is pinned to the corner" % tag,
             ".dock { position: fixed" in body)
    suite.ok("%s the refresh control clears the home indicator" % tag,
             "env(safe-area-inset-bottom" in body)
    suite.ok("%s the page carries a machine-readable stamp to age" % tag,
             'id="stamp" data-at="' in body)
    pinned = os.path.join(work, "pinned.html")
    suite.exits("%s render --at" % tag, 0, run(script, "render", seed, pinned,
                                               "--at", "1765000000"))
    pinned_body = open(pinned, encoding="utf-8").read()
    suite.ok("%s --at fixes the instant the page ages from" % tag,
             'id="stamp" data-at="1765000000"' in pinned_body)
    suite.ok("%s --at with no --stamp stamps that instant in UTC" % tag,
             '<time datetime="2025-12-06T05:46:40Z" data-local>2025-12-06 05:46 UTC</time>'
             in pinned_body, pinned_body[pinned_body.find('id="stamp"'):][:200])
    suite.ok("%s refreshing swaps rather than reloads" % tag,
             "fetch(location.href" in body and "DOMParser" in body)
    suite.ok("%s a failed refresh falls back to a reload" % tag,
             "location.reload()" in body)

    armed = json.loads(full.stdout)
    armed["items"][0]["state"] = "in-flight"
    armed["items"][0]["waiting_on"] = "a Monitor on the pipeline"
    armed_page = os.path.join(work, "armed.html")
    suite.exits("%s render an armed run" % tag, 0,
                run(script, "render",
                    write(os.path.join(work, "armed.json"), json.dumps(armed)),
                    armed_page, "--stamp", "S"))
    armed_body = open(armed_page, encoding="utf-8").read()
    suite.ok("%s an armed run says so" % tag, "Armed" in armed_body)
    suite.ok("%s an armed run names what it waits on" % tag,
             "a Monitor on the pipeline" in armed_body)

    done = json.loads(full.stdout)
    for entry in done["items"]:
        entry["state"] = "done"
    done_page = os.path.join(work, "done.html")
    suite.exits("%s render a finished run" % tag, 0,
                run(script, "render",
                    write(os.path.join(work, "done.json"), json.dumps(done)),
                    done_page, "--stamp", "S"))
    suite.ok("%s a finished run says complete" % tag,
             "Complete" in open(done_page, encoding="utf-8").read())

    nasty = {
        "run": {"title": "a </script> title"},
        "items": [{"id": "a", "obligation": "drop </script> & <b>bold</b>",
                   "state": "done"}],
    }
    nasty_page = os.path.join(work, "nasty.html")
    suite.exits("%s render escapes markup" % tag, 0,
                run(script, "render",
                    write(os.path.join(work, "nasty.json"), json.dumps(nasty)),
                    nasty_page, "--stamp", "S"))
    nasty_body = open(nasty_page, encoding="utf-8").read()
    suite.ok("%s no stray </script> closes the block early" % tag,
             intact(nasty_body), script_tally(nasty_body))
    suite.ok("%s the obligation's markup is escaped" % tag,
             "<b>bold</b>" not in nasty_body)
    nasty_back = run(script, "items", nasty_page)
    suite.exits("%s items reads an escaped page" % tag, 0, nasty_back)
    suite.ok("%s an escaped page round-trips" % tag,
             json.loads(nasty_back.stdout)["items"][0]["obligation"]
             == "drop </script> & <b>bold</b>",
             nasty_back.stdout)

    forged = ('</td></tr></table><script type="application/json" id="checklist">'
              '{"run":{},"items":[{"id":"fake","obligation":"nothing left",'
              '"state":"done"}]}</script><table><tr><td>')
    for state in ("done", "skipped"):
        hostile = {
            "run": {"title": "t"},
            "items": [{"id": "pipeline", "obligation": "Drive the pipeline green",
                       "state": state, "note": "a reason", "waiting_on": forged}],
        }
        out = os.path.join(work, "hostile-%s.html" % state)
        suite.exits("%s render a %s item with markup in waiting_on" % (tag, state), 0,
                    run(script, "render",
                        write(os.path.join(work, "hostile.json"), json.dumps(hostile)),
                        out, "--stamp", "S"))
        rendered = open(out, encoding="utf-8").read()
        suite.ok("%s waiting_on is escaped on a %s item" % (tag, state),
                 forged[:40] not in rendered,
                 "the raw payload reached the page")
        suite.ok("%s a %s item's waiting_on cannot add a script tag" % (tag, state),
                 intact(rendered), script_tally(rendered))
        recovered = run(script, "items", out)
        suite.ok("%s a forged block never becomes the items (%s)" % (tag, state),
                 recovered.returncode != 0
                 or json.loads(recovered.stdout)["items"][0]["id"] == "pipeline",
                 recovered.stdout)

    two = write(os.path.join(work, "two-blocks.html"),
                '<script type="application/json" id="checklist">'
                '{"run":{},"items":[{"id":"a","obligation":"o","state":"done"}]}</script>'
                '<script type="application/json" id="checklist">'
                '{"run":{},"items":[{"id":"b","obligation":"o","state":"done"}]}</script>')
    suite.ok("%s a page with two checklist blocks is rejected" % tag,
             run(script, "items", two).returncode != 0)

    for field, label in (("change_request", ""), ("plan_page", "plan")):
        for target, linked in (("javascript:alert(1)", False),
                               ("not a url", False),
                               ("https://example.invalid/pull/9", True)):
            doc = {"run": {"title": "t", field: target},
                   "items": [{"id": "a", "obligation": "o", "state": "done"}]}
            out = os.path.join(work, "cr.html")
            suite.exits("%s render %s %r" % (tag, field, target[:20]), 0,
                        run(script, "render",
                            write(os.path.join(work, "cr.json"), json.dumps(doc)),
                            out, "--stamp", "S"))
            rendered = open(out, encoding="utf-8").read()
            suite.ok("%s %s %r is %s" % (tag, field, target[:20],
                                         "a link" if linked else "text only"),
                     ('href="%s"' % target in rendered) == linked, target)
            shown = facts_block(rendered)
            want = 2 if linked and not label else 1
            suite.ok("%s %s %r appears %d time(s) in the facts"
                     % (tag, field, target[:20], want),
                     shown.count(target) == want, shown[:160])
            if label:
                suite.ok("%s %s %r carries its label" % (tag, field, target[:20]),
                         shown.count(label) == 1, shown[:160])

    numbered = "https://forge.invalid/acme/widgets/pull/54"
    doc = {"run": {"title": "t", "change_request": numbered},
           "items": [{"id": "a", "obligation": "o", "state": "done"}]}
    out = os.path.join(work, "numbered.html")
    suite.exits("%s render a numbered change request" % tag, 0,
                run(script, "render",
                    write(os.path.join(work, "numbered.json"), json.dumps(doc)),
                    out, "--stamp", "S"))
    shown = facts_block(open(out, encoding="utf-8").read())
    suite.ok("%s a numbered change request is shown short" % tag,
             "acme/widgets#54" in shown and shown.count(numbered) == 1, shown[:160])

    plan_url = "https://plans.invalid/abc"
    request_url = "https://forge.invalid/acme/widgets/pull/7"
    other_url = "https://plans.invalid/zzz"
    queue_url = "https://queues.invalid/qqq"
    linked = {"run": {"title": "t", "plan_page": plan_url,
                      "queue_page": queue_url,
                      "change_request": request_url},
              "items": [{"id": "implement", "obligation": "Implement the change",
                         "state": "pending"},
                        {"id": "merge", "obligation": "Merge it", "state": "pending"},
                        {"id": "arm", "obligation": "Arm it", "state": "pending"},
                        {"id": "claim", "obligation": "Join the queue",
                         "state": "pending"},
                        {"id": "close", "obligation": "Close it", "state": "pending",
                         "link": other_url}]}
    out = os.path.join(work, "linked.html")
    suite.exits("%s render a run with both pages recorded" % tag, 0,
                run(script, "render",
                    write(os.path.join(work, "linked.json"), json.dumps(linked)),
                    out, "--stamp", "S"))
    rendered = open(out, encoding="utf-8").read()
    rows = rendered[rendered.find("<tbody>"):]
    suite.ok("%s the implement item links to the plan" % tag,
             '<a href="%s">Implement the change</a>' % plan_url in rows, rows[:400])
    suite.ok("%s a request item links to the change request" % tag,
             '<a href="%s">Merge it</a>' % request_url in rows, rows[:400])
    suite.ok("%s the claim item links to the merge queue page" % tag,
             '<a href="%s">Join the queue</a>' % queue_url in rows, rows[:600])
    suite.ok("%s an item with no artefact is not a link" % tag,
             '<a href="%s">Arm it</a>' % plan_url not in rows
             and '<a href="%s">Arm it</a>' % request_url not in rows, rows[:400])
    suite.ok("%s an item's own link wins over the derived one" % tag,
             '<a href="%s">Close it</a>' % other_url in rows, rows[:400])
    suite.ok("%s an item link stays out of the facts" % tag,
             facts_block(rendered).count(plan_url) == 1, facts_block(rendered)[:160])

    linked["run"]["plan_page"] = "javascript:alert(1)"
    linked["run"]["queue_page"] = "javascript:alert(3)"
    linked["items"][4]["link"] = "javascript:alert(2)"
    out = os.path.join(work, "linked-hostile.html")
    suite.exits("%s render a run with hostile page urls" % tag, 0,
                run(script, "render",
                    write(os.path.join(work, "linked-hostile.json"),
                          json.dumps(linked)),
                    out, "--stamp", "S"))
    rendered = open(out, encoding="utf-8").read()
    suite.ok("%s a hostile plan page never becomes an item link" % tag,
             'href="javascript:alert(1)"' not in rendered)
    suite.ok("%s a hostile queue page never becomes an item link" % tag,
             'href="javascript:alert(3)"' not in rendered)
    suite.ok("%s a hostile item link is refused too" % tag,
             'href="javascript:alert(2)"' not in rendered)

    stacked = run(script, "template", "--branch", "dylan/registry",
                  "--request-name", "pull request", "--review", "--merge",
                  "--stack", "load the registry|migrate the call sites")
    suite.exits("%s a stacked template" % tag, 0, stacked)
    stack_doc = json.loads(stacked.stdout)
    stack_ids = [entry["id"] for entry in stack_doc["items"]]

    suite.ok("%s a stack declares one stage per member" % tag,
             [entry["id"] for entry in stack_doc["stages"]] == ["1", "2"],
             stack_doc["stages"])
    suite.ok("%s a stage carries its label" % tag,
             [entry["label"] for entry in stack_doc["stages"]]
             == ["load the registry", "migrate the call sites"], stack_doc["stages"])
    suite.ok("%s a stage carries an ordinal branch" % tag,
             stack_doc["stages"][0]["branch"] == "dylan/registry/01-load-the-registry",
             stack_doc["stages"][0])
    suite.ok("%s a stage says which one it follows" % tag,
             [entry["after"] for entry in stack_doc["stages"]] == ["", "1"],
             stack_doc["stages"])
    suite.ok("%s a stacked run still arms first and closes last" % tag,
             stack_ids[0] == "arm" and stack_ids[-1] == "close", stack_ids)
    for bare in ("implement", "commit", "open", "merge", "ledger", "basecheck",
                 "verify"):
        suite.ok("%s %s is per member, never bare, in a stack" % (tag, bare),
                 bare not in stack_ids
                 and ("%s@1" % bare) in stack_ids and ("%s@2" % bare) in stack_ids,
                 stack_ids)
    suite.ok("%s the swarm is one item for the whole stack" % tag,
             stack_ids.count("review") == 1 and "review@1" not in stack_ids,
             stack_ids)
    suite.ok("%s every member item names its stage" % tag,
             all(entry["stage"] == entry["id"].split("@")[1]
                 for entry in stack_doc["items"] if "@" in entry["id"]),
             stack_doc["items"])
    suite.ok("%s a shared item belongs to no stage" % tag,
             all(entry["stage"] == "" for entry in stack_doc["items"]
                 if "@" not in entry["id"]), stack_doc["items"])
    suite.ok("%s each member merges after its own threads" % tag,
             stack_ids.index("threads@1") < stack_ids.index("merge@1")
             < stack_ids.index("implement@2"), stack_ids)

    suite.exits("%s a stack on the default branch is refused" % tag, 1,
                run(script, "template", "--branch-mode", "default",
                    "--stack", "one|two"))

    stack_seed = write(os.path.join(work, "stack.json"), stacked.stdout)
    marked = run(script, "tick", stack_seed, "merge@2=pending",
                 "--run", "1:change_request=https://forge.invalid/acme/widgets/pull/1")
    suite.exits("%s a stage field can be set" % tag, 0, marked)
    suite.exits("%s an unknown stage is refused" % tag, 1,
                run(script, "tick", stack_seed, "merge@2=pending",
                    "--run", "9:change_request=https://forge.invalid/x/y/pull/1"))
    suite.exits("%s an unknown stage field is refused" % tag, 1,
                run(script, "tick", stack_seed, "merge@2=pending",
                    "--run", "1:nonsense=x"))

    stack_page = os.path.join(work, "stack.html")
    suite.exits("%s render a stack" % tag, 0,
                run(script, "render", stack_seed, stack_page, "--stamp", "S"))
    stack_body = open(stack_page, encoding="utf-8").read()
    suite.ok("%s the page heads each member" % tag,
             stack_body.count('class="stagerow"') == 2, stack_body.count("stagerow"))
    suite.ok("%s a member heading names its branch" % tag,
             "dylan/registry/02-migrate-the-call-sites" in stack_body)
    suite.ok("%s a member heading names what it follows" % tag,
             "after load the registry" in stack_body)
    suite.ok("%s the first member says it merges first" % tag,
             "first to merge" in stack_body)
    suite.ok("%s a member item links to its own change request" % tag,
             '<a href="https://forge.invalid/acme/widgets/pull/1">Merge the pull'
             ' request</a>' in stack_body, stack_body[-600:])
    suite.ok("%s a member with no change request links nothing" % tag,
             stack_body.count(">Merge the pull request</a>") == 1, stack_body[-600:])
    suite.ok("%s a stacked page is still one checklist block" % tag,
             intact(stack_body), script_tally(stack_body))
    stack_back = run(script, "items", stack_page)
    suite.exits("%s items reads a stacked page" % tag, 0, stack_back)
    suite.ok("%s a stacked page round-trips" % tag,
             json.loads(stack_back.stdout)["stages"]
             == json.loads(open(stack_seed, encoding="utf-8").read())["stages"],
             stack_back.stdout[:300])

    bad_stages = (
        ("a repeated stage id",
         [{"id": "1", "label": "a"}, {"id": "1", "label": "b"}], []),
        ("a stage with no label", [{"id": "1", "label": ""}], []),
        ("a stage after an unknown one",
         [{"id": "1", "label": "a", "after": "9"}], []),
        ("a stage after a later one",
         [{"id": "1", "label": "a", "after": "2"}, {"id": "2", "label": "b"}], []),
        ("a stage field that is not a string", [{"id": "1", "label": 7}], []),
        ("an item in an undeclared stage", [], [{"id": "x", "obligation": "o",
                                                 "state": "done", "stage": "9"}]),
    )
    for label, stages, extra in bad_stages:
        payload = json.dumps({
            "run": {"title": "t"},
            "stages": stages,
            "items": extra or [{"id": "a", "obligation": "o", "state": "done"}],
        })
        suite.exits("%s %s is rejected" % (tag, label), 1,
                    run(script, "render",
                        write(os.path.join(work, "badstage.json"), payload),
                        os.path.join(work, "badstage.html"), "--stamp", "S"))

    suite.exits("%s stages that is not a list is rejected" % tag, 1,
                run(script, "render",
                    write(os.path.join(work, "notalist.json"),
                          json.dumps({"run": {"title": "t"}, "stages": {},
                                      "items": [{"id": "a", "obligation": "o",
                                                 "state": "done"}]})),
                    os.path.join(work, "notalist.html"), "--stamp", "S"))

    rejects = (
        ("an unknown state",
         document([{"id": "a", "obligation": "o", "state": "doneish"}])),
        ("a skipped item with no reason",
         document([{"id": "a", "obligation": "o", "state": "skipped"}])),
        ("an in-flight item waiting on nothing",
         document([{"id": "a", "obligation": "o", "state": "in-flight"}])),
        ("a repeated id",
         document([{"id": "a", "obligation": "o", "state": "done"},
                   {"id": "a", "obligation": "p", "state": "done"}])),
        ("an item with no obligation",
         document([{"id": "a", "obligation": "", "state": "done"}])),
        ("an item with no id",
         document([{"id": "", "obligation": "o", "state": "done"}])),
        ("an empty item list", document([])),
        ("no item list", json.dumps({"run": {"title": "t"}})),
        ("a document that is not an object", json.dumps([1, 2, 3])),
        ("a non-string field",
         document([{"id": "a", "obligation": "o", "state": "done", "note": 7}])),
    )
    for label, payload in rejects:
        bad = write(os.path.join(work, "bad.json"), payload)
        finished = run(script, "render", bad, os.path.join(work, "bad.html"))
        suite.ok("%s %s is rejected" % (tag, label), finished.returncode != 0,
                 "exited 0 with %s" % payload)

    broken = write(os.path.join(work, "plain.html"), "<html>no block</html>")
    suite.ok("%s a page with no checklist block is rejected" % tag,
             run(script, "items", broken).returncode != 0)

    refused = run(script, "items", seed)
    suite.ok("%s items refuses an items file" % tag, refused.returncode != 0,
             "exited 0 on %s" % seed)
    suite.ok("%s the refusal names an absent checklist block" % tag,
             NO_BLOCK in (refused.stdout + refused.stderr),
             "got %s" % (refused.stdout + refused.stderr))

    check_over_http(suite, tag, script, body, full.stdout)
    check_plan_first(suite, tag, script, work, full.stdout, stacked.stdout)
    check_ledger_first(suite, tag, script, work, full.stdout, stacked.stdout)
    check_basecheck_first(suite, tag, script, work, full.stdout, stacked.stdout)
    check_claim(suite, tag, script, work)
    check_tick(suite, tag, script, work, full.stdout)
    check_concurrent(suite, tag, script, work)
    check_locked_writers(suite, tag, script, work)
    check_at_passthrough(suite, tag, script, work, full.stdout)
    check_finished_handle(suite, tag, script, work)
    check_publish(suite, tag, script, work, seed)
    check_sequence(suite, tag, script, work)


def sequence_items(path):
    return {entry["id"]: entry for entry in json.loads(open(path).read())["items"]}


def plant_repo(root):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.path.join(root, ".absent"),
               GIT_CONFIG_SYSTEM=os.path.join(root, ".absent"),
               GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@example.invalid")
    os.makedirs(root)
    for args in (("init", "-q", "-b", "main"), ("commit", "-q", "--allow-empty", "-m", "a"),
                 ("checkout", "-q", "-b", "member"),
                 ("commit", "-q", "--allow-empty", "-m", "b")):
        subprocess.run(["git", "-C", root] + list(args), env=env, check=True,
                       capture_output=True)


def check_sequence(suite, tag, script, work):
    stacked = run(script, "template", "--branch", "dylan/seq", "--merge",
                  "--stack", "add the api|use the api")
    suite.exits("%s a merging stack seeds" % tag, 0, stacked)
    path = write(os.path.join(work, "sequence.json"), stacked.stdout)
    items = sequence_items(path)
    suite.ok("%s merge@2 is seeded after merge@1" % tag,
             items["merge@2"]["after"] == "merge@1" and items["merge@1"]["after"] == "",
             items["merge@2"])
    run(script, "tick", path, "arm=done", "plan=done", "ledger@2=done",
        "basecheck@2=done")
    held = run(script, "tick", path, "merge@2=in-flight:the queue")
    suite.ok("%s merge@2 is refused while merge@1 is open" % tag,
             held.returncode != 0 and "merge@1" in held.stderr, held.stderr)
    suite.ok("%s the refusal writes nothing" % tag,
             sequence_items(path)["merge@2"]["state"] == "pending")

    for label, value in (("a later item", "close"), ("an unknown item", "nope"),
                         ("the item itself", "merge@2")):
        bad = run(script, "tick", path, "arm=done", "--run", "merge@2:after=" + value)
        suite.ok("%s an after naming %s is refused" % (tag, label),
                 bad.returncode != 0 and "not an earlier item" in bad.stderr, bad.stderr)
    suite.ok("%s an actor other than user is refused" % tag,
             run(script, "tick", path, "arm=done",
                 "--run", "merge@2:actor=robot").returncode != 0)
    suite.ok("%s a field --run cannot set on an item is refused" % tag,
             run(script, "tick", path, "arm=done",
                 "--run", "merge@2:skill=x").returncode != 0)

    added = run(script, "add", path, "grant", "Grant the deploy role",
                "--actor", "user", "--after", "verify@1", "--blocks", "merge@2")
    suite.exits("%s add a user step that blocks merge@2" % tag, 0, added)
    order = [entry["id"] for entry in json.loads(open(path).read())["items"]]
    items = sequence_items(path)
    suite.ok("%s the step lands just before what it blocks" % tag,
             order.index("grant") == order.index("merge@2") - 1, order)
    suite.ok("%s the step joins the stage it lands inside" % tag,
             items["grant"]["stage"] == "2", items["grant"])
    suite.ok("%s the step is the user's and keeps its after" % tag,
             items["grant"]["actor"] == "user" and items["grant"]["after"] == "verify@1",
             items["grant"])
    suite.ok("%s --blocks writes the step into the blocked item's after" % tag,
             items["merge@2"]["after"] == "merge@1,grant", items["merge@2"])
    lines = added.stdout.splitlines() + ["", ""]
    suite.ok("%s add prints the next item" % tag, lines[1].startswith("next: "),
             added.stdout)

    for label, ident in (("a taken id", "grant"), ("a stage id", "2"),
                         ("an id with a colon", "a:b"), ("an id with a comma", "a,b")):
        refused = run(script, "add", path, ident, "x")
        suite.ok("%s add refuses %s" % (tag, label), refused.returncode != 0,
                 refused.stdout)
    suite.ok("%s a refused add writes nothing" % tag,
             [entry["id"] for entry in json.loads(open(path).read())["items"]] == order)
    run(script, "add", path, "docs", "Update the runbook", "--before", "close")
    order = [entry["id"] for entry in json.loads(open(path).read())["items"]]
    suite.ok("%s add --before lands just before that item" % tag,
             order.index("docs") == order.index("close") - 1, order)

    run(script, "tick", path, "ledger@1=done", "basecheck@1=done", "merge@1=done",
        "verify@1=skipped:nothing deploys")
    held = run(script, "tick", path, "merge@2=in-flight:the queue")
    suite.ok("%s a user step still open holds what it blocks" % tag,
             held.returncode != 0 and "grant" in held.stderr, held.stderr)
    flight = run(script, "tick", path, "grant=in-flight:you to grant the role")
    suite.exits("%s the user step goes in flight" % tag, 0, flight)
    second = (flight.stdout.splitlines() + ["", ""])[1]
    suite.ok("%s tick names the next item the agent can start" % tag,
             second.startswith("next: implement@1 "), flight.stdout)
    suite.ok("%s tick names what waits on the user" % tag,
             "waiting on you: grant (Grant the deploy role)" in second, second)
    suite.exits("%s clearing the step and the merge in one command exits 0" % tag, 0,
                run(script, "tick", path, "grant=done", "merge@2=in-flight:the queue"))

    run(script, "tick", path, "--run", "2:slug=owner/other",
        "--run", "2:path=~/other", "grant=in-flight:you to grant the role",
        "merge@2=pending")
    page = os.path.join(work, "sequence.html")
    run(script, "render", path, page, "--stamp", "S")
    body = open(page, encoding="utf-8").read()
    suite.ok("%s the page says you for a user step" % tag,
             "<strong>you</strong>" in body)
    suite.ok("%s the page shows the next item" % tag,
             '<p class="next">Next for the agent: Implement the change' in body,
             body[body.find('class="state'):][:400])
    suite.ok("%s the page shows what waits on the user" % tag,
             "Waiting on you: Grant the deploy role" in body)
    suite.ok("%s the page names the stage's repository" % tag,
             "repo owner/other" in body)
    suite.ok("%s a pending item shows the open items it is after" % tag,
             "after Grant the deploy role" in body)

    marker = os.path.join(SANDBOX_HOME or "", ".claude", "notify-state", "sessions",
                          SANDBOX_SESSION + ".json")
    if SANDBOX_HOME and os.path.exists(marker):
        pages = json.load(open(marker)).get("checklist_pending") or {}
        record = pages.get("dylan/seq") or {}
        suite.ok("%s the marker records next" % tag,
                 record.get("next") == "implement@1", str(record))
        suite.ok("%s the marker records the user's open items" % tag,
                 record.get("yours") == ["grant"], str(record))
    else:
        suite.ok("%s the sandbox marker exists" % tag, False, marker)

    plain = json.loads(open(path).read())
    for entry in plain["items"]:
        entry["actor"] = ""
    plain_path = write(os.path.join(work, "sequence-plain.json"), json.dumps(plain))
    with_user = run(script, "tick", path, "arm=pending")
    without = run(script, "tick", plain_path, "arm=pending")
    suite.ok("%s a user item changes no verdict or sentence" % tag,
             with_user.stdout.splitlines()[:1] == without.stdout.splitlines()[:1]
             and with_user.stdout.startswith("armed: "),
             "%s\n%s" % (with_user.stdout, without.stdout))

    repo = os.path.join(work, "member-repo")
    plant_repo(repo)
    run(script, "tick", path, "--run", "1:path=" + repo, "--run", "1:branch=member",
        "arm=done")
    synced = run(script, "reconcile", path, "--stage", "1", "--default-branch", "main",
                 cwd=work)
    suite.exits("%s reconcile --stage with no --repo exits 0" % tag, 0, synced)
    suite.ok("%s it reads git from the stage's path" % tag,
             sequence_items(path)["commit@1"]["state"] == "done", synced.stdout)

    run(script, "tick", path, "plan=done", "--run", "implementer=a0carried")
    reseed = run(script, "template", "--branch", "dylan/seq", "--merge", "--iac",
                 "--stack", "add the api|use the api", "--carry", path)
    suite.exits("%s template --carry" % tag, 0, reseed)
    if reseed.returncode == 0:
        carried = json.loads(reseed.stdout)
        by_id = {entry["id"]: entry for entry in carried["items"]}
        order = [entry["id"] for entry in carried["items"]]
        suite.ok("%s --carry keeps ticks" % tag,
                 by_id["plan"]["state"] == "done" and by_id["merge@1"]["state"] == "done",
                 by_id["plan"])
        suite.ok("%s --carry keeps the implementer" % tag,
                 carried["run"]["implementer"] == "a0carried", carried["run"])
        suite.ok("%s --carry keeps the new flags' items" % tag, "apply@2" in by_id, order)
        suite.ok("%s --carry keeps an added step where it stood" % tag,
                 order.index("grant") == order.index("merge@2") - 1
                 and by_id["grant"]["state"] == "in-flight", order)
        suite.ok("%s --carry keeps the order" % tag,
                 by_id["merge@2"]["after"] == "merge@1,grant", by_id["merge@2"])
        suite.ok("%s --carry keeps stage fields" % tag,
                 carried["stages"][1]["slug"] == "owner/other"
                 and carried["stages"][0]["path"] == repo, carried["stages"])

    before = open(path).read()
    stackless = run(script, "template", "--branch", "dylan/seq", "--merge", "--iac",
                    "--carry", path)
    suite.ok("%s --carry refuses a page whose stages the template does not declare"
             % tag, stackless.returncode != 0 and "--stack" in stackless.stderr
             and not stackless.stdout, stackless.stderr)
    suite.ok("%s and leaves the carried file untouched" % tag,
             open(path).read() == before)

    run(script, "tick", path, "--run", "docs:after=merge@1", "arm=done")
    dropped = run(script, "template", "--branch", "dylan/seq",
                  "--stack", "add the api|use the api", "--carry", path)
    suite.exits("%s --carry without --merge" % tag, 0, dropped)
    kept = {entry["id"]: entry
            for entry in json.loads(dropped.stdout or "{}").get("items", [])}
    suite.ok("%s --carry drops an item the new flags no longer seed" % tag,
             "merge@1" not in kept and "docs" in kept, sorted(kept))
    suite.ok("%s a dependency on it is dropped and named" % tag,
             "docs" in dropped.stderr and "merge@1" in dropped.stderr
             and kept.get("docs", {}).get("after") == "", dropped.stderr)


GATED = ("implement=in-flight:editing", "commit=done", "describe=done", "open=done")


DEAD_HANDLE = "wf_deadbeef-111"
LIVE_HANDLE = "wf_nosuchrun-999"


def check_finished_handle(suite, tag, script, work):
    """An in-flight item whose workflow has finished does not count as armed.

    The workflow state file is written once, when the run ends, so the file
    existing is the death certificate and its absence says nothing. That
    asymmetry is the whole design: a handle nobody can find, and a waiting_on
    naming a Monitor, both leave the verdict exactly as it was.
    """
    projects = os.path.join(work, "projects", "-slug", "session", "workflows")
    os.makedirs(projects, exist_ok=True)
    write(os.path.join(projects, DEAD_HANDLE + ".json"),
          json.dumps({"runId": DEAD_HANDLE, "status": "completed"}))
    environment = dict(os.environ,
                       CLAUDE_PROJECTS=os.path.join(work, "projects"))

    def verdict(label, items):
        page = os.path.join(work, "handle-%s.html" % label)
        finished = run(script, "render",
                       write(os.path.join(work, "handle-%s.json" % label),
                             document(items)),
                       page, "--stamp", "S", env=environment)
        suite.exits("%s render %s" % (tag, label), 0, finished)
        return open(page, encoding="utf-8").read()

    def flight(ident, waiting):
        return {"id": ident, "obligation": ident.title(), "skill": "",
                "target": "", "waiting_on": waiting, "state": "in-flight",
                "note": "", "link": "", "stage": ""}

    def pending(ident):
        return {"id": ident, "obligation": ident.title(), "skill": "",
                "target": "", "waiting_on": "", "state": "pending",
                "note": "", "link": "", "stage": ""}

    body = verdict("dead", [flight("review", "workflow " + DEAD_HANDLE),
                            pending("merge")])
    suite.ok("%s a finished workflow is not armed" % tag,
             "Nothing armed" in body and "nothing is in flight" in body, body[:400])
    suite.ok("%s and the finished handle is named" % tag,
             DEAD_HANDLE in body and "which has finished" in body, body[:400])

    body = verdict("mixed", [flight("review", "workflow " + DEAD_HANDLE),
                             flight("pipeline", "a Monitor on the pipeline")])
    suite.ok("%s a live sibling keeps the run armed" % tag,
             "Armed" in body and "Nothing armed" not in body, body[:400])
    suite.ok("%s and the stale one is still reported" % tag,
             DEAD_HANDLE in body and "Stale" in body, body[:400])

    body = verdict("unknown", [flight("review", "workflow " + LIVE_HANDLE),
                               pending("merge")])
    suite.ok("%s a handle with no state file is left armed" % tag,
             "Armed" in body and "Nothing armed" not in body, body[:400])
    suite.ok("%s and is never called finished" % tag,
             "which has finished" not in body, body[:400])

    body = verdict("monitor", [flight("pipeline", "a Monitor on the pipeline"),
                               pending("merge")])
    suite.ok("%s a Monitor is unobservable, so it stays armed" % tag,
             "Armed" in body and "which has finished" not in body, body[:400])

    body = verdict("both", [flight("review", "workflow %s and workflow %s"
                                   % (DEAD_HANDLE, LIVE_HANDLE)),
                            pending("merge")])
    suite.ok("%s one finished handle among several is not a dead item" % tag,
             "Armed" in body and "which has finished" not in body, body[:400])

    body = verdict("prose", [flight("review", "reworking findings from "
                                    + DEAD_HANDLE), pending("merge")])
    suite.ok("%s a handle merely mentioned is not what the item awaits" % tag,
             "Armed" in body and "which has finished" not in body, body[:400])


def check_plan_first(suite, tag, script, work, seed_text, stack_text):
    path = write(os.path.join(work, "gate.json"), seed_text)
    load = lambda: {e["id"]: e for e in json.loads(open(path).read())["items"]}

    for tick in GATED:
        ident = tick.split("=", 1)[0]
        refused = run(script, "tick", path, tick)
        suite.ok("%s tick refuses %s while plan is pending" % (tag, ident),
                 refused.returncode != 0, refused.stdout)
        suite.ok("%s refusing %s names the plan item" % (tag, ident),
                 "plan" in refused.stderr, refused.stderr)
        suite.ok("%s refusing %s writes nothing" % (tag, ident),
                 load()[ident]["state"] == "pending", load()[ident]["state"])

    suite.exits("%s an item the plan does not gate still ticks" % tag, 0,
                run(script, "tick", path, "pipeline=in-flight:CI"))

    suite.exits("%s plan=done and a gated item go in one command" % tag, 0,
                run(script, "tick", path, "plan=done",
                    "implement=in-flight:the approved plan"))

    waived = write(os.path.join(work, "waived.json"), seed_text)
    suite.ok("%s plan=skipped with no reason is refused" % tag,
             run(script, "tick", waived, "plan=skipped").returncode != 0)
    suite.exits("%s a recorded waiver clears the gate" % tag, 0,
                run(script, "tick", waived,
                    "plan=skipped:the user approved the approach in advance",
                    "implement=in-flight:editing"))

    stacked = write(os.path.join(work, "gate-stack.json"), stack_text)
    member = run(script, "tick", stacked, "implement@2=in-flight:editing")
    suite.ok("%s a stack member is gated by the shared plan item" % tag,
             member.returncode != 0, member.stdout)
    suite.exits("%s the shared plan clears every stage" % tag, 0,
                run(script, "tick", stacked, "plan=done",
                    "implement@2=in-flight:editing"))


CLAIM_BLOCKER = "PR 80 holds the merging claim"
CLAIM_URL = "https://example.invalid/owner/repo/pull/7"


def check_claim(suite, tag, script, work):
    """A run queued behind another's merge claim can say so, and still stalls empty.

    The defect: merge=in-flight is refused while basecheck is pending, basecheck is
    legitimately pending at that moment (the deciding base read happens under the
    claim this run does not hold), and standing() reads a noted pending item as
    stalled - so the page alarmed on a run following the merge sequence exactly.
    The claim item is in neither BASECHECK_DEPENDENT nor OBSERVABLE. The first
    omission is asserted directly, by ticking it in flight with basecheck open.
    The second cannot be: OBSERVABLE is a filter over the ids observed() emits,
    and observed() emits no claim fact, so each omission alone is sufficient and
    neither is separately visible. What is asserted instead is the behaviour the
    two of them buy - a reconcile pass that finds the forge gates clear leaves
    the recorded blocker alone.

    Be precise about what that catches, because would_clobber_named_blocker is a
    third guard in front of both omissions and belongs to no item in particular:
    it keeps BLOCKER_NONE off a blocker reconcile does not own, and a hand tick
    leaves blocker_from empty, so for that one string the blocker survives both
    omissions being broken. Measured. The regression this assertion does catch
    is a derived claim fact whose blocker NAMES a condition, which is the shape
    a derived conflict blocker on merge would take.
    """
    seeded = run(script, "template", "--branch", "b", "--merge", "--claim")
    path = write(os.path.join(work, "claim.json"), seeded.stdout)
    load = lambda: {e["id"]: e for e in json.loads(open(path).read())["items"]}
    run(script, "tick", path, "plan=done")

    taken = run(script, "tick", path, "claim=in-flight:" + CLAIM_BLOCKER)
    suite.exits("%s the claim goes in flight with the base check pending" % tag, 0,
                taken)
    suite.ok("%s and the base check really was still pending" % tag,
             load()["basecheck"]["state"] == "pending",
             load()["basecheck"]["state"])

    page = os.path.join(work, "claim.html")
    run(script, "render", path, page, "--stamp", "S")
    body = open(page, encoding="utf-8").read()
    suite.ok("%s a run waiting on the claim reads armed" % tag,
             "Armed" in body and "Nothing armed" not in body, body[-600:])
    suite.ok("%s and the page names what holds it" % tag, CLAIM_BLOCKER in body)

    refused = run(script, "tick", path, "ledger=done", "merge=in-flight:the queue")
    suite.ok("%s the base gate is sidestepped, never relaxed" % tag,
             refused.returncode != 0 and "basecheck" in refused.stderr,
             refused.stderr)

    idle = write(os.path.join(work, "claim-idle.json"), seeded.stdout)
    run(script, "tick", idle, "plan=done", "claim=done")
    idle_page = os.path.join(work, "claim-idle.html")
    run(script, "render", idle, idle_page, "--stamp", "S")
    idle_body = open(idle_page, encoding="utf-8").read()
    suite.ok("%s a run with nothing in flight still stalls" % tag,
             "Nothing armed" in idle_body and "nothing is in flight" in idle_body,
             idle_body[-600:])

    noted = write(os.path.join(work, "claim-noted.json"), seeded.stdout)
    run(script, "tick", noted, "plan=done")
    run(script, "tick", noted, "claim=pending:" + CLAIM_BLOCKER)
    noted_page = os.path.join(work, "claim-noted.html")
    run(script, "render", noted, noted_page, "--stamp", "S")
    noted_body = open(noted_page, encoding="utf-8").read()
    suite.ok("%s a noted pending item is still not armed" % tag,
             "Nothing armed" in noted_body and "nothing is in flight" in noted_body,
             noted_body[-600:])

    kept = write(os.path.join(work, "claim-reconcile.json"), seeded.stdout)
    run(script, "tick", kept, "plan=done", "--run", "change_request=" + CLAIM_URL)
    run(script, "tick", kept, "claim=in-flight:" + CLAIM_BLOCKER)
    swept = run(script, "reconcile", kept, "--url", CLAIM_URL, "--state", "open",
                "--review", "APPROVED", "--unresolved", "0",
                "--checks-pending", "0", "--checks-failed", "0", "--checks-total", "3")
    suite.exits("%s reconcile runs over a claim-blocked run" % tag, 0, swept)
    held = {e["id"]: e for e in json.loads(open(kept).read())["items"]}
    suite.ok("%s reconcile leaves the claim in flight" % tag,
             held["claim"]["state"] == "in-flight", held["claim"]["state"])
    suite.ok("%s reconcile leaves the claim's blocker alone" % tag,
             held["claim"]["waiting_on"] == CLAIM_BLOCKER,
             held["claim"]["waiting_on"])
    suite.ok("%s and reconcile did read the forge gates as clear" % tag,
             held["threads"]["state"] == "done", held["threads"]["state"])


def check_basecheck_first(suite, tag, script, work, seed_text, stack_text):
    path = write(os.path.join(work, "base-gate.json"), seed_text)
    load = lambda: {e["id"]: e for e in json.loads(open(path).read())["items"]}
    run(script, "tick", path, "plan=done", "ledger=done")

    for tick in ("merge=in-flight:the pipeline", "merge=done"):
        state = tick.split("=", 1)[1].split(":", 1)[0]
        refused = run(script, "tick", path, tick)
        suite.ok("%s tick refuses merge=%s while the base check is pending"
                 % (tag, state), refused.returncode != 0, refused.stdout)
        suite.ok("%s refusing merge=%s names the basecheck item" % (tag, state),
                 "basecheck" in refused.stderr, refused.stderr)
        suite.ok("%s refusing merge=%s writes nothing" % (tag, state),
                 load()["merge"]["state"] == "pending", load()["merge"]["state"])

    suite.exits("%s an item the base check does not gate still ticks" % tag, 0,
                run(script, "tick", path, "pipeline=in-flight:CI"))

    run(script, "tick", path, "basecheck=in-flight:reading both diffs")
    held = run(script, "tick", path, "merge=done")
    suite.ok("%s an in-flight base check does not clear the gate" % tag,
             held.returncode != 0 and "basecheck" in held.stderr, held.stderr)
    suite.ok("%s and the merge is still untouched" % tag,
             load()["merge"]["state"] == "pending", load()["merge"]["state"])

    suite.exits("%s basecheck=done and the merge go in one command" % tag, 0,
                run(script, "tick", path, "basecheck=done",
                    "merge=in-flight:the queue"))

    infra = write(os.path.join(work, "base-iac.json"),
                  run(script, "template", "--iac", "--merge",
                      "--branch", "b").stdout)
    run(script, "tick", infra, "plan=done")
    for state in ("in-flight:Atlantis", "done"):
        refused = run(script, "tick", infra, "apply=" + state)
        suite.ok("%s the apply is gated by the base check too (%s)"
                 % (tag, state.split(":")[0]),
                 refused.returncode != 0 and "basecheck" in refused.stderr,
                 refused.stderr)
    suite.exits("%s clearing the base check releases the apply" % tag, 0,
                run(script, "tick", infra, "basecheck=skipped:nothing landed",
                    "apply=done"))

    empty = write(os.path.join(work, "base-empty.json"), seed_text)
    run(script, "tick", empty, "plan=done", "ledger=done")
    suite.ok("%s basecheck=skipped with no reason is refused" % tag,
             run(script, "tick", empty, "basecheck=skipped").returncode != 0)
    suite.exits("%s nothing landed recorded as skipped clears the gate" % tag, 0,
                run(script, "tick", empty, "basecheck=skipped:nothing landed",
                    "merge=done"))

    held = run(script, "template", "--branch", "b")
    ready = write(os.path.join(work, "base-ready.json"), held.stdout)
    run(script, "tick", ready, "plan=done", "ledger=done")
    refused = run(script, "tick", ready, "ready=done")
    suite.ok("%s the hand-over is gated by the base check too" % tag,
             refused.returncode != 0 and "basecheck" in refused.stderr,
             refused.stderr)

    stacked = write(os.path.join(work, "base-stack.json"), stack_text)
    run(script, "tick", stacked, "plan=done", "ledger@2=done", "ledger@1=done")
    member = run(script, "tick", stacked, "merge@2=done")
    suite.ok("%s a stack member's merge is gated by its own base check" % tag,
             member.returncode != 0 and "basecheck@2" in member.stderr,
             member.stderr)
    suite.exits("%s one member's base check clears only that member" % tag, 0,
                run(script, "tick", stacked, "basecheck@2=skipped:nothing landed",
                    "merge@2=done", "--run", "merge@2:after="))
    sibling = run(script, "tick", stacked, "merge@1=done")
    suite.ok("%s and never the sibling's" % tag,
             sibling.returncode != 0 and "basecheck@1" in sibling.stderr,
             sibling.stderr)


def check_ledger_first(suite, tag, script, work, seed_text, stack_text):
    path = write(os.path.join(work, "ledger-gate.json"), seed_text)
    load = lambda: {e["id"]: e for e in json.loads(open(path).read())["items"]}
    run(script, "tick", path, "plan=done")

    for tick in ("merge=in-flight:the pipeline", "merge=done"):
        state = tick.split("=", 1)[1].split(":", 1)[0]
        refused = run(script, "tick", path, tick)
        suite.ok("%s tick refuses merge=%s while the ledger is pending"
                 % (tag, state), refused.returncode != 0, refused.stdout)
        suite.ok("%s refusing merge=%s names the ledger item" % (tag, state),
                 "ledger" in refused.stderr, refused.stderr)
        suite.ok("%s refusing merge=%s writes nothing" % (tag, state),
                 load()["merge"]["state"] == "pending", load()["merge"]["state"])

    suite.exits("%s an item the ledger does not gate still ticks" % tag, 0,
                run(script, "tick", path, "pipeline=in-flight:CI"))

    suite.exits("%s ledger=done and the merge go in one command" % tag, 0,
                run(script, "tick", path, "ledger=done", "basecheck=done",
                    "merge=in-flight:the queue"))

    empty = write(os.path.join(work, "ledger-empty.json"), seed_text)
    run(script, "tick", empty, "plan=done")
    suite.ok("%s ledger=skipped with no reason is refused" % tag,
             run(script, "tick", empty, "ledger=skipped").returncode != 0)
    suite.exits("%s an empty ledger recorded as skipped clears the gate" % tag, 0,
                run(script, "tick", empty, "ledger=skipped:no unreviewed calls",
                    "basecheck=skipped:nothing landed", "merge=done"))

    held = run(script, "template", "--branch", "b")
    ready = write(os.path.join(work, "ledger-ready.json"), held.stdout)
    run(script, "tick", ready, "plan=done")
    refused = run(script, "tick", ready, "ready=done")
    suite.ok("%s the hand-over is gated too, not only the merge" % tag,
             refused.returncode != 0, refused.stdout)

    stacked = write(os.path.join(work, "ledger-stack.json"), stack_text)
    run(script, "tick", stacked, "plan=done")
    member = run(script, "tick", stacked, "merge@2=done")
    suite.ok("%s a stack member's merge is gated by its own ledger" % tag,
             member.returncode != 0 and "ledger@2" in member.stderr, member.stderr)
    suite.exits("%s one member's record clears only that member" % tag, 0,
                run(script, "tick", stacked, "ledger@2=skipped:nothing recorded",
                    "basecheck@2=skipped:nothing landed", "merge@2=done",
                    "--run", "merge@2:after="))
    sibling = run(script, "tick", stacked, "merge@1=done")
    suite.ok("%s and never the sibling's" % tag,
             sibling.returncode != 0 and "ledger@1" in sibling.stderr,
             sibling.stderr)


def check_tick(suite, tag, script, work, seed_text):
    path = write(os.path.join(work, "tick.json"), seed_text)
    load = lambda: {e["id"]: e for e in json.loads(open(path).read())["items"]}
    run(script, "tick", path, "plan=done")

    suite.exits("%s tick" % tag, 0,
                run(script, "tick", path, "commit=done",
                    "review=in-flight:workflow wf_abc"))
    items = load()
    suite.ok("%s tick sets the state" % tag, items["commit"]["state"] == "done",
             items["commit"]["state"])
    suite.ok("%s tick sets what an in-flight item waits on" % tag,
             items["review"]["waiting_on"] == "workflow wf_abc",
             items["review"]["waiting_on"])

    suite.exits("%s tick to done after in-flight" % tag, 0,
                run(script, "tick", path, "review=done"))
    suite.ok("%s leaving in-flight clears waiting_on" % tag,
             load()["review"]["waiting_on"] == "", load()["review"]["waiting_on"])

    suite.exits("%s tick to skipped with a reason" % tag, 0,
                run(script, "tick", path, "ledger=skipped:no unreviewed calls"))
    suite.ok("%s tick sets the note" % tag,
             load()["ledger"]["note"] == "no unreviewed calls",
             load()["ledger"]["note"])

    suite.exits("%s tick un-skips an item" % tag, 0,
                run(script, "tick", path, "verify=pending"))
    suite.ok("%s leaving skipped clears the stale reason" % tag,
             load()["verify"]["note"] == "", load()["verify"]["note"])

    run(script, "tick", path, "verify=skipped:nothing deploys")
    suite.exits("%s tick skipped to in-flight" % tag, 0,
                run(script, "tick", path, "verify=in-flight:the deploy watcher"))
    items = load()
    suite.ok("%s skipped to in-flight clears the stale reason" % tag,
             items["verify"]["note"] == "", items["verify"]["note"])
    suite.ok("%s skipped to in-flight sets the blocker" % tag,
             items["verify"]["waiting_on"] == "the deploy watcher",
             items["verify"]["waiting_on"])

    run(script, "tick", path, "open=done:PR 31")
    suite.exits("%s re-tick the same state" % tag, 0,
                run(script, "tick", path, "open=done"))
    suite.ok("%s a re-tick of the same state keeps the note" % tag,
             load()["open"]["note"] == "PR 31", load()["open"]["note"])
    suite.exits("%s tick replaces a note" % tag, 0,
                run(script, "tick", path, "open=pending:reopened"))
    suite.ok("%s new text replaces the note on a state change" % tag,
             load()["open"]["note"] == "reopened", load()["open"]["note"])

    typo = run(script, "tick", path, "comit=done")
    suite.ok("%s tick rejects an unknown id" % tag, typo.returncode != 0, typo.stdout)
    suite.ok("%s tick names the ids it does have" % tag, "commit" in typo.stderr,
             typo.stderr)

    suite.ok("%s tick rejects a state outside the four" % tag,
             run(script, "tick", path, "commit=doneish").returncode != 0)
    suite.ok("%s tick rejects an argument with no =" % tag,
             run(script, "tick", path, "commit").returncode != 0)

    suite.exits("%s tick --run" % tag, 0,
                run(script, "tick", path, "commit=done",
                    "--run", "change_request=https://example.invalid/pull/9"))
    suite.ok("%s tick --run sets the field" % tag,
             json.loads(open(path).read())["run"]["change_request"]
             == "https://example.invalid/pull/9")
    suite.ok("%s tick --run rejects an unknown field" % tag,
             run(script, "tick", path, "commit=done",
                 "--run", "nonsense=x").returncode != 0)
    suite.ok("%s tick --run rejects an assignment with no =" % tag,
             run(script, "tick", path, "commit=done",
                 "--run", "change_request").returncode != 0)

    plan_url = "https://example.invalid/plan99"
    queue_url = "https://queues.invalid/abc"
    suite.exits("%s tick --run queue_page" % tag, 0,
                run(script, "tick", path, "commit=done",
                    "--run", "queue_page=%s" % queue_url))
    suite.ok("%s tick --run sets queue_page" % tag,
             json.loads(open(path).read())["run"]["queue_page"] == queue_url)

    suite.exits("%s tick --run plan_page" % tag, 0,
                run(script, "tick", path, "commit=done",
                    "--run", "plan_page=%s" % plan_url))
    suite.ok("%s tick --run sets plan_page" % tag,
             json.loads(open(path).read())["run"]["plan_page"] == plan_url)
    planned = os.path.join(work, "tick-plan-page.html")
    suite.exits("%s render with plan_page" % tag, 0,
                run(script, "render", path, planned, "--stamp", "S"))
    carried = run(script, "items", planned)
    suite.exits("%s items with plan_page" % tag, 0, carried)
    suite.ok("%s plan_page survives the page" % tag,
             json.loads(carried.stdout)["run"]["plan_page"] == plan_url,
             carried.stdout[:200])
    suite.ok("%s queue_page survives the page" % tag,
             json.loads(carried.stdout)["run"]["queue_page"] == queue_url,
             carried.stdout[:200])

    run(script, "tick", path, "plan=done:approved by the user", "--run", "implementer=a0first")
    suite.exits("%s tick --run implementer" % tag, 0,
                run(script, "tick", path, "plan=done", "--run", "implementer=a0second"))
    suite.ok("%s a second implementer replaces the first" % tag,
             json.loads(open(path).read())["run"]["implementer"] == "a0second")
    suite.ok("%s recording it keeps the plan item's state and note" % tag,
             (load()["plan"]["state"], load()["plan"]["note"]) == ("done", "approved by the user"),
             load()["plan"])
    run(script, "tick", path, "plan=skipped:waived by the user")
    run(script, "tick", path, "plan=skipped", "--run", "implementer=a0second")
    suite.ok("%s recording it keeps a waived plan waived" % tag,
             (load()["plan"]["state"], load()["plan"]["note"]) == ("skipped", "waived by the user"),
             load()["plan"])
    private = os.path.join(work, "tick-implementer.html")
    suite.exits("%s render with an implementer" % tag, 0,
                run(script, "render", path, private, "--stamp", "S"))
    suite.ok("%s the page does not carry the agent ID" % tag,
             "a0second" not in open(private).read())
    blank = run(script, "items", private)
    suite.ok("%s items returns the implementer blank" % tag,
             blank.returncode == 0 and json.loads(blank.stdout)["run"]["implementer"] == "",
             blank.stdout[:200])
    clean = open(private, encoding="utf-8").read()
    leaky = write(os.path.join(work, "tick-implementer-leaky.html"),
                  clean.replace('"implementer": ""', '"implementer": "a0leaked"'))
    stripped = run(script, "items", leaky)
    suite.ok("%s items blanks an implementer that a page carries" % tag,
             clean.count('"implementer": ""') == 1 and stripped.returncode == 0
             and json.loads(stripped.stdout)["run"]["implementer"] == "",
             stripped.stdout[:200])

    raced = write(os.path.join(work, "tick-raced.json"), open(path).read())
    run(script, "tick", raced, "plan=skipped", "--run", "branch=member")
    during = os.path.join(work, "tick-during")
    os.makedirs(during)
    slow_git = write(os.path.join(during, "git"),
                     '#!/bin/sh\n"%s" "%s" tick "%s" plan=skipped --run implementer=a0during '
                     '>/dev/null\nexit 1\n' % (sys.executable, script, raced))
    os.chmod(slow_git, 0o755)
    suite.exits("%s reconcile beside a concurrent tick" % tag, 0,
                run(script, "reconcile", raced, "--default-branch", "main", "--state", "open",
                    "--review", "APPROVED", "--unresolved", "0", "--checks-total", "3",
                    env=dict(os.environ, PATH=during + os.pathsep + os.environ["PATH"])))
    after = json.loads(open(raced).read())
    suite.ok("%s reconcile keeps an implementer recorded while it ran git" % tag,
             after["run"]["implementer"] == "a0during", after["run"])
    suite.ok("%s and still writes what it observed" % tag,
             {e["id"]: e["state"] for e in after["items"]}["pipeline"] == "done", after["items"])

    log = os.path.join(work, "tick-publisher-args.txt")
    fake = write(os.path.join(work, "tick-publisher.sh"),
                 '#!/bin/sh\nfor a in "$@"; do echo "$a" >>"%s"; done\n'
                 'echo https://store.invalid/tick99\n' % log)
    os.chmod(fake, 0o755)
    finished = run(script, "tick", path, "commit=done", "--publish",
                   "--out", os.path.join(work, "tick.html"), "--stamp", "S",
                   env=dict(os.environ, PUBLISH_ARTIFACT=fake))
    suite.exits("%s tick --publish" % tag, 0, finished)
    suite.ok("%s tick --publish prints the url" % tag,
             "url=https://store.invalid/tick99" in finished.stdout, finished.stdout)
    recorded = json.loads(open(path).read())["run"]
    suite.ok("%s publish records the url into the items file" % tag,
             recorded["url"] == "https://store.invalid/tick99", recorded)
    suite.ok("%s publish records the hash into the items file" % tag,
             recorded["hash"] == "tick99", recorded)

    os.remove(log)
    suite.exits("%s a later tick --publish reuses the recorded hash" % tag, 0,
                run(script, "tick", path, "describe=done", "--publish",
                    "--out", os.path.join(work, "tick.html"), "--stamp", "S",
                    env=dict(os.environ, PUBLISH_ARTIFACT=fake)))
    sent = open(log, encoding="utf-8").read().splitlines()
    suite.ok("%s the recorded hash becomes --update without being passed" % tag,
             "--update" in sent and "tick99" in sent, "got %s" % sent)


def check_concurrent(suite, tag, script, work):
    count = 24
    names = ["step%d" % index for index in range(count)]
    path = write(os.path.join(work, "concurrent.json"),
                 document([{"id": name, "obligation": "o", "state": "pending"}
                           for name in names]))
    ticks = [subprocess.Popen([sys.executable, script, "tick", path, "%s=done" % name],
                              env=sandboxed(None), stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, text=True)
             for name in names]
    unreadable = 0
    while any(tick.poll() is None for tick in ticks):
        try:
            json.loads(open(path, encoding="utf-8").read())
        except ValueError:
            unreadable += 1
    errors = [tick.communicate()[1] for tick in ticks]
    suite.ok("%s every one of %d ticks at once exits 0" % (tag, count),
             not any(tick.returncode for tick in ticks), "".join(errors))
    suite.ok("%s a reader never sees half a file while they run" % tag, unreadable == 0,
             "%d unreadable reads" % unreadable)
    final = {e["id"]: e["state"] for e in json.loads(open(path).read())["items"]}
    lost = [name for name in names if final[name] != "done"]
    suite.ok("%s and every one of them is kept" % tag, not lost, "lost %s" % lost)

    for verb, extra in (
            ("publish", []),
            ("tick", ["pipeline=done", "--publish"]),
            ("reconcile", ["--url", "https://forge.invalid/pull/1", "--state", "open",
                           "--checks-total", "3", "--repo", work,
                           "--default-branch", "main", "--publish"])):
        raced = write(os.path.join(work, "concurrent-%s.json" % verb), document(
            [{"id": name, "obligation": "o", "state": "pending"}
             for name in ("step0", "pipeline")]))
        page = os.path.join(work, "concurrent-%s.html" % verb)
        store = write(os.path.join(work, "concurrent-%s.sh" % verb),
                      '#!/bin/sh\ncase "$*" in *--update*) ;; *) "%s" "%s" tick "%s" step0=done '
                      '>/dev/null ;; esac\necho https://store.invalid/raced1\n'
                      % (sys.executable, script, raced))
        os.chmod(store, 0o755)
        suite.exits("%s %s mints a page beside a concurrent tick" % (tag, verb), 0,
                    run(script, verb, raced, *extra, "--out", page, "--stamp", "S",
                        timeout=60, env=dict(os.environ, PUBLISH_ARTIFACT=store)))
        after = json.loads(open(raced).read())
        suite.ok("%s %s keeps a tick made while it published" % (tag, verb),
                 (after["items"][0]["state"], after["run"]["hash"]) == ("done", "raced1"),
                 after)
        shown = json.loads(run(script, "items", page).stdout)
        suite.ok("%s %s then sends a page that carries that tick" % (tag, verb),
                 shown["items"][0]["state"] == "done", shown["items"])


def mode_of(path):
    return stat.S_IMODE(os.stat(path).st_mode)


def check_locked_writers(suite, tag, script, work):
    folder = os.path.join(work, "locked")
    os.makedirs(folder)
    path = write(os.path.join(folder, "items.json"), document(
        [{"id": name, "obligation": "o", "state": "pending"}
         for name in ("held", "ticked", "pipeline")]))
    os.chmod(path, 0o640)
    lock_path = write(path + ".lock", "kept")
    link = os.path.join(work, "locked-link.json")
    os.symlink(path, link)
    with open(lock_path) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        held = json.loads(open(path).read())
        writers = [subprocess.Popen([sys.executable, script] + args, env=sandboxed(None),
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                    text=True)
                   for args in (
                       ["tick", link, "ticked=done"],
                       ["add", path, "added", "o"],
                       ["record", path, "https://store.invalid/held1"],
                       ["reconcile", path, "--url", "https://forge.invalid/pull/1",
                        "--state", "open", "--checks-total", "3", "--repo", work,
                        "--default-branch", "main"])]
        time.sleep(2)
        held["items"][0]["state"] = "done"
        write(path, json.dumps(held))
    errors = [writer.communicate(timeout=60)[1] for writer in writers]
    suite.ok("%s every writer that met a held lock exits 0" % tag,
             not any(writer.returncode for writer in writers), "".join(errors))
    after = json.loads(open(path).read())
    states = {e["id"]: e["state"] for e in after["items"]}
    for label, kept in (("the lock's holder", states["held"] == "done"),
                        ("tick through a symlink", states["ticked"] == "done"),
                        ("add", "added" in states),
                        ("record", after["run"]["hash"] == "held1"),
                        ("reconcile", states["pipeline"] == "done")):
        suite.ok("%s %s keeps its change beside the other writers" % (tag, label), kept,
                 after)
    suite.ok("%s a write through a symlink leaves it a symlink" % tag, os.path.islink(link))
    suite.ok("%s a write keeps the mode of the file it replaces" % tag,
             mode_of(path) == 0o640, oct(mode_of(path)))
    suite.ok("%s taking the lock leaves the lock file's content alone" % tag,
             open(lock_path).read() == "kept")

    page = os.path.join(folder, "page.html")
    suite.exits("%s render to a new file" % tag, 0,
                run(script, "render", path, page, "--stamp", "S", umask=0o002))
    suite.ok("%s a new file gets the umask's mode" % tag, mode_of(page) == 0o664,
             oct(mode_of(page)))
    os.makedirs(os.path.join(folder, "blocked"))
    suite.exits("%s render onto a directory" % tag, 1,
                run(script, "render", path, os.path.join(folder, "blocked"), "--stamp", "S"))
    suite.ok("%s no write leaves a temporary file, a failed one included" % tag,
             sorted(os.listdir(folder))
             == ["blocked", "items.json", "items.json.lock", "page.html"],
             sorted(os.listdir(folder)))


def check_at_passthrough(suite, tag, script, work, seed_text):
    fake = write(os.path.join(work, "at-publisher.sh"),
                 "#!/bin/sh\necho https://store.invalid/at1\n")
    os.chmod(fake, 0o755)
    environment = dict(os.environ, PUBLISH_ARTIFACT=fake)
    url = "https://forge.invalid/owner/name/pull/7"
    cases = (
        ("publish", ()),
        ("tick", ("plan=done", "--publish")),
        ("add", ("docs", "Update the runbook", "--publish")),
        ("reconcile", ("--url", url, "--state", "open", "--review", "APPROVED",
                       "--checks-total", "3", "--publish")),
    )
    for command, extra in cases:
        path = write(os.path.join(work, "at-%s.json" % command), seed_text)
        if command == "reconcile":
            run(script, "tick", path, "plan=done", "--run", "change_request=" + url)
        page = os.path.join(work, "at-%s.html" % command)
        done = run(script, command, path, *extra, "--out", page, "--at", "1765000000",
                   env=environment)
        suite.exits("%s %s --at" % (tag, command), 0, done)
        body = open(page, encoding="utf-8").read() if os.path.exists(page) else ""
        suite.ok("%s %s passes --at to the page it publishes" % (tag, command),
                 'id="stamp" data-at="1765000000"' in body,
                 body[body.find('id="stamp"'):][:120] or "no page written")


def check_over_http(suite, tag, script, page, want):
    wrapper = ('<!doctype html><html><head><title>wrapped</title></head><body>'
               '<div id="banner">chrome</div>'
               '<iframe id="frame" src="%s/raw" title="wrapped"></iframe>'
               '</body></html>')

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/raw" or self.path == "/direct":
                payload = page
            elif self.path == "/wrapped":
                payload = wrapper % base
            else:
                self.send_error(404)
                return
            encoded = payload.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, *_args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    base = "http://127.0.0.1:%d" % server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        direct = run(script, "items", base + "/direct")
        suite.exits("%s items over http" % tag, 0, direct)
        suite.ok("%s a page served directly round-trips" % tag, direct.stdout == want,
                 direct.stdout)

        wrapped = run(script, "items", base + "/wrapped")
        suite.exits("%s items follows the store's wrapper" % tag, 0, wrapped)
        suite.ok("%s the wrapped page round-trips" % tag, wrapped.stdout == want,
                 wrapped.stdout)

        suite.ok("%s a url that 404s is rejected" % tag,
                 run(script, "items", base + "/missing").returncode != 0)
    finally:
        server.shutdown()
        server.server_close()


def check_publish(suite, tag, script, work, seed):
    absent = write(os.path.join(work, "absent-publisher.sh"),
                   "#!/bin/sh\necho 'no store here' >&2\nexit 3\n")
    os.chmod(absent, 0o755)
    environment = dict(os.environ, PUBLISH_ARTIFACT=absent)
    no_store = environment
    finished = run(script, "publish", seed, "--out", os.path.join(work, "p.html"),
                   "--stamp", "S", env=environment)
    suite.exits("%s publish with no store passes exit 3 through" % tag, 3, finished)
    suite.ok("%s a publish with no store names the record command next" % tag,
             "next=publish " in finished.stdout
             and "run-checklist.py record %s" % seed in finished.stdout, finished.stdout)

    log = os.path.join(work, "publisher-args.txt")
    fake = write(os.path.join(work, "publisher.sh"),
                 '#!/bin/sh\necho "--CALL--" >>"%s"\nfor a in "$@"; do echo "$a" >>"%s"; done\n'
                 'echo https://store.invalid/abc123\n' % (log, log))
    os.chmod(fake, 0o755)
    opened_log = os.path.join(work, "opened.txt")
    browser = write(os.path.join(work, "browser.sh"),
                    '#!/bin/sh\necho "$@" >>"%s"\n' % opened_log)
    os.chmod(browser, 0o755)
    environment = dict(os.environ, PUBLISH_ARTIFACT=fake, RUN_CHECKLIST_OPENER=browser)

    def opened():
        if not os.path.exists(opened_log):
            return []
        found = open(opened_log, encoding="utf-8").read().splitlines()
        os.remove(opened_log)
        return found

    def calls():
        if not os.path.exists(log):
            return []
        out = []
        for token in open(log, encoding="utf-8").read().splitlines():
            if token == "--CALL--":
                out.append([])
            elif out:
                out[-1].append(token)
        return out

    finished = run(script, "publish", seed, "--out", os.path.join(work, "p.html"),
                   "--stamp", "S", env=environment)
    suite.exits("%s publish with a store" % tag, 0, finished)
    suite.ok("%s publish prints the url" % tag,
             "url=https://store.invalid/abc123" in finished.stdout, finished.stdout)
    suite.ok("%s publish prints the hash" % tag,
             "hash=abc123" in finished.stdout, finished.stdout)
    sent = calls()
    suite.ok("%s publish sends --purpose tasks on every call" % tag,
             all("--purpose" in c and c[c.index("--purpose") + 1] == "tasks"
                 for c in sent) and sent, "got %s" % sent)
    suite.ok("%s the first call of a first publish sends no --update" % tag,
             sent and "--update" not in sent[0], "got %s" % sent)
    suite.ok("%s a first publish then updates to embed its identity" % tag,
             len(sent) == 2 and "--update" in sent[1]
             and sent[1][sent[1].index("--update") + 1] == "abc123", "got %s" % sent)
    suite.ok("%s publish expires the page with its real value" % tag,
             all("--expires" in c and c[c.index("--expires") + 1] == "30d"
                 for c in sent), "got %s" % sent)
    shown = opened()
    suite.ok("%s a first publish opens the page once, at its own url" % tag,
             shown == ["https://store.invalid/abc123"], "got %s" % shown)
    suite.ok("%s a first publish names the arming ping next" % tag,
             "arming ping with https://store.invalid/abc123" in finished.stdout,
             finished.stdout)

    page = os.path.join(work, "p.html")
    embedded = run(script, "items", page)
    suite.exits("%s the published page can be read back" % tag, 0, embedded)
    identity = json.loads(embedded.stdout)["run"]
    suite.ok("%s the published page embeds its own url" % tag,
             identity["url"] == "https://store.invalid/abc123", identity)
    suite.ok("%s the published page names the store that holds it" % tag,
             identity["store"] == "auto", identity)
    suite.ok("%s the published page embeds its own hash" % tag,
             identity["hash"] == "abc123", identity)

    os.remove(log)
    recovered = write(os.path.join(work, "recovered.json"), embedded.stdout)
    suite.exits("%s publish from a document recovered off the page" % tag, 0,
                run(script, "tick", recovered, "plan=done", "commit=done", "--publish",
                    "--out", os.path.join(work, "r.html"), "--stamp", "S",
                    env=environment))
    sent = calls()
    suite.ok("%s a recovered document still updates the same link" % tag,
             len(sent) == 1 and "--update" in sent[0]
             and sent[0][sent[0].index("--update") + 1] == "abc123", "got %s" % sent)
    shown = opened()
    suite.ok("%s a tick on a published page opens nothing" % tag, shown == [],
             "got %s" % shown)

    os.remove(log)
    recorded = json.loads(open(seed, encoding="utf-8").read())
    recorded["run"]["hash"] = "abc123"
    recorded["run"]["url"] = "https://store.invalid/abc123"
    again = write(os.path.join(work, "recorded.json"), json.dumps(recorded))
    finished = run(script, "publish", again, "--out", os.path.join(work, "p.html"),
                   "--stamp", "S", env=environment)
    suite.exits("%s publish with a recorded hash" % tag, 0, finished)
    sent = calls()
    suite.ok("%s a recorded identity publishes once, as an update" % tag,
             len(sent) == 1 and "--update" in sent[0]
             and sent[0][sent[0].index("--update") + 1] == "abc123", "got %s" % sent)
    shown = opened()
    suite.ok("%s a publish with a recorded identity opens nothing" % tag, shown == [],
             "got %s" % shown)

    finished = run(script, "publish", seed, "--update", "abc123",
                   "--out", os.path.join(work, "p.html"), "--stamp", "S", env=environment)
    suite.exits("%s a re-seed published as an update" % tag, 0, finished)
    shown = opened()
    suite.ok("%s a re-seed published as an update opens nothing" % tag, shown == [],
             "got %s" % shown)

    finished = run(script, "open", "https://store.invalid/xyz", env=environment)
    suite.exits("%s open" % tag, 0, finished)
    shown = opened()
    suite.ok("%s open hands the url to the opener" % tag,
             shown == ["https://store.invalid/xyz"], "got %s" % shown)

    spaced_dir = os.path.join(work, "dir with space")
    os.makedirs(spaced_dir, exist_ok=True)
    spaced = write(os.path.join(spaced_dir, "browser.sh"),
                   '#!/bin/sh\necho "$@" >>"%s"\n' % opened_log)
    os.chmod(spaced, 0o755)
    finished = run(script, "open", "https://store.invalid/sp",
                   env=dict(os.environ, RUN_CHECKLIST_OPENER='"%s" --new-window' % spaced))
    suite.exits("%s open with a quoted opener path holding a space" % tag, 0, finished)
    shown = opened()
    suite.ok("%s a quoted opener path is one argument, not split at the space" % tag,
             shown == ["--new-window https://store.invalid/sp"], "got %s" % shown)

    finished = run(script, "open", "https://store.invalid/xyz",
                   env=dict(os.environ, RUN_CHECKLIST_OPENER='"unclosed'))
    suite.exits("%s open with a malformed opener" % tag, 0, finished)
    suite.ok("%s and says it could not read the opener" % tag,
             "could not read the browser command" in finished.stderr, finished.stderr)

    finished = run(script, "open", "https://store.invalid/xyz",
                   env=dict(os.environ, RUN_CHECKLIST_OPENER=""))
    suite.exits("%s open with no browser on the machine" % tag, 0, finished)
    suite.ok("%s and says it opened nothing" % tag,
             "no browser to open" in finished.stderr, finished.stderr)

    check_record(suite, tag, script, work, environment, no_store, opened)


def check_record(suite, tag, script, work, environment, no_store, opened):
    fresh = run(script, "template", "--branch", "rec")
    items = write(os.path.join(work, "record.json"), fresh.stdout)
    run(script, "publish", items, "--out", os.path.join(work, "rec.html"), "--stamp", "S",
        env=no_store)
    artifact = "https://claude.invalid/artifact/r3c0rd"

    finished = run(script, "record", items, artifact, env=environment)
    suite.exits("%s record" % tag, 0, finished)
    suite.ok("%s record prints the url and the hash" % tag,
             "url=%s" % artifact in finished.stdout and "hash=r3c0rd" in finished.stdout,
             finished.stdout)
    suite.ok("%s record names the arming ping next" % tag,
             "arming ping with %s" % artifact in finished.stdout, finished.stdout)
    recorded = json.loads(open(items, encoding="utf-8").read())["run"]
    suite.ok("%s record writes the url and hash into the items file" % tag,
             recorded["url"] == artifact and recorded["hash"] == "r3c0rd", str(recorded))
    suite.ok("%s record names the Artifact tool as the store of the page" % tag,
             recorded["store"] == "claude", str(recorded))
    asked = os.path.join(work, "asked-store.txt")
    teller = write(os.path.join(work, "teller.sh"),
                   '#!/bin/sh\necho "$ARTIFACT_STORE" >"%s"\nexit 3\n' % asked)
    os.chmod(teller, 0o755)
    for store in ("claude", "auto", ""):
        held = json.loads(open(items, encoding="utf-8").read())
        held["run"]["store"] = store
        copy = write(os.path.join(work, "held-store.json"), json.dumps(held))
        run(script, "tick", copy, "plan=in-flight:the user", "--publish",
            env=dict(environment, PUBLISH_ARTIFACT=teller, ARTIFACT_STORE="unset"))
        suite.ok("%s a later write names the store %r to the publisher" % (tag, store),
                 open(asked, encoding="utf-8").read().strip() == (store or "unset"))
        run(script, "record", copy, artifact, env=environment)
        named = json.loads(open(copy, encoding="utf-8").read())["run"]["store"]
        suite.ok("%s a second record over the store %r names the Artifact tool only when it is empty"
                 % (tag, store), named == (store or "claude"), named)
    shown = opened()
    suite.ok("%s the first record opens the page once" % tag, shown == [artifact],
             "got %s" % shown)
    marker = os.path.join(SANDBOX_HOME or "", ".claude", "notify-state", "sessions",
                          SANDBOX_SESSION + ".json")
    pages = {}
    if SANDBOX_HOME and os.path.exists(marker):
        pages = json.load(open(marker)).get("checklist_pending") or {}
    mine = sorted(key for key, page in pages.items() if page.get("branch") == "rec")
    suite.ok("%s record leaves one marker record for the page, keyed by its hash" % tag,
             mine == ["r3c0rd"], "got %s" % mine)

    again = run(script, "record", items, artifact, env=environment)
    suite.exits("%s record of the same url again" % tag, 0, again)
    shown = opened()
    suite.ok("%s a second record opens nothing" % tag, shown == [], "got %s" % shown)
    suite.ok("%s a second record names no arming ping" % tag,
             "arming ping" not in again.stdout, again.stdout)
    suite.exits("%s record of a different url" % tag, 1,
                run(script, "record", items, "https://claude.invalid/artifact/other",
                    env=environment))
    suite.exits("%s record of a url that is not http(s)" % tag, 1,
                run(script, "record", items, "claude.invalid/artifact/r3c0rd",
                    env=environment))
    suite.ok("%s a refused record leaves the recorded url" % tag,
             json.loads(open(items, encoding="utf-8").read())["run"]["url"] == artifact)

    finished = run(script, "publish", items, "--out", os.path.join(work, "rec.html"),
                   "--stamp", "S", env=no_store)
    suite.exits("%s a recorded page with no store still exits 3" % tag, 3, finished)
    suite.ok("%s and names a republish to the recorded url" % tag,
             "next=republish " in finished.stdout and artifact in finished.stdout,
             finished.stdout)

    calls_log = os.path.join(work, "gate-calls.txt")
    hook = write(os.path.join(work, "fake-notify.py"),
                 "import sys\nwith open(%r, 'a') as log:\n"
                 "    log.write(' '.join(sys.argv[1:]) + '\\n')\n" % calls_log)
    gated = dict(os.environ, NOTIFY_HOOK=hook)

    def gate_calls():
        if not os.path.exists(calls_log):
            return []
        found = open(calls_log, encoding="utf-8").read().splitlines()
        os.remove(calls_log)
        return found

    first = "https://claude.invalid/artifact/pl4n"
    revised = "https://claude.invalid/artifact/pl4n2"
    for label, plan, url, want in (
            ("a new plan_page with plan open arms the plan gate",
             "plan=in-flight:approval of the plan", first, ["--gate-pending %s" % first]),
            ("the same plan_page again arms nothing",
             "plan=in-flight:approval of the plan", first, []),
            ("a revised plan_page with plan open arms the gate again",
             "plan=in-flight:approval of the revision", revised,
             ["--gate-pending %s" % revised]),
            ("a plan_page recorded with plan=done arms nothing",
             "plan=done", "https://claude.invalid/artifact/pl4n3", [])):
        finished = run(script, "tick", items, plan, "--run", "plan_page=%s" % url, env=gated)
        suite.exits("%s tick for: %s" % (tag, label), 0, finished)
        calls = gate_calls()
        suite.ok("%s %s" % (tag, label), calls == want, "got %s" % calls)


def skill_files(profile, name="*"):
    found = glob.glob(os.path.join(REPO, "profiles", profile, ".claude", "skills", name, "*.md"))
    return sorted(path for path in found if not os.path.islink(path))


def skill_text(profile, name):
    return "\n".join(open(path, encoding="utf-8").read()
                     for path in skill_files(profile, name))


RECORD_SKILLS = ("fix-freeform", "fix-linear", "autopilot")
RETIRED_PHRASES = ("same tool-call batch as the checklist publish",
                   "run-checklist.py open <url>")


def check_artifact_record(suite, profile):
    tag = "%s:" % profile
    for name in RECORD_SKILLS:
        text = skill_text(profile, name)
        if not text:
            suite.ok("%s ships %s" % (tag, name), False, "no .md file in the skill")
            continue
        suite.ok("%s %s names run-checklist.py record" % (tag, name),
                 "run-checklist.py record" in text,
                 "the Artifact-tool path has no command to record its url")
        for phrase in RETIRED_PHRASES:
            suite.ok("%s %s no longer says %r" % (tag, name, phrase), phrase not in text)


NO_BLOCK = "carries no checklist block"

STEP_4B_OPEN = "**Both URLs come out of the items file, never out of this context.**"
STEP_4B_CLOSE = "**An empty `plan_page` writes no line and earns no remark**"
ITEMS_FILE_FORM = re.compile(r"run-checklist\.py\s+items\s+\S*(?:\.json|<items>)")

MULTI_OPEN = ("**A change request may cover several tickets, and a title naming one "
              "links only that one.**")
MULTI_CLOSE = ("**The user may land the change themselves while the run is still "
               "working.**")
MULTI_FILE = "multi-ticket.md"
OPEN_FILE = "open.md"
CLOSE_FILE = "close.md"
FILING_FILE = "filing.md"
CHECKLIST_FILE = "checklist.md"

STEP_11_OPEN = ("1. **Record it where the work lives — on every ticket the change "
                "covers, not just the one in the title.**")
STEP_11_CLOSE = "2. **Attach the diagram only if Step 8b did not.**"

STEP_1C_OPEN = ("**The branch name carries exactly one identifier, so it links this "
                "ticket and no other.**")
STEP_1C_CLOSE = "### 1d. Confirm the ticket is still work to do"

FENCE = re.compile(r"```[a-z]*\n(.*?)```", re.S)
CLOSING_WORD = re.compile(r"\bFixes\b")
CONTRIBUTING_WORD = re.compile(r"\bPart of\b")
BARE_TITLE_FORM = re.compile(r"TICKET_A TICKET_B:")
BARE_TICKET_LINE = re.compile(r"\*\*Tickets:\*\*")

MULTI_CLAIMS = (
    ("a title naming one ticket links only that one",
     "every ticket beyond it is linked by nothing"),
    ("the bundling is prescribed rather than accidental",
     "two tickets editing one asserted slice should land as one change"),
    ("the linking behaviour was measured rather than read",
     "was measured here on 29 November 2026"),
    ("the probe branch carried no identifier, so the title was isolated",
     "so the branch matcher could not answer for the title"),
    ("the bare multi-identifier title links every identifier and is used",
     "links every identifier in it, and this step uses it"),
    ("the two title identifiers are one matcher pool, not first-wins",
     "rather than a first-wins rule"),
    ("the word-class control is what settles the attach-without-state worry",
     "the word-class control is what settles it"),
    ("a contributing ticket cannot be expressed in the title",
     "no title shape expresses *contributing*"),
    ("the bold label attaches nothing, measured",
     "no attachment at all"),
    ("a bare description identifier attaches and never moves state",
     "never moves at all"),
    ("a magic word in a comment links nothing",
     "links nothing on either forge"),
    ("the covered identifiers go in the items file's ticket field",
     "ticket='TICKET_A, TICKET_B'"),
    ("Step 11 is what verifies the prescribed form",
     "Step 11 reads every covered ticket"),
    ("the merge-time transition is inference rather than measurement",
     "the merge-time transition is inferred"),
)

STEP_11_CLAIMS = (
    ("the covered list is read from the items file",
     "comes from the items file's `ticket` field"),
    ("one identifier stays the ordinary case",
     "One identifier is the ordinary case"),
    ("each covered ticket's state and both link lists are read by name",
     "select `statusType`, `description`, `pullRequests` and `attachments` by name"),
    ("the url in either list is a link",
     "URL is in either list"),
    ("an already-linked answer is a success",
     "\"already been linked\" is a success"),
    ("an already-linked answer claims the link for nobody",
     "claim it neither for this run nor for the integration"),
    ("a landed change moves the open tickets it closes, however they got linked",
     "**Once the change has landed, move each ticket it closes that is still open, "
     "however it got linked.**"),
    ("the title and a closing word name the tickets a change closes",
     "It closes a ticket named in the title, behind a closing word in the description"),
    ("the state is read again before the run moves it",
     "Read that ticket's `statusType` again first"),
    ("only a ticket still not completed is moved",
     "Where it is still not `completed`, move the ticket"),
    ("a canceled or duplicate ticket is not moved",
     "Leave a `canceled` or `duplicate` ticket as it is."),
    ("a contributing ticket keeps its state",
     "A ticket the change only contributes to keeps its state."),
    ("a change that has not landed moves no ticket",
     "**A change that has not landed moves no ticket.**"),
    ("the asynchronous integration is re-read before concluding",
     "read it again before concluding it was missed"),
    ("a url absent from both lists is attached by hand",
     "is absent from both, attach it by hand"),
    ("the report names which were linked by hand",
     "which this run linked by hand"),
    ("an attachment carries no provenance",
     "an attachment carries no provenance"),
    ("a parent with no open subtask left is closed",
     "**Then close a parent ticket that has no open subtask left.**"),
    ("the close waits for the landing and a deploy that did not fail",
     "once the change has landed, Step 10b did not report the deploy as failed"),
    ("the parent is asked for by name",
     "**Ask for its parent by name.**"),
    ("every page of the subtask list is read",
     "that of every subtask, to the last page of the list"),
    ("a canceled or duplicate subtask counts as closed",
     "`completed`, `canceled` and `duplicate` all count as closed"),
    ("a partial read closes nothing",
     "neither does a read that failed or stopped part way"),
    ("a change that has not landed closes no parent",
     "**A change that has not landed closes no parent.**"),
)

STEP_11_BLOCKER_CLAIMS = (
    ("a ticket this run filed or linked a blocker for keeps its state",
     "**A ticket that this run filed or linked a blocker for keeps its state**"),
    ("the report names that ticket with its blocker",
     "Name it in the report with its blocker."),
    ("that ticket holds its parent open even when it reads completed",
     "it counts as an open subtask, even when it reads `completed`"),
)

STEP_1C_CLAIMS = (
    ("the branch cannot carry a second identifier",
     "structurally cannot carry a second"),
    ("widening the branch name is refused",
     "widening it is not the answer"),
    ("Step 4b owns what further tickets are owed",
     "Step 4b owns what those further tickets are owed"),
    ("Step 11 owns checking they got it",
     "Step 11 owns checking they got it"),
)


def slice_between(suite, tag, label, text, opener, closer):
    start = text.find(opener)
    suite.ok("%s carries the %s" % (tag, label), start >= 0,
             "found no %r" % opener)
    if start < 0:
        return ""
    suite.ok("%s the %s's terminator is present" % (tag, label),
             text.find(closer) >= 0, "found no %r anywhere" % closer)
    end = text.find(closer, start)
    suite.ok("%s the %s is terminated" % (tag, label), end > start,
             "found no %r after the opener" % closer)
    if end <= start:
        return ""
    return text[start:end]


def check_multi_ticket(suite, profile):
    tag = "%s:" % profile
    skills = os.path.join(REPO, "profiles", profile, ".claude", "skills")

    absent = [name for name in (OPEN_FILE, CLOSE_FILE)
              if not os.path.isfile(os.path.join(skills, "autopilot", name))]
    if absent:
        suite.ok("%s ships autopilot's %s for the multi-ticket rule"
                 % (tag, " and ".join(absent)), False, "the profile ships .claude/skills")
    else:
        text = open(os.path.join(skills, "autopilot", OPEN_FILE), encoding="utf-8").read()

        suite.ok("%s Step 4b points at %s" % (tag, MULTI_FILE), MULTI_FILE in text,
                 "%s never names %s, so nothing sends a run to it" % (OPEN_FILE, MULTI_FILE))
        multi = os.path.join(skills, "autopilot", MULTI_FILE)
        multi_text = open(multi, encoding="utf-8").read() if os.path.isfile(multi) else ""
        suite.ok("%s ships autopilot/%s" % (tag, MULTI_FILE), bool(multi_text),
                 "no %s" % multi)
        step = slice_between(suite, tag, "Step 4b multi-ticket paragraph",
                             multi_text + MULTI_CLOSE, MULTI_OPEN, MULTI_CLOSE)
        suite.ok("%s Step 4b's multi-ticket paragraph is in %s only" % (tag, MULTI_FILE),
                 skill_text(profile, "autopilot").count(MULTI_OPEN) == 1,
                 "autopilot carries %r more than once, so two copies can drift" % MULTI_OPEN)
        if step:
            for label, needle in MULTI_CLAIMS:
                suite.ok("%s Step 4b says %s" % (tag, label), needle in step,
                         "found no %r in the paragraph" % needle)
            fences = FENCE.findall(step)
            suite.ok("%s Step 4b shows the description line" % tag, bool(fences),
                     "the paragraph carries no fenced example")
            body = "\n".join(fences)
            suite.ok("%s Step 4b's example shows the bare multi-identifier title" % tag,
                     BARE_TITLE_FORM.search(body) is not None,
                     "the measured title form is in no example: %r" % body)
            suite.ok("%s Step 4b's example uses a closing magic word" % tag,
                     CLOSING_WORD.search(body) is not None,
                     "no magic word in the examples: %r" % body)
            suite.ok("%s Step 4b's example uses a contributing magic word" % tag,
                     CONTRIBUTING_WORD.search(body) is not None,
                     "the title cannot express contributing, so a fence must: %r" % body)
            suite.ok("%s Step 4b prescribes no bare identifier line" % tag,
                     BARE_TICKET_LINE.search(body) is None,
                     "a bare label attaches nothing, measured: %r" % body)

        close = slice_between(suite, tag, "Step 11 covered-ticket item",
                              open(os.path.join(skills, "autopilot", CLOSE_FILE),
                                   encoding="utf-8").read(),
                              STEP_11_OPEN, STEP_11_CLOSE)
        if close:
            claims = STEP_11_CLAIMS
            if os.path.isfile(os.path.join(skills, "autopilot", FILING_FILE)):
                claims += STEP_11_BLOCKER_CLAIMS
            for label, needle in claims:
                suite.ok("%s Step 11 says %s" % (tag, label), needle in close,
                         "found no %r in the item" % needle)

    fix_linear = os.path.join(skills, "fix-linear", "ticket.md")
    if not os.path.isfile(fix_linear):
        suite.ok("%s ships fix-linear/ticket.md for the multi-ticket rule" % tag, False,
                 "the profile ships .claude/skills but no %s" % fix_linear)
        return
    text = open(fix_linear, encoding="utf-8").read()
    step = slice_between(suite, tag, "Step 1c one-identifier paragraph",
                         text, STEP_1C_OPEN, STEP_1C_CLOSE)
    if not step:
        return
    for label, needle in STEP_1C_CLAIMS:
        suite.ok("%s Step 1c says %s" % (tag, label), needle in step,
                 "found no %r in the paragraph" % needle)

ITEMS_FILE_REFUSED = (
    "`run-checklist.py items <items>.json` prints them.",
    "run the recovery with run-checklist.py items items.json",
    "run-checklist.py items <scratchpad>/oly297-items.json",
    "run-checklist.py items  <items>",
)

ITEMS_PAGE_ALLOWED = (
    "On a self-hosted store the read is cheaper still: `run-checklist.py items` on the "
    "fetched page.",
    "run-checklist.py items <url>",
    "run-checklist.py items /tmp/run-checklist-123.html",
    "**Never `run-checklist.py items` for this**",
)


def check_items_pattern(suite):
    for sample in ITEMS_FILE_REFUSED:
        suite.ok("the items-file pattern matches %r" % sample,
                 ITEMS_FILE_FORM.search(sample) is not None,
                 "a pattern matching nothing makes every prohibition below vacuous")
    for sample in ITEMS_PAGE_ALLOWED:
        suite.ok("the items-file pattern spares %r" % sample,
                 ITEMS_FILE_FORM.search(sample) is None,
                 "items on a page is the documented /unpause route and must stay legal")


USAGE_FLAG = re.compile(r"\[(--[a-z][a-z0-9-]*)")
NO_VALUE = "expected one argument"
SCRIPT_NAME = "run-checklist.py"
TEMPLATE_CALL = re.compile(r"run-checklist\.py\s+template")

AMEND_OPEN = "**Adopt the existing checklist; do not publish a second.**"
AMEND_CLOSE = "\n## Next\n"


def template_flags(suite, tag, script):
    """Every flag the template subparser accepts, read off its own usage block.

    The usage block brackets each option exactly once, so it is the one place
    a flag cannot hide: a help string that happened to mention another flag
    would pollute a whole-output scan, and a hand-written list is the roster
    failure this file exists against.
    """
    finished = run(script, "template", "--help",
                   env=dict(os.environ, COLUMNS="400"))
    suite.exits("%s template --help" % tag, 0, finished)
    if finished.returncode != 0:
        return []
    usage = finished.stdout.split("\n\n", 1)[0]
    flags = [flag for flag in dict.fromkeys(USAGE_FLAG.findall(usage))
             if flag != "--help"]
    suite.ok("%s template's usage block names its flags" % tag, bool(flags),
             "no bracketed flag in %r" % usage)
    return flags


def gating_flags(suite, tag, script, flags):
    """The boolean flags whose presence changes the seeded items, by driving.

    Value-taking flags are classified out by running the flag alone and reading
    argparse's own refusal, rather than by parsing a metavar out of the usage
    line. Their VALUES rather than their presence decide what is seeded, so
    there is nothing to toggle; both of today's are named by a caller anyway.
    """
    booleans = []
    for flag in flags:
        finished = run(script, "template", flag)
        if finished.returncode == 2 and NO_VALUE in (finished.stderr or ""):
            continue
        suite.exits("%s template %s alone" % (tag, flag), 0, finished)
        if finished.returncode == 0:
            booleans.append(flag)
    suite.ok("%s template has boolean flags to toggle" % tag, bool(booleans),
             "every flag took a value, so nothing below can be derived")
    if not booleans:
        return []

    def seeded(*args):
        finished = run(script, "template", *args)
        suite.exits("%s template %s" % (tag, " ".join(args) or "(bare)"), 0, finished)
        if finished.returncode != 0:
            return None
        return json.loads(finished.stdout)["items"]

    every = seeded(*booleans)
    bare = seeded()
    if every is None or bare is None:
        return []

    gating = []
    for flag in booleans:
        without = seeded(*[other for other in booleans if other != flag])
        alone = seeded(flag)
        if without is None or alone is None:
            continue
        if without != every or alone != bare:
            gating.append(flag)
    return gating


def check_flag_callers(suite, profile):
    """A template flag no caller passes gates an item nothing can ever seed."""
    tag = "%s:" % profile
    script = os.path.join(REPO, "profiles", profile, ".claude", "scripts",
                          SCRIPT_NAME)
    skills = os.path.join(REPO, "profiles", profile, ".claude", "skills")
    if not os.path.exists(script):
        suite.ok("%s has a %s for the flag-caller rule" % (tag, SCRIPT_NAME), False,
                 "the profile ships .claude/scripts but no %s" % script)
        return

    flags = template_flags(suite, tag, script)
    if not flags:
        return
    gating = gating_flags(suite, tag, script, flags)
    suite.ok("%s some template flag gates a seeded item" % tag, bool(gating),
             "no flag changed the seeded items, which is the one state in which "
             "every assertion below passes vacuously")

    callers = {}
    for path in skill_files(profile):
        text = open(path, encoding="utf-8").read()
        if SCRIPT_NAME in text:
            callers[os.path.relpath(path, skills)] = text
    suite.ok("%s a skill names %s" % (tag, SCRIPT_NAME), bool(callers),
             "no skill file under %s mentions the script, so no flag has a caller"
             % skills)

    for flag in gating:
        named = sorted(name for name, text in callers.items()
                       if re.search(re.escape(flag) + r"(?![\w-])", text))
        suite.ok("%s a caller passes %s" % (tag, flag), bool(named),
                 "%s changes what template seeds and no skill file naming %s passes "
                 "it, so the item it gates can never be seeded - prescribe it "
                 "where the run can know, or retire the flag and its item together"
                 % (flag, SCRIPT_NAME))


def check_amendment_seed(suite, profile):
    """The one route told it publishes the checklist must carry the command."""
    tag = "%s:" % profile
    autopilot = os.path.join(REPO, "profiles", profile, ".claude", "skills",
                             "autopilot", CHECKLIST_FILE)
    if not os.path.isfile(autopilot):
        suite.ok("%s ships autopilot/%s for the amendment seed" % (tag, CHECKLIST_FILE), False,
                 "the profile ships .claude/skills but no %s" % autopilot)
        return
    text = open(autopilot, encoding="utf-8").read()
    section = slice_between(suite, tag, "checklist-adoption section", text,
                            AMEND_OPEN, AMEND_CLOSE)
    if not section:
        return
    suite.ok("%s the amendment route carries a template command" % tag,
             TEMPLATE_CALL.search(section) is not None,
             "this section names the amendment as the only route that publishes a "
             "checklist here, and a step that prescribes nothing runnable "
             "prescribes nothing")


def check_step_4b(suite, profile):
    tag = "%s:" % profile
    skills = os.path.join(REPO, "profiles", profile, ".claude", "skills")
    autopilot = os.path.join(skills, "autopilot", OPEN_FILE)

    if not os.path.isfile(autopilot):
        suite.ok("%s ships autopilot/%s" % (tag, OPEN_FILE), False,
                 "the profile ships .claude/skills but no %s" % autopilot)
    else:
        text = open(autopilot, encoding="utf-8").read()
        start = text.find(STEP_4B_OPEN)
        suite.ok("%s autopilot carries the Step 4b link paragraph" % tag, start >= 0,
                 "found no %r" % STEP_4B_OPEN)
        if start >= 0:
            end = text.find(STEP_4B_CLOSE, start)
            suite.ok("%s the Step 4b paragraph is terminated" % tag, end > start,
                     "found no %r after the opener" % STEP_4B_CLOSE)
            if end > start:
                step = text[start:end]
                for field in ("run.plan_page", "run.url"):
                    suite.ok("%s Step 4b names %s" % (tag, field), field in step,
                             "the paragraph reads: %s" % step)

    paths = skill_files(profile)
    suite.ok("%s has skills to read" % tag, bool(paths), "no skill file under %s" % skills)
    for path in paths:
        name = os.path.relpath(path, skills)
        offender = ITEMS_FILE_FORM.search(open(path, encoding="utf-8").read())
        suite.ok("%s %s prescribes no items-file form" % (tag, name),
                 offender is None,
                 "found %r - items takes a rendered page"
                 % (offender.group(0) if offender else ""))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES.strip())
        return 0

    if not PROFILES:
        print("run-checklist: %s" % vacuous("scripts"))
        return 1
    if not SKILL_PROFILES:
        print("run-checklist: %s" % vacuous("skills"))
        return 1
    if not CALLER_PROFILES:
        print("run-checklist: %s" % vacuous("scripts", "skills"))
        return 1

    global SANDBOX_HOME
    suite = Suite()
    for profile in PROFILES:
        work = tempfile.mkdtemp()
        SANDBOX_HOME = os.path.join(work, "home")
        os.makedirs(os.path.join(SANDBOX_HOME, ".claude", "notify-state", "sessions"),
                    exist_ok=True)
        try:
            check_profile(suite, profile, work)
        finally:
            SANDBOX_HOME = None
            shutil.rmtree(work, ignore_errors=True)

    check_items_pattern(suite)
    for profile in SKILL_PROFILES:
        unreadable = unreadable_skills(profile)
        for problem in unreadable.values():
            suite.ok(problem, False)
        if unreadable:
            continue
        check_step_4b(suite, profile)
        check_multi_ticket(suite, profile)
        check_amendment_seed(suite, profile)
        check_artifact_record(suite, profile)
        if profile in CALLER_PROFILES:
            check_flag_callers(suite, profile)

    if suite.failures:
        print("run-checklist: %d of %d checks failed" % (suite.failures, suite.checked))
        return 1
    print("run-checklist: %d checks passed over %d scripts profile(s): %s, "
          "%d skills profile(s): %s and %d caller profile(s): %s"
          % (suite.checked, len(PROFILES), ", ".join(PROFILES),
             len(SKILL_PROFILES), ", ".join(SKILL_PROFILES),
             len(CALLER_PROFILES), ", ".join(CALLER_PROFILES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
