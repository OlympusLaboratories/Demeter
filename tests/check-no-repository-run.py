#!/usr/bin/env python3
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, merge_claim_label, vacuous

FIX_SKILLS = {'fix-linear': 'ticket', 'fix-freeform': 'request'}
OTHER_SKILLS = ('autopilot', 'pause', 'unpause')
LONGEST_CHAIN = 8

FENCE = re.compile(r'^\s*(`{3,}|~{3,})(.*)$')
UNIT_START = re.compile(r'^\s*(?:[-*+] |\d+\. |#{1,6} |\||>|<!--)')
SENTENCE_END = re.compile(r'(?<=[.?!])\s+(?=[A-Z*`])')
ASKS = re.compile(r'\bask(?:s|ed|ing)?\b|\bAskUserQuestion\b|\bquestions?\b|\?[*`"]*$', re.I)
BAN = re.compile(r"""(?:\b(?:never|(?:do|does|must|should|may|can)\ not|don't|cannot)\ (?:(?:even|ever)\ )?
                       (?:ask|(?:use|call|send|open|put|show|raise|pose|add|make|start|print)\ (?:\S+\ ){0,3}?`?(?:AskUserQuestion|questions?))
                     |\b(?:nothing|none|no\ \w+)(?:\ \w+){0,3}\ asks
                     |\bask(?:s|ed|ing)?\ no(?:thing|\ questions?)
                     |\bno\ questions?
                     |\b(?:AskUserQuestion`?|questions?)\ (?:is|are|must)\ (?:never|not)
                     )\b(?:(?!\b(?:but|instead|unless|except|ask|asks|asking)\b)[^.,;:])*""", re.I | re.X)
CHECKOUT_CHOICE = re.compile(r'\bwhich (?:checkout|repository|repo|one to use)\b|\b(?:checkout|repository|repo) to (?:use|work in)\b'
                             r'|\bask(?:s|ed|ing)? (?:the user )?(?:for|about) (?:a|an|the|its|another) (?:checkout|repository|repo)\b', re.I)
STEP_0_STOP = re.compile(r'\bstop\b[^.]*\b(?:checkout|repository|create nothing)\b|\bcreated? nothing\b|\bcannot move to a checkout\b', re.I)
GIT_COMMAND = re.compile(r'(?<![\w.-])git(?:[ \t]+(?:-[Cc][ \t]+(?:<[^>]*>|\S+)|-\S+))*[ \t]+([a-z][\w-]*)')
NEEDS_NO_TREE = ('clone', 'config', 'help', 'init', 'version')
TREE_GUARD = re.compile(r'(?:outside every repository|the shell does not stand in it)\b[^.]*\bskip\b', re.I)

QUESTIONS = (
    '- **The line names no repository**, such as `none, on the Pi`: ask with `AskUserQuestion` which checkout to use, and always offer `Stop`.',
    '- **Several printed**: ask with `AskUserQuestion` which one to use, and always offer `Stop`.',
    'Never ask twice: ask the user for a checkout now.',
    '- **Several printed**: ask with `AskUserQuestion`\n  which one to use, and always offer `Stop`.',
    'Ask with\n`AskUserQuestion` which\ncheckout to use.',
    'Ask the user one thing:\n\n- which checkout to use, or `Stop`.',
    'Use the dialog. Which checkout is the right one?',
    'Never guess the repository to use: ask with `AskUserQuestion`.',
    'When the run does not know it, ask which checkout to use.',
    'Do not guess but ask the user which checkout to use.',
    '```bash\n~~~\n```\n\nAsk which checkout to use.',
    '~~~\n```\n~~~\n\nAsk which checkout to use.',
    '````\n```\n````\n\nAsk which checkout to use.',
)
ONLY_QUESTION = '- **Nothing above gives the repository, or several repositories are left**: only now, ask'
BANS = (
    '**Nothing here asks for a checkout, and nothing here stops for the lack of one.**',
    '**Never ask here which checkout to use**: Step 2 settles that.',
    'Do not use `AskUserQuestion` to learn which checkout to use.',
    'Never put a question about\nwhich checkout to use in a dialog.',
    'Never ask with `AskUserQuestion` which checkout to use.',
    '`AskUserQuestion` is never the way to learn which checkout to use.',
    'Ask no question about which checkout to use.',
    'There is no question here about which checkout to use.',
    '```\nAsk which checkout to use.\n~~~\nAsk which checkout to use.\n```',
)
GUARD = 'Outside every repository, skip this command:\n\n'
UNGUARDED = (
    '```bash\ngit fetch origin main\n```',
    GUARD + '```bash\ngit log -1\n```\n\nThen read the branches:\n\n```bash\ngit branch -r\n```',
    'Outside every repository, skip both commands. Outside every repository, skip them.\n\nRead on.\n\n```bash\ngit log -1\n```',
    '```bash\nTZ=UTC git log -1\n```',
    '```bash\ntrue && git fetch origin main\n```',
    '```bash\ngit rev-parse HEAD\n```',
    '```bash\necho HEAD | git log --stdin\n```',
    '```bash\ngit status --short\n```',
    '```bash\nhead="$(git symbolic-ref HEAD)"\n```',
    '```bash\ngit --no-pager -c color.ui=false diff\n```',
    '```bash\n/usr/bin/git worktree list\n```',
    '~~~bash\n```\ngit diff\n~~~',
)
GUARDED = (
    GUARD + '```bash\ngit fetch origin main\n```',
    GUARD + '```bash\ngit log -1\n```\n\n' + GUARD + '```bash\nTZ=UTC git status\n```',
    '```bash\ngit config user.name || id -un\n```',
    "```bash\nfind . -path '*/.git/config' -print0 | xargs -0 grep -i url\n```",
    'Run `git status`.',
)

SESSION = '11111111-2222-3333-4444-555555555555'
STORE = 'https://artifacts.example.dev/'
HOST = 'forge.example.dev'
STORE_STUB = f'''#!/bin/sh
page=$(basename "$1" .html)
while [ $# -gt 0 ]; do
  [ "$1" = --update ] && page=$2
  shift
done
echo "{STORE}$page"
'''
KEPT = ('arm', 'plan', 'implement', 'verify', 'close')
PLAN = {
    'title': 'Stop the timer', 'approving': ['One timer stops.'], 'after_merge': 'nothing',
    'problem': {'today': 'It runs.', 'cause': 'It is enabled.'}, 'approach': ['Stop it.'],
    'requirements': [{'requirement': 'It is off.', 'accept': ['It is off.']}],
    'verification': [{'check': 'systemctl is-active x', 'expected': 'inactive'}],
    'steps': [{'title': 'Stop it', 'kind': 'judgement', 'detail': 'systemctl stop x'}],
}

RULES = """check-no-repository-run.py -- a fix run asks for a checkout only after Step 2
has decided that a file must change, and every command that it runs before
that works outside every repository.

what it is written against

  a ticket said "Repo: none, on the Pi". Step 0 of fix-linear stopped the run
  and asked which checkout to use, and every answer gave the same result,
  because Step 2 sends such a ticket down no-code.md.

the prose half, for fix-linear and fix-freeform in every discovered profile

  the steps before the decision are derived: start.md, then the file that
  each `## Next` section names, until branch.md. none of them asks for a
  checkout, and Step 0 does not stop for the lack of one. a question can
  stand on several lines or in a list below its first line. a ban such as
  "never ask", "do not use AskUserQuestion" or "no question" is not a
  question, and it covers only its own clause.

  in branch.md these stand in this order, each once: the decision whether a
  file changes, "a sign, never proof", the exit for work that changes no
  file, the section that finds the repository, the one question, Step 2a.
  the question comes only when nothing gives the repository, never because
  a known one has several checkouts.

  no other file of the two skills, autopilot, pause or unpause asks for a
  checkout.

  each fenced block with a git command that needs a tree, in a step that runs
  before the decision or in explore.md, has a sentence directly before it that
  skips it outside a repository. git exits 128 there. every subcommand counts
  but the few that NEEDS_NO_TREE names, also after a variable, a pipe or &&.

  a fence closes only on its own character, at its own length or longer. a
  block that never closes is a problem in every file read here, because it
  hides the text below it. an empty file has nothing to check.

  the samples in QUESTIONS, BANS, UNGUARDED and GUARDED go through the same
  functions on each run, so a pattern that goes blind fails here.

the command half, in every discovered profile

  one run is driven in a folder that git itself says is outside every
  repository, with a scratch HOME, a stub sender, a stub store and a stub
  opener: the flags, the checklist, the first ping, the plan page and its
  gate, the Stop hook, a user step, the quota, the saved requirements block,
  the commands of pause and unpause, the close and the silence. two user steps
  that the work waits for are added while `implement` is pending. the claim of
  the pause file is read out of the skill, and a second run with the same name
  does not get it. the first name comes from the account when git has none.

  then the run moves to a planted checkout: the by_host settings change there
  and the flags do not, and a re-seed with --carry replaces the repository name
  `none` and keeps the rest. the settings there name another artifact store,
  and both pages are still updated in the store that holds them. the two
  search commands are read out of the skills and run from the scratch HOME.
  Step 2a exits 0 outside a repository and prints nothing, so only its output
  shows that it failed.

  NOT caught: a question in words that these patterns do not know, a question
  whose two halves are two sentences, and what the merge queue page does
  outside a repository, which needs a login.
"""


def parts(text):
    found, fence = [], None
    for line in text.split('\n'):
        mark = FENCE.match(line)
        if fence:
            if mark and mark.group(1).startswith(fence) and not mark.group(2).strip():
                fence = None
            else:
                found[-1][1].append(line)
        elif mark and '`' not in mark.group(2):
            fence = mark.group(1)
            found.append(('block', []))
        elif not line.strip():
            found.append(('gap', []))
        elif found and found[-1][0] == 'prose' and not UNIT_START.match(line) and not found[-1][1][0].startswith('#'):
            found[-1][1].append(line.strip())
        else:
            found.append(('prose', [line.strip()]))
    if fence:
        found.append(('unclosed', []))
    return [(kind, ('\n' if kind == 'block' else ' ').join(lines)) for kind, lines in found if kind != 'gap']


def prose(text):
    return '\n\n'.join(content for kind, content in parts(text) if kind == 'prose')


def checkout_questions(text):
    found = []
    for sentence in SENTENCE_END.split(text):
        asking = BAN.sub('', sentence)
        if ASKS.search(asking) and CHECKOUT_CHOICE.search(asking):
            found.append(sentence.strip())
    return found


def asks_for_checkout(text):
    found, lead = [], ''
    for kind, content in parts(text):
        if kind != 'prose':
            lead = ''
            continue
        listed = re.match(r'[-*+] |\d+\. ', content)
        alone = checkout_questions(content)
        found += alone or (checkout_questions(f'{lead} {content}') if lead and listed else [])
        if content.endswith(':'):
            lead = content
        elif not listed:
            lead = ''
    return found


def needs_tree(block):
    return any(name not in NEEDS_NO_TREE for name in GIT_COMMAND.findall(block.replace('\\\n', ' ')))


def unguarded_blocks(text):
    found, before = [], ''
    for kind, content in parts(text):
        if kind == 'block' and needs_tree(content) and not TREE_GUARD.search(before):
            found.append(content)
        before = content if kind == 'prose' else ''
    return found


def section(text, heading, end=r'\n#{1,3} '):
    body = prose(text)
    starts = [match.end() for match in re.finditer('(?m)^' + re.escape(heading) + '.*$', body)]
    if len(starts) != 1:
        return None
    stop = re.search(end, body[starts[0]:])
    return body[starts[0]:starts[0] + stop.start()] if stop else body[starts[0]:]


def fenced_blocks(text):
    return [content for kind, content in parts(text) if kind == 'block']


def steps_before_branch(problems, label, files, skill):
    name, steps = 'start.md', []
    while name != 'branch.md':
        if name not in files or name in steps or len(steps) == LONGEST_CHAIN:
            problems.append(f'{label}: the `## Next` sections go {" -> ".join(steps + [name])} and do not reach branch.md')
            return steps
        steps.append(name)
        following = re.search(r'~/\.claude/skills/%s/([\w-]+\.md)' % skill, section(files[name], '## Next') or '')
        name = following.group(1) if following else 'no file'
    return steps


def check_order(problems, label, text, source):
    body = prose(text)
    asked = asks_for_checkout(text)
    if len(asked) != 1:
        problems.append(f'{label}/branch.md: {len(asked)} question(s) about the checkout; expected exactly 1')
        return
    anchors = (
        ('the decision', f'**First decide from the {source} whether the work changes a file in any repository'),
        ('the sign that is never proof', 'is a sign, never proof.'),
        ('the exit without a file', '**When the work changes no file, cut no branch and look for no checkout**'),
        ('the repository section', '### Stand in the repository that the file is in\n\n**Do this only when a file must change**'),
        ('the checkout question', asked[0]),
        ('Step 2a', '### 2a. Determine the default branch'),
    )
    if not asked[0].startswith(ONLY_QUESTION):
        problems.append(f'{label}/branch.md: the checkout question also comes when the repository is known: {asked[0][:160]!r}')
    last = -1
    for name, needle in anchors:
        if body.count(needle) != 1:
            problems.append(f'{label}/branch.md: {name} is there {body.count(needle)} time(s), expected 1: {needle[:90]!r}')
            return
        if body.index(needle) < last:
            problems.append(f'{label}/branch.md: {name} comes too early, so the run asks before it has decided that a file must change')
        last = body.index(needle)


def read_skill(profile, skill):
    folder = os.path.join(REPO, 'profiles', profile, '.claude', 'skills', skill)
    files = {}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if name.endswith('.md'):
            with open(os.path.join(folder, name), encoding='utf-8') as handle:
                files[name] = handle.read()
    return files


def check_fences(problems, label, files):
    for name, text in files.items():
        if any(kind == 'unclosed' for kind, _ in parts(text)):
            problems.append(f'{label}/{name}: a fenced block never closes, so the text below it was not read')


def check_prose(problems, profile):
    for skill, source in FIX_SKILLS.items():
        label = f'{profile}/{skill}'
        files = read_skill(profile, skill)
        if 'start.md' not in files or 'branch.md' not in files:
            problems.append(f'{label}: no start.md or no branch.md, so nothing here was checked')
            continue
        check_fences(problems, label, files)
        before = steps_before_branch(problems, label, files, skill)
        for name, text in files.items():
            for sentence in asks_for_checkout(text) if name != 'branch.md' else ():
                when = ' before Step 2 has decided that a file must change' if name in before else ''
                problems.append(f'{label}/{name}: asks for a checkout{when}: {sentence[:160]!r}')
        step_0 = section(files['start.md'], '## Step 0', r'\n### Resolve the flags')
        if step_0 is None:
            problems.append(f'{label}/start.md: no single Step 0 heading')
        for stop in STEP_0_STOP.findall(step_0 or ''):
            problems.append(f'{label}/start.md: Step 0 stops for the lack of a checkout: {stop[:160]!r}')
        check_order(problems, label, files['branch.md'], source)
        for name in before + [name for name in ('explore.md',) if name in files]:
            for block in unguarded_blocks(files[name]):
                problems.append(f'{label}/{name}: no sentence directly before this block skips it outside every repository: {block[:160]!r}')
    for skill in OTHER_SKILLS:
        files = read_skill(profile, skill)
        if not files:
            problems.append(f'{profile}/{skill}: no .md file to read')
        check_fences(problems, f'{profile}/{skill}', files)
        for name, text in files.items():
            for sentence in asks_for_checkout(text):
                problems.append(f'{profile}/{skill}/{name}: asks for a checkout: {sentence[:160]!r}')


def executable(path, text):
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)
    os.chmod(path, 0o755)


def write_json(path, value):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as handle:
        json.dump(value, handle)


def read_json(path):
    with open(path, encoding='utf-8') as handle:
        return json.load(handle)


class Run:
    def __init__(self, problems, profile, home):
        self.problems, self.profile, self.home = problems, profile, home
        self.source = os.path.join(REPO, 'profiles', profile, '.claude')
        self.claude = os.path.join(home, '.claude')
        self.away = os.path.join(home, 'away')
        self.planted = os.path.join(home, 'planted')
        self.items = os.path.join(self.away, 'items.json')
        self.sent = os.path.join(home, 'sent.jsonl')
        binaries = os.path.join(home, 'bin')
        for folder in (self.away, binaries, os.path.join(self.claude, 'scripts'), os.path.join(self.claude, 'notify-state', 'sessions')):
            os.makedirs(folder)
        os.symlink(os.path.join(self.source, 'hooks'), os.path.join(self.claude, 'hooks'))
        for name in os.listdir(os.path.join(self.source, 'scripts')):
            if name not in ('notify-send.sh', '__pycache__'):
                os.symlink(os.path.join(self.source, 'scripts', name), os.path.join(self.claude, 'scripts', name))
        executable(os.path.join(self.claude, 'scripts', 'notify-send.sh'),
                   '#!/bin/sh\ncat >> "$HOME/sent.jsonl"\necho >> "$HOME/sent.jsonl"\necho \'{"thread": "t1"}\'\n')
        executable(os.path.join(binaries, 'publish-artifact'), STORE_STUB)
        executable(os.path.join(binaries, 'codex'), '#!/bin/sh\necho "codex-cli 9.9.9"\n')
        write_json(os.path.join(self.claude, 'notify.json'), {'transport': 'stub', 'stub': {'token': 'planted'}, 'summarize': {'enabled': False}})
        write_json(os.path.join(self.claude, 'environment.json'),
                   {'artifact_store': 'auto', 'by_host': {HOST: {'artifact_store': 'claude', 'change_request': 'planted request', 'fix_max_rounds': 99}}})
        write_json(os.path.join(self.claude, 'quota', 'claude.json'),
                   {'snapshot': {'meters': [{'id': 'weekly', 'group': 'weekly', 'label': 'Weekly', 'percent': 12, 'resetsAt': None}],
                                 'fetchedAt': int(time.time() * 1000)}, 'intervalMs': 600000})
        write_json(os.path.join(self.away, 'plan.json'), PLAN)
        self.env = {name: value for name, value in os.environ.items()
                    if not name.startswith('GIT_') and name not in ('CLAUDE_SESSION_ID', 'PUBLISH_ARTIFACT', 'NOTIFY_HOOK', 'SKILL_ENV', 'XDG_CONFIG_HOME')}
        self.env.update(HOME=home, TMPDIR=home, CLAUDE_CODE_SESSION_ID=SESSION, RUN_CHECKLIST_OPENER='true', GIT_CONFIG_GLOBAL=os.devnull,
                        GIT_CONFIG_NOSYSTEM='1', PATH=binaries + os.pathsep + os.environ['PATH'])

    def sh(self, what, command, where=None, stdin='', exits=0, prints=None, silent=False):
        done = subprocess.run(['/bin/bash', '-c', command], cwd=where or self.away, env=self.env, input=stdin,
                              capture_output=True, text=True, timeout=120)
        told = (done.stdout + done.stderr).strip()
        if exits is not None and (done.returncode == 0) != (exits == 0):
            self.problem(f'{what} exited {done.returncode}: {told[-300:]!r}')
        if prints is not None and prints not in done.stdout:
            self.problem(f'{what} did not print {prints!r}: {told[-300:]!r}')
        if silent and done.stdout.strip():
            self.problem(f'{what} printed {done.stdout.strip()[:200]!r}; expected nothing')
        return done.stdout.strip()

    def problem(self, text):
        self.problems.append(f'{self.profile}: outside every repository, {text}')

    def checklist(self, verb, rest='', **expected):
        return self.sh(f'run-checklist.py {verb}', f'~/.claude/scripts/run-checklist.py {verb} {rest}', **expected)

    def tick(self, *changes, **expected):
        return self.checklist('tick', f'{self.items} {" ".join(shlex.quote(change) for change in changes)} --publish', **expected)

    def stop_hook(self, what, where, held):
        event = json.dumps({'hook_event_name': 'Stop', 'session_id': SESSION, 'cwd': where, 'transcript_path': None})
        answer = self.sh(what, '~/.claude/hooks/notify.py', where=where, stdin=event)
        if ('"block"' in answer) != held:
            self.problem(f'{what} {"let the turn end" if held else "held the turn"}: {answer[:200]!r}')


def skill_command(problems, profile, skill, name, needle):
    found = [block.strip() for block in fenced_blocks(read_skill(profile, skill).get(name, '')) if needle in block]
    if len(found) != 1:
        problems.append(f'{profile}/{skill}/{name}: {len(found)} command(s) with {needle!r}; expected 1')
        return None
    return found[0]


def check_searches(run):
    for skill, source in FIX_SKILLS.items():
        naming = skill_command(run.problems, run.profile, skill, f'{source}.md', 'git config user.name')
        if naming and not run.sh(f'the first name of {skill}', naming):
            run.problem(f'the first name of {skill} is empty, so the branch name has no prefix')
        name = f'the Step 0 search of {skill}'
        search = skill_command(run.problems, run.profile, skill, 'start.md', 'xargs -0 grep')
        if search:
            found = run.sh(name, search.replace('<owner/name>', 'me/planted'), where=run.home, prints='./planted/.git/config')
            if f'{HOST}:me/planted.git' not in found:
                run.problem(f'{name} does not print the host of a checkout: {found[:200]!r}')
            run.sh(name, search.replace('<owner/name>', 'me/absent'), where=run.home, exits=None, silent=True)
        listing = skill_command(run.problems, run.profile, skill, 'branch.md', "'*/.git/config' -print 2>")
        if listing:
            run.sh(f'the Step 2 listing of {skill}', listing, where=run.home, prints='./planted/.git/config')
        for command in ('git symbolic-ref refs/remotes', 'git branch -r |'):
            default = skill_command(run.problems, run.profile, skill, 'branch.md', command)
            if default:
                run.sh(f'Step 2a of {skill}', default, silent=True)
    for command in ('git fetch origin main', 'git branch --list me/x', 'git worktree list'):
        run.sh(command, command, exits=1)


def check_run(run):
    get = '~/.claude/scripts/skill-env.sh get '
    run.sh('skill-env.sh check', '~/.claude/scripts/skill-env.sh check', prints='fix_autopilot')
    request = run.sh('the change request name', get + 'change_request')
    rounds = run.sh('a flag', get + 'fix_max_rounds')
    if not request or request == 'planted request':
        run.problem(f'skill-env.sh names the change request {request!r}')
    run.sh('the change request name after a move', get + 'change_request', where=run.planted, prints='planted request')
    if run.sh('a flag after a move', get + 'fix_max_rounds', where=run.planted) != rounds:
        run.problem('a flag value changes when the run moves to a checkout, so a re-read would drop the values of Step 0')

    template = f"template --title 'ENG-1: a change' --branch me/ENG-1 --request-name {shlex.quote(request)} --branch-mode new --review --merge --repo "
    run.checklist(template + 'none', f'> {run.items}')
    page = run.checklist('publish', run.items, prints='url=' + STORE)
    url = next((line[4:] for line in page.split('\n') if line.startswith('url=')), '')
    run.sh('the first ping', "~/.claude/hooks/notify.py --ping --level progress --title 'ENG-1 starting' --threshold warn --body -", stdin='Starting.')
    pings = open(run.sent, encoding='utf-8').read() if os.path.isfile(run.sent) else ''
    if not url or url not in pings:
        run.problem(f'the first ping did not carry the checklist link {url!r}: {pings[:200]!r}')

    items = read_json(run.items)['items']
    run.tick('arm=done', *(f'{item["id"]}=skipped:the work needs no commit' for item in items if item['id'] not in KEPT))
    run.tick('arm=done', '--run', 'branch=me/ENG-1-again')
    run.tick('plan=in-flight:the plan from the implementer', '--run', 'implementer=abc', '--run', 'branch=me/ENG-1')
    run.stop_hook('the Stop hook', run.away, held=False)
    run.stop_hook('the Stop hook in an unrelated checkout on a feature branch', run.planted, held=True)
    run.stop_hook('the same Stop hook a second time', run.planted, held=False)

    render = '~/.claude/scripts/render-plan.py plan.json '
    run.sh('render-plan.py --text', render + '--text', prints='Stop the timer')
    run.sh('render-plan.py', render + 'plan.html')
    saved = '~/.claude/pause-state/none--me-ENG-1.spec.md'
    run.sh('the saved requirements', f'mkdir -p ~/.claude/pause-state && {render} --requirements > {saved} && test -s {saved}')
    plan_page = run.sh('publish-artifact.sh', "~/.claude/scripts/publish-artifact.sh plan.html --purpose plan --expires 7d --title x --description x").split('\n')[-1]
    run.tick('plan=in-flight:approval of the plan', '--run', f'plan_page={plan_page}')
    run.sh('notify.py --gate-clear', '~/.claude/hooks/notify.py --gate-clear')
    run.tick('plan=done:approved')
    run.checklist('add', f"{run.items} vpn 'Turn on the VPN' --actor user --after plan --blocks implement --publish")
    run.tick('vpn=in-flight:you turn it on')
    run.tick('vpn=done', 'implement=in-flight:the approved plan')
    run.tick('implement=pending')
    run.checklist('add', f"{run.items} key 'Make the key' --actor user --after plan --blocks implement --publish")
    run.tick('key=in-flight:you make it')
    run.tick('key=done', 'implement=in-flight:the approved plan')
    run.checklist('add', f"{run.items} look 'Look at it' --actor user --after implement --blocks verify --publish")
    run.checklist('add', f"{run.items} phone 'Check the phone' --actor user --after plan --blocks verify --publish")
    run.tick('phone=in-flight:you look at the phone')
    run.tick('phone=done')
    run.checklist('reconcile', f'{run.items} --publish')
    run.sh('notify.py --checklist-status', '~/.claude/hooks/notify.py --checklist-status')
    run.sh('quota.py read', '~/.claude/scripts/quota.py read claude')
    if shutil.which('node'):
        run.sh('run-codex.js check', shlex.quote(os.path.join(run.source, 'skills', 'review-code', 'run-codex.js')) + ' check')

    run.checklist('tick', f'{run.items} implement=in-flight:the-pause --publish --out paused.html')
    run.sh('the pause ping', "~/.claude/hooks/notify.py --ping --level paused --title 'ENG-1 paused' --body -", stdin='Paused.')
    claim = skill_command(run.problems, run.profile, 'pause', 'SKILL.md', 'ln ~/.claude/pause-state/')
    for owner, exits in (('first', 0), ('second', 1)) if claim else ():
        command = claim.replace('<temp file>', owner).replace('<repo>', 'none').replace('<branch>', 'me-ENG-1')
        run.sh(f'the pause file of the {owner} of two runs with one name', f'echo {owner} > ~/.claude/pause-state/{owner} && {command}', exits=exits)
        run.sh('the pause file of the first run', 'cat ~/.claude/pause-state/none--me-ENG-1.json', prints='first')
    run.sh('quota.py wait', "~/.claude/scripts/quota.py wait '2020-01-01T00:00:00Z'", prints='RESET')
    run.checklist('items', 'paused.html', prints='"none"')
    run.tick('plan=done:approved', 'implement=in-flight:the approved plan', '--run', 'implementer=abc')
    run.sh('the blocked ping', "~/.claude/hooks/notify.py --ping --level permission --title 'ENG-1 waits' --body -", stdin='Blocked.')

    moved = os.path.join(run.away, 'moved.json')
    run.checklist(template + 'planted', f'--carry {run.items} > {moved}', where=run.planted)
    before, after = read_json(run.items), read_json(moved)
    for field in ('url', 'hash', 'store', 'plan_page', 'branch'):
        if not before['run'].get(field) or after['run'].get(field) != before['run'][field]:
            run.problem(f'a re-seed after a move changes `{field}` from {before["run"].get(field)!r} to {after["run"].get(field)!r}')
    states = {item['id']: item['state'] for item in after['items']}
    if before['run']['repo'] != 'none' or after['run']['repo'] != 'planted' or states.get('plan') != 'done':
        run.problem(f'a re-seed after a move gives the repository {after["run"]["repo"]!r} and the plan {states.get("plan")!r}')
    run.checklist('tick', f"{moved} commit=pending implement=pending --publish", where=run.planted, prints=f'url={url}')
    run.sh('a new plan page after a move', f'ARTIFACT_STORE={after["run"]["store"]} ~/.claude/scripts/publish-artifact.sh {run.away}/plan.html '
           f'--purpose plan --update {plan_page.split("/")[-1]}', where=run.planted, prints=plan_page)
    run.sh('notify.py --gate-clear after the new plan page', '~/.claude/hooks/notify.py --gate-clear')

    run.tick('implement=done', 'look=done', 'verify=done:2 of 2 checks', 'close=done', prints='complete')
    run.stop_hook('the Stop hook after the close', run.away, held=False)
    run.sh('the closing ping', "~/.claude/hooks/notify.py --ping --level done --title 'ENG-1 done' --body -", stdin='Done.')
    sent = len([line for line in open(run.sent, encoding='utf-8') if line.strip()])
    if sent != 4:
        run.problem(f'{sent} ping(s) were sent; expected the first, the paused, the blocked and the closing one')

    run.checklist(template + 'none', f'> {run.items}')
    run.checklist('publish', run.items)
    run.tick(*(f'{item["id"]}=skipped:no checkout of me/absent in reach' for item in read_json(run.items)['items']), prints='complete')
    run.stop_hook('the Stop hook after a stop in Step 2', run.away, held=False)
    if merge_claim_label(run.profile):
        run.sh('merge-claim.sh release', '~/.claude/scripts/merge-claim.sh release origin me 1', exits=1)
    run.sh('notify.py --silence', '~/.claude/hooks/notify.py --silence')


def check_commands(problems, profile):
    with tempfile.TemporaryDirectory() as scratch:
        run = Run(problems, profile, os.path.realpath(scratch))
        for folder in (run.home, run.away):
            inside = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=folder, env=run.env, capture_output=True, text=True)
            if inside.returncode == 0:
                problems.append(f'{profile}: the scratch folder is inside the repository {inside.stdout.strip()!r}, so the commands were not run')
                return
        run.sh('the planted checkout', f'git init -q -b other/feature planted && cd planted && git remote add origin git@{HOST}:me/planted.git '
               '&& git -c user.name=a -c user.email=a@example.dev commit -q --allow-empty -m one && git update-ref refs/remotes/origin/main HEAD', where=run.home)
        check_searches(run)
        check_run(run)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    profiles = discover('skills', 'hooks', 'scripts')
    if not profiles:
        print('1 problem(s):')
        print('  %s' % vacuous('skills', 'hooks', 'scripts'))
        return 1

    problems = [f'the patterns no longer see a question: {text!r}' for text in QUESTIONS if not asks_for_checkout(text)]
    problems += [f'the patterns take a ban for a question: {text!r}' for text in BANS if asks_for_checkout(text)]
    problems += [f'the patterns no longer see a block with no guard of its own: {text!r}' for text in UNGUARDED if len(unguarded_blocks(text)) != 1]
    problems += [f'the patterns take a guarded block for one with no guard: {text!r}' for text in GUARDED if unguarded_blocks(text)]
    for profile in profiles:
        check_prose(problems, profile)
        try:
            check_commands(problems, profile)
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
            problems.append(f'{profile}: the run outside every repository did not finish: {error!r}')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: no checkout question before the decision, and a whole run outside every repository, in '
          f'{len(profiles)} discovered profile(s): {", ".join(profiles)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
