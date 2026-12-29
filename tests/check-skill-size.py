#!/usr/bin/env python3
import glob
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from profile_discovery import REPO, discover, names, unreadable_skills, vacuous

BUDGET = 20_000
BESIDE_BUDGET = 30_000
SMALLER = {'autopilot': 14_000, 'fix-linear': 14_000, 'fix-freeform': 14_000}
DESCRIPTION_LIMIT = 1_536
LARGER = {
    'fix-feedback': 51_500,
    'review-code': 49_500,
    'plan-tasks': 35_000,
    'changes-description': 26_000,
    'reflect-week': 24_000,
}
BUDGETS = {**LARGER, **SMALLER}
FENCE = re.compile(r'^\s*(?:```|~~~)')
FOOTER = re.compile(r'^## Next\n+[^\s#<](?:(?!^#).)*\Z', re.M | re.S)
NO_FOOTER = {'autopilot/amend.md', 'autopilot/filing.md', 'autopilot/multi-ticket.md',
             'fix-freeform/fallback.md', 'fix-linear/fallback.md'}
FRONTMATTER = re.compile(r'\A---\n(.*?)\n---\n', re.S)
DESCRIPTION = re.compile(r'^description: *(\S.*)$', re.M)
STEP_ROW = re.compile(r'^\| `([a-z-]+\.md)` \|', re.M)
INSTALLED_PATH = re.compile(r'(?:~|\$HOME|\$\{HOME\})/\.claude/((?:(?:skills|tools)(?:/[\w-]+)+|scripts|hooks)/[\w-]+\.(?:md|py|js|sh|html))\b')
JOINED_PATH = re.compile(r"""["'](scripts|hooks)["'],\s*["']([\w-]+\.(?:md|py|js|sh|html))["']""")
SIZED = ('skills/*.md', 'skills/*/*.md')
KINDS = ('py', 'js', 'sh', 'html')
SCRIPT_PATTERNS = [f'{folder}/**/*.{kind}' for folder in ('skills', 'hooks', 'scripts') for kind in KINDS]
NAMING = (*SIZED, 'hooks/AGENTS.md', 'settings.json', 'environment.json.example', *SCRIPT_PATTERNS)

RULES = f"""tests/check-skill-size.py

  every SKILL.md stays under {BUDGET:,} characters, or under its own entry in
  LARGER or SMALLER, and every other .md file in a skill's folder stays under
  {BESIDE_BUDGET:,}.

  a skill is loaded whole when it is invoked, and Claude Code keeps only its
  start when a long session is summarized. that was the first 20,000 characters
  on 2.1.334 to 2.1.339, and the first 60,000 on 2.1.341 to 2.1.358. its docs
  still say 5,000 tokens, which is 20,000 at 4 characters each. the measurement
  is in docs/rationale/autopilot.md, under "What a summary keeps of a skill". so
  length costs twice, and the end of a long skill is what a long run loses. #145
  cut autopilot from 226,305 bytes to 202,119, and twenty days later it was back
  at 221,429, because nothing measured it.

  LARGER holds the skills that are over the general budget today, each a little
  above its present size. lower an entry when a skill shrinks. do not raise one
  to make room: move a step that only some runs reach into a file beside
  SKILL.md, and the history into docs/rationale/. every entry is under 60,000,
  so these skills survive a summary whole on 2.1.341 to 2.1.358, and are cut
  where the older limit applies. an entry whose skill fits the general budget,
  or no longer exists, fails, so the table cannot go stale.

  SMALLER holds autopilot, fix-linear and fix-freeform, whose SKILL.md is the
  rules and the step table, with the steps in files beside it. 14,000 is under
  both limits, so the whole file survives a summary. each SKILL.md has a table
  row for each file beside it and for no other, because no run opens a step
  that the table leaves out, and a row with no file behind it is a dead end. a
  link whose target is gone is no file, and a name in the prose is no row. a
  skill in SMALLER that no profile ships fails too.

  a .md, .py, .js, .sh or .html file of any skill, a .py, .js, .sh or .html
  file in hooks/ or scripts/, settings.json, environment.json.example,
  skills/AGENTS.md and hooks/AGENTS.md name a file of one of those types by its
  path under ~/.claude/skills/<skill>/, ~/.claude/scripts/, ~/.claude/hooks/ or
  ~/.claude/tools/<tool>/, with ~, $HOME or ${{HOME}} in front. code also names
  one in scripts/ or hooks/ as two quoted parts, "scripts", "<file>", the way
  os.path.join takes them. each one exists, because a run opens or runs the file
  by that path. a tool file is looked for in the root tools/ folder, and any
  other in the same profile. a file that the user writes is skipped: the root
  .gitignore has a line for it that reads
  profiles/*/.claude/skills/<skill>/<file>, or a line for its folder that ends
  in /. a * in a line stands for any text without a /, as in git. any other
  line must match the whole path. this half also runs over a planted tree on
  every run, because no real file names a missing path, so without that tree it
  could go and the suite stay green. NOT caught: a path with a placeholder in
  it, such as ~/.claude/skills/<skill>/workflow.js, a path that code builds in
  another way, such as from the script's own folder, and a path in a .md file in
  a folder below a skill's own, where a skill keeps the user's data.

  each file beside the SKILL.md of a skill in SMALLER ends with a "## Next"
  section that has text in it, and no heading comes after that one. a line in a
  fenced code block is never a heading. the section says which file the run
  opens next, and other checks end their last slice there. NO_FOOTER holds the
  files that end without one, and an entry that has the section, or that no
  profile ships, fails. a section lost from one copy already failed
  check-profile-transform.sh, and one lost from every copy failed nothing. NOT
  caught: a section that names the wrong step.

  every SKILL.md also carries a frontmatter description, of at most
  {DESCRIPTION_LIMIT:,} characters, which is where Claude Code cuts it. without
  one the listing shows only the title, which does not say when to use the
  skill.

  the skills come from every profile discover("skills") finds, and the largest
  copy of a skill is the one an entry is judged against. a linked file has no
  budget here, since the file it points at is measured in its own profile. the
  paths it names are looked for in the profile that holds the link, because a
  run reads it there. the path half covers every profile names() finds, because
  a profile that links its skills still ships its own environment.json.example.
  so a dead path in a linked file is reported once for each profile that reaches
  it. a link with no file behind it fails, and so does a file that cannot be
  read, by name.
"""


def fenced_mask(lines):
    mask = [False] * len(lines)
    inside = False
    for i, line in enumerate(lines):
        if FENCE.match(line):
            mask[i] = True
            inside = not inside
            continue
        mask[i] = inside
    return mask


def has_footer(text):
    lines = text.split('\n')
    return FOOTER.search('\n'.join('(code)' if fenced else line for line, fenced in zip(lines, fenced_mask(lines))))


def profile_files(root, base, patterns):
    return sorted(os.path.relpath(path, root) for pattern in patterns
                  for path in glob.glob(os.path.join(root, base, pattern), recursive=True))


def ignores(line, entry):
    pattern = re.escape(line).replace(r'\*', '[^/]*')
    return re.fullmatch(f'{pattern}.*' if line.endswith('/') else pattern, entry)


def path_problems(root, base, ignored, unreadable):
    for label in profile_files(root, base, NAMING):
        if label in unreadable:
            continue
        try:
            with open(os.path.join(root, label), encoding='utf-8') as handle:
                text = handle.read()
        except OSError as error:
            yield f'{label}: cannot read it ({error.strerror})'
            continue
        named = {*INSTALLED_PATH.findall(text), *map('/'.join, JOINED_PATH.findall(text))}
        for file in sorted(named):
            target = file if file.startswith('tools/') else f'{base}/{file}'
            entry = f'profiles/*/.claude/{file}'
            if any(ignores(line, entry) for line in ignored):
                continue
            if not os.path.isfile(os.path.join(root, target)):
                yield f'{label}: names ~/.claude/{file}, and {target} does not exist'


def plant(root, label, text=''):
    path = os.path.join(root, label)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)


def planted_problems():
    here = ('hooks/here.py', 'scripts/here.sh', 'skills/one/assets/here.html', 'tools/kit/here.js')
    gone = [*(file.replace('here', 'gone') for file in here), 'hooks/joined.py', 'scripts/joined.sh']
    forms = {'hooks/gone.py': '$HOME/.claude/hooks/gone.py', 'scripts/gone.sh': '${HOME}/.claude/scripts/gone.sh',
             'hooks/joined.py': '"hooks", "joined.py"', 'scripts/joined.sh': '"scripts", "joined.sh"'}
    text = '\n'.join(forms.get(file, f'~/.claude/{file}')
                     for file in (*here, *gone, 'skills/one/mine.md', 'skills/one/mine/notes.md',
                                  'skills/one/any.md', 'skills/one/any/notes.md'))
    ignored = [f'profiles/*/.claude/{line}'
               for line in ('scripts/gone', 'skills/*/gone.html', 'skills/one/mine.md', 'skills/one/mine/',
                            'skills/*/any.md', 'skills/*/any/')]
    read = ('settings.json', 'environment.json.example', 'hooks/AGENTS.md', 'hooks/run.py', 'scripts/run.sh',
            'skills/AGENTS.md', 'skills/one/run.js', 'skills/one/run.sh', 'skills/one/scripts/run.py',
            'skills/one/assets/page.html')
    with tempfile.TemporaryDirectory() as root:
        for file in here:
            plant(root, file if file.startswith('tools/') else f'base/{file}')
        plant(root, 'other/scripts/gone.sh')
        plant(root, 'other/skills/one/SKILL.md', text)
        for file in read:
            plant(root, f'base/{file}', text)
        os.symlink('nowhere.md', os.path.join(root, 'base/skills/one/dead.md'))
        os.symlink('../../../other/skills/one/SKILL.md', os.path.join(root, 'base/skills/one/linked.md'))
        found = sorted(line.split(', ')[0] for line in path_problems(root, 'base', ignored, {}))
    want = sorted(['base/skills/one/dead.md: cannot read it (No such file or directory)',
                   *(f'base/{label}: names ~/.claude/{file}' for label in (*read, 'skills/one/linked.md')
                     for file in gone)])
    if found != want:
        yield f'on the planted skill tree, the path check found {found}, and it should find {want}'


def main(argv):
    if argv[1:] == ['rules']:
        print(RULES, end='')
        return 0
    if argv[1:]:
        print('usage: tests/check-skill-size.py [rules]', file=sys.stderr)
        return 2
    problems = []
    largest = {}
    unfooted = set()
    with open(os.path.join(REPO, '.gitignore'), encoding='utf-8') as handle:
        ignored = set(handle.read().splitlines())
    for profile in names():
        problems.extend(path_problems(REPO, f'profiles/{profile}/.claude', ignored, unreadable_skills(profile)))
    profiles = discover('skills')
    if not profiles:
        problems.append(vacuous('skills'))
    for profile in profiles:
        base = f'profiles/{profile}/.claude'
        unreadable = unreadable_skills(profile)
        problems.extend(unreadable.values())
        for label in profile_files(REPO, base, SIZED):
            if label in unreadable:
                continue
            path = os.path.join(REPO, label)
            skill, name = label.split('/')[-2:]
            if skill == 'skills' or os.path.islink(path):
                continue
            with open(path, encoding='utf-8') as handle:
                text = handle.read()
            budget = BUDGETS.get(skill, BUDGET) if name == 'SKILL.md' else BESIDE_BUDGET
            if len(text) > budget:
                problems.append(f'{label}: {len(text):,} characters, over its {budget:,} budget. move a '
                                f'step that only some runs reach into a file beside SKILL.md, and '
                                f'history into docs/rationale/')
            if name != 'SKILL.md':
                if skill in SMALLER and not has_footer(text):
                    unfooted.add(f'{skill}/{name}')
                    if f'{skill}/{name}' not in NO_FOOTER:
                        problems.append(f'{label}: does not end with a "## Next" section that has text in it')
                continue
            if skill in SMALLER:
                named = set(STEP_ROW.findall(text))
                beside = glob.glob(os.path.join(os.path.dirname(path), '*.md'))
                shipped = {os.path.basename(one) for one in beside if os.path.isfile(one)} - {name}
                for file in sorted(shipped - named):
                    problems.append(f'{label}: no table row names {file}, so no run opens it')
                for file in sorted(named - shipped):
                    problems.append(f'{label}: a table row names {file}, which is not in its folder')
            largest[skill] = max(largest.get(skill, 0), len(text))
            head = FRONTMATTER.match(text)
            description = DESCRIPTION.search(head.group(1)) if head else None
            if not description:
                problems.append(f'{label}: no description in its frontmatter, so the skill list shows '
                                f'only the title')
            elif len(description.group(1)) > DESCRIPTION_LIMIT:
                problems.append(f'{label}: a {len(description.group(1)):,}-character description, cut at '
                                f'{DESCRIPTION_LIMIT:,}')
    for skill in LARGER:
        if largest.get(skill, 0) <= BUDGET:
            problems.append(f'LARGER names {skill}, whose largest copy is {largest.get(skill, 0):,} '
                            f'characters. remove the entry')
    for file in sorted(NO_FOOTER - unfooted):
        problems.append(f'NO_FOOTER names {file}, which has a "## Next" section or which no profile ships. '
                        f'remove the entry')
    for skill in sorted(SMALLER.keys() - largest.keys()):
        problems.append(f'SMALLER names {skill}, which no profile ships. remove the entry')
    problems += planted_problems()
    for skill, size in sorted(largest.items()):
        print(f'ok  {skill}: {size:,} of {BUDGETS.get(skill, BUDGET):,}' if size <= BUDGETS.get(skill, BUDGET)
              else f'over  {skill}: {size:,}')
    for problem in problems:
        print(f'FAIL  {problem}', file=sys.stderr)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
