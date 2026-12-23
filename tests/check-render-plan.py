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
SUMMARY = "Implementation detail for the implementer (steps and files)"

PAGE_HEADINGS = ["You are approving", "Open questions", "The problem", "Requirements",
                 "The approach", "Decisions I took for you", "Not changing", "Risks",
                 "How you will know it worked"]
DETAIL_HEADINGS = ["What the code already says", "Steps", "Files"]
DETAIL_ROOTS = ("findings", "steps", "files")
PROSE_RULES = ("has not seen the code", "comes from the code, the ticket or a command you ran",
               '"not known"')

RULES = """
render-plan.py, the one way a fix run's plan becomes a page

  a valid plan                     renders, exit 0, and prints the page path
  the page                         declares the viewport and an inline icon, and
                                   loads nothing over the network
  the plan block                   exactly one, script tags balance, and `items`
                                   hands back the document that went in
  a full plan                      built from `schema` itself, so every field the
                                   schema accepts has to reach the page and the
                                   terminal copy
  the reader's sections            You are approving (with its After the merge
                                   line), Open questions, The problem,
                                   Requirements, The approach, Decisions I took
                                   for you, Not changing, Risks, How you will
                                   know it worked, in that order, outside the
                                   closed <details>
  the implementer's sections       What the code already says, Steps and Files,
                                   only inside one <details> with no open
                                   attribute; nothing from the reader's sections
                                   is inside it
  an empty optional section        left out
  `backticks` and an http(s) url   become <code> and a link; nothing else is markup
  hostile text                     a </script> in every field stays inert text, and
                                   a javascript: value never becomes a link
  --text                           the same sections in the same order, no html,
                                   and a | or a line break in a table cell keeps
                                   the row's column count
  --requirements                   one closed <details> block for a change
                                   description, titled with the count, carrying
                                   every requirement and criterion of a full plan
                                   and nothing else from it; a </details> in a
                                   value stays inert, `code` keeps its <, and a
                                   plan with no requirements prints nothing. a
                                   value stays on one line, and a < is escaped
                                   wherever a renderer could read its backticks
                                   as anything but one plain code span
  a criterion                      sits inside its own requirement, on the page, in
                                   --text and in --requirements
  a value at its cap               accepted
  each of these is refused         exit 2, no page written, the field named:
                                   every required field missing, each wrong type,
                                   each list over its cap or under its minimum,
                                   each value over its cap, a title that starts
                                   with "Plan:" or the ticket id, the retired
                                   restatement field, a hint key, a file that is
                                   not JSON, and a JSON list where the plan goes
  several faults in one plan       every one is listed
  schema                           every field carries a non-empty hint, the hints
                                   state the three prose rules, and no hint text
                                   reaches a refusal or the embedded plan
  rules                            answers

the profile list is derived from profile_discovery.discover("scripts"), and zero
discovered profiles is an error
"""

PLAN = {
    "title": "Skip the agent on a prose-only overlap",
    "repo": "owner/name",
    "branch": "feature/x",
    "base": "main",
    "branch_mode": "new",
    "ticket": {"id": "T-1", "url": "https://tracker.example/T-1"},
    "approving": ["Uses `pagekit.py` and https://example.com/doc today.",
                  "Says %s and javascript:alert(1) plainly." % HOSTILE],
    "after_merge": "nothing",
    "problem": {"today": "The agent runs on every merge.", "cause": "No condition."},
    "approach": ["Skip it when only prose overlaps."],
    "steps": [{"title": "Do it", "kind": "judgement", "detail": "Carefully.",
               "files": ["a.py"]}],
    "files": [{"path": "a.py", "change": "modify", "why": "it is wrong"}],
}


def drop(*path):
    def change(plan):
        for key in path[:-1]:
            plan = plan[key]
        plan.pop(path[-1])
    return change


def put(value, *path):
    def change(plan):
        for key in path[:-1]:
            plan = plan[key]
        plan[path[-1]] = value
    return change


REFUSED = (
    ("an unknown field", put("red", "colour"), "colour is not a plan field"),
    ("the retired restatement field", put(["x"], "restatement"),
     "restatement is not a plan field"),
    ("a hint key in the plan", put("write well", "hint"), "hint is not a plan field"),
    ("a hint key in an object", put("x", "problem", "hint"),
     "problem.hint is not a plan field"),
    ("a missing title", drop("title"), "title is required"),
    ("a title one over its cap", put("x" * 91, "title"), "title is 91 characters"),
    ("a whitespace-only title", put("   ", "title"), "title is empty"),
    ("a number where a string is required", put(5, "title"), "title must be a string"),
    ("a title that starts with Plan:", put("Plan: skip the agent", "title"),
     'title starts with "Plan"'),
    ("a title that starts with Plan and a dash", put("plan - skip the agent", "title"),
     'title starts with "Plan"'),
    ("a title that starts with the ticket id", put("T-1: skip the agent", "title"),
     "title starts with the ticket id"),
    ("a missing approving", drop("approving"), "approving is required"),
    ("an empty approving list", put([], "approving"), "approving needs at least 1 entry"),
    ("a fifth approving line", put(["a", "b", "c", "d", "e"], "approving"),
     "approving has 5 entries; the cap is 4"),
    ("an approving line one over its cap", put(["x" * 301], "approving"),
     "approving[0] is 301 characters"),
    ("approving as a string", put("a", "approving"), "approving must be a list"),
    ("a missing after_merge", drop("after_merge"), "after_merge is required"),
    ("an empty after_merge", put("", "after_merge"), "after_merge is empty"),
    ("after_merge as a list", put(["nothing"], "after_merge"),
     "after_merge must be a string"),
    ("a missing problem", drop("problem"), "problem is required"),
    ("problem as a string", put("broken", "problem"), "problem must be an object"),
    ("a missing problem.today", drop("problem", "today"), "problem.today is required"),
    ("a missing problem.cause", drop("problem", "cause"), "problem.cause is required"),
    ("a problem.today one over its cap", put("x" * 401, "problem", "today"),
     "problem.today is 401 characters"),
    ("evidence as a string", put("x", "problem", "evidence"),
     "problem.evidence must be a list"),
    ("a requirement with no accept", put([{"requirement": "x"}], "requirements"),
     "requirements[0].accept is required"),
    ("a requirement with an empty accept",
     put([{"requirement": "x", "accept": []}], "requirements"),
     "requirements[0].accept needs at least 1 entry"),
    ("a fifth criterion on one requirement",
     put([{"requirement": "x", "accept": list("abcde")}], "requirements"),
     "requirements[0].accept has 5 entries; the cap is 4"),
    ("a requirement one over its cap",
     put([{"requirement": "x" * 301, "accept": ["y"]}], "requirements"),
     "requirements[0].requirement is 301 characters"),
    ("a criterion one over its cap",
     put([{"requirement": "x", "accept": ["y", "y" * 301]}], "requirements"),
     "requirements[0].accept[1] is 301 characters"),
    ("a criterion with no requirement", put([{"accept": ["x"]}], "requirements"),
     "requirements[0].requirement is required"),
    ("a ninth requirement",
     put([{"requirement": "x", "accept": ["y"]}] * 9, "requirements"),
     "requirements has 9 entries; the cap is 8"),
    ("a missing approach", drop("approach"), "approach is required"),
    ("an empty approach", put([], "approach"), "approach needs at least 1 entry"),
    ("a fourth approach paragraph", put(["a", "b", "c", "d"], "approach"),
     "approach has 4 entries; the cap is 3"),
    ("a rejected option with no why", put([{"option": "x"}], "rejected"),
     "rejected[0].why is required"),
    ("a decision with no alternative",
     put([{"question": "q", "chose": "c"}], "decisions"),
     "decisions[0].alternative is required"),
    ("a decision as a string", put(["q"], "decisions"), "decisions[0] must be an object"),
    ("a verification line as a string", put(["run the suite"], "verification"),
     "verification[0] must be an object"),
    ("a verification with no expected", put([{"check": "run"}], "verification"),
     "verification[0].expected is required"),
    ("a step with no kind", drop("steps", 0, "kind"), "steps[0].kind is required"),
    ("a step kind outside mechanical/judgement", put("easy", "steps", 0, "kind"),
     "steps[0].kind must be one of mechanical, judgement"),
    ("a missing steps", drop("steps"), "steps is required"),
    ("a change outside add/modify/delete", put("rename", "files", 0, "change"),
     "files[0].change"),
    ("a branch mode outside new/default", put("side", "branch_mode"), "branch_mode"),
    ("a ticket url that is not http(s)", put("javascript:alert(1)", "ticket", "url"),
     "ticket.url must be an http(s) url"),
    ("a boolean revision", put(True, "revision"), "revision must be a whole number"),
    ("a revision out of range", put(500, "revision"), "revision must be between 1 and 99"),
    ("a file that is not JSON", '{"title": "unterminated', "is not valid JSON"),
    ("a JSON list at the top level", "[]", "the plan must be an object"),
)

AT_CAP = (
    ("a title at its cap", put("x" * 90, "title")),
    ("an approving line at its cap", put(["x" * 300], "approving")),
    ("problem.today at its cap", put("x" * 400, "problem", "today")),
    ("a requirement and its criterion at their caps",
     put([{"requirement": "x" * 300, "accept": ["y" * 300]}], "requirements")),
    ("a title with a hyphenated Plan- compound", put("Plan-gate hold on a revision", "title")),
)

FOLDED = (
    ("r ``</details>` tail", "r ``&lt;/details>` tail"),
    ("A \\`</details>` here", "A \\`&lt;/details>` here"),
    ("Strip ``` and `a` but keep </details> in `b`",
     "Strip ``` and `a` but keep &lt;/details> in `b`"),
    ("ends `a\\` </details> `b`", "ends `a\\` &lt;/details> `b`"),
    ("`a<b>\\` tail", "`a&lt;b>\\` tail"),
    ("[x](`)</details>`", "[x](`)&lt;/details>`"),
    ("[x][`]</details>`", "[x][`]&lt;/details>`"),
    ("[^`]</details>`", "[^`]&lt;/details>`"),
    ("[[`]]</details>`", "[[`]]&lt;/details>`"),
    ("$a`b$ </details> `", "$a`b$ &lt;/details> `"),
    ("`a[0]` and `$b` are `a<b>`", "`a[0]` and `$b` are `a<b>`"),
    ("http://a.b/`</details>`", "http://a.b/`&lt;/details>`"),
    ("www.a.b/` x ` y `</details>`", "www.a.b/` x ` y `&lt;/details>`"),
    ("``a<b>`` then `a<b>`", "``a&lt;b>`` then `a<b>`"),
    ("`http://a.b` answers `a<b>`", "`http://a.b` answers `a<b>`"),
    ("Line one\n```", "Line one ```"),
    ("a\n\n</details>\r\n\tb", "a &lt;/details> b"),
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


def tag(path):
    return "zz-%s-zz" % path


def fill(spec, path, leaves):
    kind = spec["type"]
    if kind == "text":
        leaves.append(path)
        return ("%s %s" % (tag(path), HOSTILE))[:spec["max"]]
    if kind == "url":
        return "https://example.com/%s" % path
    if kind == "choice":
        return spec["choices"][0]
    if kind == "int":
        return spec["min"]
    if kind == "list":
        return [fill(spec["item"], "%s[%d]" % (path, index), leaves)
                for index in range(min(2, spec["max"]))]
    return {key: fill(field, "%s.%s" % (path, key), leaves)
            for key, field in spec["fields"].items()}


def full_plan(schema):
    leaves = []
    plan = {key: fill(spec, key, leaves) for key, spec in schema.items()}
    return plan, leaves


def hints(fields, where=""):
    for key, spec in fields.items():
        yield "%s%s" % (where, key), spec.get("hint")
        inner = spec.get("item", spec) if spec["type"] == "list" else spec
        if "fields" in inner:
            yield from hints(inner["fields"], "%s%s." % (where, key))


def walk_keys(value):
    if isinstance(value, dict):
        for key, inner in value.items():
            yield key
            yield from walk_keys(inner)
    elif isinstance(value, list):
        for inner in value:
            yield from walk_keys(inner)


def nested(out):
    return [re.match(r"( *)(\d+\.|-) zz-(\S+)-zz", line).groups()
            for line in out.splitlines() if "zz-requirements[" in line]


NESTED = [("" if leaf == "requirement" else "   ",
           "%d." % (index + 1) if leaf == "requirement" else "-",
           "requirements[%d].%s" % (index, leaf))
          for index in range(2) for leaf in ("requirement", "accept[0]", "accept[1]")]


def main_of(page):
    return page[page.find("<main>"):page.find("</main>")]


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
    suite.ok("%s backticks become code" % profile, "<code>pagekit.py</code>" in body)
    suite.ok("%s an http(s) url becomes a link" % profile,
             '<a href="https://example.com/doc">' in body)
    suite.ok("%s a javascript: value never becomes a link" % profile,
             'href="javascript' not in body)
    suite.ok("%s the After the merge line closes the approving block" % profile,
             re.search(r'<section class="approve"><h2>You are approving</h2>.*'
                       r'<strong>After the merge:</strong> nothing</p></section>', body)
             is not None)
    present = re.findall(r"<h2>([^<]*)</h2>", main_of(body))
    suite.ok("%s empty optional sections are left out" % profile,
             present == ["You are approving", "The problem", "The approach", "Steps",
                         "Files"], present)
    suite.ok("%s a minimal plan still closes on the implementer's detail" % profile,
             "<summary>%s</summary>" % SUMMARY in body)
    back = run(script, "items", page)
    suite.ok("%s items hands back the document" % profile,
             back.returncode == 0 and json.loads(back.stdout) == PLAN, back.stderr)


def check_full(suite, profile, script, work, schema):
    plan, leaves = full_plan(schema)
    plan["decisions"][0]["question"] = "left | right\nnext"
    leaves.remove("decisions[0].question")
    source = write(os.path.join(work, "full.json"), plan)
    page = os.path.join(work, "full.html")
    done = run(script, source, page)
    suite.ok("%s a plan with every field filled renders" % profile, done.returncode == 0,
             done.stderr)
    if done.returncode != 0:
        return
    body = open(page, encoding="utf-8").read()
    main = main_of(body)
    suite.ok("%s script tags balance with %s in every field" % (profile, HOSTILE),
             body.count("<script") == body.count("</script>"),
             "%d <script, %d </script>" % (body.count("<script"), body.count("</script>")))
    suite.ok("%s hostile text in every field stays inert" % profile,
             "<script>alert(1)</script>" not in body and "&lt;/script&gt;" in main)
    opener = re.findall(r"<details[^>]*>", main)
    suite.ok("%s there is one <details>, and it is closed" % profile,
             opener == ['<details class="detail">'], opener)
    start = main.find("<details")
    end = main.find("</details>")
    before, inside = main[:start], main[start:end]
    suite.ok("%s the details summary names the implementer's detail" % profile,
             inside.startswith('<details class="detail"><summary>%s</summary>' % SUMMARY))
    for path in leaves:
        detail = path.split(".")[0].split("[")[0] in DETAIL_ROOTS
        home, away = (inside, before) if detail else (before, inside)
        suite.ok("%s %s renders %s the details" % (profile, path,
                                                   "inside" if detail else "outside"),
                 tag(path) in home and tag(path) not in away)
    items = re.findall(r"<li>([^<]*)<ul[^>]*><li>([^<]*)</li><li>([^<]*)</li></ul></li>", before)
    suite.ok("%s each criterion sits inside its own requirement on the page" % profile,
             [re.findall(r"zz-(requirements\S+)-zz", " ".join(item)) for item in items]
             == [[path for _, _, path in NESTED[:3]], [path for _, _, path in NESTED[3:]]],
             items)
    for option in ("--text", "--requirements"):
        shape = nested(run(script, source, option).stdout)
        suite.ok("%s each criterion sits inside its own requirement in %s" % (profile, option),
                 shape == NESTED, shape)
    suite.ok("%s the reader's sections render in the fixed order" % profile,
             re.findall(r"<h2>([^<]*)</h2>", before) == PAGE_HEADINGS,
             re.findall(r"<h2>([^<]*)</h2>", before))
    suite.ok("%s the implementer's sections render in the fixed order" % profile,
             re.findall(r"<h2>([^<]*)</h2>", inside) == DETAIL_HEADINGS,
             re.findall(r"<h2>([^<]*)</h2>", inside))
    suite.ok("%s a step carries its kind" % profile,
             '<span class="chip t-idle">mechanical</span>' in inside)
    suite.ok("%s an opened details stays open across a refresh" % profile,
             'querySelectorAll("details")' in body and "node.open = true" in body)

    back = run(script, "items", page)
    returned = json.loads(back.stdout) if back.returncode == 0 else None
    suite.ok("%s items hands back the full document" % profile, returned == plan,
             back.stderr)
    suite.ok("%s no hint reaches the embedded plan" % profile,
             returned is not None and "hint" not in set(walk_keys(returned)))

    text = run(script, source, "--text")
    suite.ok("%s --text renders the full plan" % profile, text.returncode == 0, text.stderr)
    out = text.stdout
    headings = re.findall(r"^##+ (.*)$", out, re.MULTILINE)
    suite.ok("%s --text carries every section in the fixed order" % profile,
             headings == PAGE_HEADINGS + [SUMMARY] + DETAIL_HEADINGS, headings)
    missing = [path for path in leaves if tag(path) not in out]
    suite.ok("%s --text carries every field" % profile, not missing, missing)
    suite.ok("%s --text closes the approving block on After the merge" % profile,
             "\n**After the merge:** %s" % tag("after_merge") in out)
    suite.ok("%s --text carries no html" % profile,
             "<code>" not in out and "<a " not in out and "<table" not in out
             and "<details" not in out)
    row = [line for line in out.splitlines() if line.startswith("| left")]
    suite.ok("%s a | and a line break in a cell keep the row's three columns" % profile,
             len(row) == 1 and len(re.findall(r"(?<!\\)\|", row[0])) == 4
             and row[0].startswith("| left \\| right next |"), row)


def check_block(suite, profile, script, work, schema):
    plan, leaves = full_plan(schema)
    plan["requirements"][0]["accept"][0] = "</details> then `a<b>` %s" % tag("criterion")
    leaves.remove("requirements[0].accept[0]")
    source = write(os.path.join(work, "block.json"), plan)
    done = run(script, source, "--requirements")
    block = done.stdout
    suite.ok("%s --requirements prints one closed block titled with the count" % profile,
             done.returncode == 0
             and block.startswith("<details>\n<summary>Requirements (2)</summary>\n\n1. ")
             and block.endswith("\n\n</details>\n"), done.stderr or block)
    owned = [path for path in leaves if path.startswith("requirements")]
    missing = [path for path in owned if tag(path) not in block]
    suite.ok("%s --requirements carries every requirement and criterion" % profile,
             owned and not missing and tag("criterion") in block, missing)
    extra = [path for path in leaves if path not in owned and tag(path) in block]
    suite.ok("%s --requirements carries nothing else from the plan" % profile,
             not extra, extra)
    suite.ok("%s a value cannot close the block or open a script" % profile,
             block.count("</details>") == 1 and "<script" not in block
             and "&lt;/details>" in block and "`a<b>`" in block, block)
    for value, line in FOLDED:
        hostile = dict(PLAN, requirements=[{"requirement": value, "accept": [value]}])
        done = run(script, write(os.path.join(work, "hostile.json"), hostile), "--requirements")
        suite.ok("%s --requirements renders %r as one inert line" % (profile, value),
                 done.stdout == "<details>\n<summary>Requirements (1)</summary>\n\n"
                 "1. %s\n   - %s\n\n</details>\n" % (line, line), done.stderr or done.stdout)
    bare = run(script, write(os.path.join(work, "bare.json"), PLAN), "--requirements")
    suite.ok("%s --requirements prints nothing for a plan with none" % profile,
             bare.returncode == 0 and bare.stdout == "", bare.stderr or bare.stdout)


def check_schema(suite, profile, script, work, schema):
    found = list(hints(schema))
    bare = [path for path, hint in found if not (isinstance(hint, str) and hint.strip())]
    suite.ok("%s every field in the schema carries a hint" % profile,
             found and not bare, bare)
    stated = " ".join(hint for _, hint in found if isinstance(hint, str))
    for rule in PROSE_RULES:
        suite.ok("%s the hints state %r" % (profile, rule), rule in stated)
    broken = copy.deepcopy(PLAN)
    broken.pop("after_merge")
    broken["approving"] = []
    broken["steps"][0]["kind"] = "easy"
    broken["hint"] = "x"
    done = run(script, write(os.path.join(work, "several.json"), broken),
               os.path.join(work, "several.html"))
    listed = [line.strip() for line in done.stderr.splitlines()[1:]]
    suite.ok("%s several faults in one plan are all listed" % profile,
             done.returncode == 2 and len(listed) == 4
             and any("after_merge is required" in line for line in listed)
             and any("approving needs at least 1 entry" in line for line in listed)
             and any("steps[0].kind" in line for line in listed)
             and any("hint is not a plan field" in line for line in listed),
             done.stderr)
    leaked = [hint for _, hint in found if hint and hint in done.stderr]
    suite.ok("%s no hint text reaches a refusal" % profile, not leaked, leaked)


def check_refusals(suite, profile, script, work):
    for label, change in AT_CAP:
        capped = copy.deepcopy(PLAN)
        change(capped)
        done = run(script, write(os.path.join(work, "capped.json"), capped),
                   os.path.join(work, "capped.html"))
        suite.ok("%s %s is accepted" % (profile, label), done.returncode == 0,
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
        printed = run(script, "schema")
        try:
            schema = json.loads(printed.stdout)
        except ValueError:
            schema = None
        suite.ok("%s schema prints the fields as JSON" % profile,
                 printed.returncode == 0 and isinstance(schema, dict) and "title" in schema,
                 printed.stderr or printed.stdout[:200])
        with tempfile.TemporaryDirectory(prefix="check-render-plan-") as work:
            check_page(suite, profile, script, work)
            check_refusals(suite, profile, script, work)
            if isinstance(schema, dict):
                check_full(suite, profile, script, work, schema)
                check_block(suite, profile, script, work, schema)
                check_schema(suite, profile, script, work, schema)
    if suite.failures:
        print("check-render-plan: %d of %d checks failed" % (suite.failures, suite.checked))
        return 1
    print("check-render-plan: %d checks passed over %d discovered profile(s): %s"
          % (suite.checked, len(PROFILES), ", ".join(PROFILES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
