#!/usr/bin/env python3

import importlib.util
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

PROFILES = discover("scripts", "skills")
KIT = "profiles/%s/.claude/scripts/pagekit.py"
PUBLISH = "profiles/%s/.claude/scripts/publish-artifact.sh"
TEMPLATE = "profiles/%s/.claude/skills/changes-diagram/assets/template.html"
RENDERERS = (
    "profiles/%s/.claude/scripts/run-checklist.py",
    "profiles/%s/.claude/scripts/render-plan.py",
    "tools/merge-queue/queue.py",
)
HEX = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b(?![0-9a-fA-F])")

TEXT_PAIRS = (
    ("ink", "bg"), ("ink", "surface"), ("ink", "sunken"), ("ink", "select"),
    ("ink", "ok-bg"), ("ink", "flight-bg"), ("ink", "alarm-bg"),
    ("muted", "bg"), ("muted", "surface"), ("muted", "sunken"), ("muted", "ok-bg"),
    ("muted", "flight-bg"),
    ("accent", "bg"), ("accent", "surface"), ("accent", "sunken"),
    ("ok", "ok-bg"), ("ok", "surface"), ("surface", "ok"),
    ("flight", "flight-bg"), ("flight", "surface"),
    ("alarm", "alarm-bg"), ("alarm", "surface"),
    ("skip", "skip-bg"), ("skip", "surface"),
    ("add", "add-bg"), ("add", "surface"), ("del", "del-bg"), ("del", "surface"),
    ("shell-ink", "shell"), ("shell-muted", "shell"), ("mint", "shell"),
)
FLOOR = 4.5

RULES = """
pagekit.py is the one design system every published page is drawn from

  the profile copies               byte-identical, so a page looks the same from
                                   every machine
  LIGHT and DARK                   declare the same tokens, every one a #rrggbb
                                   colour except the module fill
  every text pairing the pages     at least %.1f:1 in both schemes - WCAG AA for
  draw                             body text, chips, step nodes and the bar
  the font stacks                  system faces only, so no page waits on, or
                                   lays out differently for, a web font
  the icons                        one per page kind, each identical to the glyph
                                   publish-artifact.sh injects for that purpose
  the renderers                    run-checklist.py, render-plan.py and queue.py
                                   carry no <style> and no colour literal: every
                                   style reaches a page through the kit
  the diagram template             takes its tokens and bar from the kit through
                                   /*PAGE_TOKENS*/ and <!--PAGE_BAR-->, declares
                                   no token of its own and loads no web font

the profile list is derived from profile_discovery.discover("scripts",
"skills"), and zero discovered profiles is an error
""" % FLOOR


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


def read(relative):
    with open(os.path.join(REPO, relative), encoding="utf-8") as handle:
        return handle.read()


def load(profile):
    path = os.path.join(REPO, KIT % profile)
    spec = importlib.util.spec_from_file_location("pagekit_%s" % profile, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def luminance(colour):
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
              for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first, second):
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def shell_icon(source, name):
    found = re.search(r"^%s='([^']+)'" % name, source, re.MULTILINE)
    return found.group(1) if found else None


def check_profile(suite, profile):
    kit = load(profile)
    suite.ok("%s LIGHT and DARK declare the same tokens" % profile,
             list(kit.LIGHT) == list(kit.DARK),
             sorted(set(kit.LIGHT) ^ set(kit.DARK)))
    for scheme, values in (("light", kit.LIGHT), ("dark", kit.DARK)):
        for name, value in values.items():
            if name == "module-fill":
                continue
            suite.ok("%s %s --%s is a #rrggbb colour" % (profile, scheme, name),
                     re.fullmatch(r"#[0-9a-fA-F]{6}", value) is not None, value)
        for text, ground in TEXT_PAIRS:
            ratio = contrast(values[text], values[ground])
            suite.ok("%s %s --%s on --%s is at least %.1f:1"
                     % (profile, scheme, text, ground, FLOOR), ratio >= FLOOR,
                     "%.2f:1" % ratio)
    for name, stack in kit.FONTS.items():
        suite.ok("%s --%s is a system stack" % (profile, name),
                 "Plex" not in stack and "url(" not in stack, stack)

    publish = read(PUBLISH % profile)
    for kind in kit.KIND_LABEL:
        suite.ok("%s the %s icon matches publish-artifact.sh ICON_%s"
                 % (profile, kind, kind.upper()),
                 kit.ICONS.get(kind) == shell_icon(publish, "ICON_" + kind.upper()))

    for pattern in RENDERERS:
        relative = pattern % profile if "%s" in pattern else pattern
        source = read(relative)
        suite.ok("%s carries no <style>" % relative, "<style" not in source)
        suite.ok("%s carries no colour literal" % relative, not HEX.findall(source),
                 HEX.findall(source)[:5])

    template = read(TEMPLATE % profile)
    style = template[template.find("<style>"):template.find("</style>")]
    suite.ok("%s the diagram takes the kit's tokens" % profile,
             style.count("/*PAGE_TOKENS*/") == 1)
    suite.ok("%s the diagram takes the kit's bar" % profile,
             template.count("<!--PAGE_BAR-->") == 1)
    suite.ok("%s the diagram declares no colour of its own" % profile,
             not HEX.findall(style), HEX.findall(style)[:5])
    suite.ok("%s the diagram loads no web font" % profile,
             "fonts.googleapis" not in template and "fonts.gstatic" not in template)
    return kit


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES.strip())
        return 0
    if not PROFILES:
        print("check-page-theme: %s" % vacuous("scripts", "skills"))
        return 1
    suite = Suite()
    for profile in PROFILES:
        check_profile(suite, profile)
    reference = read(KIT % PROFILES[0])
    for profile in PROFILES[1:]:
        suite.ok("%s pagekit.py is byte-identical to %s's" % (profile, PROFILES[0]),
                 read(KIT % profile) == reference)
    if suite.failures:
        print("check-page-theme: %d of %d checks failed" % (suite.failures, suite.checked))
        return 1
    print("check-page-theme: %d checks passed over %d discovered profile(s): %s"
          % (suite.checked, len(PROFILES), ", ".join(PROFILES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
