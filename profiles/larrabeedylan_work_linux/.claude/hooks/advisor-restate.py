#!/usr/bin/env python3
import json
import os
import re
import sys
import time

STATE = os.path.join(os.path.expanduser("~"), ".claude", "notify-state")
LOG = os.path.join(STATE, "advisor-restate.log")
MARKERS = os.path.join(STATE, "advisor-restate")
LOG_LIMIT = 1024 * 1024
TAIL = 262144
BARRIER_WAIT = 2.0
STOP_WAIT = 1.5
POLL = 0.05
MARKER_TTL = 86400
DISABLERS = ("CLAUDE_CODE_DISABLE_ADVISOR_TOOL", "NOTIFY_SUMMARIZING")
CALL_ID = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
RESTATEMENT = re.compile(r"(?<![^\n])[^\w\n]*Advisor said:", re.ASCII)
TOOL_CALLS = ("tool_use", "server_tool_use")
REASON = (
    "You called the advisor, and no visible text block starting `Advisor said:` follows it"
    " in your transcript. The user can read encrypted advice only through that line. Start"
    " your next message with one sentence of at most 150 characters that begins exactly"
    " `Advisor said:` and restates the advice. A longer note before a tool call is stored as"
    " a summary, and the line is lost. This reminder fires once per advisor call.")


def log(event, who, outcome):
    try:
        os.makedirs(STATE, exist_ok=True)
        if os.path.exists(LOG) and os.path.getsize(LOG) > LOG_LIMIT:
            os.replace(LOG, LOG + ".1")
        with open(LOG, "a") as handle:
            handle.write("%s %s %s %s\n" % (
                time.strftime("%Y-%m-%dT%H:%M:%S"), event, who, outcome))
    except OSError:
        pass


def transcript_for(payload):
    main = payload.get("transcript_path") or ""
    agent = payload.get("agent_id") or ""
    if payload.get("agent_transcript_path"):
        return payload["agent_transcript_path"], "agent_transcript_path"
    if not agent:
        return main, "transcript_path"
    own = "agent-%s.jsonl" % agent
    if os.path.basename(main) == own:
        return main, "transcript_path"
    derived = os.path.join(
        os.path.dirname(main), payload.get("session_id") or "", "subagents", own)
    if os.path.isfile(derived):
        return derived, "derived subagent path"
    return None, "no transcript found for agent %s" % agent


def tail(path):
    try:
        with open(path, "rb") as handle:
            handle.seek(0, os.SEEK_END)
            start = max(0, handle.tell() - TAIL)
            handle.seek(start)
            chunk = handle.read().decode("utf-8", "replace")
    except OSError:
        return None
    return chunk.split("\n", 1)[-1] if start else chunk


def replies(chunk, sidechain):
    found = []
    for line in chunk.splitlines():
        if '"assistant"' not in line:
            continue
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if (isinstance(record, dict) and record.get("type") == "assistant"
                and bool(record.get("isSidechain")) == sidechain):
            found.append(record)
    return found


def blocks(records):
    for record in records:
        message = record.get("message")
        content = message.get("content") if isinstance(message, dict) else None
        for block in content if isinstance(content, list) else ():
            if isinstance(block, dict):
                yield message.get("id"), block


def newest_call(records, final=""):
    call = None
    previous = ()
    for message_id, block in blocks(records):
        kind = block.get("type")
        if call and kind in TOOL_CALLS and previous == ((message_id, "thinking"),) * 2:
            call["noted"] = True
        previous = previous[-1:] + ((message_id, kind),)
        if kind == "server_tool_use" and block.get("name") == "advisor":
            if not call or call["id"] != block.get("id"):
                call = {"id": block.get("id") or "", "result": None, "restated": False,
                        "noted": False}
        elif call and kind == "advisor_tool_result" and block.get("tool_use_id") == call["id"]:
            result = block.get("content")
            call["result"] = result.get("type") if isinstance(result, dict) else None
        elif call and kind == "text" and RESTATEMENT.search(block.get("text") or ""):
            call["restated"] = True
    if call and RESTATEMENT.search(final):
        call["restated"] = True
    return call


def marker(call_id):
    return os.path.join(MARKERS, call_id) if CALL_ID.match(call_id) else None


def held(call_id):
    path = marker(call_id)
    return bool(path) and os.path.exists(path)


def final_on_disk(records, final):
    texts = [(block.get("text") or "").strip() for _, block in blocks(records)
             if block.get("type") == "text"]
    return any(text and final.endswith(text) for text in texts[-3:])


def wait_for(path, ready, limit):
    deadline = time.time() + limit
    while True:
        chunk = tail(path)
        if chunk is not None and ready(chunk):
            return chunk
        if time.time() >= deadline:
            return None
        time.sleep(POLL)


def prune():
    now = time.time()
    for name in os.listdir(MARKERS):
        path = os.path.join(MARKERS, name)
        if now - os.path.getmtime(path) > MARKER_TTL:
            os.remove(path)


def claim(call_id):
    path = marker(call_id)
    if not path:
        return "unclaimable id"
    try:
        os.makedirs(MARKERS, exist_ok=True)
        os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
    except FileExistsError:
        return "already held"
    except OSError as error:
        return "marker not written (%s)" % error.strerror
    try:
        prune()
    except OSError:
        pass
    return "held"


def entrypoint(records):
    for record in reversed(records):
        if record.get("entrypoint"):
            return str(record["entrypoint"])
    return os.environ.get("CLAUDE_CODE_ENTRYPOINT") or ""


def judge(payload):
    event = payload.get("hook_event_name")
    if event not in ("PostToolUse", "Stop"):
        return None, "skip: unhandled event"
    if any(os.environ.get(name) for name in DISABLERS):
        return None, "skip: the advisor is disabled in this process"
    agent = payload.get("agent_id") or ""
    if event == "Stop" and agent:
        return None, "skip: subagent"
    path, source = transcript_for(payload)
    if not path:
        return None, "skip: " + source
    chunk = tail(path)
    if chunk is None:
        return None, "skip: transcript unreadable (%s)" % source
    sidechain = bool(agent)
    final = (payload.get("last_assistant_message") or "").strip()

    if event == "PostToolUse":
        if not payload.get("tool_use_id"):
            return None, "skip: no tool_use_id (%s)" % source
        barrier = '"%s"' % payload["tool_use_id"]
        if barrier not in chunk:
            chunk = wait_for(path, lambda text: barrier in text, BARRIER_WAIT)
            if chunk is None:
                return None, "skip: tool call not on disk after %ss (%s)" % (BARRIER_WAIT, source)
    elif final and not RESTATEMENT.search(final):
        settled = wait_for(
            path, lambda text: final_on_disk(replies(text, sidechain), final), STOP_WAIT)
        chunk = settled if settled is not None else chunk

    records = replies(chunk, sidechain)
    call = newest_call(records, final)
    if not call:
        return None, "ok: no advisor call (%s)" % source
    if call["result"] != "advisor_redacted_result":
        return None, "ok: %s returned %s" % (call["id"], call["result"] or "no result")
    if call["restated"]:
        after = " after hold" if held(call["id"]) else ""
        return None, "ok: %s restated%s" % (call["id"], after)
    if call["noted"]:
        return None, "skip: %s a long note is stored as thinking" % call["id"]
    if entrypoint(records).startswith("sdk"):
        return None, "skip: %s unrestated in an sdk session" % call["id"]
    outcome = claim(call["id"])
    if outcome != "held":
        return None, "skip: %s %s" % (call["id"], outcome)
    return REASON, "held: %s (%s)" % (call["id"], source)


def main():
    if sys.argv[1:] == ["--check"]:
        print("advisor-restate: ok")
        return 0
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        log("-", "-", "skip: stdin is not JSON")
        return 0
    if not isinstance(payload, dict):
        log("-", "-", "skip: stdin is not an object")
        return 0
    reason, outcome = judge(payload)
    log(payload.get("hook_event_name") or "-", payload.get("agent_id") or "main", outcome)
    if reason:
        print(json.dumps({"decision": "block", "reason": reason}))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as error:
        if "--check" in sys.argv:
            raise
        log("-", "-", "crash: %r" % (error,))
        sys.exit(0)
