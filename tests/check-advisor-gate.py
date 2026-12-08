#!/usr/bin/env python3
import importlib.util
import io
import json
import os
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, names, vacuous

PROFILES = discover("hooks")

SESSION = "22222222-3333-4444-5555-666666666666"
INTENDED = "fable"
ENVIRONMENT = ("CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_DISABLE_ADVISOR_TOOL", "NOTIFY_SUMMARIZING")
USER_LINE = {"type": "user", "message": {"role": "user", "content": "Go."}}
REQUIRED = {
    "oauthAccount": {"organizationUuid": "org-1", "organizationName": "Org"},
    "cachedGrowthBookFeatures": {
        "tengu_saffron_lattice": {"enabled": True, "overageConsentRequired": True,
                                  "consentRound": 2}},
}

RULES = """notify.py's advisor gate, over every profile copy that ships its own hooks:

  Claude Code skips an advisor it cannot use without saying so: no consent,
  no usage credits, or an advisor ranked below the main model all end in a
  debug-log line. The Stop hook makes that loud. It reads the newest main-
  thread assistant line of the transcript, and a line with no advisorModel
  while the profile's settings.json names one is an advisor that is off.

  the cause is named:
    drift       ~/.claude/settings.json says something other than the profile
    unattached  the settings agree and the session still has no advisor; the
                remedy reads ~/.claude.json read-only to tell credits that are
                off from consent that is not recorded

  the alert reaches the user three ways, and none of them points at the phone:
    a hold      the first Stop of an interactive session is refused once, with
                a reason that makes the next reply open with the notice
    a message   the notice goes out as the hook's systemMessage
    a push      a pending advisor_off entry is sent through handle() at the
                failure level, unarmed like a blocking question, and is kept
                across a rate limit, quiet hours and a failed send until one
                send succeeds

  an sdk entrypoint (a headless job, a Remote Control session on the Pi) is
  never held, because nothing reads the reply there; it still gets the
  message and the push.

  bounds, because a hold that repeats is a hang and a push that repeats is
  noise: one alert per session (advisor_alerted), no hold while continuing
  from a hook block, no hold or entry when the state cannot be written, and
  one push per cause per machine per 24 hours (notify-state/advisor.json).

  a subagent, a process with the advisor disabled, a session with no reply
  yet, a profile that sets no advisorModel, and a session whose main model is
  the advisor's model (Claude Code attaches none there by design) are skipped
  with a log line.
  sidechain lines and <synthetic> lines are never the newest reply.

  every hooks copy resolves a non-empty intended advisor from the settings.json
  beside its real path, including a profile whose hooks are a symlink.

  the profile list is derived through profile_discovery, never written down."""


def write(path, value):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(value, handle)


def load(profile, scratch):
    path = os.path.join(REPO, "profiles", profile, ".claude", "hooks", "notify.py")
    spec = importlib.util.spec_from_file_location("advisor_" + profile, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    sessions = os.path.join(scratch, "sessions")
    os.makedirs(sessions)
    module.scratch = scratch
    module.session_path = lambda sid: os.path.join(sessions, (sid or "none") + ".json")
    module.ADVISOR_STAMPS = os.path.join(scratch, "advisor.json")
    module.USER_SETTINGS = os.path.join(scratch, "settings.json")
    module.PROFILE_SETTINGS = os.path.join(scratch, "profile-settings.json")
    module.CLAUDE_CONFIG = os.path.join(scratch, ".claude.json")
    write(module.USER_SETTINGS, {"advisorModel": INTENDED})
    write(module.PROFILE_SETTINGS, {"advisorModel": INTENDED})
    module.load_config = lambda: (dict(module.DEFAULTS), None)
    module.in_quiet_hours = lambda config: False
    module.away_until = lambda: (None, False)
    module.repo_label = lambda cwd, host_label="": "Demeter"
    module.branch_label = lambda cwd: "dylan/advisor"
    module.session_title = lambda *a, **k: "Switch the advisor"
    module.change_request_for = lambda *a, **k: None
    module.turn_seconds = lambda path: 5.0
    module.shorten = lambda raw, kind, config: (raw, "already short")
    module.logged = []
    module.log = module.logged.append
    module.sent = []

    def record(envelope):
        module.sent.append(envelope)
        return 900, None

    module.send = record
    module.restate_gate = lambda payload: None
    return module


def reply(advisor=None, entrypoint="claude-vscode", sidechain=False, model="claude-sonnet-5-5"):
    record = {"type": "assistant", "isSidechain": sidechain, "version": "2.1.337",
              "message": {"model": model, "role": "assistant",
                          "content": [{"type": "text", "text": "Done."}]}}
    if entrypoint:
        record["entrypoint"] = entrypoint
    if advisor:
        record["advisorModel"] = advisor
    return record


def stop(module, *records, **extra):
    path = os.path.join(module.scratch, "transcript.jsonl")
    with open(path, "w", encoding="utf-8") as handle:
        for record in (USER_LINE,) + records:
            handle.write(json.dumps(record) + "\n")
    payload = {"hook_event_name": "Stop", "session_id": SESSION, "cwd": REPO,
               "transcript_path": path}
    payload.update(extra)
    return payload


def state_of(module):
    path = module.session_path(SESSION)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def put_state(module, **fields):
    write(module.session_path(SESSION), fields)


def stamps_of(module):
    if not os.path.exists(module.ADVISOR_STAMPS):
        return {}
    with open(module.ADVISOR_STAMPS, encoding="utf-8") as handle:
        return json.load(handle)


def logged(module, text):
    return any(text in line for line in module.logged)


def drive_main(module, payload):
    saved = (sys.stdin, sys.stdout, sys.argv)
    sys.stdin = io.StringIO(json.dumps(payload))
    sys.stdout = io.StringIO()
    sys.argv = ["notify.py"]
    try:
        return module.main(), sys.stdout.getvalue()
    finally:
        sys.stdin, sys.stdout, sys.argv = saved


def case_attached_advisor_is_quiet(module):
    result = module.advisor_gate(stop(module, reply(advisor="claude-fable-5-2")))
    if result != (None, None):
        return "an attached advisor produced %r" % (result,)
    if not logged(module, "advisor ok: claude-fable-5-2"):
        return "the attached advisor was not logged: %r" % module.logged
    if state_of(module):
        return "an attached advisor wrote session state: %r" % state_of(module)
    return None


def case_the_advisor_as_main_model_is_quiet(module):
    result = module.advisor_gate(stop(module, reply(model="claude-fable-5-2")))
    if result != (None, None):
        return "a session whose main model is the advisor alerted: %r" % (result,)
    if not logged(module, "is the advisor"):
        return "the skip was not logged: %r" % module.logged
    return None


def case_unattached_holds_an_interactive_session(module):
    hold, notice = module.advisor_gate(stop(module, reply()))
    if not notice or not notice.startswith("ADVISOR OFF on "):
        return "the notice does not open with ADVISOR OFF on <host>: %r" % notice
    if not hold or notice not in hold:
        return "an interactive session was not held with the notice: %r" % hold
    state = state_of(module)
    entry = state.get("advisor_off") or {}
    if not state.get("advisor_alerted"):
        return "the session latch was not written"
    if entry.get("cause") != "unattached" or entry.get("text") != notice:
        return "the pending push entry is wrong: %r" % entry
    return None


def case_cli_is_held(module):
    hold, _ = module.advisor_gate(stop(module, reply(entrypoint="cli")))
    if not hold:
        return "a terminal session was not held"
    return None


def case_sdk_is_not_held(module):
    hold, notice = module.advisor_gate(stop(module, reply(entrypoint="sdk-cli")))
    if hold:
        return "an sdk session was held, and nothing reads its reply"
    if not notice or "advisor_off" not in state_of(module):
        return "an sdk session lost the message or the push"
    return None


def case_entrypoint_falls_back_to_the_environment(module):
    os.environ["CLAUDE_CODE_ENTRYPOINT"] = "sdk-ts"
    hold, notice = module.advisor_gate(stop(module, reply(entrypoint=None)))
    if hold or not notice:
        return "a record with no entrypoint ignored CLAUDE_CODE_ENTRYPOINT: %r" % hold
    return None


def case_once_per_session(module):
    payload = stop(module, reply())
    module.advisor_gate(payload)
    again = module.advisor_gate(payload)
    if again != (None, None):
        return "the second Stop of one session alerted again: %r" % (again,)
    if not logged(module, "already alerted"):
        return "the repeat was not logged"
    return None


def case_skips(module):
    payloads = (
        ("continuing from a hook block", stop(module, reply(), stop_hook_active=True)),
        ("subagent", stop(module, reply(), agent_id="a1")),
        ("subagent", stop(module, reply(), agent_type="Explore")),
        ("no session id", stop(module, reply(), session_id="")),
    )
    for reason, payload in payloads:
        if module.advisor_gate(payload) != (None, None) or not logged(module, reason):
            return "the %s case was not skipped with a log line" % reason
    for name in ("CLAUDE_CODE_DISABLE_ADVISOR_TOOL", "NOTIFY_SUMMARIZING"):
        os.environ[name] = "1"
        try:
            if module.advisor_gate(stop(module, reply())) != (None, None):
                return "%s did not skip the gate" % name
        finally:
            os.environ.pop(name, None)
    for event in ("PreToolUse", "Notification", "StopFailure"):
        if module.advisor_gate(stop(module, reply(), hook_event_name=event)) != (None, None):
            return "a %s event ran the gate" % event
    if state_of(module):
        return "a skipped case wrote session state: %r" % state_of(module)
    return None


def case_drift_is_named(module):
    write(module.USER_SETTINGS, {"advisorModel": "opus"})
    _, notice = module.advisor_gate(stop(module, reply(advisor="claude-opus-5-5")))
    if not notice or "advisorModel=opus" not in notice or "profile says fable" not in notice:
        return "a drifted setting was not named, even with an advisor attached: %r" % notice
    if state_of(module).get("advisor_off", {}).get("cause") != "drift":
        return "the cause was not recorded as drift"
    return None


def case_missing_user_setting_is_drift(module):
    write(module.USER_SETTINGS, {})
    _, notice = module.advisor_gate(stop(module, reply()))
    if not notice or "advisorModel=nothing" not in notice:
        return "a missing user setting was not named: %r" % notice
    return None


def case_no_intended_advisor_skips(module):
    write(module.PROFILE_SETTINGS, {})
    if module.advisor_gate(stop(module, reply())) != (None, None):
        return "a profile that sets no advisor alerted"
    if not logged(module, "sets no advisorModel"):
        return "the skip was not logged"
    return None


def case_recent_stamp_suppresses_the_push(module):
    write(module.ADVISOR_STAMPS, {"unattached": time.time() - 60})
    hold, notice = module.advisor_gate(stop(module, reply()))
    state = state_of(module)
    if not hold or not notice:
        return "a recent push suppressed the hold or the message as well"
    if "advisor_off" in state or not state.get("advisor_alerted"):
        return "a push within 24h was queued again: %r" % state
    return None


def case_old_stamp_pushes_again(module):
    write(module.ADVISOR_STAMPS, {"unattached": time.time() - 25 * 3600})
    module.advisor_gate(stop(module, reply()))
    if "advisor_off" not in state_of(module):
        return "a push older than 24h did not queue a new one"
    return None


def case_handle_pushes_unarmed(module):
    payload = stop(module, reply(entrypoint="sdk-cli"))
    _, notice = module.advisor_gate(payload)
    result = module.handle(payload)
    if not result.startswith("sent failure") or "advisor alert" not in result:
        return "the entry was not sent at the failure level: %s" % result
    events = [e for e in module.sent if e.get("body")]
    if len(events) != 1 or events[0]["body"] != notice or events[0]["level"] != "failure":
        return "the push did not carry the notice: %r" % events
    if "advisor is off" not in events[0]["title"]:
        return "the title does not say the advisor is off: %r" % events[0]["title"]
    if "advisor_off" in state_of(module):
        return "a successful send left the entry pending"
    if abs(stamps_of(module).get("unattached", 0) - time.time()) > 60:
        return "the per-machine stamp was not written: %r" % stamps_of(module)
    return None


def case_rate_limit_keeps_the_entry(module):
    payload = stop(module, reply(entrypoint="sdk-cli"))
    module.advisor_gate(payload)
    entry = state_of(module)["advisor_off"]
    put_state(module, advisor_alerted=1, advisor_off=entry, last_sent=time.time())
    result = module.handle(payload)
    if "rate limited" not in result or "advisor_off" not in state_of(module):
        return "a rate-limited turn dropped the entry: %s" % result
    if stamps_of(module):
        return "a rate-limited turn wrote the stamp"
    put_state(module, advisor_alerted=1, advisor_off=entry, last_sent=time.time() - 3600)
    result = module.handle(payload)
    if not result.startswith("sent failure") or "advisor_off" in state_of(module):
        return "a later Stop did not send the kept entry: %s" % result
    return None


def case_quiet_hours_keep_the_entry(module):
    payload = stop(module, reply(entrypoint="sdk-cli"))
    module.advisor_gate(payload)
    module.in_quiet_hours = lambda config: True
    result = module.handle(payload)
    if "quiet hours" not in result or "advisor_off" not in state_of(module):
        return "quiet hours dropped the entry: %s" % result
    return None


def case_failed_send_keeps_the_entry(module):
    payload = stop(module, reply(entrypoint="sdk-cli"))
    module.advisor_gate(payload)
    module.send = lambda envelope: (None, "could not reach telegram")
    result = module.handle(payload)
    if not result.startswith("error") or "advisor_off" not in state_of(module):
        return "a failed send dropped the entry: %s" % result
    if stamps_of(module):
        return "a failed send wrote the stamp"
    return None


def case_unwritable_state_raises_nothing(module):
    blocker = os.path.join(module.scratch, "blocker")
    write(blocker, {})
    module.session_path = lambda sid: os.path.join(blocker, "state.json")
    if module.advisor_gate(stop(module, reply())) != (None, None):
        return "an alert that could not be latched was raised, so it could repeat"
    if not logged(module, "could not be written"):
        return "the failed write was not logged"
    return None


def case_no_reply_yet_skips(module):
    if module.advisor_gate(stop(module)) != (None, None):
        return "a transcript with no reply alerted"
    payload = stop(module)
    payload["transcript_path"] = None
    if module.advisor_gate(payload) != (None, None) or not logged(module, "no assistant reply"):
        return "a missing transcript alerted or was not logged"
    return None


def case_sidechain_and_synthetic_lines_are_ignored(module):
    later = (reply(sidechain=True), reply(model="<synthetic>"))
    if module.advisor_gate(stop(module, reply(advisor="claude-fable-5-2"), *later)) != (None, None):
        return "a sidechain or synthetic line after an attached reply raised an alert"
    module.logged[:] = []
    attached = (reply(advisor="x", sidechain=True), reply(advisor="x", model="<synthetic>"))
    _, notice = module.advisor_gate(stop(module, reply(), *attached))
    if not notice:
        return "a sidechain or synthetic line hid an unattached main reply"
    return None


def notices(module):
    found = {}
    variants = (
        ("credits", {"cachedExtraUsageDisabledReason": "out_of_credits"}),
        ("consent", REQUIRED),
        ("otherwise", None),
    )
    for label, config in variants:
        if config is None:
            if os.path.exists(module.CLAUDE_CONFIG):
                os.unlink(module.CLAUDE_CONFIG)
        else:
            write(module.CLAUDE_CONFIG, config)
        found[label] = module.advisor_notice("unattached", reply(), INTENDED, INTENDED)
    found["drift"] = module.advisor_notice("drift", reply(), INTENDED, "opus")
    return found


def case_wording_names_the_cause(module):
    found = notices(module)
    expected = {
        "credits": ("out_of_credits", "https://claude.ai/settings/usage"),
        "consent": ("consent is not recorded", "Re-run the Demeter installer"),
        "otherwise": ("Re-run the Demeter installer", "`claude --model fable`"),
        "drift": ("Re-run the Demeter installer",),
    }
    for label, needles in expected.items():
        for needle in needles:
            if needle not in found[label]:
                return "the %s notice does not say %r: %s" % (label, needle, found[label])
    return None


def case_wording_never_points_at_the_phone(module):
    found = notices(module)
    found["hold"] = module.ADVISOR_HOLD
    for label, text in found.items():
        lowered = text.lower()
        for needle in ("phone", "remote control", "telegram", "slack"):
            if needle in lowered:
                return "the %s text points at %r: %s" % (label, needle, text)
    return None


def case_main_holds_an_interactive_session(module):
    code, out = drive_main(module, stop(module, reply()))
    if code != 0:
        return "main() exited %r" % code
    try:
        decision = json.loads(out)
    except ValueError as error:
        return "stdout is not the JSON Claude Code parses: %s (%r)" % (error, out)
    notice = state_of(module).get("advisor_off", {}).get("text")
    if decision.get("decision") != "block" or notice not in (decision.get("reason") or ""):
        return "main() did not print a block carrying the notice: %r" % decision
    if decision.get("systemMessage") != notice:
        return "the block carries no systemMessage: %r" % decision
    if module.sent:
        return "a held Stop also sent, so the push would go out twice"
    return None


def case_main_pushes_after_the_hold(module):
    drive_main(module, stop(module, reply()))
    notice = state_of(module)["advisor_off"]["text"]
    code, out = drive_main(module, stop(module, reply(), stop_hook_active=True))
    if code != 0 or out.strip():
        return "the continuation printed %r, which could hold the turn again" % out
    if not any(e.get("body") == notice for e in module.sent):
        return "the continuation did not push the pending entry"
    return None


def case_main_reports_an_sdk_session(module):
    code, out = drive_main(module, stop(module, reply(entrypoint="sdk-cli")))
    if code != 0:
        return "main() exited %r" % code
    try:
        decision = json.loads(out)
    except ValueError as error:
        return "stdout is not the JSON Claude Code parses: %s (%r)" % (error, out)
    if "decision" in decision or not decision.get("systemMessage", "").startswith("ADVISOR OFF"):
        return "an sdk session got %r, not a systemMessage alone" % decision
    if not any(e.get("body") == decision["systemMessage"] for e in module.sent):
        return "an sdk session was not pushed in the same Stop"
    return None


def case_main_is_silent_with_the_advisor_on(module):
    code, out = drive_main(module, stop(module, reply(advisor="claude-fable-5-2")))
    if code != 0 or out.strip():
        return "main() printed %r with the advisor attached" % out
    return None


CASES = (
    ("an attached advisor is logged and nothing else", case_attached_advisor_is_quiet),
    ("a session whose main model is the advisor is logged and nothing else",
     case_the_advisor_as_main_model_is_quiet),
    ("an unattached interactive session is held with the notice",
     case_unattached_holds_an_interactive_session),
    ("a terminal session is held", case_cli_is_held),
    ("an sdk session is not held, and keeps the message and the push", case_sdk_is_not_held),
    ("a record with no entrypoint reads CLAUDE_CODE_ENTRYPOINT",
     case_entrypoint_falls_back_to_the_environment),
    ("one alert per session", case_once_per_session),
    ("a hook block, a subagent, no session id, a disabler and another event skip",
     case_skips),
    ("drift is named even with an advisor attached", case_drift_is_named),
    ("a missing user setting is drift", case_missing_user_setting_is_drift),
    ("a profile that sets no advisor skips", case_no_intended_advisor_skips),
    ("a push within 24h is not queued again", case_recent_stamp_suppresses_the_push),
    ("a push older than 24h is queued again", case_old_stamp_pushes_again),
    ("handle() pushes the entry unarmed at the failure level", case_handle_pushes_unarmed),
    ("a rate limit keeps the entry for a later Stop", case_rate_limit_keeps_the_entry),
    ("quiet hours keep the entry", case_quiet_hours_keep_the_entry),
    ("a failed send keeps the entry", case_failed_send_keeps_the_entry),
    ("state that cannot be written raises nothing", case_unwritable_state_raises_nothing),
    ("no reply yet skips", case_no_reply_yet_skips),
    ("sidechain and synthetic lines are never the newest reply",
     case_sidechain_and_synthetic_lines_are_ignored),
    ("each notice names its cause and its remedy", case_wording_names_the_cause),
    ("no text points at the phone", case_wording_never_points_at_the_phone),
    ("main() prints the block and the systemMessage, and sends nothing",
     case_main_holds_an_interactive_session),
    ("the continuation after the hold pushes the entry", case_main_pushes_after_the_hold),
    ("main() gives an sdk session a systemMessage and the push",
     case_main_reports_an_sdk_session),
    ("main() is silent with the advisor attached", case_main_is_silent_with_the_advisor_on),
)


def run(profile, directory):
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


def intended_everywhere():
    reached, problems = [], []
    for profile in names():
        path = os.path.join(REPO, "profiles", profile, ".claude", "hooks", "notify.py")
        if not os.path.isfile(path):
            continue
        spec = importlib.util.spec_from_file_location("intent_" + profile, path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        reached.append(profile)
        if not module.advisor_setting(module.PROFILE_SETTINGS):
            problems.append("  %s: %s names no advisorModel" % (profile, module.PROFILE_SETTINGS))
    return reached, problems


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES)
        print()
        print("cases:")
        for label, _ in CASES:
            print("  %s" % label)
        return 0

    print("advisor gate")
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
    reached, problems = intended_everywhere()

    for profile in PROFILES:
        if profile in broken:
            print("  fail — %s" % profile)
            for line in broken[profile]:
                print(line)
        else:
            print("  ok   — %s (%d cases)" % (profile, len(CASES)))
    if problems or len(reached) < len(PROFILES):
        print("  fail — an intended advisor is missing")
        for line in problems:
            print(line)
    else:
        print("  ok   — every hooks copy intends an advisor (%s)" % ", ".join(reached))
    print()
    if broken or problems or len(reached) < len(PROFILES):
        print("failed")
        return 1
    print("passed (%d checks over %d discovered profile(s): %s)"
          % (len(CASES) * len(PROFILES), len(PROFILES), ", ".join(PROFILES)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
