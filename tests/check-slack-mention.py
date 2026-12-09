#!/usr/bin/env python3

import importlib.util
import os
import sys
from importlib.machinery import SourceFileLoader

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

PROFILES = discover("scripts")
SENDER = "profiles/%s/.claude/scripts/notify-send.sh"

MENTION = "UTESTER"
AT = "<@%s>" % MENTION
THREAD = "1700000000.000100"
BOT = ("xoxb-stub", "C0CHANNEL", "", MENTION)
WEBHOOK = ("", "", "https://webhook.invalid/stub", MENTION)

RULES = """
notify-send.sh's Slack mention, driven rather than read:

  every discovered profile's copy is imported, its config and its HTTP post
  stubbed, and the real send function called — so the assertion is over the
  payload that would reach chat.postMessage, not over the source that builds it.

  the mention is APPENDED                 to `text` and to the rendered section
                                          block, never prepended
  the mention is in the BLOCKS            `text` alone never registers as a
                                          mention and never notifies, which is
                                          the one property that must not be lost
                                          to a change about position
  only a thread's ROOT carries it         a message with no thread carries it at
                                          every level, progress included; a reply
                                          carries it in neither field
  the empty-bodied root carries it        the header-only first message notify.py
                                          sends to open a thread: its rendered
                                          block is the mention alone
  a webhook message is a root             a webhook cannot thread, so every
                                          message it posts carries the mention
  one definition of the position          with_mention() exists and no inline
                                          prepend format survives beside it

why the shapes, and why driven:

  `text` is the lock screen preview and push_text truncates the body to
  PUSH_LIMIT (140) BEFORE the mention is applied, so a prefix was spent on top
  of that budget rather than inside it and every notification opened with the
  reader's own name. the end costs nothing because Slack parses the mention
  anywhere in the rendered block — position is irrelevant to registration, the
  FIELD is not.

  a reply carries no mention because the user observed that Slack notifies
  every reply in a thread whose root mentions them. that is Slack's behaviour
  and is not verified here: this pins what the sender posts, not what Slack
  does with it.

  endswith is asserted together with "does not start with", because a
  composition that carries the mention at both ends satisfies endswith alone.
  the two send sites are asserted SEPARATELY, since the defect this guards is
  two independently-written copies of one rule drifting apart — which is why
  the helper is pinned too: a behavioural check passes with the rule inlined
  twice, right up to the edit that changes only one of them.

what it is written against:

  scripts/notify-send.sh is on check-transform.py's TRANSFORM_EXEMPT list, so
  the home copy is compared against NOTHING — the work pair is pinned
  byte-identical to each other and the home copy's Slack half had no mechanical
  guard at all, nor did any file under tests/ touch it. an identical regression
  across all three copies is not drift and passed every check in the repo.

  a grep would pin the proxy rather than the property: the prose in
  hooks/AGENTS.md quotes the refused position by name, and the source could
  satisfy any pattern while composing the message wrongly. check-diagram-template.py
  is the precedent for driving a shipped artefact instead of reading it.

  profiles are discovered, never listed. zero discovered profiles is an error,
  that being the one state in which every assertion below passes vacuously.
"""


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
                print("      %s" % detail.strip().replace("\n", "\n      "))


def load(path, name):
    loader = SourceFileLoader(name, path)
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def pick(module, *candidates):
    for candidate in candidates:
        if hasattr(module, candidate):
            return candidate
    return None


def block_texts(payload):
    found = []
    for block in payload.get("blocks") or []:
        text = block.get("text")
        if isinstance(text, dict) and text.get("text"):
            found.append(text["text"])
        for element in block.get("elements") or []:
            if isinstance(element, dict) and element.get("text"):
                found.append(element["text"])
    return found


def section_text(payload):
    for block in payload.get("blocks") or []:
        if block.get("type") == "section":
            text = block.get("text")
            if isinstance(text, dict):
                return text.get("text") or ""
    return None


def drive(module, send_name, config_name, post_name, level, body, thread, config=BOT):
    captured = {}

    def fake_config():
        return config

    def fake_post(url, payload, headers):
        captured["payload"] = payload
        return '{"ok": true, "ts": "%s"}' % THREAD

    setattr(module, config_name, fake_config)
    setattr(module, post_name, fake_post)
    envelope = {"level": level, "title": "a title", "body": body}
    if thread:
        envelope["thread"] = thread
    getattr(module, send_name)(envelope)
    return captured.get("payload")


def appended(suite, profile, case, value, where):
    label = "%s · %s · the mention is at the end of %s" % (profile, case, where)
    if value is None:
        suite.ok(label, False, "no %s in the payload" % where)
        return
    suite.ok(label, value.endswith(AT), repr(value))
    suite.ok("%s · %s · %s does not open with the mention" % (profile, case, where),
             not value.lstrip().startswith("<@"), repr(value))


def check(suite, profile):
    path = os.path.join(REPO, SENDER % profile)
    if not os.path.isfile(path):
        suite.ok("%s ships scripts/notify-send.sh" % profile, False, path)
        return
    suite.ok("%s ships scripts/notify-send.sh" % profile, True)

    try:
        module = load(path, "notify_send_%s" % profile)
    except Exception as error:
        suite.ok("%s · the sender imports" % profile, False, "%s: %s" % (type(error).__name__, error))
        return
    suite.ok("%s · the sender imports" % profile, True)

    send_name = pick(module, "slack_send", "send")
    config_name = pick(module, "slack_config", "config")
    post_name = pick(module, "slack_post", "post")
    resolved = send_name and config_name and post_name
    suite.ok("%s · the Slack send, config and post seams are all present" % profile,
             bool(resolved),
             "send=%s config=%s post=%s" % (send_name, config_name, post_name))
    if not resolved:
        return

    helper = getattr(module, "with_mention", None)
    suite.ok("%s · one definition of where the mention goes (with_mention)" % profile,
             callable(helper))
    if callable(helper):
        suite.ok("%s · with_mention appends behind a space" % profile,
                 helper("a body", MENTION) == "a body " + AT,
                 repr(helper("a body", MENTION)))
        suite.ok("%s · with_mention leaves text alone with no mention" % profile,
                 helper("a body", "") == "a body",
                 repr(helper("a body", "")))
        suite.ok("%s · with_mention adds no leading space to an empty text" % profile,
                 helper("", MENTION) == AT,
                 repr(helper("", MENTION)))

    source = open(path, encoding="utf-8").read()
    suite.ok("%s · no inline prepend format survives beside the helper" % profile,
             '"<@%s> %s"' not in source,
             "an inline prepend is a second definition of the position")

    for level in ("stop", "progress"):
        case = "root at %s" % level
        root = drive(module, send_name, config_name, post_name, level, "the body", None)
        appended(suite, profile, case, (root or {}).get("text"), "text")
        appended(suite, profile, case, section_text(root or {}), "the rendered block")
        suite.ok("%s · %s · the mention reaches the blocks at all" % (profile, case),
                 any(AT in text for text in block_texts(root or {})),
                 "a mention only in text never registers and never notifies")

    anchor = drive(module, send_name, config_name, post_name, "question", "", None)
    appended(suite, profile, "empty-bodied root", (anchor or {}).get("text"), "text")
    suite.ok("%s · empty-bodied root · the rendered block is the mention alone" % profile,
             section_text(anchor or {}) == AT,
             repr(section_text(anchor or {})))

    for level, body in (("stop", "the body"), ("question", "")):
        reply = drive(module, send_name, config_name, post_name, level, body, THREAD)
        texts = [(reply or {}).get("text") or ""] + block_texts(reply or {})
        suite.ok("%s · reply at %s · no mention in text or any block" % (profile, level),
                 not any("<@" in text for text in texts),
                 repr(texts))

    flat = drive(module, send_name, config_name, post_name, "progress", "the body", None, WEBHOOK)
    appended(suite, profile, "webhook", (flat or {}).get("text"), "text")
    suite.ok("%s · webhook · the mention reaches the blocks" % profile,
             any(AT in text for text in block_texts(flat or {})),
             repr(block_texts(flat or {})))


def main():
    if "rules" in sys.argv[1:]:
        print(RULES.strip())
        return 0

    if not PROFILES:
        print("check-slack-mention: %s" % vacuous("scripts"))
        return 1

    suite = Suite()
    for profile in PROFILES:
        check(suite, profile)

    if suite.failures:
        print("check-slack-mention: %d of %d checks failed" % (suite.failures, suite.checked))
        return 1
    print("check-slack-mention: %d checks passed over %d discovered profile(s): %s"
          % (suite.checked, len(PROFILES), ", ".join(PROFILES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
