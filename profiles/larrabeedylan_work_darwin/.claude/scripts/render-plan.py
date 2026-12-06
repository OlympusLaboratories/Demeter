#!/usr/bin/env python3

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import pagekit

BLOCK_ID = "plan"
MODES = ("new", "default")
CHANGES = ("add", "modify", "delete")
CHANGE_TONE = {"add": "ok", "modify": "idle", "delete": "alarm"}
CHANGE_LABEL = {"add": "added", "modify": "modified", "delete": "deleted"}

SCHEMA = {
    "title": {"type": "text", "required": True, "max": 90},
    "repo": {"type": "text", "max": 100},
    "branch": {"type": "text", "max": 120},
    "base": {"type": "text", "max": 120},
    "branch_mode": {"type": "choice", "choices": list(MODES)},
    "revision": {"type": "int", "min": 1, "max": 99},
    "ticket": {"type": "object", "fields": {
        "id": {"type": "text", "required": True, "max": 40},
        "url": {"type": "url", "max": 300},
        "title": {"type": "text", "max": 120},
    }},
    "escalation": {"type": "text", "max": 400},
    "restatement": {"type": "list", "required": True, "min": 1, "max": 3,
                    "item": {"type": "text", "max": 400}},
    "questions": {"type": "list", "max": 6, "item": {"type": "text", "max": 300}},
    "findings": {"type": "list", "max": 8, "item": {"type": "text", "max": 400}},
    "steps": {"type": "list", "required": True, "min": 1, "max": 12, "item": {
        "type": "object", "fields": {
            "title": {"type": "text", "required": True, "max": 90},
            "detail": {"type": "text", "max": 600},
            "files": {"type": "list", "max": 12, "item": {"type": "text", "max": 200}},
        }}},
    "files": {"type": "list", "max": 40, "item": {"type": "object", "fields": {
        "path": {"type": "text", "required": True, "max": 200},
        "change": {"type": "choice", "required": True, "choices": list(CHANGES)},
        "why": {"type": "text", "max": 300},
    }}},
    "verification": {"type": "list", "max": 8, "item": {"type": "text", "max": 300}},
    "risks": {"type": "list", "max": 8, "item": {"type": "text", "max": 300}},
    "out_of_scope": {"type": "list", "max": 8, "item": {"type": "text", "max": 300}},
}

SECTIONS = (
    ("restatement", "The change"),
    ("questions", "Open questions"),
    ("findings", "What the code already says"),
    ("steps", "Steps"),
    ("files", "Files"),
    ("verification", "Verification"),
    ("risks", "Risks"),
    ("out_of_scope", "Out of scope"),
)

CODE = re.compile(r"`([^`\n]+)`")
LINK = re.compile(r"https?://[^\s<>\"'`]*[^\s<>\"'`.,;:!?)\]]")
URL = re.compile(r"^https?://\S+$")

RULES = """
render-plan.py - the implementation plan page, rendered from one JSON document

  render-plan.py <plan>.json <plan>.html    write the page, print its path
  render-plan.py <plan>.json --text         print the terminal copy of the same plan
  render-plan.py schema                     print the accepted fields and their limits
  render-plan.py items <plan>.html          print the plan JSON a page carries
  render-plan.py rules                      print this

the page is a pure function of the JSON. no clock, locale, environment or hash order
reaches it, so the same document renders the same bytes on every machine.

the document is validated before anything is written. an unknown field, a wrong type,
a missing required field, a value outside its choices and a value over its length cap
are each refused, every problem is listed, and the exit status is 2. the caps keep
every plan the same shape: a refusal means shorten the plan, never raise the cap.

text is plain. `backticks` become code and an http(s) url becomes a link; every other
character is escaped, so markdown, html and javascript: urls arrive inert.

sections render in one fixed order and an empty section is left out. lists keep the
order they were written in.

the page embeds the document as <script type="application/json" id="plan">, so a
revision reads the plan back as data rather than parsing prose.
"""


def check(value, spec, where, problems):
    kind = spec["type"]
    if kind in ("text", "url"):
        if not isinstance(value, str):
            problems.append("%s must be a string" % where)
            return
        if not value.strip():
            problems.append("%s is empty; leave the field out instead" % where)
        if len(value) > spec["max"]:
            problems.append("%s is %d characters; the cap is %d"
                            % (where, len(value), spec["max"]))
        if kind == "url" and not URL.match(value):
            problems.append("%s must be an http(s) url" % where)
    elif kind == "choice":
        if value not in spec["choices"]:
            problems.append("%s must be one of %s, not %r"
                            % (where, ", ".join(spec["choices"]), value))
    elif kind == "int":
        if not isinstance(value, int) or isinstance(value, bool):
            problems.append("%s must be a whole number" % where)
        elif not spec["min"] <= value <= spec["max"]:
            problems.append("%s must be between %d and %d"
                            % (where, spec["min"], spec["max"]))
    elif kind == "list":
        if not isinstance(value, list):
            problems.append("%s must be a list" % where)
            return
        if len(value) < spec.get("min", 0):
            problems.append("%s needs at least %d entr%s"
                            % (where, spec["min"], "y" if spec["min"] == 1 else "ies"))
        if len(value) > spec["max"]:
            problems.append("%s has %d entries; the cap is %d"
                            % (where, len(value), spec["max"]))
        for index, entry in enumerate(value):
            check(entry, spec["item"], "%s[%d]" % (where, index), problems)
    elif kind == "object":
        check_fields(value, spec["fields"], where, problems)


def check_fields(value, fields, where, problems):
    if not isinstance(value, dict):
        problems.append("%s must be an object" % (where or "the plan"))
        return
    prefix = where + "." if where else ""
    for key in value:
        if key not in fields:
            problems.append("%s%s is not a plan field" % (prefix, key))
    for key, spec in fields.items():
        if key in value:
            check(value[key], spec, prefix + key, problems)
        elif spec.get("required"):
            problems.append("%s%s is required" % (prefix, key))


def validate(document):
    problems = []
    check_fields(document, SCHEMA, "", problems)
    return problems


def links(text):
    out, last = [], 0
    for found in LINK.finditer(text):
        url = found.group(0)
        out.append(pagekit.escape(text[last:found.start()]))
        out.append('<a href="%s">%s</a>' % (pagekit.escape(url), pagekit.escape(url)))
        last = found.end()
    out.append(pagekit.escape(text[last:]))
    return "".join(out)


def inline(text):
    return "".join("<code>%s</code>" % pagekit.escape(part) if index % 2 else links(part)
                   for index, part in enumerate(CODE.split(text)))


def page_code(value):
    return "<code>%s</code>" % pagekit.escape(value)


def page_link(url, label):
    return '<a href="%s">%s</a>' % (pagekit.escape(url), pagekit.escape(label))


def text_code(value):
    return "`%s`" % value


def text_link(url, label):
    return "%s (%s)" % (label, url)


def facts(plan, text=False):
    code, link = (text_code, text_link) if text else (page_code, page_link)
    plain = (lambda value: value) if text else pagekit.escape
    parts = []
    if plan.get("repo"):
        parts.append("repo %s" % plain(plan["repo"]))
    if plan.get("branch"):
        parts.append("branch %s" % code(plan["branch"]))
    mode = plan.get("branch_mode")
    base = plan.get("base")
    if mode == "new":
        parts.append("a new branch off %s" % code(base) if base else "a new branch")
    elif mode == "default":
        parts.append("straight onto %s" % code(base) if base
                     else "straight onto the default branch")
    ticket = plan.get("ticket")
    if ticket:
        label = link(ticket["url"], ticket["id"]) if ticket.get("url") else plain(ticket["id"])
        if ticket.get("title"):
            label += " %s" % plain(ticket["title"])
        parts.append("ticket %s" % label)
    if plan.get("revision"):
        parts.append("revision %d" % plan["revision"])
    return " · ".join(parts)


def bullets(entries, ordered=False):
    tag = "ol" if ordered else "ul"
    return '<%s class="prose">%s</%s>' % (
        tag, "".join("<li>%s</li>" % inline(entry) for entry in entries), tag)


def steps_html(steps):
    rows = []
    for index, step in enumerate(steps, start=1):
        body = ["<h3>%s</h3>" % inline(step["title"])]
        if step.get("detail"):
            body.append("<p>%s</p>" % inline(step["detail"]))
        if step.get("files"):
            body.append('<p class="files">%s</p>' % "".join(
                "<code>%s</code>" % pagekit.escape(path) for path in step["files"]))
        rows.append("<li>%s<div>%s</div></li>" % (pagekit.node(index), "".join(body)))
    return '<ol class="steps">%s</ol>' % "".join(rows)


def files_html(files):
    rows = []
    for entry in files:
        rows.append(
            '<tr><td class="path">%s</td><td data-label="Change">%s</td>'
            '<td class="why%s" data-label="Why">%s</td></tr>' % (
                pagekit.escape(entry["path"]),
                pagekit.chip(CHANGE_TONE[entry["change"]], CHANGE_LABEL[entry["change"]]),
                "" if entry.get("why") else " nil",
                inline(entry["why"]) if entry.get("why") else "—"))
    return ('<div class="wrap"><table class="changes"><thead><tr><th>Path</th>'
            '<th>Change</th><th>Why</th></tr></thead><tbody>%s</tbody></table></div>'
            % "".join(rows))


def section_html(key, heading, plan):
    entries = plan.get(key)
    if not entries:
        return ""
    if key == "steps":
        inner = steps_html(entries)
    elif key == "files":
        inner = files_html(entries)
    else:
        inner = bullets(entries, ordered=key == "questions")
    css = ' class="ask"' if key == "questions" else ""
    return '<section%s><h2>%s</h2>%s</section>' % (css, heading, inner)


def dump(plan):
    return json.dumps(plan, indent=2, sort_keys=True, ensure_ascii=False).replace(
        "<", "\\u003c")


def render(plan):
    head = ['<div class="head"><h1>%s</h1>' % pagekit.escape(plan["title"])]
    summary = facts(plan)
    if summary:
        head.append('<p class="facts">%s</p>' % summary)
    head.append("</div>")
    if plan.get("escalation"):
        head.append('<div class="alert"><strong>Escalation.</strong> %s</div>'
                    % inline(plan["escalation"]))
    body = "\n".join(head + [section_html(key, heading, plan)
                             for key, heading in SECTIONS if plan.get(key)])
    return pagekit.page("plan", plan["title"], body, [(BLOCK_ID, dump(plan))])


def text_lines(key, heading, plan):
    entries = plan.get(key)
    if not entries:
        return []
    lines = ["", "## %s" % heading]
    if key == "steps":
        for index, step in enumerate(entries, start=1):
            lines.append("%d. **%s**" % (index, step["title"]))
            if step.get("detail"):
                lines.append("   %s" % step["detail"])
            if step.get("files"):
                lines.append("   files: %s" % ", ".join("`%s`" % path
                                                       for path in step["files"]))
    elif key == "files":
        for entry in entries:
            why = ": %s" % entry["why"] if entry.get("why") else ""
            lines.append("- `%s` (%s)%s" % (entry["path"], CHANGE_LABEL[entry["change"]],
                                            why))
    elif key == "questions":
        lines.extend("%d. %s" % (index, entry)
                     for index, entry in enumerate(entries, start=1))
    else:
        lines.extend("- %s" % entry for entry in entries)
    return lines


def render_text(plan):
    lines = ["# %s" % plan["title"]]
    summary = facts(plan, text=True)
    if summary:
        lines.append(summary)
    if plan.get("escalation"):
        lines += ["", "**Escalation.** %s" % plan["escalation"]]
    for key, heading in SECTIONS:
        lines += text_lines(key, heading, plan)
    return "\n".join(lines) + "\n"


def load(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle), []
    except OSError as error:
        return None, ["cannot read %s: %s" % (path, error)]
    except ValueError as error:
        return None, ["%s is not valid JSON: %s" % (path, error)]


def items(page_path):
    with open(page_path, encoding="utf-8") as handle:
        page = handle.read()
    opener = '<script type="application/json" id="%s">' % BLOCK_ID
    start = page.find(opener)
    if start < 0:
        print("%s carries no plan block" % page_path, file=sys.stderr)
        return 1
    start += len(opener)
    sys.stdout.write(dump(json.loads(page[start:page.find("</script>", start)])) + "\n")
    return 0


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "rules":
        print(RULES.strip())
        return 0
    if len(sys.argv) > 1 and sys.argv[1] == "schema":
        print(json.dumps(SCHEMA, indent=2))
        return 0
    if len(sys.argv) > 2 and sys.argv[1] == "items":
        return items(sys.argv[2])
    parser = argparse.ArgumentParser(prog="render-plan.py")
    parser.add_argument("plan")
    parser.add_argument("out", nargs="?")
    parser.add_argument("--text", action="store_true")
    args = parser.parse_args()
    if not args.text and not args.out:
        parser.error("name the page to write, or pass --text")
    plan, problems = load(args.plan)
    if not problems:
        problems = validate(plan)
    if problems:
        print("%s is not a plan the page can render:" % args.plan, file=sys.stderr)
        for problem in problems:
            print("  " + problem, file=sys.stderr)
        return 2
    if args.text:
        sys.stdout.write(render_text(plan))
        return 0
    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write(render(plan))
    print(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
