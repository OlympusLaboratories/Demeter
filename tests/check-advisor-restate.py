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
RESTATED = "Advisor said: test first."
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
    ("Done.\rAdvisor said: test first.", False),
    ("Done.\N{LINE SEPARATOR}Advisor said: test first.", False),
    ("Done.\N{PARAGRAPH SEPARATOR}Advisor said: test first.", False),
    ("Done.\r\nAdvisor said: test first.", True),
)
NODE_DRIVER = (
    "const [source, flags, lines] = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
    "const pattern = new RegExp(source, flags);"
    "process.stdout.write(JSON.stringify(lines.map((text) => [...text.matchAll(pattern)].length > 0)));"
)

RULES = """advisor-restate.py, over every profile copy that ships its own hooks:

  the advisor's reply reaches the client encrypted, so the user reads advice
  only through a restatement by the agent that called it. the agent writes it
  as the description of a Bash call whose command is `true`, because a tool
  input is stored word for word. on PostToolUse the hook prints a description
  that starts `Advisor said:`, or a relayed `Implementer's advisor said:`, as
  systemMessage, which the client shows. a subagent's is logged and not
  printed, because Claude Code drops a subagent's systemMessage. another
  command's description is never shown or credited. the call is judged as
  any other is, and a notice and a hold go out as one JSON object.

  the hook reminds an agent that called the advisor and restated nothing:
  as a PostToolUse block in a main session or a subagent, registered on
  PostToolUse alone. at a main session's Stop, notify.py loads the hook from
  its own directory and runs judge() after its own gates, so one process
  decides between a hold and a push: a hold prints the block and sends
  nothing, and a missing hook leaves notify.py as it was.

  credited: a Bash description that starts `Advisor said:` after non-word
  characters, and a line that starts so in a text block that no tool call
  follows in the same message, or in the Stop payload's
  last_assistant_message. a line starts at the start of the text or after a
  newline, never after a carriage return, U+2028 or U+2029, so python and
  javascript agree. never credited: "Implementer's advisor said:", the phrase
  in the middle of a line, or another tool's description. only the newest
  advisor call is judged, and only an advisor_redacted_result is owed a
  restatement. a restating call whose result is an error, denied or cancelled,
  credits nothing, and one with no result yet does.

  a note before a tool call that is longer than a sentence or two reaches the
  transcript as another model's summary, in a thinking block. a text line
  before a tool call is therefore too short to help or lost, so it is owed a
  reminder, and so are thinking blocks, whatever they hold. the reason asks
  for up to 1,000 characters.

  lag may delay a hold but never cause one on PostToolUse. the advisor call,
  its result and the tool_use land in one write, so a PostToolUse whose own
  tool_use_id is not on disk waits for it, for at most BARRIER_WAIT, and a
  barrier that never lands skips. a Stop waits at most STOP_WAIT for its final
  message, then judges what is on disk.

  bounds: one hold per advisor call id, claimed by an exclusive-create marker,
  and each claim drops markers older than MARKER_TTL and keeps the rest.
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
      matcher, and never on Stop; a profile with no settings.json is named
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


def line(block, sidechain=False, entrypoint="claude-vscode", message="msg_01"):
    record = {"type": "assistant", "isSidechain": sidechain,
              "message": {"id": message, "role": "assistant", "content": [block]}}
    if entrypoint:
        record["entrypoint"] = entrypoint
    return record


def advice(result="advisor_redacted_result", call=CALL, **extra):
    return [line({"type": "server_tool_use", "id": call, "name": "advisor", "input": {}}, **extra),
            line({"type": "advisor_tool_result", "tool_use_id": call,
                  "content": {"type": result}}, **extra)]


def said(text, **extra):
    return [line({"type": "text", "text": text}, **extra)]


def thought(text="Planning the edit.", **extra):
    return [line({"type": "thinking", "thinking": text, "signature": "c2ln"}, **extra)]


def tool(tool_id=TOOL, name="Bash", description=None, command="true", **extra):
    given = {"command": command, "description": description} if description else {}
    return [line({"type": "tool_use", "id": tool_id, "name": name, "input": given}, **extra)]


def result(tool_id, error, sidechain=False):
    return [{"type": "user", "isSidechain": sidechain, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tool_id, "is_error": error, "content": "x"}]}}]


def shown(module, description, name="Bash", records=(), command="true", **extra):
    payload = dict(post(module, list(records)), tool_name=name,
                   tool_input={"command": command, "description": description}, **extra)
    return drive_main(module, json.dumps(payload))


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


def timed(low, high, check):
    started = time.time()
    problem = check()
    spent = time.time() - started
    if not problem and not low <= spent <= high:
        problem = "took %.2fs, outside %.2fs to %.2fs" % (spent, low, high)
    return problem


def append(path, records):
    with open(path, "a", encoding="utf-8") as handle:
        handle.write("".join(json.dumps(record) + "\n" for record in records))


def landing(path, records, check):
    timer = threading.Timer(0.1, append, (path, records))
    timer.start()
    try:
        return check()
    finally:
        timer.join()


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


def run_notify(module, payload, with_hook=True):
    home = os.path.join(module.scratch, "home")
    hooks = os.path.join(home, ".claude", "hooks")
    os.makedirs(hooks)
    os.symlink(os.path.join(os.path.dirname(module.__file__), "notify.py"),
               os.path.join(hooks, "notify.py"))
    if with_hook:
        os.symlink(module.__file__, os.path.join(hooks, "advisor-restate.py"))
    done = subprocess.run([os.path.join(hooks, "notify.py")], input=json.dumps(payload),
                          capture_output=True, text=True, env=dict(BARE, HOME=home))
    state = os.path.join(home, ".claude", "notify-state")
    notify_log = read(os.path.join(state, "notify.log"))
    sent = bool(re.search(r"^\S+ Stop (?!held)", notify_log, re.M))
    return done, sent, notify_log, read(os.path.join(state, "advisor-restate.log"))


def case_an_unrestated_call_holds_once(module):
    payload = post(module, advice() + tool())
    reason, outcome = module.judge(payload)
    if reason != module.REASON or not outcome.startswith("held: " + CALL):
        return "first judgement: %r" % outcome
    for needle in ("`Advisor said:`", "`true`", "`description`", "up to 1,000 characters"):
        if needle not in reason:
            return "the reason does not name %s" % needle
    return verdict(module, payload, False, "already held")


def case_a_restatement_after_the_hold_is_credited(module):
    module.judge(post(module, advice() + tool()))
    records = advice() + tool() + tool("toolu_02", description=RESTATED)
    return verdict(module, post(module, records, "toolu_02"), False, "restated after hold")


def case_a_description_is_credited(module):
    for text in (RESTATED, "**Advisor said:** test first.", RESTATED + "\n\nIt warns about lag."):
        records = advice() + thought() + tool("toolu_00", description=text) + tool()
        problem = verdict(module, post(module, records), False, CALL + " restated")
        if problem:
            return "%r: %s" % (text, problem)
    return None


def case_a_subagent_description_is_credited(module):
    write(agent_path(module), advice(sidechain=True)
          + tool("toolu_00", description=RESTATED, sidechain=True) + tool(sidechain=True))
    payload = dict(post(module, []), agent_id=AGENT)
    return verdict(module, payload, False, CALL + " restated")


def case_a_description_that_restates_nothing_still_holds(module):
    for name, text in (("Bash", "Run the tests"), ("Bash", "Implementer's advisor said: test first."),
                       ("Bash", "Run the tests.\nAdvisor said: test first."), ("Agent", RESTATED)):
        module.MARKERS = os.path.join(module.scratch, "markers", hashlib.md5((name + text).encode()).hexdigest())
        records = advice() + tool("toolu_00", name=name, description=text) + tool()
        problem = verdict(module, post(module, records), True, "held: " + CALL)
        if problem:
            return "%s %r: %s" % (name, text, problem)
    return None


def case_another_command_credits_nothing(module):
    for index, command in enumerate(("npm test", "true && npm test", "", None)):
        module.MARKERS = os.path.join(module.scratch, "markers-%d" % index)
        records = advice() + tool("toolu_00", description=RESTATED, command=command) + tool()
        problem = verdict(module, post(module, records), True, "held: " + CALL)
        if problem:
            return "%r: %s" % (command, problem)
    records = advice() + tool("toolu_00", description=RESTATED, command=" true\n") + tool()
    return verdict(module, post(module, records), False, CALL + " restated")


def case_a_failed_call_credits_nothing(module):
    for sidechain in (False, True):
        module.MARKERS = os.path.join(module.scratch, "markers-%s" % sidechain)
        records = (advice(sidechain=sidechain)
                   + tool("toolu_00", description=RESTATED, sidechain=sidechain)
                   + result("toolu_00", True, sidechain) + tool(sidechain=sidechain))
        payload = post(module, records)
        if sidechain:
            write(agent_path(module), records)
            payload["agent_id"] = AGENT
        problem = verdict(module, payload, True, "held: " + CALL)
        if problem:
            return "sidechain %s: %s" % (sidechain, problem)
    return None


def case_a_call_that_worked_or_still_runs_is_credited(module):
    for after in ([], result("toolu_00", False), result("toolu_other", True)):
        records = advice() + tool("toolu_00", description=RESTATED) + after + tool()
        problem = verdict(module, post(module, records), False, CALL + " restated")
        if problem:
            return problem
    records = (advice() + tool("toolu_00", description=RESTATED) + result("toolu_00", True)
               + tool("toolu_01", description=RESTATED) + tool())
    return verdict(module, post(module, records), False, CALL + " restated")


def case_a_description_before_the_advice_still_holds(module):
    records = tool("toolu_00", description=RESTATED) + advice() + tool()
    return verdict(module, post(module, records), True, "held: " + CALL)


def case_a_text_line_before_a_tool_call_holds(module):
    records = advice() + said("Done.\n\nAdvisor said: test first.\n\nNext.") + tool()
    return verdict(module, post(module, records), True, "held: " + CALL)


def case_a_text_line_before_a_tool_call_leaves_a_description_credited(module):
    records = (advice() + tool("toolu_00", description=RESTATED)
               + said("Advisor said: test first.", message="msg_02") + tool(message="msg_02"))
    return verdict(module, post(module, records), False, CALL + " restated")


def case_a_text_line_that_ended_a_turn_is_credited(module):
    records = (advice() + said("Done.\n\nAdvisor said: test first.") + [USER_LINE]
               + tool(message="msg_02"))
    return verdict(module, post(module, records), False, CALL + " restated")


def case_a_line_that_ended_a_turn_outlasts_a_repeat_before_a_tool_call(module):
    records = (advice() + said(RESTATED) + [USER_LINE] + said(RESTATED, message="msg_02")
               + tool("toolu_00", message="msg_02") + tool(message="msg_03"))
    return verdict(module, post(module, records), False, CALL + " restated")


def case_a_description_is_shown_word_for_word(module):
    long = ("Advisor said: keep the user's \"quotes\", a `tick`, $HOME and \u00e9.\n\n- then git.\n" + "x" * 1000)[:1000]
    for text in (long, "Implementer's advisor said: test first.", "Designer's advisor said: test first."):
        status, printed = shown(module, text)
        if status != 0 or not printed or json.loads(printed) != {"systemMessage": text}:
            return "%r: returned %r and printed %r" % (text[:40], status, printed[:200])
    return None if "PostToolUse main shown: 1000 characters" in read(module.LOG) else (
        "the notice is not logged: %r" % read(module.LOG))


def case_a_relay_is_shown_and_still_judged(module):
    relay = "Implementer's advisor said: test first."
    records = advice() + tool(description=relay)
    status, printed = shown(module, relay, records=records)
    if status != 0 or json.loads(printed) != {"systemMessage": relay, "decision": "block",
                                              "reason": module.REASON}:
        return "returned %r and printed %r" % (status, printed)
    status, printed = shown(module, relay, records=records)
    if status != 0 or json.loads(printed) != {"systemMessage": relay}:
        return "after the hold: returned %r and printed %r" % (status, printed)
    return None


def case_a_restatement_is_shown_and_credited(module):
    status, printed = shown(module, RESTATED, records=advice() + tool(description=RESTATED))
    if status != 0 or json.loads(printed) != {"systemMessage": RESTATED}:
        return "returned %r and printed %r" % (status, printed)
    return no_marker(module)


def case_a_subagent_that_relays_is_still_held(module):
    relay = "Implementer's advisor said: test first."
    write(agent_path(module), advice(sidechain=True) + tool(description=relay, sidechain=True))
    status, printed = shown(module, relay, agent_id=AGENT)
    if status != 0 or not printed or json.loads(printed) != {"decision": "block", "reason": module.REASON}:
        return "returned %r and printed %r" % (status, printed)
    return None


def case_a_subagent_description_is_kept_and_not_printed(module):
    status, printed = shown(module, RESTATED, agent_id=AGENT)
    if status != 0 or printed:
        return "returned %r and printed %r" % (status, printed)
    return None if "%s kept: " % AGENT in read(module.LOG) else "not logged: %r" % read(module.LOG)


def case_an_ordinary_description_prints_nothing(module):
    for name, text in (("Bash", "Run the tests"), ("Bash", "Check that the advisor said yes"),
                       ("Bash", None), ("Bash", 7), ("Agent", RESTATED)):
        status, printed = shown(module, text, name)
        if status != 0 or printed:
            return "%s %r: returned %r and printed %r" % (name, text, status, printed)
    status, printed = shown(module, "Check what the advisor said: run it", command="npm test")
    return "another command printed %r" % printed if status != 0 or printed else None


def case_the_final_message_is_credited_without_waiting(module):
    module.STOP_WAIT = 5.0
    payload = stop(module, advice(), "Advisor said: test first.")
    return timed(0, 1.0, lambda: verdict(module, payload, False, CALL + " restated"))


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
    records = advice() + tool("toolu_00", description=RESTATED) + advice(call=LATER) + tool()
    return verdict(module, post(module, records), True, "held: " + LATER)


def case_a_barrier_that_never_lands_never_holds(module):
    payload = post(module, advice(), "toolu_absent")
    problem = timed(WAIT, WAIT + 1.0, lambda: verdict(module, payload, False, "not on disk"))
    return problem or no_marker(module)


def case_a_payload_without_a_tool_use_id_never_holds(module):
    payload = post(module, advice() + tool())
    del payload["tool_use_id"]
    return verdict(module, payload, False, "no tool_use_id") or no_marker(module)


def case_a_late_barrier_is_waited_for(module):
    module.BARRIER_WAIT = 5.0
    payload = post(module, advice())
    return landing(payload["transcript_path"], tool(),
                   lambda: verdict(module, payload, True, "held: " + CALL))


def case_a_call_written_with_its_barrier_holds(module):
    module.BARRIER_WAIT = 5.0
    payload = post(module, said("Hello."))
    return landing(payload["transcript_path"], advice() + tool(),
                   lambda: verdict(module, payload, True, "held: " + CALL))


def case_an_unrestated_stop_holds(module):
    return verdict(module, stop(module, advice() + said("Done."), "Done."), True, "held: " + CALL)


def case_a_restatement_landing_after_stop_starts_is_credited(module):
    module.STOP_WAIT = 5.0
    payload = stop(module, advice(), "Done.")
    return landing(payload["transcript_path"], said("Advisor said: test first.") + said("Done."),
                   lambda: verdict(module, payload, False, CALL + " restated"))


def case_a_final_message_that_never_lands_ends_the_wait(module):
    payload = stop(module, advice(), "Done.")
    return timed(WAIT, WAIT + 1.0, lambda: verdict(module, payload, True, "held: " + CALL))


def case_a_subagent_transcript_is_derived(module):
    write(agent_path(module), advice(sidechain=True) + tool(sidechain=True))
    payload = dict(post(module, []), agent_id=AGENT)
    return verdict(module, payload, True, "derived subagent path")


def case_an_agent_transcript_path_is_used_as_given(module):
    path = write(agent_path(module), advice(sidechain=True) + tool(sidechain=True))
    payload = {"hook_event_name": "PostToolUse", "session_id": SESSION,
               "transcript_path": path, "agent_id": AGENT, "tool_use_id": TOOL}
    return verdict(module, payload, True, "(transcript_path)")


def case_thinking_before_the_tool_call_holds(module):
    for index, notes in enumerate((thought(), thought() + thought("Advice folded in; running the tests next."))):
        module.MARKERS = os.path.join(module.scratch, "markers-%d" % index)
        problem = verdict(module, post(module, advice() + notes + tool()), True, "held: " + CALL)
        if problem:
            return "%d blocks: %s" % (index + 1, problem)
    return None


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


def case_a_claim_drops_only_markers_past_the_ttl(module):
    os.makedirs(module.MARKERS)
    now = time.time()
    for name, age in (("srvtoolu_old", module.MARKER_TTL + 60), ("srvtoolu_recent", module.MARKER_TTL - 60)):
        path = os.path.join(module.MARKERS, name)
        open(path, "w").close()
        os.utime(path, (now - age, now - age))
    problem = verdict(module, post(module, advice() + tool()), True, "held: " + CALL)
    left = sorted(os.listdir(module.MARKERS))
    return problem or (None if left == sorted([CALL, "srvtoolu_recent"]) else "markers left: %s" % left)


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


def case_notify_holds_at_stop_and_sends_nothing(module):
    payload = dict(stop(module, advice() + said("Done."), "Done."), cwd=module.scratch)
    done, sent, notify_log, restate_log = run_notify(module, payload)
    try:
        decision = json.loads(done.stdout)
    except ValueError:
        return "exited %d, printed %r, stderr %r" % (done.returncode, done.stdout, done.stderr)
    if done.returncode != 0 or decision != {"decision": "block", "reason": module.REASON}:
        return "exited %d, printed %r" % (done.returncode, decision)
    if sent:
        return "handle() ran beside the hold: %r" % notify_log
    return None if "Stop main held: " + CALL in restate_log else "the hold is not logged: %r" % restate_log


def case_notify_sends_when_the_advice_was_restated(module):
    final = "Advisor said: test first."
    payload = dict(stop(module, advice() + said(final), final), cwd=module.scratch)
    done, sent, notify_log, restate_log = run_notify(module, payload)
    if done.returncode != 0 or done.stdout.strip():
        return "exited %d, printed %r, stderr %r" % (done.returncode, done.stdout, done.stderr)
    if not sent:
        return "handle() never ran: %r" % notify_log
    return None if CALL + " restated" in restate_log else "the outcome is not logged: %r" % restate_log


def case_notify_without_the_hook_behaves_as_before(module):
    payload = dict(stop(module, advice() + said("Done."), "Done."), cwd=module.scratch)
    done, sent, notify_log, _ = run_notify(module, payload, with_hook=False)
    if done.returncode != 0 or done.stdout.strip():
        return "exited %d, printed %r, stderr %r" % (done.returncode, done.stdout, done.stderr)
    if not sent:
        return "handle() never ran: %r" % notify_log
    return None if "advisor restatement not judged" in notify_log else "the miss is not logged: %r" % notify_log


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
        if set(re.findall(r"re\.(\w+)", pattern.group(2))) != {"ASCII"}:
            problems.append("  %s: flags %s, expected re.ASCII" % (profile, pattern.group(2)))
    if flags != "g":
        problems.append("  agent-watch flags %r, expected g" % flags)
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
        for event, expected in (("PostToolUse", 1), ("Stop", 0)):
            entries = [entry for entry in hooks.get(event) or []
                       if any(str(hook.get("command", "")).endswith("/advisor-restate.py")
                              for hook in entry.get("hooks") or [])]
            if len(entries) != expected:
                problems.append("  %s: %s registers the hook %d times, expected %d"
                                % (profile, event, len(entries), expected))
            elif entries and entries[0].get("matcher") not in (None, "", "*"):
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
    report("registered on PostToolUse and not on Stop in %s; no settings.json in %s"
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
