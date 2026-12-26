#!/usr/bin/env python3
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import time
from importlib.machinery import SourceFileLoader

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

PROFILES = discover("hooks", "scripts", "skills")

SESSION = "11111111-2222-3333-4444-555555555555"
CHECKLIST = "https://artifacts.example.dev/checklist1"
PLAN = "https://artifacts.example.dev/plan1"
FIX_SKILLS = ("fix-linear", "fix-freeform")
FIRST_PING = "### Arm the phone at Step 0"
PASSES_THRESHOLD = "Pass the resolved `--ping` value to the `ping` skill as `--info` or `--warn`"
OLD_SKIP = "Skip it when the session is already armed"
CALLERS_PASS_THRESHOLD = (
    ("autopilot", "setup.md", "## Step 0d:",
     "Pass the run's `--ping` value as `--info` or `--warn`"),
    ("autopilot", "amend.md", "# autopilot: a flag arriving late",
     "Send one `progress` ping now with `--info` or `--warn`"),
    ("ping", "SKILL.md", "### The threshold",
     "`--info` or `--warn` in `$ARGUMENTS` sets it: pass `--threshold info` or"
     " `--threshold warn` in Step 3."),
    ("ping", "SKILL.md", "## Step 3:",
     "Add `--threshold info` or `--threshold warn` when `$ARGUMENTS` carried"
     " `--info` or `--warn`"),
    ("unpause", "SKILL.md", "## Step 9:",
     "pass the recorded `--ping` value as `--info` or `--warn`"),
)
CLOSING = {"done": "🏁", "ready": "👀"}
SENT_AT_WARN = dict(CLOSING, paused="⏸️")
OFF_ROW = "| `--ping info\\|warn\\|off` | `fix_ping` |"
CALLERS_HONOUR_OFF = (
    ("fix-linear", "start.md", "## Step 0:", "notify.py --silence"),
    ("fix-freeform", "start.md", "## Step 0:", "notify.py --silence"),
    ("fix-linear", "start.md", FIRST_PING, "Under `--ping off`, send no ping"),
    ("fix-freeform", "start.md", FIRST_PING, "Under `--ping off`, send no ping"),
    ("autopilot", "setup.md", "## Step 0d:", "Under `--ping off`, send nothing and arm nothing"),
    ("autopilot", "amend.md", "# autopilot: a flag arriving late", "| `--ping off` |"),
    ("ping", "SKILL.md", "## When Another Skill Calls You",
     "A run at `--ping off` calls this skill not at all"),
    ("unpause", "SKILL.md", "## Step 1:", "notify.py --silence"),
    ("unpause", "SKILL.md", "## Step 9:", "never pass `off` to the `ping` skill"),
)
CALLERS_SEND_PAUSED = (
    ("pause", "SKILL.md", "## Step 5:", "Level `paused` when the return is armed"),
    ("ping", "SKILL.md", "## Step 1:", "| `paused`, `pause`, `parked` | `paused` |"),
)
CLOSE_OUT = "**On `--autopilot false`, send the run's closing ping first**"
CALLERS_SEND_CLOSING = (
    ("autopilot", "close.md", "## Step 11:",
     "`ready` for a change request held unmerged under `--merge false`, otherwise `done`"),
    ("autopilot", "close.md", "## Step 11:",
     "**`done` and `ready` send at either threshold**"),
    ("fix-freeform", "SKILL.md", "## Step 6: Close Out the Run", CLOSE_OUT),
    ("fix-linear", "SKILL.md", "## Step 7: Close Out the Run", CLOSE_OUT),
    ("ping", "SKILL.md", "## Step 1:", "| `done`, `finished`, `complete` | `done` |"),
    ("ping", "SKILL.md", "## Step 1:", "| `ready`, `held`, `yield` | `ready` |"),
)
DROPPED_CLOSING = (
    ("autopilot", "closing ping not sent at warn"),
    ("ping", "never reports the finish"),
    ("pause", "pause ping is not sent"),
)

RULES = """check-ping-threshold.py - the ping threshold, over every profile copy.

  a session's threshold, info or warn, is stored beside armed_at. info sends
  every event; warn sends only question, permission and failure, and drops
  stop, idle and progress with a skip line naming the threshold. it applies
  only to an armed session: the unarmed blocking path is unchanged, and an
  absent threshold means info, so a session armed before the threshold existed
  keeps every event. away mode skips the arming check and never the threshold.
  a Stop that leaves a published plan unasked is a question in all but its
  event name, so warn never drops it.

  notify.py --ping obeys it too. a stop or progress ping at warn prints
  'not sent', exits 0 and writes nothing, because a caller reads a non-zero
  exit as a failed send. two pings always send: the one that arms the session,
  and one that passes --threshold. both carry every tracked run checklist url
  the body lacks. that is the hard requirement: a fix run sends its first ping
  with the run's threshold, so its checklist link reaches the phone even in a
  session armed by an earlier run. an arming ping with no --threshold stores
  warn; a later ping with none keeps what the session holds, so a session
  armed with no threshold keeps none. that default is decided against the
  state as it is written, not the state read before the send: a session
  disarmed during the send is armed again at warn. --disarm and --disarm all
  clear the threshold with armed_at, and a ping with no session id always
  sends.

  a run's closing ping names done or ready. neither is in INFO_KINDS, so both
  send at either threshold, and a closing ping keeps the stored threshold.
  --level takes only a name in LEVELS: anything else, the ping skill's words
  yield and blocked included, exits 2 and sends nothing, so an unknown level
  cannot pass warn. every level has a glyph in the profile's notify-send.sh,
  done 🏁, ready 👀 and paused ⏸️.

  a quota pause that arms its own return names paused. it is not in
  INFO_KINDS either, so it reaches the phone at warn; it used to go out as
  progress and warn dropped it. the pause skill's Step 5 and the ping
  skill's level table pin it, and the old 'pause ping is not sent' text is
  gone.

  a fix run at --ping off (or false) runs notify.py --silence, which stores
  threshold off and drops armed_at, keeping every other key; with no id it
  takes the session from the environment, and with neither it exits 2; a
  state write that fails exits 1. an off session drops every
  handle() event - a question, a permission prompt, a failure, a Stop that
  leaves a published plan unasked and the advisor alert included, away mode
  or not - and every --ping without --threshold prints 'not sent', exits 0
  and writes nothing. a --threshold ping sends, arms and stores its
  threshold. --disarm and --disarm all clear an off session as well as an
  armed one, so /ping off turns it back to the default; armed_sessions(),
  which away status counts as opted in, still lists only armed sessions.
  the prose half: both fix skills' flag row reads info|warn|off and Step 0
  names notify.py --silence, their first-ping section, autopilot Step 0d,
  amend.md, the ping skill's caller section, unpause Step 1, which silences
  a resumed session before it can ask, and unpause Step 9 each pin their off
  sentence.

  the end-to-end case runs the real scripts under a scratch HOME with a stub
  sender: run-checklist.py record writes the checklist marker, and the first
  notify.py --ping must carry its url. a done and a paused ping at warn still
  send, and
  after notify.py --silence a question ping does not. the
  stub stands in for the transport only; every byte of state is the scripts'
  own.

  the prose half: both fix skills pass the resolved --ping value on their
  first ping and no longer skip it in an armed session, and autopilot no
  longer skips its Step 0d ping as already armed. reconcile ticks arm done
  from any armed_at, even one older than the run, so this text is the only
  thing holding each run to its own first ping. every other caller is pinned
  by its own sentence, each inside its own section: autopilot Step 0d and
  amend.md's --ping row pass --info or --warn, the ping skill maps them to
  --threshold in its threshold section and again in Step 3, and unpause
  Step 9 passes the recorded --ping value. skill-env.sh's fix_ping default is
  warn. the closing ping is pinned the same way: autopilot Step 11 picks ready
  for a held change request and says both levels send at either threshold,
  both fix skills' close-out sends done under --autopilot false, the ping
  skill's level table maps done and ready, and the old text saying the closing
  ping is not sent at warn is gone.

  the profile list is DERIVED: every real directory under profiles/ shipping
  its own .claude/hooks, .claude/scripts and .claude/skills, the three
  capabilities this file drives. zero discovered profiles is an error, and the
  count and names go in the passing line.
"""


def load(profile, directory):
    path = os.path.join(REPO, "profiles", profile, ".claude", "hooks", "notify.py")
    spec = importlib.util.spec_from_file_location("threshold_" + profile, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    sessions = os.path.join(directory, profile)
    os.makedirs(sessions, exist_ok=True)
    module.SESSIONS = sessions
    module.session_path =lambda sid: os.path.join(sessions, (sid or "none") + ".json")
    module.load_config = lambda: (dict(module.DEFAULTS), None)
    module.in_quiet_hours = lambda config: False
    module.away_until = lambda: (None, False)
    module.repo_label = lambda cwd, host_label="": "Demeter"
    module.branch_label = lambda cwd: "dylan/ping-threshold"
    module.session_title = lambda *a, **k: "Add a ping threshold"
    module.change_request_for = lambda *a, **k: None
    module.transcript_for = lambda sid: None
    module.session_from_env = lambda: SESSION
    module.turn_seconds = lambda path: 5.0
    module.shorten = lambda raw, kind, config: (raw, "already short")
    module.log = lambda message: None
    module.restate_gate = lambda payload: None
    module.sent = []
    module.send = lambda envelope: (module.sent.append(envelope), ("900", None))[1]
    return module


def plant(module, **fields):
    with open(module.session_path(SESSION), "w", encoding="utf-8") as handle:
        json.dump(fields, handle)


def state_of(module):
    path = module.session_path(SESSION)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def tracked(url=CHECKLIST):
    return {"page1": {"url": url, "branch": "dylan/ping-threshold"}}


def armed(threshold=None, **fields):
    state = dict(armed_at=time.time() - 600, **fields)
    if threshold:
        state["threshold"] = threshold
    return state


def stop():
    return {"hook_event_name": "Stop", "session_id": SESSION, "cwd": REPO,
            "transcript_path": None, "last_assistant_message": "Finished the change."}


def notification(kind):
    return {"hook_event_name": "Notification", "notification_type": kind,
            "session_id": SESSION, "cwd": REPO, "transcript_path": None,
            "message": "Claude needs you"}


def question():
    return {"hook_event_name": "PreToolUse", "tool_name": "AskUserQuestion",
            "session_id": SESSION, "cwd": REPO, "transcript_path": None,
            "tool_input": {"questions": [{"question": "Which one?",
                                          "options": [{"label": "A"}, {"label": "B"}]}]}}


def failure():
    return {"hook_event_name": "StopFailure", "session_id": SESSION, "cwd": REPO,
            "transcript_path": None, "error": "rate_limit"}


def ping(module, *args):
    saved = sys.stdout
    sys.stdout = io.StringIO()
    try:
        code = module.cmd_ping(list(args))
        return code, sys.stdout.getvalue()
    finally:
        sys.stdout = saved


def bodies(module):
    return [envelope.get("body") or "" for envelope in module.sent]


def case_warn_drops_stop_idle_and_agent_completed(profile, module):
    for payload in (stop(), notification("idle_prompt"), notification("agent_completed")):
        plant(module, **armed("warn"))
        result = module.handle(payload)
        if not result.startswith("skip:") or "below the warn threshold" not in result:
            return "%s at warn was not dropped: %s" % (payload.get("notification_type")
                                                       or payload["hook_event_name"], result)
    if module.sent:
        return "a dropped event still reached the sender"
    return None


def case_away_mode_does_not_override_warn(profile, module):
    module.away_until = lambda: (None, True)
    plant(module, **armed("warn"))
    result = module.handle(stop())
    if "below the warn threshold" not in result:
        return "an armed Stop at warn was sent in away mode: %s" % result
    plant(module, threshold="warn")
    result = module.handle(stop())
    if not result.startswith("sent"):
        return "an unarmed Stop in away mode was not sent: %s" % result
    return None


def case_warn_sends_question_permission_and_failure(profile, module):
    for payload in (question(), notification("permission_prompt"), failure()):
        plant(module, **armed("warn"))
        result = module.handle(payload)
        if not result.startswith("sent"):
            return "%s at warn was not sent: %s" % (payload["hook_event_name"], result)
    return None


def case_warn_keeps_a_stranded_plan_gate(profile, module):
    plant(module, **armed("warn", gate_pending={"url": PLAN, "at": time.time()}))
    result = module.handle(stop())
    if not result.startswith("sent") or "stranded plan gate" not in result:
        return "a Stop leaving a published plan unasked was dropped at warn: %s" % result
    return None


def case_info_and_no_threshold_send_stop(profile, module):
    for threshold in ("info", None):
        plant(module, **armed(threshold))
        result = module.handle(stop())
        if not result.startswith("sent"):
            return "an armed Stop with threshold %r was not sent: %s" % (threshold, result)
    return None


def case_the_unarmed_paths_are_unchanged(profile, module):
    plant(module, threshold="warn")
    result = module.handle(stop())
    if "session not armed" not in result:
        return "an unarmed Stop was not skipped as unarmed: %s" % result
    plant(module, threshold="warn")
    result = module.handle(question())
    if not result.startswith("sent") or "unarmed: blocking gate" not in result:
        return "an unarmed question no longer notifies: %s" % result
    return None


def case_the_arming_ping_sends_with_the_link_and_stores_warn(profile, module):
    plant(module, checklist_pending=tracked())
    code, out = ping(module, "--level", "progress", "--title", "Starting",
                     "--body", "Starting the run.")
    if code != 0 or not module.sent:
        return "the arming ping was not sent: exit %r %r" % (code, out)
    if CHECKLIST not in bodies(module)[0]:
        return "the arming ping carried no checklist url: %r" % bodies(module)[0]
    state = state_of(module)
    if not isinstance(state.get("armed_at"), (int, float)) or state.get("threshold") != "warn":
        return "the arming ping did not arm at warn: %r" % state
    return None


def case_warn_does_not_send_a_progress_or_stop_ping(profile, module):
    for level in ("progress", "stop"):
        before = armed("warn", checklist_pending=tracked())
        plant(module, **before)
        code, out = ping(module, "--level", level, "--title", "Update", "--body", "Half done.")
        if code != 0:
            return "a %s ping below the threshold exited %r" % (level, code)
        if "not sent" not in out:
            return "a %s ping below the threshold did not say 'not sent': %r" % (level, out)
        if module.sent:
            return "a %s ping below the threshold reached the sender" % level
        if state_of(module) != before:
            return "a %s ping below the threshold wrote the session state" % level
    return None


def case_warn_sends_a_question_permission_or_failure_ping(profile, module):
    for level in ("question", "permission", "failure"):
        plant(module, **armed("warn"))
        code, out = ping(module, "--level", level, "--title", "Need you", "--body", "Pick one.")
        if code != 0 or "not sent" in out:
            return "a %s ping at warn was not sent: exit %r %r" % (level, code, out)
    if len(module.sent) != 3:
        return "expected three sends, got %d" % len(module.sent)
    return None


def case_a_closing_or_paused_ping_sends_at_every_threshold(profile, module):
    for threshold in ("warn", "info", None):
        for level in SENT_AT_WARN:
            plant(module, **armed(threshold))
            code, out = ping(module, "--level", level, "--title", "Finished",
                             "--body", "Merged the change.")
            if code != 0 or "not sent" in out:
                return "a %s ping at threshold %r was not sent: exit %r %r" % (
                    level, threshold, code, out)
            if state_of(module).get("threshold") != threshold:
                return "a %s ping changed threshold %r to %r" % (
                    level, threshold, state_of(module).get("threshold"))
    if len(module.sent) != 3 * len(SENT_AT_WARN):
        return "expected %d sends, got %d" % (3 * len(SENT_AT_WARN), len(module.sent))
    return None


def case_an_unknown_level_exits_two(profile, module):
    for level in ("finished", "yield", "blocked", ""):
        before = armed("warn")
        plant(module, **before)
        saved = sys.stderr
        sys.stderr = io.StringIO()
        try:
            code, _ = ping(module, "--level", level, "--title", "Update", "--body", "Half done.")
            usage = sys.stderr.getvalue()
        finally:
            sys.stderr = saved
        if code != 2 or module.sent:
            return "--level %r exited %r and sent %d" % (level, code, len(module.sent))
        if "done, ready" not in usage:
            return "--level %r printed no level list: %r" % (level, usage)
        if state_of(module) != before:
            return "--level %r wrote the session state" % level
    return None


def case_every_level_has_a_glyph_in_the_sender(profile, module):
    path = os.path.join(REPO, "profiles", profile, ".claude", "scripts", "notify-send.sh")
    loader = SourceFileLoader("sender_" + profile, path)
    spec = importlib.util.spec_from_loader(loader.name, loader)
    sender = importlib.util.module_from_spec(spec)
    loader.exec_module(sender)
    if set(sender.GLYPHS) != set(module.LEVELS):
        return "notify-send.sh glyphs %s do not match LEVELS %s" % (
            sorted(sender.GLYPHS), sorted(module.LEVELS))
    for level, glyph in SENT_AT_WARN.items():
        if sender.GLYPHS.get(level) != glyph:
            return "notify-send.sh shows %r for %s, not %s" % (
                sender.GLYPHS.get(level), level, glyph)
    return None


def case_a_threshold_ping_in_an_armed_session_sends_with_the_link(profile, module):
    for value in ("info", "warn"):
        module.sent = []
        plant(module, **armed("warn", checklist_pending=tracked()))
        code, out = ping(module, "--level", "progress", "--title", "Next run",
                         "--body", "Starting the next run.", "--threshold", value)
        if code != 0 or not module.sent:
            return "a --threshold %s ping in an armed session was not sent: %r" % (value, out)
        if CHECKLIST not in bodies(module)[0]:
            return "a --threshold %s ping carried no checklist url: %r" % (
                value, bodies(module)[0])
        if state_of(module).get("threshold") != value:
            return "--threshold %s was not stored: %r" % (value, state_of(module))
    return None


def case_a_bare_ping_keeps_an_armed_sessions_threshold(profile, module):
    plant(module, **armed("info"))
    code, _ = ping(module, "--level", "progress", "--title", "Update", "--body", "Half done.")
    if code != 0 or not module.sent:
        return "a progress ping at info was not sent"
    if state_of(module).get("threshold") != "info":
        return "a bare ping reset the session to %r" % state_of(module).get("threshold")
    return None


def case_a_bare_ping_leaves_a_legacy_session_without_a_threshold(profile, module):
    before = armed()
    plant(module, **before)
    code, _ = ping(module, "--level", "progress", "--title", "Update", "--body", "Half done.")
    state = state_of(module)
    if code != 0 or not module.sent:
        return "a progress ping in a session armed with no threshold was not sent"
    if state.get("armed_at") == before["armed_at"]:
        return "a bare ping in a session armed with no threshold wrote nothing"
    if "threshold" in state:
        return "a bare ping gave a session armed with no threshold %r" % state["threshold"]
    return None


def case_a_session_disarmed_during_the_send_is_armed_at_warn(profile, module):
    plant(module, **armed())

    def send(envelope):
        module.sent.append(envelope)
        module.cmd_disarm([SESSION])
        return "900", None

    module.send = send
    code, _ = ping(module, "--level", "progress", "--title", "Update", "--body", "Half done.")
    state = state_of(module)
    if code != 0 or not module.sent:
        return "a ping in a session disarmed during the send was not sent"
    if not isinstance(state.get("armed_at"), (int, float)):
        return "a ping in a session disarmed during the send did not arm it: %r" % state
    if state.get("threshold") != "warn":
        return "a session disarmed during the send ended at %r, not warn" % (
            state.get("threshold"),)
    return None


def case_a_bad_threshold_exits_two(profile, module):
    plant(module, **armed("info"))
    saved = sys.stderr
    sys.stderr = io.StringIO()
    try:
        code, _ = ping(module, "--level", "progress", "--title", "Update",
                       "--body", "Half done.", "--threshold", "debug")
    finally:
        sys.stderr = saved
    if code != 2 or module.sent:
        return "--threshold debug exited %r and sent %d" % (code, len(module.sent))
    return None


def case_a_ping_with_no_session_always_sends(profile, module):
    module.session_from_env = lambda: ""
    saved = sys.stderr
    sys.stderr = io.StringIO()
    try:
        code, out = ping(module, "--level", "progress", "--title", "Install",
                         "--body", "The installer failed.")
    finally:
        sys.stderr = saved
    if code != 0 or not module.sent:
        return "a ping with no session id was not sent: %r" % out
    if os.path.exists(module.session_path("")):
        return "a ping with no session id wrote session state"
    return None


def case_disarm_clears_the_threshold(profile, module):
    plant(module, **armed("warn"))
    saved = sys.stdout
    sys.stdout = io.StringIO()
    try:
        module.cmd_disarm([SESSION])
    finally:
        sys.stdout = saved
    state = state_of(module)
    if "armed_at" in state or "threshold" in state:
        return "--disarm left %r" % state
    return None


def case_disarm_all_clears_the_threshold(profile, module):
    plant(module, **armed("warn"))
    cleared = module.disarm_sessions()
    state = state_of(module)
    if cleared != 1:
        return "--disarm all cleared %d sessions, not the one planted" % cleared
    if "armed_at" in state or "threshold" in state:
        return "--disarm all left %r" % state
    return None


def case_record_sent_never_carries_the_threshold(profile, module):
    if "threshold" in module.STATE_CARRIED:
        return "threshold is in STATE_CARRIED, so a stale read can undo a /ping --info"
    return None


def silenced(module):
    saved = sys.stdout
    sys.stdout = io.StringIO()
    try:
        return module.cmd_silence([SESSION])
    finally:
        sys.stdout = saved


def case_silence_stores_off_and_drops_armed_at(profile, module):
    plant(module, **armed("warn", thread="t1"))
    code = silenced(module)
    state = state_of(module)
    if code != 0:
        return "--silence exited %r" % code
    if state.get("threshold") != "off" or "armed_at" in state:
        return "--silence left %r" % state
    if state.get("thread") != "t1":
        return "--silence dropped a key it does not own: %r" % state
    return None


def case_silence_takes_the_session_from_the_environment(profile, module):
    saved = sys.stdout
    sys.stdout = io.StringIO()
    try:
        code = module.cmd_silence([])
    finally:
        sys.stdout = saved
    if code != 0 or state_of(module).get("threshold") != "off":
        return "--silence with no id did not silence the session from the environment"
    return None


def captured(call, *args):
    saved = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = io.StringIO(), io.StringIO()
    try:
        return call(list(args)), sys.stdout.getvalue(), sys.stderr.getvalue()
    finally:
        sys.stdout, sys.stderr = saved


def isolate(module):
    sessions = tempfile.mkdtemp(dir=module.SESSIONS)
    module.SESSIONS = sessions
    module.session_path = lambda sid: os.path.join(sessions, (sid or "none") + ".json")


def plant_session(module, session, **fields):
    with open(module.session_path(session), "w", encoding="utf-8") as handle:
        json.dump(fields, handle)


def case_silence_with_no_session_exits_two(profile, module):
    isolate(module)
    path = os.path.join(REPO, "profiles", profile, ".claude", "hooks", "notify.py")
    spec = importlib.util.spec_from_file_location("unstubbed_" + profile, path)
    unstubbed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(unstubbed)
    module.session_from_env = unstubbed.session_from_env
    names = ("CLAUDE_CODE_SESSION_ID", "CLAUDE_SESSION_ID")
    saved = dict((name, os.environ.pop(name)) for name in names if name in os.environ)
    try:
        code, _, err = captured(module.cmd_silence)
    finally:
        os.environ.update(saved)
    if code != 2 or "usage" not in err:
        return "--silence with no id and no session in the environment exited %r" % code
    if os.listdir(module.SESSIONS):
        return "--silence with no session wrote %r" % os.listdir(module.SESSIONS)
    return None


def case_silence_exits_one_when_the_write_fails(profile, module):
    blocker = os.path.join(module.SESSIONS, "not-a-directory")
    with open(blocker, "w", encoding="utf-8") as handle:
        handle.write("")
    module.session_path = lambda sid: os.path.join(blocker, sid + ".json")
    code, out, err = captured(module.cmd_silence, SESSION)
    if code != 1 or "could not write" not in err:
        return "--silence with an unwritable state path exited %r: %r" % (code, err)
    if "notifications off" in out:
        return "--silence claimed success after a failed write: %r" % out
    return None


def case_disarm_clears_a_silenced_session(profile, module):
    plant(module, threshold="off", thread="t1")
    code, out, _ = captured(module.cmd_disarm, SESSION)
    state = state_of(module)
    if code != 0 or "disarmed session" not in out:
        return "--disarm on a silenced session printed %r" % out
    if "threshold" in state or state.get("thread") != "t1":
        return "--disarm on a silenced session left %r" % state
    return None


def case_disarm_all_clears_silenced_sessions(profile, module):
    isolate(module)
    plant_session(module, "armed", **armed("warn"))
    plant_session(module, "silenced", threshold="off")
    plant_session(module, "idle", thread="t1")
    cleared = module.disarm_sessions()
    left = [name for name in ("armed", "silenced")
            if {"armed_at", "threshold"} & set(read(module, name))]
    if cleared != 2 or left:
        return "--disarm all cleared %d and left %r armed or silenced" % (cleared, left)
    return None


def read(module, session):
    with open(module.session_path(session), encoding="utf-8") as handle:
        return json.load(handle)


def case_a_silenced_session_is_not_opted_in(profile, module):
    isolate(module)
    plant_session(module, "armed", **armed("warn"))
    plant_session(module, "silenced", threshold="off")
    module.describe_away = lambda: "not away"
    found = module.armed_sessions()
    _, out, _ = captured(module.cmd_away, "status")
    if found != ["armed"] or "sessions opted in: 1" not in out:
        return "a silenced session changed the opted-in count: %r, %r" % (found, out)
    return None


def case_an_off_session_drops_every_event_in_handle(profile, module):
    payloads = (stop(), notification("idle_prompt"), notification("permission_prompt"),
                question(), failure())
    for away in (False, True):
        module.away_until = lambda: (None, away)
        for payload in payloads:
            plant(module, threshold="off",
                  gate_pending={"url": PLAN, "at": time.time()},
                  advisor_off={"text": "the advisor is off"})
            result = module.handle(payload)
            if result != "skip: notifications are off for this session":
                return "%s in an off session%s was not dropped: %s" % (
                    payload["hook_event_name"], " in away mode" if away else "", result)
    if module.sent:
        return "an off session still reached the sender"
    return None


def case_an_off_session_drops_every_unthresholded_ping(profile, module):
    for level in module.LEVELS:
        before = {"threshold": "off", "checklist_pending": tracked()}
        plant(module, **before)
        code, out = ping(module, "--level", level, "--title", "Update", "--body", "Half done.")
        if code != 0 or "not sent" not in out or "notifications are off" not in out:
            return "a %s ping in an off session was not dropped: exit %r %r" % (
                level, code, out)
        if state_of(module) != before:
            return "a %s ping in an off session wrote the session state" % level
    if module.sent:
        return "a ping in an off session reached the sender"
    return None


def case_a_threshold_ping_turns_an_off_session_back_on(profile, module):
    plant(module, threshold="off", checklist_pending=tracked())
    code, out = ping(module, "--level", "progress", "--title", "Next run",
                     "--body", "Starting the next run.", "--threshold", "warn")
    state = state_of(module)
    if code != 0 or len(module.sent) != 1:
        return "a --threshold warn ping in an off session was not sent: %r" % out
    if state.get("threshold") != "warn" or not isinstance(state.get("armed_at"), (int, float)):
        return "a --threshold warn ping left an off session at %r" % state
    return None


def case_every_caller_honours_off_and_sends_paused(profile, module):
    for name in FIX_SKILLS:
        if OFF_ROW not in skill(profile, name):
            return "%s has no %r flag row" % (name, OFF_ROW)
    for name, filename, heading, sentence in CALLERS_HONOUR_OFF + CALLERS_SEND_PAUSED:
        part = section(skill(profile, name, filename), heading)
        if part is None:
            return "%s/%s has no single %r section" % (name, filename, heading)
        if sentence not in part:
            return "%s/%s %r no longer says %r" % (name, filename, heading, sentence)
    return None


def fenced(lines):
    inside, mask = False, []
    for line in lines:
        if line.lstrip().startswith("```"):
            inside = not inside
            mask.append(True)
        else:
            mask.append(inside)
    return mask


def section(text, heading):
    lines = text.splitlines()
    mask = fenced(lines)
    starts = [i for i, line in enumerate(lines) if not mask[i] and line.startswith(heading)]
    if len(starts) != 1:
        return None
    level = len(heading) - len(heading.lstrip("#"))
    end = len(lines)
    for i in range(starts[0] + 1, len(lines)):
        if mask[i]:
            continue
        hashes = len(lines[i]) - len(lines[i].lstrip("#"))
        if 0 < hashes <= level and lines[i][hashes:hashes + 1] == " ":
            end = i
            break
    return "\n".join(lines[starts[0]:end])


def skill(profile, name, filename="SKILL.md"):
    path = os.path.join(REPO, "profiles", profile, ".claude", "skills", name, filename)
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def whole_skill(profile, name):
    folder = os.path.join(REPO, "profiles", profile, ".claude", "skills", name)
    return "\n".join(skill(profile, name, filename) for filename in sorted(os.listdir(folder))
                     if filename.endswith(".md"))


def case_both_fix_skills_pass_the_threshold_on_the_first_ping(profile, module):
    for name in FIX_SKILLS:
        part = section(skill(profile, name, "start.md"), FIRST_PING)
        if part is None:
            return "%s has no single %r section" % (name, FIRST_PING)
        if PASSES_THRESHOLD not in part:
            return "%s's first ping does not pass the run's --ping value" % name
        if OLD_SKIP in part:
            return "%s still skips the first ping in an armed session" % name
        if "`fix_ping`" not in skill(profile, name):
            return "%s has no --ping flag row reading fix_ping" % name
    if OLD_SKIP in whole_skill(profile, "autopilot"):
        return "autopilot still skips its Step 0d ping in an armed session"
    return None


def case_every_other_caller_passes_the_threshold(profile, module):
    for name, filename, heading, sentence in CALLERS_PASS_THRESHOLD:
        part = section(skill(profile, name, filename), heading)
        if part is None:
            return "%s/%s has no single %r section" % (name, filename, heading)
        if sentence not in part:
            return "%s/%s %r no longer says %r" % (name, filename, heading, sentence)
    return None


def case_every_caller_sends_the_closing_ping(profile, module):
    for name, filename, heading, sentence in CALLERS_SEND_CLOSING:
        part = section(skill(profile, name, filename), heading)
        if part is None:
            return "%s/%s has no single %r section" % (name, filename, heading)
        if sentence not in part:
            return "%s/%s %r no longer says %r" % (name, filename, heading, sentence)
    for name, stale in DROPPED_CLOSING:
        if stale in whole_skill(profile, name):
            return "%s still says %r" % (name, stale)
    return None


def case_fix_ping_defaults_to_warn(profile, module):
    script = os.path.join(REPO, "profiles", profile, ".claude", "scripts", "skill-env.sh")
    with tempfile.TemporaryDirectory() as home:
        done = subprocess.run([sys.executable, script, "get", "fix_ping"],
                              env=dict(os.environ, HOME=home),
                              capture_output=True, text=True, timeout=30)
    if done.returncode != 0 or done.stdout.strip() != "warn":
        return "skill-env.sh get fix_ping gave %r (exit %d): %s" % (
            done.stdout.strip(), done.returncode, done.stderr.strip())
    return None


STUB_SENDER = """#!/bin/sh
cat >> "$HOME/sent.jsonl"
printf '\\n' >> "$HOME/sent.jsonl"
printf '{"thread": "t1"}\\n'
"""


def case_end_to_end_the_first_ping_after_record_carries_the_url(profile, module):
    hooks = os.path.join(REPO, "profiles", profile, ".claude", "hooks", "notify.py")
    checklist = os.path.join(REPO, "profiles", profile, ".claude", "scripts",
                             "run-checklist.py")
    with tempfile.TemporaryDirectory() as home:
        claude = os.path.join(home, ".claude")
        os.makedirs(os.path.join(claude, "scripts"))
        sessions = os.path.join(claude, "notify-state", "sessions")
        os.makedirs(sessions)
        sender = os.path.join(claude, "scripts", "notify-send.sh")
        with open(sender, "w", encoding="utf-8") as handle:
            handle.write(STUB_SENDER)
        os.chmod(sender, 0o755)
        with open(os.path.join(claude, "notify.json"), "w", encoding="utf-8") as handle:
            json.dump({"transport": "stub", "stub": {"token": "planted"},
                       "summarize": {"enabled": False}}, handle)
        with open(os.path.join(sessions, SESSION + ".json"), "w", encoding="utf-8") as handle:
            json.dump(armed("info", title="Add a ping threshold"), handle)
        env = dict(os.environ, HOME=home, CLAUDE_CODE_SESSION_ID=SESSION,
                   RUN_CHECKLIST_OPENER="true")
        env.pop("CLAUDE_SESSION_ID", None)

        def run(*argv, stdin=None):
            return subprocess.run(list(argv), env=env, cwd=home, input=stdin,
                                  capture_output=True, text=True, timeout=60)

        template = run(sys.executable, checklist, "template", "--branch", "dylan/ping-threshold")
        if template.returncode != 0:
            return "run-checklist.py template failed: %s" % template.stderr.strip()
        items = os.path.join(home, "items.json")
        with open(items, "w", encoding="utf-8") as handle:
            handle.write(template.stdout)
        recorded = run(sys.executable, checklist, "record", items, CHECKLIST)
        if recorded.returncode != 0:
            return "run-checklist.py record failed: %s" % recorded.stderr.strip()

        first = run(sys.executable, hooks, "--ping", "--level", "progress", "--title",
                    "Starting", "--threshold", "warn", "--body", "-", stdin="Starting the run.")
        later = run(sys.executable, hooks, "--ping", "--level", "progress", "--title",
                    "Update", "--body", "-", stdin="Half done.")
        asked = run(sys.executable, hooks, "--ping", "--level", "question", "--title",
                    "Need you", "--body", "-", stdin="Pick one.")
        closed = run(sys.executable, hooks, "--ping", "--level", "done", "--title",
                     "Finished", "--body", "-", stdin="Merged the change.")
        parked = run(sys.executable, hooks, "--ping", "--level", "paused", "--title",
                     "Paused", "--body", "-", stdin="Paused on quota; back at 14:05.")
        sent_path = os.path.join(home, "sent.jsonl")
        sent = []
        if os.path.exists(sent_path):
            with open(sent_path, encoding="utf-8") as handle:
                sent = [json.loads(line) for line in handle if line.strip()]
        with open(os.path.join(sessions, SESSION + ".json"), encoding="utf-8") as handle:
            state = json.load(handle)
        silence = run(sys.executable, hooks, "--silence")
        muted = run(sys.executable, hooks, "--ping", "--level", "question", "--title",
                    "Need you", "--body", "-", stdin="Pick one.")
        with open(sent_path, encoding="utf-8") as handle:
            after = [line for line in handle if line.strip()]

    if first.returncode != 0:
        return "the first ping failed: %s" % first.stderr.strip()
    if not sent or CHECKLIST not in (sent[0].get("body") or ""):
        return "the first ping after record carried no checklist url: %r" % (
            sent[0].get("body") if sent else None)
    if state.get("threshold") != "warn":
        return "the first ping did not store warn: %r" % state.get("threshold")
    if later.returncode != 0 or "not sent" not in later.stdout:
        return "a later progress ping at warn was sent: exit %d %r" % (
            later.returncode, later.stdout)
    if asked.returncode != 0 or len(sent) < 2 or sent[1].get("level") != "question":
        return "a question ping at warn was not sent: %d sends, %r" % (len(sent), asked.stderr)
    if closed.returncode != 0 or len(sent) < 3 or sent[2].get("level") != "done":
        return "a done ping at warn was not sent: %d sends, %r" % (len(sent), closed.stderr)
    if parked.returncode != 0 or len(sent) != 4 or sent[3].get("level") != "paused":
        return "a paused ping at warn was not sent: %d sends, %r" % (len(sent), parked.stderr)
    if silence.returncode != 0 or "notifications off" not in silence.stdout:
        return "notify.py --silence failed: exit %d %r %r" % (
            silence.returncode, silence.stdout, silence.stderr)
    if muted.returncode != 0 or "not sent" not in muted.stdout or len(after) != len(sent):
        return "a question ping after --silence was sent: exit %d %r" % (
            muted.returncode, muted.stdout)
    return None


CASES = (
    ("warn drops stop, idle and agent_completed in handle()",
     case_warn_drops_stop_idle_and_agent_completed),
    ("away mode does not override an armed session's warn",
     case_away_mode_does_not_override_warn),
    ("warn sends question, permission and failure in handle()",
     case_warn_sends_question_permission_and_failure),
    ("warn never drops a Stop that leaves a published plan unasked",
     case_warn_keeps_a_stranded_plan_gate),
    ("info, and an absent threshold, send stop",
     case_info_and_no_threshold_send_stop),
    ("an unarmed session's paths are unchanged by a threshold",
     case_the_unarmed_paths_are_unchanged),
    ("the arming --ping sends, carries the checklist url and stores warn",
     case_the_arming_ping_sends_with_the_link_and_stores_warn),
    ("a stop or progress --ping at warn prints not sent, exits 0, writes nothing",
     case_warn_does_not_send_a_progress_or_stop_ping),
    ("a question, permission or failure --ping sends at warn",
     case_warn_sends_a_question_permission_or_failure_ping),
    ("a closing done or ready, or a paused, --ping sends at every threshold and keeps it",
     case_a_closing_or_paused_ping_sends_at_every_threshold),
    ("a --level outside LEVELS exits 2, sends nothing and writes nothing",
     case_an_unknown_level_exits_two),
    ("every level has a glyph in notify-send.sh, done, ready and paused included",
     case_every_level_has_a_glyph_in_the_sender),
    ("a --threshold ping in an armed session sends with the checklist url",
     case_a_threshold_ping_in_an_armed_session_sends_with_the_link),
    ("a bare --ping keeps an armed session's threshold",
     case_a_bare_ping_keeps_an_armed_sessions_threshold),
    ("a bare --ping leaves a session armed with no threshold without one",
     case_a_bare_ping_leaves_a_legacy_session_without_a_threshold),
    ("a session disarmed during the send is armed again at warn",
     case_a_session_disarmed_during_the_send_is_armed_at_warn),
    ("a threshold outside info and warn exits 2",
     case_a_bad_threshold_exits_two),
    ("a --ping with no session id always sends and writes nothing",
     case_a_ping_with_no_session_always_sends),
    ("--disarm clears the threshold with armed_at",
     case_disarm_clears_the_threshold),
    ("--disarm all clears the threshold with armed_at",
     case_disarm_all_clears_the_threshold),
    ("threshold stays out of STATE_CARRIED",
     case_record_sent_never_carries_the_threshold),
    ("both fix skills pass the threshold on the first ping, and nothing skips it",
     case_both_fix_skills_pass_the_threshold_on_the_first_ping),
    ("autopilot, amend.md, ping and unpause each pin the sentence that passes it",
     case_every_other_caller_passes_the_threshold),
    ("autopilot Step 11, both fix close-outs and the ping table send the closing ping",
     case_every_caller_sends_the_closing_ping),
    ("--silence stores threshold off, drops armed_at and keeps the rest",
     case_silence_stores_off_and_drops_armed_at),
    ("--silence with no id silences the session from the environment",
     case_silence_takes_the_session_from_the_environment),
    ("--silence with no id and no session in the environment exits 2",
     case_silence_with_no_session_exits_two),
    ("--silence exits 1 when the state write fails",
     case_silence_exits_one_when_the_write_fails),
    ("--disarm clears a silenced session's off threshold",
     case_disarm_clears_a_silenced_session),
    ("--disarm all clears silenced sessions too",
     case_disarm_all_clears_silenced_sessions),
    ("a silenced session is not counted as opted in",
     case_a_silenced_session_is_not_opted_in),
    ("an off session drops every handle() event, plan gate and advisor alert included",
     case_an_off_session_drops_every_event_in_handle),
    ("an off session drops a --ping at every level, exits 0, writes nothing",
     case_an_off_session_drops_every_unthresholded_ping),
    ("a --threshold ping turns an off session back on",
     case_a_threshold_ping_turns_an_off_session_back_on),
    ("the fix skills, autopilot, amend.md, ping and unpause honour --ping off; pause sends paused",
     case_every_caller_honours_off_and_sends_paused),
    ("skill-env.sh's fix_ping default is warn",
     case_fix_ping_defaults_to_warn),
    ("end to end: the first --ping after record carries its url; done and paused send"
     " at warn;"
     " --silence stops a question",
     case_end_to_end_the_first_ping_after_record_carries_the_url),
)


def run(profile, directory):
    failures = []
    for label, case in CASES:
        module = load(profile, directory)
        try:
            problem = case(profile, module)
        except Exception as error:
            problem = "raised %r" % (error,)
        if problem:
            failures.append("  %s\n      %s" % (label, problem))
    return failures


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES)
        print("cases:")
        for label, _ in CASES:
            print("  %s" % label)
        return 0

    print("ping threshold")
    print()
    if not PROFILES:
        print("  fail — %s" % vacuous("hooks", "scripts", "skills"))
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
            for line in broken[profile]:
                print(line)
        else:
            print("  ok   — %s (%d cases)" % (profile, len(CASES)))
    print()
    if broken:
        print("failed")
        return 1
    print("passed (%d checks over %d discovered profile(s): %s)"
          % (len(CASES) * len(PROFILES), len(PROFILES), ", ".join(PROFILES)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
