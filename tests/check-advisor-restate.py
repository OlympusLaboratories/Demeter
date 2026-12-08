#!/usr/bin/env python3
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True

from profile_discovery import discover, names, vacuous

PROFILES = discover("hooks")

HOOK = os.path.join(".claude", "hooks", "advisor-restate.py")
ADVISOR_TS = os.path.join(REPO, "tools", "agent-watch", "src", "advisor.ts")
INSTALLER = os.path.join(REPO, "install.sh")
TS_PATTERN = re.compile(r"^const RESTATEMENT_LINE = /(.+)/([a-z]*);$", re.M)
INSTALLER_LINES = (
    'local restate_hook="$claude_dst/hooks/advisor-restate.py"',
    'env -i HOME="$HOME" PATH="/usr/bin:/bin" "$restate_hook" --check',
    'fail_step "The advisor restatement hook',
)
BARE = {"PATH": "/usr/bin:/bin"}
SESSION = "33333333-4444-5555-6666-777777777777"
AGENT = "a0123456789abcdef"
CALL = "srvtoolu_01Advice"
LATER = "srvtoolu_02Later"
TOOL = "toolu_01Next"
WAIT = 0.3
ENVIRONMENT = ("CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_DISABLE_ADVISOR_TOOL", "NOTIFY_SUMMARIZING")
USER_LINE = {"type": "user", "message": {"role": "user", "content": "Go."}}
FIXTURES = (
    ("Advisor said: test first.", True),
    ("Done.\n\nAdvisor said: test first.", True),
    ("**Advisor said:** test first.", True),
    ("> Advisor said: test first.", True),
    ("- Advisor said: test first.", True),
    ("éAdvisor said: test first.", True),
    ("Implementer's advisor said: test first.", False),
    ("The advisor said: test first.", False),
    ("Done. Advisor said: test first.", False),
    ("_Advisor said: test first.", False),
    ("1. Advisor said: test first.", False),
    ("advisor said: test first.", False),
)
NODE_DRIVER = (
    "const [source, flags, lines] = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
    "const pattern = new RegExp(source, flags);"
    "process.stdout.write(JSON.stringify(lines.map((text) => [...text.matchAll(pattern)].length > 0)));"
)

RULES = """advisor-restate.py, over every profile copy that ships its own hooks:

  the advisor's reply reaches the client encrypted, so the user reads advice
  only through a visible text block with a line that starts `Advisor said:`.
  the hook reminds an agent that called the advisor and wrote no such line:
  as a PostToolUse block in a main session or a subagent, and as a Stop hold
  in a main session.

  credited: a line that starts `Advisor said:` after non-word characters, at
  the start of a text block or in the middle of one, or in the Stop payload's
  last_assistant_message. never credited: "Implementer's advisor said:" or the
  phrase in the middle of a line. only the newest advisor call is judged, and
  only an advisor_redacted_result is owed a restatement.

  lag may delay a hold but never cause one. a PostToolUse waits for its own
  tool_use_id to reach the transcript, only while a call is pending and for at
  most BARRIER_WAIT, and a barrier that never lands skips. a Stop waits at
  most STOP_WAIT for its final message.

  bounds: one hold per advisor call id, claimed by an exclusive-create marker.
  an unsafe call id or an unwritable marker never holds. an sdk entrypoint
  (read from the transcript, else CLAUDE_CODE_ENTRYPOINT), a disabled advisor,
  a subagent Stop and every other event are skipped. bad stdin and a crash
  exit 0 and log.

  a subagent's transcript is <session>/subagents/agent-<id>.jsonl beside the
  main transcript, and only sidechain lines are read there. the main thread
  reads no sidechain line.

  checked once over the tree:
    every discovered copy is byte-identical and executable
    the pattern equals agent-watch's RESTATEMENT_LINE in source and flags, and
      python and node agree on every fixture line
    every shipped settings.json registers the hook once on PostToolUse with no
      matcher, and once on Stop; a profile with no settings.json is named
    install.sh probes the hook with --check under a bare PATH

  the profile list is derived through profile_discovery, never written down."""


def load(profile, scratch):
    path = os.path.join(REPO, "profiles", profile, HOOK)
    spec = importlib.util.spec_from_file_location("restate_" + profile, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    os.makedirs(scratch)
    module.scratch = scratch
    module.STATE = os.path.join(scratch, "state")
    module.LOG = os.path.join(module.STATE, "advisor-restate.log")
    module.MARKERS = os.path.join(module.STATE, "advisor-restate")
    module.BARRIER_WAIT = WAIT
    module.STOP_WAIT = WAIT
    return module


def line(block, sidechain=False, entrypoint="claude-vscode"):
    record = {"type": "assistant", "isSidechain": sidechain,
              "message": {"id": "msg_01", "role": "assistant", "content": [block]}}
    if entrypoint:
        record["entrypoint"] = entrypoint
    return record


def advice(result="advisor_redacted_result", call=CALL, **extra):
    return [line({"type": "server_tool_use", "id": call, "name": "advisor", "input": {}}, **extra),
            line({"type": "advisor_tool_result", "tool_use_id": call,
                  "content": {"type": result}}, **extra)]


def said(text, **extra):
    return [line({"type": "text", "text": text}, **extra)]


def tool(tool_id=TOOL, **extra):
    return [line({"type": "tool_use", "id": tool_id, "name": "Bash", "input": {}}, **extra)]


def write(path, records):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        for record in [USER_LINE] + list(records):
            handle.write(json.dumps(record) + "\n")
    return path


def main_path(module):
    return os.path.join(module.scratch, "project", SESSION + ".jsonl")


def agent_path(module):
    return os.path.join(module.scratch, "project", SESSION, "subagents",
                        "agent-%s.jsonl" % AGENT)


def post(module, records, tool_id=TOOL):
    return {"hook_event_name": "PostToolUse", "session_id": SESSION,
            "transcript_path": write(main_path(module), records), "tool_use_id": tool_id}


def stop(module, records, final):
    return {"hook_event_name": "Stop", "session_id": SESSION,
            "transcript_path": write(main_path(module), records),
            "last_assistant_message": final}


def read(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return handle.read()
    except OSError:
        return ""


def no_marker(module):
    found = os.listdir(module.MARKERS) if os.path.isdir(module.MARKERS) else []
    return "a marker was written: %s" % found if found else None


def verdict(module, payload, holds, fragment):
    reason, outcome = module.judge(payload)
    if bool(reason) != holds:
        return "expected %s, got %r" % ("a hold" if holds else "no hold", outcome)
    if fragment not in outcome:
        return "outcome %r does not name %r" % (outcome, fragment)
    return None


def timed(limit, check):
    started = time.time()
    problem = check()
    spent = time.time() - started
    if not problem and spent > limit:
        problem = "took %.2fs, over the %.2fs bound" % (spent, limit)
    return problem


def drive_main(module, text):
    saved = (sys.stdin, sys.stdout, sys.argv)
    sys.stdin, sys.stdout, sys.argv = io.StringIO(text), io.StringIO(), ["advisor-restate.py"]
    try:
        return module.main(), sys.stdout.getvalue()
    finally:
        sys.stdin, sys.stdout, sys.argv = saved


def run_file(module, argv, stdin, home):
    os.makedirs(home, exist_ok=True)
    return subprocess.run([module.__file__] + argv, input=stdin, capture_output=True,
                          text=True, env=dict(BARE, HOME=home))


def case_an_unrestated_call_holds_once(module):
    payload = post(module, advice() + tool())
    reason, outcome = module.judge(payload)
    if reason != module.REASON or not outcome.startswith("held: " + CALL):
        return "first judgement: %r" % outcome
    if "`Advisor said:`" not in reason:
        return "the reason does not name the line to write"
    return verdict(module, payload, False, "already held")


def case_a_restatement_after_the_hold_is_credited(module):
    module.judge(post(module, advice() + tool()))
    records = advice() + tool() + said("Advisor said: test first.") + tool("toolu_02")
    return verdict(module, post(module, records, "toolu_02"), False, "restated after hold")


def case_a_restatement_at_block_start_is_credited(module):
    records = advice() + said("Advisor said: test first.") + tool()
    return verdict(module, post(module, records), False, CALL + " restated")


def case_a_restatement_mid_block_is_credited(module):
    records = advice() + said("Done.\n\nAdvisor said: test first.\n\nNext.") + tool()
    return verdict(module, post(module, records), False, CALL + " restated")


def case_the_final_message_is_credited_without_waiting(module):
    module.STOP_WAIT = 5.0
    payload = stop(module, advice(), "Advisor said: test first.")
    return timed(1.0, lambda: verdict(module, payload, False, CALL + " restated"))


def case_an_attributed_restatement_still_holds(module):
    records = advice() + said("Implementer's advisor said: test first.") + tool()
    return verdict(module, post(module, records), True, "held: " + CALL)


def case_a_readable_result_is_owed_nothing(module):
    for result in ("advisor_result", "advisor_tool_result_error"):
        problem = verdict(module, post(module, advice(result) + tool()), False, "returned " + result)
        if problem:
            return problem
    return None


def case_a_newer_call_is_judged_on_its_own(module):
    records = advice() + said("Advisor said: test first.") + advice(call=LATER) + tool()
    return verdict(module, post(module, records), True, "held: " + LATER)


def case_a_barrier_that_never_lands_never_holds(module):
    payload = post(module, advice(), "toolu_absent")
    return timed(WAIT + 1.0, lambda: verdict(module, payload, False, "not on disk")) or no_marker(module)


def case_a_payload_without_a_tool_use_id_never_holds(module):
    payload = post(module, advice() + tool())
    del payload["tool_use_id"]
    return verdict(module, payload, False, "no tool_use_id") or no_marker(module)


def case_a_late_barrier_is_waited_for(module):
    module.BARRIER_WAIT = 5.0
    payload = post(module, advice())

    def land():
        with open(payload["transcript_path"], "a", encoding="utf-8") as handle:
            handle.write(json.dumps(tool()[0]) + "\n")

    timer = threading.Timer(0.1, land)
    timer.start()
    try:
        return verdict(module, payload, True, "held: " + CALL)
    finally:
        timer.join()


def case_nothing_pending_does_not_wait(module):
    module.BARRIER_WAIT = 5.0
    payload = post(module, said("Hello."), "toolu_absent")
    return timed(1.0, lambda: verdict(module, payload, False, "nothing pending"))


def case_an_unrestated_stop_holds(module):
    return verdict(module, stop(module, advice() + said("Done."), "Done."), True, "held: " + CALL)


def case_a_final_message_that_never_lands_is_bounded(module):
    payload = stop(module, advice(), "Done.")
    return timed(WAIT + 1.0, lambda: verdict(module, payload, True, "held: " + CALL))


def case_a_subagent_transcript_is_derived(module):
    write(agent_path(module), advice(sidechain=True) + tool(sidechain=True))
    payload = dict(post(module, []), agent_id=AGENT)
    return verdict(module, payload, True, "derived subagent path")


def case_an_agent_transcript_path_is_used_as_given(module):
    path = write(agent_path(module), advice(sidechain=True) + tool(sidechain=True))
    payload = {"hook_event_name": "PostToolUse", "session_id": SESSION,
               "transcript_path": path, "agent_id": AGENT, "tool_use_id": TOOL}
    return verdict(module, payload, True, "(transcript_path)")


def case_a_missing_subagent_transcript_skips(module):
    payload = dict(post(module, advice() + tool()), agent_id=AGENT)
    return verdict(module, payload, False, "no transcript found")


def case_the_main_thread_reads_no_sidechain_line(module):
    records = advice(sidechain=True) + tool()
    return verdict(module, post(module, records), False, "no advisor call")


def case_a_subagent_stop_is_skipped(module):
    payload = dict(stop(module, advice(), "Done."), agent_id=AGENT)
    return verdict(module, payload, False, "skip: subagent")


def case_other_events_are_skipped(module):
    payload = dict(post(module, advice() + tool()), hook_event_name="SubagentStop")
    return verdict(module, payload, False, "unhandled event")


def case_an_sdk_session_is_never_held(module):
    records = advice(entrypoint="sdk-cli") + tool(entrypoint="sdk-cli")
    return verdict(module, post(module, records), False, "sdk session") or no_marker(module)


def case_the_entrypoint_falls_back_to_the_environment(module):
    os.environ["CLAUDE_CODE_ENTRYPOINT"] = "sdk-py"
    records = advice(entrypoint=None) + tool(entrypoint=None)
    return verdict(module, post(module, records), False, "sdk session")


def case_a_disabled_advisor_skips(module):
    for name in module.DISABLERS:
        os.environ[name] = "1"
        problem = verdict(module, post(module, advice() + tool()), False, "disabled")
        del os.environ[name]
        if problem:
            return "%s: %s" % (name, problem)
    return None


def case_an_unwritable_marker_never_holds(module):
    blocker = os.path.join(module.scratch, "not-a-directory")
    open(blocker, "w").close()
    module.MARKERS = os.path.join(blocker, "markers")
    return verdict(module, post(module, advice() + tool()), False, "marker not written")


def case_an_unsafe_call_id_never_holds(module):
    records = advice(call="../escape") + tool()
    return verdict(module, post(module, records), False, "unclaimable id")


def case_a_hold_prints_the_block_decision(module):
    status, printed = drive_main(module, json.dumps(post(module, advice() + tool())))
    if status != 0:
        return "main returned %r" % status
    try:
        decision = json.loads(printed)
    except ValueError:
        return "printed %r, not JSON" % printed
    if decision != {"decision": "block", "reason": module.REASON}:
        return "printed %r" % decision
    if "PostToolUse main held: " + CALL not in read(module.LOG):
        return "the hold is not logged: %r" % read(module.LOG)
    return None


def case_bad_stdin_exits_zero_and_logs(module):
    for text, fragment in (("not json", "stdin is not JSON"), ("[1]", "stdin is not an object")):
        status, printed = drive_main(module, text)
        if status != 0 or printed:
            return "%r: returned %r and printed %r" % (text, status, printed)
        if fragment not in read(module.LOG):
            return "%r: the log does not say %r" % (text, fragment)
    return None


def case_a_crash_exits_zero_and_logs(module):
    home = os.path.join(module.scratch, "home")
    payload = {"hook_event_name": "PostToolUse", "session_id": 7, "agent_id": AGENT,
               "transcript_path": "transcript.jsonl", "tool_use_id": TOOL}
    done = run_file(module, [], json.dumps(payload), home)
    if done.returncode != 0 or done.stdout:
        return "exited %d, printed %r, stderr %r" % (done.returncode, done.stdout, done.stderr)
    log = read(os.path.join(home, ".claude", "notify-state", "advisor-restate.log"))
    return None if "crash: " in log else "the crash is not logged: %r" % log


def case_check_runs_under_a_bare_path(module):
    done = run_file(module, ["--check"], "", os.path.join(module.scratch, "home"))
    if done.returncode != 0 or done.stdout.strip() != "advisor-restate: ok":
        return "exited %d, printed %r, stderr %r" % (done.returncode, done.stdout, done.stderr)
    return None


def case_the_pattern_agrees_with_python_fixtures(module):
    wrong = [text for text, expected in FIXTURES
             if bool(module.RESTATEMENT.search(text)) != expected]
    return "misjudged: %r" % wrong if wrong else None


CASES = tuple((name[len("case_"):].replace("_", " "), function)
              for name, function in list(globals().items()) if name.startswith("case_"))


def run(profile, directory):
    if not os.path.isfile(os.path.join(REPO, "profiles", profile, HOOK)):
        return ["  the hook is missing: %s" % os.path.join("profiles", profile, HOOK)]
    failures = []
    for index, (label, case) in enumerate(CASES):
        saved = dict((name, os.environ.pop(name)) for name in ENVIRONMENT if name in os.environ)
        try:
            module = load(profile, os.path.join(directory, profile, str(index)))
            problem = case(module)
        except Exception as error:
            problem = "raised %r" % (error,)
        finally:
            for name in ENVIRONMENT:
                os.environ.pop(name, None)
            os.environ.update(saved)
        if problem:
            failures.append("  %s\n      %s" % (label, problem))
    return failures


def identical_copies():
    digests, problems = {}, []
    for profile in PROFILES:
        path = os.path.join(REPO, "profiles", profile, HOOK)
        if not os.path.isfile(path):
            continue
        if not os.access(path, os.X_OK):
            problems.append("  %s is not executable" % os.path.join("profiles", profile, HOOK))
        with open(path, "rb") as handle:
            digests[profile] = hashlib.md5(handle.read()).hexdigest()
    if len(set(digests.values())) > 1:
        problems.extend("  %s %s" % (digest, profile) for profile, digest in sorted(digests.items()))
    return problems


def agent_watch_pattern():
    found = TS_PATTERN.search(read(ADVISOR_TS))
    if not found:
        return None, ["  %s declares no RESTATEMENT_LINE regex literal" % os.path.relpath(ADVISOR_TS, REPO)]
    return found.groups(), []


def pattern_agreement():
    declared, problems = agent_watch_pattern()
    if problems:
        return problems
    source, flags = declared
    for profile in PROFILES:
        path = os.path.join(REPO, "profiles", profile, HOOK)
        if not os.path.isfile(path):
            continue
        pattern = re.search(r'^RESTATEMENT = re\.compile\(r"(.+)", (.+)\)$', read(path), re.M)
        if not pattern:
            problems.append("  %s: no RESTATEMENT = re.compile(...) line" % profile)
            continue
        if pattern.group(1) != source:
            problems.append("  %s: source %r, agent-watch %r" % (profile, pattern.group(1), source))
        if set(re.findall(r"re\.(\w+)", pattern.group(2))) != {"M", "ASCII"}:
            problems.append("  %s: flags %s, expected re.M | re.ASCII" % (profile, pattern.group(2)))
    if set(flags) != {"g", "m"}:
        problems.append("  agent-watch flags %r, expected gm" % flags)
    node = shutil.which("node")
    if node is None:
        problems.append("  no node on PATH, so agent-watch's pattern could not be driven")
        return problems
    lines = [text for text, _ in FIXTURES]
    done = subprocess.run([node, "-e", NODE_DRIVER], input=json.dumps([source, flags, lines]),
                          capture_output=True, text=True)
    if done.returncode != 0:
        problems.append("  node exited %d: %s" % (done.returncode, done.stderr.strip()))
        return problems
    for (text, expected), matched in zip(FIXTURES, json.loads(done.stdout)):
        if matched != expected:
            problems.append("  node judged %r as %s" % (text, matched))
    return problems


def registrations():
    reached, bare, problems = [], [], []
    for profile in names():
        path = os.path.join(REPO, "profiles", profile, ".claude", "settings.json")
        if not os.path.isfile(path):
            bare.append(profile)
            continue
        reached.append(profile)
        try:
            hooks = json.loads(read(path)).get("hooks") or {}
        except ValueError as error:
            problems.append("  %s: settings.json does not parse: %s" % (profile, error))
            continue
        for event in ("PostToolUse", "Stop"):
            entries = [entry for entry in hooks.get(event) or []
                       if any(str(hook.get("command", "")).endswith("/advisor-restate.py")
                              for hook in entry.get("hooks") or [])]
            if len(entries) != 1:
                problems.append("  %s: %s registers the hook %d times, expected once"
                                % (profile, event, len(entries)))
            elif event == "PostToolUse" and entries[0].get("matcher") not in (None, "", "*"):
                problems.append("  %s: the PostToolUse matcher %r narrows the hook"
                                % (profile, entries[0]["matcher"]))
    return reached, bare, problems


def installer_probe():
    text = read(INSTALLER)
    return ["  install.sh lacks: %s" % needed for needed in INSTALLER_LINES if needed not in text]


def report(label, problems):
    print("  %s — %s" % ("fail" if problems else "ok  ", label))
    for problem in problems:
        print(problem)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES)
        print()
        print("cases:")
        for label, _ in CASES:
            print("  %s" % label)
        return 0

    print("advisor restatement hook")
    print()
    if not PROFILES:
        print("  fail — %s" % vacuous("hooks"))
        return 1

    broken = {}
    with tempfile.TemporaryDirectory() as directory:
        for profile in PROFILES:
            failures = run(profile, directory)
            if failures:
                broken[profile] = failures
    for profile in PROFILES:
        if profile in broken:
            print("  fail — %s" % profile)
            for line_text in broken[profile]:
                print(line_text)
        else:
            print("  ok   — %s (%d cases)" % (profile, len(CASES)))

    copies = identical_copies()
    report("every copy is byte-identical and executable (%s)" % ", ".join(PROFILES), copies)
    patterns = pattern_agreement()
    report("the pattern equals agent-watch's RESTATEMENT_LINE, and python and node agree on %d "
           "fixture lines" % len(FIXTURES), patterns)
    reached, bare, registered = registrations()
    report("registered on PostToolUse and Stop in %s; no settings.json in %s"
           % (", ".join(reached) or "no profile", ", ".join(bare) or "no profile"),
           registered + ([] if reached else ["  no profile ships a settings.json"]))
    probe = installer_probe()
    report("install.sh probes the hook with --check under a bare PATH", probe)
    print()
    if broken or copies or patterns or registered or probe or not reached:
        print("failed")
        return 1
    print("passed (%d checks over %d discovered profile(s): %s)"
          % (len(CASES) * len(PROFILES) + 4, len(PROFILES), ", ".join(PROFILES)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
