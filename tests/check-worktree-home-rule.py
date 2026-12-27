#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

SKILLS = ['fix-linear', 'fix-freeform']
CATALOGUE_FILE = 'worktree.md'
INSTALLER_FILE = 'build.md'

CATALOGUE_START = re.compile(r'isolation guard', re.I)
INSTALLER_START = re.compile(r"^- \*\*Running the repo's own installer")
SIBLING_BULLET = re.compile(r'^- \S')
HEADING = re.compile(r'^#')
RECIPE = re.compile(r'```bash\n(.*?)```', re.S)

HOME_NAMED = re.compile(r'`?HOME=')
EVERY_FORM = re.compile(r'in\s+every\s+form', re.I)
BARE_FORM = re.compile(r'`HOME=<scratch>')
ENV_FORM = re.compile(r'`env\s+HOME=<scratch>')
EXPORT_FORM = re.compile(r'`export\s+HOME=<scratch>')
ONE_MESSAGE = re.compile(r'injecting\s+git\s+configuration', re.I)

SUBST_START = re.compile(
    r'No\s+single\s+construct\s+is\s+the\s+trigger', re.I)
NEWLINE_DECIDES = re.compile(r'newline\s+decides\s+nothing', re.I)
PLAIN_TWO_LINE = re.compile(r'plain\s+two-line\s+`?git`?\s+body\s+runs', re.I)
STATIC_COMPLEXITY = re.compile(r"whole\s+command's\s+static\s+complexity", re.I)
NOT_EVEN_SUFFICIENT = re.compile(
    r'do\s+not\s+read\s+it\s+as\s+a\s+sufficient\s+trigger\s+either', re.I)
OLD_SUFFICIENT_CLAIM = re.compile(
    r'\*?a\s+sufficient\*?\s+trigger\s+rather\s+than\s+\*?the\*?\s+one', re.I)
OLD_NEWLINE_CLAIM = re.compile(r'on\s+one\s+line\s+are\s+accepted', re.I)

ENTRY_START = re.compile(
    r"redirect's\s+path\s+operand\s+must\s+be\s+written\s+out\s+literally", re.I)
ENTRY_STOP = re.compile(r'Setting\s+`?HOME`?\s+is\s+refused', re.I)
VAR_REDIRECT = re.compile(r'<\s*["\']?\$[A-Za-z_{]')
LITERAL_OPERAND = ENTRY_START
NEITHER_ALONE = re.compile(
    r'assignment\s+is\s+not\s+the\s+trigger\s+and\s+neither\s+is\s+the\s+redirect', re.I)
POSITIONAL_RUNS = re.compile(r'\*?positional\*?\s+argument\s+runs', re.I)
TOO_COMPLEX = re.compile(r'too\s+complex\s+to\s+verify')
ENTRY_API = re.compile(r'([A-Za-z0-9_-]+-api\.sh)')

EXIT_TOOL = re.compile(r'`ExitWorktree`')
KEEP_ACTION = re.compile(r'action:\s*"keep"')
RETURN_TOOL = re.compile(r'`EnterWorktree`')
ABSOLUTE_PATH = re.compile(r'absolute\s+path', re.I)
WRAPPER_REJECTED = re.compile(
    r'wrapper\s+script[^.]{0,200}?(?:is\s+still\s+wrong|not\s+the\s+way)', re.I)
MKTEMP = re.compile(r'mktemp -d')

RECIPE_PINS = (
    (re.compile(r'\bHOME='), 'the HOME= assignment'),
    (re.compile(r'\bXDG_CONFIG_HOME='), 'the XDG_CONFIG_HOME= unset'),
    (re.compile(r'\bGIT_CONFIG_GLOBAL='), 'the GIT_CONFIG_GLOBAL= pin'),
    (re.compile(r'<WORKTREE>/'), "the worktree-rooted path to the installer"),
)

RULES = """check-worktree-home-rule.py -- the scratch-HOME seam in the fix skills.

the unit is the SECTION, not the file. two earlier drafts got this wrong in the
same direction and each was caught by running it. the first searched each
SKILL.md whole, and passed a mutation that deleted the escape from the guard
catalogue because the installer step further down still named it. the second
bounded the catalogue only at its far end, by the installer bullet -- so the
slice ran from the first /isolation guard/ match to that bullet, measured at
261 lines across 12 headings in fix-linear and 151 across 4 in fix-freeform,
and a HOME paragraph relocated anywhere in that quarter of the file still
passed. the catalogue now ends at the first heading after the LAST guard
match, which is the section boundary, so relocation out of the section fails
where plain deletion already did.

each fix skill now keeps its steps in their own files. the catalogue is read
from worktree.md and the installer bullet from build.md, so one of them can no
longer satisfy an assertion about the other.

the general lesson, since it has now cost two drafts: a section is bounded at
BOTH ends or it is not a section. an assertion scoped to a slice is only as
strong as the slice, and a slice that reaches to the next thing you happened
to be looking for is a file search wearing a section's name.

what the guard catalogue owes, in both fix skills in every profile

  it names the HOME= refusal at all. fix-linear Step 5 prescribed a scratch
  HOME as THE way to verify an installer change and forbade the real HOME in
  the same bullet, while the guard refuses every form of setting HOME -- so
  from a worktree the step offered one option the harness refuses and one it
  forbids itself, with no third. Step 2 cuts that worktree on every
  --branch new run, which is this machine's default. the catalogue already
  listed the for loop, the compound inspection, the $(git ...) substitution and
  the heredoc naming git, and a list that thorough reads as exhaustive: an
  omission from it is a claim, not a silence.

  it says the assignment is refused in EVERY form, and names all three -- the
  bare HOME=<scratch> prefix, the env HOME=<scratch> prefix, and an
  export HOME=<scratch> line in a multi-line script.

  it names the escape. a catalogue entry that records a refusal and no way out
  leaves the reader exactly where the missing entry left them, which is the
  whole defect one step along.

  it carries an entry for a variable in a redirect operand. the catalogue tells
  a run to keep prose out of the command by redirecting from a file, and the
  obvious way to issue six such commands is to hoist the directory into a
  variable -- which is refused. the entry owes five things, each against a way
  the reader goes wrong. the LITERAL operand rule, because that one
  substitution is the entire fix. the refusal message, because it names git
  while no git appears in the command at all -- the forge adapter carries the
  word in its own filename -- so a reader who greps their command concludes the
  refusal is not about them, the same trap HOME= recorded for its own message.
  an explicit clearing of BOTH the assignment and the redirect, because the
  ticket that reported this blamed the assignment, and a reader who blames the
  redirect instead retreats to the heredoc, which is refused whenever the prose
  names git. the POSITIONAL argument RUNNING, because without it the reader
  over-corrects and gives up variables wholesale. and the adapter it names
  being one THIS PROFILE SHIPS.

  the adapter assertion is the one that earns its place by having already
  fired. the entry shipped naming github-api.sh in all six copies, so the four
  work-profile copies prescribed a script those profiles do not have, two
  paragraphs below one correctly naming gitlab-api.sh. check-transform.py
  cannot see that and never will: its rule rewrites gitlab-api.sh to
  github-api.sh, so the github spelling is a FIXED POINT of the transform and
  passes on both sides. the expected adapter is therefore derived from
  profiles/<p>/.claude/scripts/ -- what the profile actually ships -- rather
  than written down here, and it is checked over every *-api.sh the entry
  names rather than only the ones under a ~/.claude/scripts/ path, because a
  bare name in the reason sentence misleads a reader exactly as much as a dead
  path does.

  the five are pinned to the entry's own SPAN rather than anywhere in the
  catalogue, and that is not fussiness: "too complex to verify" already appears
  in the symlink paragraph, so a catalogue-wide pin of the message would have
  passed with no entry present at all. that is the vacuous assertion this file
  has already shipped twice, caught both times only by running it.

  that span is bounded at BOTH ends on content this checker independently
  requires -- the entry's own headline, and the HOME= headline that follows it
  -- which is the same rule the section boundary above follows. it deliberately
  is NOT a blank-line-delimited block: the entry's two examples sit either side
  of its mid-point, so reflowing it into two paragraphs would have failed two
  assertions while naming content still present a few lines below, and the
  message would have blamed a deletion that never happened. an unterminated
  span is an error rather than a fallback to end-of-catalogue, for the reason
  the section slice records.

  every one of these was proved by mutation rather than by reading, and the
  reword mutations are the point: deleting a claim is the easy case, while
  inverting one -- "a positional argument IS REFUSED", "the assignment IS the
  trigger" -- is what the first draft's keyword patterns passed. the suite also
  pins the two shapes that must NOT fail: a quoted redirect operand, which
  shellcheck prefers, and the two-paragraph reflow.

  it quotes the one refusal message. the ticket that reported this predicted
  the compound form would answer with the "too complex to verify" wording other
  shapes get; it does not, and all three return the same "injecting git
  configuration" message. a reader who greps for the wrong string concludes the
  refusal is not about them, so the message is pinned rather than the
  prediction.

  it names NO single construct as the refused shape - not the newline, and not
  the substitution either. the entry used to open "a multi-line script body
  naming git is refused where the same statements joined by ; on one line are
  accepted", and measurement from inside a worktree says that is wrong on BOTH
  halves: two plain git lines in one call run and printed the SHA, while the
  ;-joined substitutions are refused exactly as the three-line form is. the
  replacement opening then named the substitution instead, and OLY-306 measured
  that wrong too: a lone DEFAULT_BRANCH=$(git ...) capture runs, the backtick
  form runs, and a capture followed by a second statement runs, while the one
  refused row the old conclusion rested on had ; echo "$A" appended and the
  refusal belonged to that. an over-statement costs what an omission costs -- a
  reader checks a command against the sentence, concludes the shape is refused,
  and rewrites a command that would have run -- and it is worse here because
  the paragraph hedged correctly two sentences later and the bold opening is
  what a skimming reader takes away.

  five claims are pinned to that entry's own SPAN, bounded at the entry headline
  and at the literal-redirect-operand headline, which this checker already
  requires exactly once. the newline-decides-nothing claim, because that is half
  the correction. the plain two-line body RUNNING, because the entry's value is
  in being checkable and a reader holding one should be able to tell from the
  text that theirs is fine -- the same argument that put the positional
  argument's acceptance in the entry below. the refusal message, for the reason
  every sibling pins it. the WHOLE COMMAND'S STATIC COMPLEXITY as the mechanism,
  because an entry that corrects one shape without naming what does decide the
  refusal leaves the next reader to guess at another shape -- which is how the
  newline correction turned into the substitution over-statement. and an
  explicit refusal of the reading that a substitution is A SUFFICIENT trigger,
  which is the assertion that earns its place: that hedge was itself the claim
  this file used to REQUIRE, and OLY-306's measurement disproves sufficiency as
  well -- a lone capture is under the bar in both syntaxes, and a capture
  followed by a second statement runs -- so requiring it would now pin a false
  claim with a test defending it, the failure this checker's sibling shipped
  once already. a ~30-line heredoc naming no git is refused, and so is every
  zsh -ic payload naming neither cd nor git, where skills/AGENTS.md says
  outright that the diagnosis that it was the command substitution was wrong.

  BOTH old wordings are refused CATALOGUE-WIDE rather than only inside the
  span: the ;-on-one-line-are-accepted claim, and the A SUFFICIENT trigger
  hedge. each is an over-statement wherever it is written, and a guard narrowed
  to the one place it is expected exempts the places it is not -- the hole the
  swarm-opt-in checker shipped and had found by review.

what the installer step owes, in both fix skills in every profile

  it still carries the technique (mktemp -d). the fix was to name the escape,
  not to retire the bullet.

  it carries a runnable bash recipe, and the recipe itself holds the HOME=
  assignment, the XDG_CONFIG_HOME= unset, the GIT_CONFIG_GLOBAL= pin and the
  <WORKTREE>/-rooted path. these are pinned INSIDE the fenced block, not
  anywhere in the bullet, and that distinction was a defect twice over. MKTEMP
  was meant to stand for "still carries the technique" and matches the bullet's
  own prose sentence "pointing HOME at a mktemp -d keeps its links and settings
  out of the real home folder", so the whole fenced block could be deleted --
  the XDG and GIT_CONFIG_GLOBAL pins with it -- and every assertion still
  passed. ABSOLUTE_PATH likewise matches the sentence "the absolute path is the
  load-bearing part", so rewriting the recipe's last line to a bare
  ./install.sh passed the very check whose message says the run would verify
  the main checkout's installer instead. an assertion pointed at the prose
  describing a command is not an assertion about the command.

  it names both legs of the escape -- ExitWorktree with action "keep", and
  EnterWorktree to come back. keep is the action because the worktree was
  entered by path rather than created by the tool, so the exit removes nothing.
  autopilot Step 10d already takes that exit to reach freshen, so this is a
  route already measured in this repo rather than a new one.

  it says the worktree's copy is invoked by absolute path. running the
  installer from the main checkout verifies the code the branch is changing
  away from, so a run that reports success there has proved nothing about the
  change; install.sh resolves REPO_DIR from BASH_SOURCE, and the absolute path
  is what makes the run read the branch's own tree.

  it records the wrapper script as rejected. a script holding the assignment
  inside the file IS accepted, because the guard is static and reads a
  command's text -- which is exactly why it is not the sanctioned route: it
  hides the refusal rather than answering it, it cannot be reviewed by anyone
  reading the command, and it depends on harness text analysis staying loose
  where the exit depends on a declared tool contract. somebody will find it, so
  it is written down as refused instead of left unmentioned.

what it deliberately does not check

  whether the guard accepts any given command. that lives in the harness, not
  this repo, so this pins what the prose instructs. the refusals behind it were
  measured by running them from inside a worktree, which is the only place they
  are visible. check-stdin-body-rule.py pins its sibling rule the same way.

why a separate checker at all

  check-transform.py compares each file against its counterpart ACROSS
  profiles and never two skills against each other, so three identical copies
  of a bullet missing from the sibling skill pass every other check. only
  fix-linear carried the technique while both carried the catalogue, so the two
  skills disagreed about whether it exists; that agreement is the one property
  nothing else pins.

the profile list is derived, not written down

  profile_discovery.discover('skills') answers it: a real directory under
  profiles/ shipping its own .claude/skills, which is the capability this file
  asserts about. a hardcoded list of three needs a human to remember it when a
  fourth profile arrives, and until they do this checker keeps passing while
  quietly not covering it - the roster failure this repo has already replaced
  with discovery twice.

  zero discovered profiles is an error, that being the one state in which every
  assertion above passes vacuously, and the discovered count and names go in
  the ok line so a narrowed set is visible rather than inferred
"""


def read_step(problems, label, profile, skill, name):
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        skill, name)
    if not os.path.isfile(path):
        problems.append(f'{label}: no {name} at {path}')
        return None
    with open(path, encoding='utf-8') as handle:
        return handle.read().split('\n')


def catalogue_section(problems, label, lines):
    guard = [i for i, line in enumerate(lines) if CATALOGUE_START.search(line)]
    if not guard:
        problems.append(f'{label}: no isolation-guard catalogue in {CATALOGUE_FILE}')
        return None
    stop = next((i for i in range(guard[-1] + 1, len(lines)) if HEADING.match(lines[i])), None)
    if stop is None:
        problems.append(f'{label}: no heading after the isolation-guard catalogue in '
                        f'{CATALOGUE_FILE}, so its section has no far end')
        return None
    return '\n'.join(lines[guard[0]:stop])


def installer_bullet(problems, label, lines):
    starts = [i for i, line in enumerate(lines) if INSTALLER_START.match(line)]
    if len(starts) != 1:
        problems.append(f'{label}: {len(starts)} installer bullet(s) in {INSTALLER_FILE}; expected 1 '
                        f'(the scratch-HOME technique must live in both skills)')
        return None
    end = starts[0] + 1
    while end < len(lines) and not SIBLING_BULLET.match(lines[end]):
        end += 1
    return '\n'.join(lines[starts[0]:end])


def subst_span(problems, label, catalogue):
    lines = catalogue.split('\n')
    starts = [i for i, line in enumerate(lines) if SUBST_START.search(line)]
    if len(starts) != 1:
        problems.append(f'{label}: {len(starts)} catalogue entry(ies) open by saying '
                        f'no single construct is the trigger; expected 1. what the guard '
                        f'refuses is the whole command\'s static complexity, and an entry '
                        f'naming any one shape instead - the newline, or the '
                        f'substitution - sends a reader to rewrite a command that would '
                        f'have run')
        return None
    stop = next((i for i in range(starts[0] + 1, len(lines))
                 if ENTRY_START.search(lines[i])), None)
    if stop is None:
        problems.append(f'{label}: the substitution entry is not followed by the '
                        f'literal-redirect-operand entry, so its span has no far end. '
                        f'an assertion scoped to a slice is only as strong as the '
                        f'slice, and an unterminated slice runs to the end of the '
                        f'catalogue')
        return None
    return '\n'.join(lines[starts[0]:stop])


def entry_span(problems, label, catalogue):
    lines = catalogue.split('\n')
    starts = [i for i, line in enumerate(lines) if ENTRY_START.search(line)]
    if len(starts) != 1:
        problems.append(f'{label}: {len(starts)} catalogue entry(ies) prescribe a literal '
                        f'redirect operand; expected 1. a reader batching six redirects '
                        f'hoists the directory into a variable, and a list this thorough '
                        f'reads as exhaustive, so the omission is a claim')
        return None
    stop = next((i for i in range(starts[0] + 1, len(lines))
                 if ENTRY_STOP.search(lines[i])), None)
    if stop is None:
        problems.append(f'{label}: the entry is not followed by the HOME= entry, so its '
                        f'span has no far end. an assertion scoped to a slice is only as '
                        f'strong as the slice, and an unterminated slice runs to the end '
                        f'of the catalogue')
        return None
    return '\n'.join(lines[starts[0]:stop])


def profile_scripts(profile):
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'scripts')
    if not os.path.isdir(path):
        return set()
    return set(os.listdir(path))


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    profiles = discover('skills')
    if not profiles:
        print('1 problem(s):')
        print('  %s' % vacuous('skills'))
        return 1

    problems = []
    checked = 0

    for profile in profiles:
        for skill in SKILLS:
            label = f'{profile}/{skill}'
            guard_lines = read_step(problems, label, profile, skill, CATALOGUE_FILE)
            build_lines = read_step(problems, label, profile, skill, INSTALLER_FILE)
            if guard_lines is None or build_lines is None:
                continue
            catalogue = catalogue_section(problems, label, guard_lines)
            installer = installer_bullet(problems, label, build_lines)
            if catalogue is None or installer is None:
                continue
            checked += 1

            if not HOME_NAMED.search(catalogue):
                problems.append(f'{label}: the guard catalogue never names the HOME= '
                                f'refusal, so a reader consulting a list that '
                                f'thorough concludes a scratch HOME is available')
            else:
                if not EVERY_FORM.search(catalogue):
                    problems.append(f'{label}: the catalogue does not say the '
                                    f'assignment is refused in every form')
                for pattern, form in ((BARE_FORM, 'the bare HOME=<scratch> prefix'),
                                      (ENV_FORM, 'the env HOME=<scratch> prefix'),
                                      (EXPORT_FORM, 'the export HOME=<scratch> line')):
                    if not pattern.search(catalogue):
                        problems.append(f'{label}: the catalogue does not name {form}')
                if not ONE_MESSAGE.search(catalogue):
                    problems.append(f'{label}: the catalogue does not quote the '
                                    f'refusal message, so a reader greps for the '
                                    f'wrong wording and concludes it is not about them')
                if not EXIT_TOOL.search(catalogue):
                    problems.append(f'{label}: the catalogue names the refusal and no '
                                    f'way out, which leaves the reader where the '
                                    f'missing entry left them')

            if OLD_NEWLINE_CLAIM.search(catalogue):
                problems.append(f'{label}: the catalogue still says statements joined by '
                                f'";" on one line are accepted. measured from inside a '
                                f'worktree, the ";"-joined substitutions are refused too, '
                                f'so that half of the sentence is as wrong as the newline '
                                f'half it was contrasted with')

            if OLD_SUFFICIENT_CLAIM.search(catalogue):
                problems.append(f'{label}: the catalogue still says a substitution is A '
                                f'SUFFICIENT trigger rather than THE one. measured from '
                                f'inside a worktree, a lone capture RUNS in both syntaxes '
                                f'and a capture followed by a second statement runs, so '
                                f'sufficiency is false as well and the hedge is the same '
                                f'over-statement one step smaller')

            subst = subst_span(problems, label, catalogue)
            if subst is not None:
                if not NEWLINE_DECIDES.search(subst):
                    problems.append(f'{label}: the substitution entry does not say the '
                                    f'newline decides nothing, which is the whole '
                                    f'correction: one substitution is enough on one line '
                                    f'or several')
                if not PLAIN_TWO_LINE.search(subst):
                    problems.append(f'{label}: the substitution entry does not record that '
                                    f'a plain two-line git body RUNS, so a reader holding '
                                    f'one cannot tell from the text that theirs is fine '
                                    f'and rewrites it for nothing')
                if not STATIC_COMPLEXITY.search(subst):
                    problems.append(f'{label}: the substitution entry does not name the '
                                    f'whole command\'s static complexity as the '
                                    f'mechanism, so it corrects one shape and leaves the '
                                    f'next reader to guess at another: a heredoc naming '
                                    f'no git is refused with no substitution in it at all')
                if not NOT_EVEN_SUFFICIENT.search(subst):
                    problems.append(f'{label}: the substitution entry does not refuse the '
                                    f'reading that a substitution is A SUFFICIENT '
                                    f'trigger. measured from inside a worktree, a lone '
                                    f'capture RUNS in both syntaxes and a capture '
                                    f'followed by a second statement runs, so an entry '
                                    f'hedging only against THE trigger still leaves a '
                                    f'reader rewriting a capture that would have run')
                if not TOO_COMPLEX.search(subst):
                    problems.append(f'{label}: the substitution entry does not quote the '
                                    f'refusal message, so a reader greps for the wrong '
                                    f'wording and concludes the refusal is not about them')

            entry = entry_span(problems, label, catalogue)
            if entry is not None:
                if not VAR_REDIRECT.search(entry):
                    problems.append(f'{label}: the entry never shows a variable standing in '
                                    f'a redirect operand, which is the shape it is about')
                if not TOO_COMPLEX.search(entry):
                    problems.append(f'{label}: the entry does not quote the refusal '
                                    f'message, so a reader greps for the wrong wording '
                                    f'and concludes the refusal is not about them')
                if not NEITHER_ALONE.search(entry):
                    problems.append(f'{label}: the entry does not clear BOTH the assignment '
                                    f'and the redirect, so a reader blames the form just '
                                    f'prescribed and retreats to the heredoc, refused for a '
                                    f'different reason')
                if not POSITIONAL_RUNS.search(entry):
                    problems.append(f'{label}: the entry does not record that a positional '
                                    f'argument RUNS, so the reader over-corrects and '
                                    f'abandons variables wholesale')
                named = set(ENTRY_API.findall(entry))
                shipped = profile_scripts(profile)
                stray = sorted(n for n in named if n not in shipped)
                if stray:
                    problems.append(
                        f'{label}: the entry names {", ".join(stray)}, which this profile '
                        f'does not ship '
                        f'({", ".join(sorted(n for n in shipped if n.endswith("-api.sh"))) or "no forge adapter"}). '
                        f'check-transform.py cannot see this: its rule rewrites '
                        f'gitlab-api.sh to github-api.sh, so the github spelling is a '
                        f'fixed point and passes on both sides')

            if not MKTEMP.search(installer):
                problems.append(f'{label}: the installer bullet no longer carries the '
                                f'technique; the fix was to name the escape, not to '
                                f'retire the bullet')
            if not EXIT_TOOL.search(installer) or not RETURN_TOOL.search(installer):
                problems.append(f'{label}: the installer bullet names no escape '
                                f'(ExitWorktree out, EnterWorktree back)')
            elif not KEEP_ACTION.search(installer):
                problems.append(f'{label}: the installer bullet names ExitWorktree '
                                f'without action "keep", the action that removes '
                                f'nothing')
            if not ABSOLUTE_PATH.search(installer):
                problems.append(f'{label}: the installer bullet does not say the '
                                f"worktree's copy is invoked by absolute path, so the "
                                f"run verifies the main checkout's installer instead")
            recipe = RECIPE.search(installer)
            if not recipe:
                problems.append(f'{label}: the installer bullet carries no bash recipe, '
                                f'so the runnable form this rule exists to supply is '
                                f'described and never given')
            else:
                for pattern, pin in RECIPE_PINS:
                    if not pattern.search(recipe.group(1)):
                        problems.append(f'{label}: the recipe is missing {pin}')
            if not WRAPPER_REJECTED.search(installer):
                problems.append(f'{label}: the installer bullet does not record the '
                                f'wrapper script as rejected, and the guard accepts '
                                f'it, so a reader finds it and takes it as the answer')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {checked} skill copy(ies) across {len(profiles)} discovered '
          f'profile(s): {", ".join(profiles)}, {len(SKILLS)} skill(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
