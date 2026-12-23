#!/usr/bin/env python3

import importlib.util
import json
import os
import subprocess
import sys
import tempfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

PROFILES = discover("scripts", "skills")
QUEUE = os.path.join(REPO, "tools", "merge-queue", "queue.py")
SCRIPTS = "profiles/%s/.claude/scripts"
DIAGRAM = "profiles/%s/.claude/skills/changes-diagram"
AT = 1765000000
TITLE = "Kit & <check>"

ENVIRONMENTS = (
    {"PYTHONHASHSEED": "1", "TZ": "UTC", "LC_ALL": "C"},
    {"PYTHONHASHSEED": "2", "TZ": "Asia/Kolkata", "LC_ALL": "en_US.UTF-8"},
    {"PYTHONHASHSEED": "3", "TZ": "America/Los_Angeles", "LC_ALL": "C"},
    {"PYTHONHASHSEED": "4", "TZ": "Pacific/Auckland", "LC_ALL": "C"},
    {"PYTHONHASHSEED": "5", "TZ": "Europe/Berlin", "LC_ALL": "C"},
)

RULES = """
every page a fix run publishes is a pure function of its input

  the plan page          render-plan.py over one plan document
  the run checklist      run-checklist.py render over one items file, --at fixed
  the merge queue page   queue.py render() over one snapshot, at fixed
  the diagram            build_changes_graph.py over one planted repository,
                         then render_page.py over the graph it wrote

the diagram page must also carry what render_page.py injects: the kit's tokens
and shell css in place of /*PAGE_TOKENS*/, the kit's bar in place of
<!--PAGE_BAR-->, and the --title text, escaped, as its <title>. a template
rendered with a marker left in is the same bytes every run, so sameness alone
cannot see a dropped injection.

each is run in five separate processes, each with its own PYTHONHASHSEED, TZ and
LC_ALL, and every run must write the same bytes. a difference is reported with
the environment that produced it and the first line that differs.

the diagram's repository is planted with Go, TypeScript and Terraform files that
import one another across directories and no Python, so the builder takes its
file-map path. that path once iterated sets of path strings straight into the
edge list, so the edge order - and the layout drawn from it - followed the hash
seed. string hashing is randomised per process, which is why a run in one
process can never show this: only a second process with a second seed can.

the profile list is derived from profile_discovery.discover("scripts",
"skills"), and zero discovered profiles is an error
"""

PLAN = {
    "title": "Fixture plan",
    "repo": "owner/name",
    "branch": "feature/fixture",
    "base": "main",
    "branch_mode": "new",
    "revision": 2,
    "ticket": {"id": "FX-1", "url": "https://tracker.example/FX-1", "title": "fixture"},
    "escalation": "None fired.",
    "approving": ["One `code` span and https://example.com/a link."],
    "after_merge": "nothing",
    "questions": ["Is the fixture stable?"],
    "problem": {"today": "It varies.", "cause": "A set.", "evidence": ["a.py line 3"]},
    "requirements": [{"requirement": "Two runs match.", "accept": ["`cmp` exits 0.", "No diff."]},
                     {"requirement": "The order holds.", "accept": ["b.py is first."]}],
    "approach": ["Sort it.", "Pin it."],
    "rejected": [{"option": "Leave it", "why": "It varies."}],
    "decisions": [{"question": "Which order?", "chose": "Sorted | stable",
                   "alternative": "Insertion"}],
    "findings": ["Nothing contradicts it."],
    "steps": [{"title": "First", "kind": "judgement", "detail": "Do it.",
               "files": ["b.py", "a.py"]},
              {"title": "Second", "kind": "mechanical"}],
    "files": [{"path": "b.py", "change": "modify", "why": "because"},
              {"path": "a.py", "change": "add"}],
    "verification": [{"check": "run it", "expected": "exit 0"}],
    "risks": ["none"],
    "out_of_scope": ["more"],
}

CHECKLIST = {
    "run": {"title": "Fixture run", "repo": "owner/name", "branch": "feature/fixture",
            "plan_page": "https://pages.example/plan"},
    "items": [
        {"id": "plan", "obligation": "Approve the plan", "state": "done"},
        {"id": "implement", "obligation": "Implement the change", "state": "in-flight",
         "waiting_on": "the implementer"},
        {"id": "commit", "obligation": "Commit", "state": "pending"},
        {"id": "diagram", "obligation": "Draw the diagram", "state": "skipped",
         "note": "not asked for"},
    ],
}

SNAPSHOT = {
    "slug": "owner/name",
    "namespace": "merging",
    "depth": 2,
    "default_branch": "main",
    "nodes": [
        {"pr": 4, "url": "https://forge.example/owner/name/pull/4", "status": "merging",
         "title": "four", "epoch": AT - 600, "head": "abc1234", "sha": "abc1234",
         "position": 1, "holding": True, "checks_total": 3, "checks_read": 3},
        {"pr": 7, "url": "https://forge.example/owner/name/pull/7", "status": "checking",
         "title": "seven", "epoch": AT - 7200, "head": "", "sha": "def5678",
         "position": 2, "holding": False, "checks_total": 140, "checks_read": 100},
    ],
    "landed": [{"pr": 3, "url": "https://forge.example/owner/name/pull/3",
                "title": "three", "at": "2026-12-05T10:00:00Z"}],
}

QUEUE_RENDER = """
import importlib.util, json, sys
spec = importlib.util.spec_from_file_location("queue_under_test", sys.argv[1])
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
sys.stdout.write(module.render(json.load(sys.stdin), at=int(sys.argv[2])))
"""

PLANTED = {
    "go.mod": "module example.test/app\n\ngo 1.22\n",
    "svc/alpha/a.go": 'package alpha\n\nimport (\n\t"example.test/app/svc/beta"\n'
                      '\t"example.test/app/svc/gamma"\n\t"example.test/app/lib/delta"\n)\n',
    "svc/beta/b.go": 'package beta\n\nimport (\n\t"example.test/app/svc/gamma"\n'
                     '\t"example.test/app/lib/delta"\n\t"example.test/app/lib/eps"\n)\n',
    "svc/gamma/g.go": 'package gamma\n\nimport "example.test/app/lib/eps"\n',
    "lib/delta/d.go": 'package delta\n\nimport "example.test/app/lib/eps"\n',
    "lib/eps/e.go": "package eps\n",
    "web/a.ts": 'import { b } from "./b";\nimport { c } from "./c";\nimport { d } from "./d";\n',
    "web/b.ts": 'import { c } from "./c";\nimport { d } from "./d";\nexport const b = 1;\n',
    "web/c.ts": 'import { d } from "./d";\nexport const c = 1;\n',
    "web/d.ts": "export const d = 1;\n",
    "infra/main.tf": 'module "net" {\n  source = "./net"\n}\nmodule "db" {\n'
                     '  source = "./db"\n}\n',
    "infra/net/n.tf": 'resource "null_resource" "net" {}\n',
    "infra/db/d.tf": 'resource "null_resource" "db" {}\n',
}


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


def run(command, extra, stdin=None):
    environment = dict(os.environ)
    environment.update(extra)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(command, capture_output=True, env=environment, input=stdin)


def first_difference(want, got):
    left, right = want.splitlines(), got.splitlines()
    for number, (a, b) in enumerate(zip(left, right), start=1):
        if a != b:
            return "line %d: %r != %r" % (number, a[:120], b[:120])
    return "lengths %d and %d" % (len(want), len(got))


def same_everywhere(suite, label, produce):
    outputs = []
    for extra in ENVIRONMENTS:
        output, error = produce(extra)
        if output is None:
            suite.ok("%s renders" % label, False, error)
            return
        outputs.append((extra, output))
    reference = outputs[0][1]
    for extra, output in outputs[1:]:
        suite.ok("%s is the same bytes under %s" % (label, extra), output == reference,
                 first_difference(reference.decode("utf-8", "replace"),
                                  output.decode("utf-8", "replace")))


def from_file(command, out):
    def produce(extra):
        if os.path.exists(out):
            os.unlink(out)
        done = run(command, extra)
        if done.returncode != 0:
            return None, done.stderr.decode() or done.stdout.decode()
        with open(out, "rb") as handle:
            return handle.read(), ""
    return produce


def git(root, *args):
    subprocess.run(["git", "-C", root, *args], check=True, capture_output=True)


def plant(root):
    for path, text in PLANTED.items():
        full = os.path.join(root, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as handle:
            handle.write(text)
    git(root, "init", "--quiet", "--initial-branch", "main")
    git(root, "config", "user.email", "t@example.invalid")
    git(root, "config", "user.name", "t")
    git(root, "add", "-A")
    git(root, "commit", "--quiet", "--no-gpg-sign", "-m", "base")
    for path in PLANTED:
        if path != "go.mod":
            with open(os.path.join(root, path), "a", encoding="utf-8") as handle:
                handle.write("\n")


def check_profile(suite, profile, work):
    scripts = os.path.join(REPO, SCRIPTS % profile)
    plan = os.path.join(work, "plan.json")
    with open(plan, "w", encoding="utf-8") as handle:
        json.dump(PLAN, handle)
    page = os.path.join(work, "plan.html")
    same_everywhere(suite, "%s plan page" % profile,
                    from_file([os.path.join(scripts, "render-plan.py"), plan, page], page))
    same_everywhere(suite, "%s plan text" % profile, lambda extra: (
        run([os.path.join(scripts, "render-plan.py"), plan, "--text"], extra).stdout, ""))

    items = os.path.join(work, "items.json")
    with open(items, "w", encoding="utf-8") as handle:
        json.dump(CHECKLIST, handle)
    page = os.path.join(work, "checklist.html")
    same_everywhere(suite, "%s run checklist" % profile, from_file(
        [os.path.join(scripts, "run-checklist.py"), "render", items, page, "--at",
         str(AT)], page))

    snapshot = json.dumps(SNAPSHOT).encode()
    same_everywhere(suite, "%s merge queue page" % profile, lambda extra: (
        run([sys.executable, "-c", QUEUE_RENDER, QUEUE, str(AT)],
            dict(extra, PAGE_KIT=scripts), stdin=snapshot).stdout or None, ""))

    diagram = os.path.join(REPO, DIAGRAM % profile)
    repo = os.path.join(work, "planted")
    plant(repo)
    graph = os.path.join(work, "graph.json")
    same_everywhere(suite, "%s diagram graph" % profile, from_file(
        [sys.executable, os.path.join(diagram, "scripts", "build_changes_graph.py"), repo,
         "HEAD", graph, "--title", "fixture"], graph))
    with open(graph, encoding="utf-8") as handle:
        edges = len(json.load(handle)["edges"])
    suite.ok("%s the planted repository yields a graph with edges to order" % profile,
             edges >= 6, "%d edge(s)" % edges)
    page = os.path.join(work, "diagram.html")
    same_everywhere(suite, "%s diagram page" % profile, from_file(
        [sys.executable, os.path.join(diagram, "scripts", "render_page.py"), graph,
         os.path.join(diagram, "assets", "template.html"), page, "--title", "Fixture"],
        page))
    check_injection(suite, profile, scripts, diagram, graph, work)


def load_kit(profile, scripts):
    spec = importlib.util.spec_from_file_location(
        "pagekit_%s" % profile, os.path.join(scripts, "pagekit.py"))
    kit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(kit)
    return kit


def check_injection(suite, profile, scripts, diagram, graph, work):
    page = os.path.join(work, "injected.html")
    done = run([sys.executable, os.path.join(diagram, "scripts", "render_page.py"),
                graph, os.path.join(diagram, "assets", "template.html"), page,
                "--title", TITLE], {})
    suite.ok("%s render_page.py renders with --title" % profile,
             done.returncode == 0, done.stderr.decode())
    if done.returncode != 0:
        return
    with open(page, encoding="utf-8") as handle:
        body = handle.read()
    kit = load_kit(profile, scripts)
    suite.ok("%s the diagram's token marker is replaced" % profile,
             "/*PAGE_TOKENS*/" not in body)
    suite.ok("%s the diagram carries the kit's tokens and shell css" % profile,
             kit.shell_css() in body)
    suite.ok("%s the diagram's bar marker is replaced" % profile,
             "<!--PAGE_BAR-->" not in body)
    suite.ok("%s the diagram carries the kit's bar" % profile,
             kit.bar("diagram") in body)
    suite.ok("%s the diagram carries the given title, escaped" % profile,
             "<title>%s</title>" % kit.escape(TITLE) in body,
             body[body.find("<title>"):][:120])


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES.strip())
        return 0
    if not PROFILES:
        print("check-page-determinism: %s" % vacuous("scripts", "skills"))
        return 1
    suite = Suite()
    for profile in PROFILES:
        with tempfile.TemporaryDirectory(prefix="check-page-determinism-") as work:
            check_profile(suite, profile, work)
    if suite.failures:
        print("check-page-determinism: %d of %d checks failed"
              % (suite.failures, suite.checked))
        return 1
    print("check-page-determinism: %d checks passed over %d discovered profile(s): %s"
          % (suite.checked, len(PROFILES), ", ".join(PROFILES)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
