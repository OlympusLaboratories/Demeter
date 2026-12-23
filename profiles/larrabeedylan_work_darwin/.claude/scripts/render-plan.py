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
KINDS = ("mechanical", "judgement")
CHANGE_TONE = {"add": "ok", "modify": "idle", "delete": "alarm"}
CHANGE_LABEL = {"add": "added", "modify": "modified", "delete": "deleted"}
KIND_TONE = {"mechanical": "idle", "judgement": "flight"}

PLAIN = ("Write for a reader who has not seen the code: name no step number, skill, "
         "flag or function without a plain description beside it.")
SOURCED = "Every number and claim comes from the code, the ticket or a command you ran."
UNKNOWN = "When a cost, impact or follow-up is not known, write \"not known\"."

SCHEMA = {
    "title": {"type": "text", "required": True, "max": 90,
              "hint": "Name the change as a plain noun phrase. Do not start it with "
                      "\"Plan:\" or the ticket id: the page shows both elsewhere."},
    "repo": {"type": "text", "max": 100, "hint": "The repository as owner/name."},
    "branch": {"type": "text", "max": 120, "hint": "The branch the work lands on."},
    "base": {"type": "text", "max": 120, "hint": "The branch the work starts from."},
    "branch_mode": {"type": "choice", "choices": list(MODES),
                    "hint": "new for a new branch off base, default for straight onto "
                            "the default branch."},
    "revision": {"type": "int", "min": 1, "max": 99,
                 "hint": "1 for the first plan, one higher for each revision asked for."},
    "ticket": {"type": "object", "hint": "The ticket the change closes, when there is one.",
               "fields": {
                   "id": {"type": "text", "required": True, "max": 40,
                          "hint": "The ticket identifier."},
                   "url": {"type": "url", "max": 300, "hint": "The ticket's http(s) link."},
                   "title": {"type": "text", "max": 120, "hint": "The ticket's own title."},
               }},
    "escalation": {"type": "text", "max": 400,
                   "hint": "Only when a branch condition fired: what fired and what it "
                           "changes for the reader, in plain words. " + PLAIN},
    "approving": {"type": "list", "required": True, "min": 1, "max": 4,
                  "item": {"type": "text", "max": 300},
                  "hint": "One line each: what changes, any behaviour the reader will "
                          "notice, and what it costs. " + PLAIN + " " + SOURCED + " "
                          + UNKNOWN},
    "after_merge": {"type": "text", "required": True, "max": 300,
                    "hint": "What the reader must do after the merge, as an action or a "
                            "command, or the word \"nothing\". " + UNKNOWN},
    "questions": {"type": "list", "max": 6, "item": {"type": "text", "max": 300},
                  "hint": "Only a question the reader must answer before the work can "
                          "start, one per entry. A default you can take goes in "
                          "decisions."},
    "problem": {"type": "object", "required": True,
                "hint": "The problem as it stands before the change.",
                "fields": {
                    "today": {"type": "text", "required": True, "max": 400,
                              "hint": "What happens now, in one or two sentences. "
                                      + PLAIN},
                    "cause": {"type": "text", "required": True, "max": 400,
                              "hint": "Why it happens, traced to the code or the ticket. "
                                      "If the cause is not proven, say so. " + PLAIN},
                    "evidence": {"type": "list", "max": 5,
                                 "item": {"type": "text", "max": 300},
                                 "hint": "One fact per entry that shows the problem: a "
                                         "file and line, a command and its output, or a "
                                         "ticket quote. " + SOURCED},
                }},
    "requirements": {"type": "list", "max": 8,
                     "hint": "Only on a --spec run: what the finished change must do, "
                             "most important first. " + PLAIN,
                     "item": {"type": "object", "fields": {
                         "requirement": {"type": "text", "required": True, "max": 300,
                                         "hint": "One behaviour the change must have, in one "
                                                 "sentence that can be true or false. Name "
                                                 "what is required, never how it is built."},
                         "accept": {"type": "list", "required": True, "min": 1, "max": 4,
                                    "item": {"type": "text", "max": 300},
                                    "hint": "One acceptance criterion per entry: a starting "
                                            "state, an action and the exact result, so that "
                                            "two people who run it agree on pass or fail."},
                     }}},
    "approach": {"type": "list", "required": True, "min": 1, "max": 3,
                 "item": {"type": "text", "max": 600},
                 "hint": "One to three short paragraphs on what the change does, in the "
                         "order it happens. " + PLAIN},
    "rejected": {"type": "list", "max": 3, "hint": "An approach you weighed and did not take.",
                 "item": {"type": "object", "fields": {
                     "option": {"type": "text", "required": True, "max": 200,
                                "hint": "The approach, in a few words."},
                     "why": {"type": "text", "required": True, "max": 300,
                             "hint": "The concrete reason it lost, in one sentence."},
                 }}},
    "decisions": {"type": "list", "max": 6,
                  "hint": "A choice the request left open that you settled yourself.",
                  "item": {"type": "object", "fields": {
                      "question": {"type": "text", "required": True, "max": 200,
                                   "hint": "The open choice, as the reader would put it."},
                      "chose": {"type": "text", "required": True, "max": 200,
                                "hint": "What you chose."},
                      "alternative": {"type": "text", "required": True, "max": 200,
                                      "hint": "The option you did not choose, and what it "
                                              "would have meant."},
                  }}},
    "out_of_scope": {"type": "list", "max": 8, "item": {"type": "text", "max": 300},
                     "hint": "Something the reader might expect this change to touch that "
                             "it does not, with the reason in a few words."},
    "risks": {"type": "list", "max": 8, "item": {"type": "text", "max": 300},
              "hint": "What could go wrong after the merge and how you would notice. "
                      "Leave the field out rather than list a generic risk."},
    "verification": {"type": "list", "max": 8,
                     "hint": "How the reader can tell the change worked.",
                     "item": {"type": "object", "fields": {
                         "check": {"type": "text", "required": True, "max": 200,
                                   "hint": "A command to run, or a thing to look at."},
                         "expected": {"type": "text", "required": True, "max": 200,
                                      "hint": "The exact result that shows it worked: an "
                                              "exit status, a count or a line of output."},
                     }}},
    "findings": {"type": "list", "max": 8, "item": {"type": "text", "max": 400},
                 "hint": "A fact the code already establishes that the work relies on, "
                         "with the file it comes from."},
    "steps": {"type": "list", "required": True, "min": 1, "max": 12,
              "hint": "The implementer's work order, in the order it is done.",
              "item": {"type": "object", "fields": {
                  "title": {"type": "text", "required": True, "max": 90,
                            "hint": "The edit, as an imperative."},
                  "kind": {"type": "choice", "required": True, "choices": list(KINDS),
                           "hint": "mechanical only when the step states the exact old and "
                                   "new text or the exact command; judgement otherwise, "
                                   "and when in doubt."},
                  "detail": {"type": "text", "max": 600,
                             "hint": "The exact paths, the exact edit and the command that "
                                     "shows it worked, literal enough that a smaller model "
                                     "could carry it out."},
                  "files": {"type": "list", "max": 12, "item": {"type": "text", "max": 200},
                            "hint": "Every path the step touches."},
              }}},
    "files": {"type": "list", "max": 40, "hint": "Every path the change touches.",
              "item": {"type": "object", "fields": {
                  "path": {"type": "text", "required": True, "max": 200,
                           "hint": "The path from the repository root."},
                  "change": {"type": "choice", "required": True, "choices": list(CHANGES),
                             "hint": "add, modify or delete."},
                  "why": {"type": "text", "max": 300, "hint": "Why this path changes."},
              }}},
}

HEADINGS = {
    "approving": "You are approving",
    "questions": "Open questions",
    "problem": "The problem",
    "requirements": "Requirements",
    "approach": "The approach",
    "decisions": "Decisions I took for you",
    "out_of_scope": "Not changing",
    "risks": "Risks",
    "verification": "How you will know it worked",
    "findings": "What the code already says",
    "steps": "Steps",
    "files": "Files",
}
SECTIONS = ("approving", "questions", "problem", "requirements", "approach", "decisions",
            "out_of_scope", "risks", "verification")
DETAIL = ("findings", "steps", "files")
SUMMARY = "Implementation detail for the implementer (steps and files)"
DECISION_COLUMNS = (("question", "Question"), ("chose", "I chose"),
                    ("alternative", "Alternative"))
CHECK_COLUMNS = (("check", "Check"), ("expected", "Expected"))

CODE = re.compile(r"`([^`\n]+)`")
RUN = re.compile(r"\\.|`+")
SWALLOWS = re.compile(r"[\[$]|(?:://|www\.)\S*`", re.IGNORECASE)
LINK = re.compile(r"https?://[^\s<>\"'`]*[^\s<>\"'`.,;:!?)\]]")
URL = re.compile(r"^https?://\S+$")
PLAN_PREFIX = re.compile(r"^\s*plan(?:\s*:|\s+[-–—])", re.IGNORECASE)

RULES = """
render-plan.py - the implementation plan page, rendered from one JSON document

  render-plan.py <plan>.json <plan>.html    write the page, print its path
  render-plan.py <plan>.json --text         print the terminal copy of the same plan
  render-plan.py <plan>.json --requirements
                                           print the requirements as one closed <details>
                                           block for a change description, or nothing when
                                           the plan has none
  render-plan.py schema                     print the accepted fields, their limits and
                                            a hint on what to write in each
  render-plan.py items <plan>.html          print the plan JSON a page carries
  render-plan.py rules                      print this

the page is written for the person approving the plan. it opens on what they are
approving and what they must do after the merge, then the open questions, the
problem as it is today and its cause, the requirements and their acceptance
criteria when the run asked for them, the approach and what was rejected, the
decisions taken for them, what is not changing, the risks, and how they will know
it worked. the implementer's steps, files and findings sit last, in one section
that is closed until opened.

three rules hold for every sentence a reader sees:
  no internal vocabulary the reader has not used - a step number, a skill name or
  a checklist id - unless a plain description stands beside it.
  a number or a claim comes from the code, the ticket or a command that was run,
  or it is left out.
  a cost, impact or follow-up that is not known is written "not known".

the page is a pure function of the JSON. no clock, locale, environment or hash order
reaches it, so the same document renders the same bytes on every machine.

the document is validated before anything is written. an unknown field, a wrong type,
a missing required field, a value outside its choices, a value over its length cap,
and a title that starts with "Plan:" or the ticket id are each refused, every problem
is listed, and the exit status is 2. the caps keep every plan the same shape: a
refusal means shorten the plan, never raise the cap. the hints `schema` prints are
guidance and are never validated.

text is plain. `backticks` become code and an http(s) url becomes a link; every other
character is escaped, so markdown, html and javascript: urls arrive inert.

sections render in one fixed order and an empty optional section is left out. lists
keep the order they were written in. --text prints the same sections in the same
order as markdown. --requirements puts each value on one line and escapes every <
outside a plain `code` span, so a value can never close the block it sits in. a <
inside code stays escaped when a renderer could read the backticks another way.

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


def check_title(document, problems):
    title = document.get("title")
    if not isinstance(title, str):
        return
    if PLAN_PREFIX.match(title):
        problems.append("title starts with \"Plan\"; the page already says it is a plan")
    ticket = document.get("ticket")
    ident = ticket.get("id") if isinstance(ticket, dict) else None
    if isinstance(ident, str) and ident.strip() and \
            title.strip().lower().startswith(ident.strip().lower()):
        problems.append("title starts with the ticket id; the facts line already "
                        "carries it")


def validate(document):
    problems = []
    check_fields(document, SCHEMA, "", problems)
    if isinstance(document, dict):
        check_title(document, problems)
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


def requirements_html(entries):
    return '<ol class="prose">%s</ol>' % "".join(
        "<li>%s%s</li>" % (inline(entry["requirement"]), bullets(entry["accept"]))
        for entry in entries)


def lead(label, text):
    return "<p><strong>%s</strong> %s</p>" % (label, inline(text))


def table_html(rows, columns):
    head = "".join("<th>%s</th>" % label for _, label in columns)
    body = "".join("<tr>%s</tr>" % "".join(
        '<td data-label="%s">%s</td>' % (label, inline(row[key])) for key, label in columns)
        for row in rows)
    return ('<div class="wrap"><table class="pairs"><thead><tr>%s</tr></thead>'
            '<tbody>%s</tbody></table></div>' % (head, body))


def steps_html(steps):
    rows = []
    for index, step in enumerate(steps, start=1):
        body = ["<h3>%s %s</h3>" % (inline(step["title"]),
                                    pagekit.chip(KIND_TONE[step["kind"]], step["kind"]))]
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


def inner_html(key, plan):
    value = plan[key]
    if key == "approving":
        return bullets(value) + '<p class="after"><strong>After the merge:</strong> %s</p>' \
            % inline(plan["after_merge"])
    if key == "problem":
        parts = [lead("Today.", value["today"]), lead("Cause.", value["cause"])]
        if value.get("evidence"):
            parts.append(bullets(value["evidence"]))
        return "".join(parts)
    if key == "requirements":
        return requirements_html(value)
    if key == "approach":
        return "".join(["<p>%s</p>" % inline(paragraph) for paragraph in value] + [
            "<p><strong>Rejected:</strong> %s — %s</p>" % (inline(entry["option"]),
                                                          inline(entry["why"]))
            for entry in plan.get("rejected", ())])
    if key == "decisions":
        return table_html(value, DECISION_COLUMNS)
    if key == "verification":
        return table_html(value, CHECK_COLUMNS)
    if key == "steps":
        return steps_html(value)
    if key == "files":
        return files_html(value)
    return bullets(value, ordered=key == "questions")


SECTION_CLASS = {"approving": ' class="approve"', "questions": ' class="ask"'}


def section_html(key, plan):
    return "<section%s><h2>%s</h2>%s</section>" % (SECTION_CLASS.get(key, ""),
                                                   HEADINGS[key], inner_html(key, plan))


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
    body = head + [section_html(key, plan) for key in SECTIONS if plan.get(key)]
    detail = [section_html(key, plan) for key in DETAIL if plan.get(key)]
    body.append('<details class="detail"><summary>%s</summary>\n%s\n</details>'
                % (SUMMARY, "\n".join(detail)))
    return pagekit.page("plan", plan["title"], "\n".join(body), [(BLOCK_ID, dump(plan))])


def cell(text):
    return " ".join(text.split()).replace("|", "\\|")


def table_lines(rows, columns):
    return (["| %s |" % " | ".join(label for _, label in columns),
             "|" + "---|" * len(columns)]
            + ["| %s |" % " | ".join(cell(row[key]) for key, _ in columns) for row in rows])


def text_body(key, plan):
    value = plan[key]
    if key == "approving":
        return ["- %s" % entry for entry in value] + [
            "", "**After the merge:** %s" % plan["after_merge"]]
    if key == "problem":
        lines = ["**Today.** %s" % value["today"], "", "**Cause.** %s" % value["cause"]]
        if value.get("evidence"):
            lines += [""] + ["- %s" % entry for entry in value["evidence"]]
        return lines
    if key == "requirements":
        lines = []
        for index, entry in enumerate(value, start=1):
            lines.append("%d. %s" % (index, entry["requirement"]))
            lines += ["   - %s" % criterion for criterion in entry["accept"]]
        return lines
    if key == "approach":
        lines = []
        for paragraph in value:
            lines += [paragraph, ""]
        lines += ["**Rejected:** %s — %s" % (entry["option"], entry["why"])
                  for entry in plan.get("rejected", ())]
        return lines if lines[-1] else lines[:-1]
    if key == "decisions":
        return table_lines(value, DECISION_COLUMNS)
    if key == "verification":
        return table_lines(value, CHECK_COLUMNS)
    if key == "steps":
        lines = []
        for index, step in enumerate(value, start=1):
            lines.append("%d. **%s** (%s)" % (index, step["title"], step["kind"]))
            if step.get("detail"):
                lines.append("   %s" % step["detail"])
            if step.get("files"):
                lines.append("   files: %s" % ", ".join("`%s`" % path
                                                       for path in step["files"]))
        return lines
    if key == "files":
        return ["- `%s` (%s)%s" % (entry["path"], CHANGE_LABEL[entry["change"]],
                                   ": %s" % entry["why"] if entry.get("why") else "")
                for entry in value]
    if key == "questions":
        return ["%d. %s" % (index, entry) for index, entry in enumerate(value, start=1)]
    return ["- %s" % entry for entry in value]


def render_text(plan):
    lines = ["# %s" % plan["title"]]
    summary = facts(plan, text=True)
    if summary:
        lines.append(summary)
    if plan.get("escalation"):
        lines += ["", "**Escalation.** %s" % plan["escalation"]]
    for key in SECTIONS:
        if plan.get(key):
            lines += ["", "## %s" % HEADINGS[key]] + text_body(key, plan)
    lines += ["", "## %s" % SUMMARY]
    for key in DETAIL:
        if plan.get(key):
            lines += ["", "### %s" % HEADINGS[key]] + text_body(key, plan)
    return "\n".join(lines) + "\n"


def fold_line(value):
    text = " ".join(value.split())
    out, done, at, settled = "", 0, 0, 0
    while True:
        opener = RUN.search(text, at)
        if not opener or SWALLOWS.search(text[settled:opener.end()]):
            return out + text[done:].replace("<", "&lt;")
        at = opener.end()
        run = opener.group()
        closer = run[0] == "`" and re.compile("(?<!`)%s(?!`)" % run).search(text, at)
        if not closer:
            continue
        code = text[at:closer.start()]
        if run == "`" and code[-1] != "\\":
            out += text[done:at].replace("<", "&lt;") + code
            done = closer.start()
        at = settled = closer.end()


def render_fold(plan):
    entries = [{"requirement": fold_line(entry["requirement"]),
                "accept": [fold_line(criterion) for criterion in entry["accept"]]}
               for entry in plan.get("requirements", ())]
    if not entries:
        return ""
    return "<details>\n<summary>%s (%d)</summary>\n\n%s\n\n</details>\n" % (
        HEADINGS["requirements"], len(entries),
        "\n".join(text_body("requirements", {"requirements": entries})))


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
    parser.add_argument("--requirements", action="store_true")
    args = parser.parse_args()
    if not args.text and not args.requirements and not args.out:
        parser.error("name the page to write, or pass --text or --requirements")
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
    if args.requirements:
        sys.stdout.write(render_fold(plan))
        return 0
    with open(args.out, "w", encoding="utf-8") as handle:
        handle.write(render(plan))
    print(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
