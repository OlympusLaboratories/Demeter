#!/usr/bin/env python3

import copy
import json
import os
import re
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

PROFILES = discover("scripts")
SCRIPT = "profiles/%s/.claude/scripts/render-plan.py"
BLOCK = '<script type="application/json" id="plan">'
HOSTILE = "</script><script>alert(1)</script>"

HEADINGS = ("The change", "Open questions", "What the code already says", "Steps",
            "Files", "Verification", "Risks", "Out of scope")

RULES = """
render-plan.py, the one way a fix run's plan becomes a page

  a valid plan                     renders, exit 0, and prints the page path
  the page                         declares the viewport and an inline icon, and
                                   loads nothing over the network
  the plan block                   exactly one, script tags balance, and `items`
                                   hands back the document that went in
  every section                    in one fixed order; an empty one is left out
  `backticks` and an http(s) url   become <code> and a link; nothing else is markup
  hostile text                     a </script> in any field stays inert text, and
                                   a javascript: value never becomes a link
  --text                           the same plan, the same order, no html
  a value at its cap               accepted
  each of these is refused         exit 2, no page written, the field named:
                                   an unknown field, a missing title, a title one
                                   over its cap, a fourth restatement, a change
                                   that is not add/modify/delete, a branch mode
                                   that is not new/default, a ticket url that is
                                   not http(s), a revision that is a boolean,
                                   a whitespace-only title, an empty
                                   restatement, a number where a string goes,
                                   a revision of 500, a file that is not JSON,
                                   and a JSON list where the plan object goes
  schema and rules                 both answer

the profile list is derived from profile_discovery.discover("scripts"), and zero
discovered profiles is an error
"""

PLAN = {
    "title": "Plan for %s" % HOSTILE,
    "repo": "owner/name",
    "branch": "feature/x",
    "base": "main",
    "branch_mode": "new",
    "ticket": {"id": "T-1", "url": "https://tracker.example/T-1"},
    "restatement": ["Uses `pagekit.py` and https://example.com/doc today.",
                    "Says %s and javascript:alert(1) plainly." % HOSTILE],
    "questions": ["Which way?"],
    "steps": [{"title": "Do it", "detail": "Carefully.", "files": ["a.py"]}],
    "files": [{"path": "a.py", "change": "modify", "why": "it is wrong"}],
    "verification": ["run the suite"],
}

REFUSED = (
    ("an unknown field", lambda plan: plan.update(colour="red"), "colour"),
    ("a missing title", lambda plan: plan.pop("title"), "title"),
    ("a title one over its cap", lambda plan: plan.update(title="x" * 91), "title"),
    ("a fourth restatement",
     lambda plan: plan.update(restatement=["a", "b", "c", "d"]), "restatement"),
    ("a change outside add/modify/delete",
     lambda plan: plan["files"][0].update(change="rename"), "files[0].change"),
    ("a branch mode outside new/default",
     lambda plan: plan.update(branch_mode="side"), "branch_mode"),
    ("a ticket url that is not http(s)",
     lambda plan: plan["ticket"].update(url="javascript:alert(1)"), "ticket.url"),
    ("a boolean revision", lambda plan: plan.update(revision=True), "revision"),
    ("a whitespace-only title", lambda plan: plan.update(title="   "),
     "title is empty"),
    ("an empty restatement list", lambda plan: plan.update(restatement=[]),
     "restatement needs at least 1 entry"),
    ("a number where a string is required", lambda plan: plan.update(title=5),
     "title must be a string"),
    ("a revision out of range", lambda plan: plan.update(revision=500),
     "revision must be between 1 and 99"),
    ("a file that is not JSON", '{"title": "unterminated', "is not valid JSON"),
    ("a JSON list at the top level", "[]", "the plan must be an object"),
)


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


def run(script, *args):
    environment = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    return subprocess.run([script, *args], capture_output=True, text=True,
                          env=environment)


def write(path, document):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(document, handle)
    return path


def check_page(suite, profile, script, work):
    source = write(os.path.join(work, "plan.json"), PLAN)
    page = os.path.join(work, "plan.html")
    done = run(script, source, page)
    suite.ok("%s a valid plan renders" % profile, done.returncode == 0,
             done.stderr or done.stdout)
    if done.returncode != 0:
        return
    body = open(page, encoding="utf-8").read()
    suite.ok("%s the page declares the viewport" % profile,
             '<meta name="viewport" content="width=device-width' in body)
    suite.ok("%s the page declares an inline icon" % profile,
             '<link rel="icon" type="image/svg+xml" href="data:image/svg+xml,' in body)
    suite.ok("%s the page loads nothing over the network" % profile,
             not re.search(r'(?:src|href)="(?:https?:)?//', re.sub(
                 r'<a href="https?://[^"]*"', "", body)))
    suite.ok("%s the page carries exactly one plan block" % profile,
             body.count(BLOCK) == 1)
    suite.ok("%s script tags balance" % profile,
             body.count("<script") == body.count("</script>"),
             "%d <script, %d </script>" % (body.count("<script"), body.count("</script>")))
    suite.ok("%s hostile text stays inert" % profile,
             "<script>alert(1)</script>" not in body and "&lt;/script&gt;" in body)
    suite.ok("%s a javascript: value never becomes a link" % profile,
             'href="javascript' not in body)
    suite.ok("%s backticks become code" % profile, "<code>pagekit.py</code>" in body)
    suite.ok("%s an http(s) url becomes a link" % profile,
             '<a href="https://example.com/doc">' in body)
    present = [heading for heading in HEADINGS if "<h2>%s</h2>" % heading in body]
    suite.ok("%s sections render in the fixed order" % profile,
             sorted(present, key=body.index) == present, present)
    suite.ok("%s empty sections are left out" % profile,
             "<h2>Risks</h2>" not in body and "<h2>What the code already says</h2>"
             not in body)
    back = run(script, "items", page)
    suite.ok("%s items hands back the document" % profile,
             back.returncode == 0 and json.loads(back.stdout) == PLAN, back.stderr)

    text = run(script, source, "--text")
    suite.ok("%s --text renders" % profile, text.returncode == 0, text.stderr)
    order = [text.stdout.find("## %s" % heading) for heading in HEADINGS
             if "## %s" % heading in text.stdout]
    suite.ok("%s --text keeps the order" % profile, order == sorted(order), order)
    suite.ok("%s --text carries no html" % profile,
             "<code>" not in text.stdout and "<a " not in text.stdout)


def check_refusals(suite, profile, script, work):
    capped = copy.deepcopy(PLAN)
    capped["title"] = "x" * 90
    page = os.path.join(work, "capped.html")
    done = run(script, write(os.path.join(work, "capped.json"), capped), page)
    suite.ok("%s a value at its cap is accepted" % profile, done.returncode == 0,
             done.stderr)
    for label, change, field in REFUSED:
        source = os.path.join(work, "refused.json")
        if isinstance(change, str):
            with open(source, "w", encoding="utf-8") as handle:
                handle.write(change)
        else:
            broken = copy.deepcopy(PLAN)
            change(broken)
            write(source, broken)
        page = os.path.join(work, "refused.html")
        if os.path.exists(page):
            os.unlink(page)
        done = run(script, source, page)
        suite.ok("%s %s is refused with exit 2" % (profile, label),
                 done.returncode == 2, done.stdout + done.stderr)
        suite.ok("%s %s writes no page" % (profile, label), not os.path.exists(page))
        suite.ok("%s %s names %s" % (profile, label, field), field in done.stderr,
                 done.stderr)
    schema = run(script, "schema")
    suite.ok("%s schema prints the fields" % profile,
             schema.returncode == 0 and "title" in json.loads(schema.stdout or "{}"))
    suite.ok("%s rules answers" % profile, run(script, "rules").returncode == 0)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES.strip())
        return 0
    if not PROFILES:
        print("check-render-plan: %s" % vacuous("scripts"))
        return 1
    suite = Suite()
    for profile in PROFILES:
        script = os.path.join(REPO, SCRIPT % profile)
        suite.ok("%s ships an executable render-plan.py" % profile,
                 os.access(script, os.X_OK), script)
        if not os.access(script, os.X_OK):
            continue
        with tempfile.TemporaryDirectory(prefix="check-render-plan-") as work:
            check_page(suite, profile, script, work)
            check_refusals(suite, profile, script, work)
    if suite.failures:
        print("check-render-plan: %d of %d checks failed" % (suite.failures, suite.checked))
        return 1
    print("check-render-plan: %d checks passed over %d discovered profile(s): %s"
          % (suite.checked, len(PROFILES), ", ".join(PROFILES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
