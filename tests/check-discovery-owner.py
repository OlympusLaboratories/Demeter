#!/usr/bin/env python3
"""Refuse a checker that decides which profiles are real instead of asking the owner."""

import ast
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(REPO, 'tests')

ENUMERATORS = ('listdir', 'scandir', 'walk', 'glob', 'iglob', 'iterdir',
               'rglob')

BUILDERS = ('join', 'Path', 'PurePath', 'PosixPath')

SCRATCH = ('mkdtemp', 'TemporaryDirectory')

PLANTED = '\x00planted'

SHELL_ROSTER = re.compile(r'profiles/[^/\s"\'`]*[*?]')

OWNERS = {
    'profile_discovery.py':
        'it is the one owner of "which profiles are real" - discover() and '
        'names() walk profiles/ with every segment link-checked, and every '
        'other checker asks it for the capability that checker asserts about',
}

SHELL_OWNERS = {
    'check-verdict-commands.sh':
        'it globs profiles/*/.claude/scripts/github-api.sh deliberately and '
        'with no link guards, so the pi profile - whose scripts/ is a symlink '
        'into the home profile - is verified under its own name. the reason is '
        'in a comment above the glob',
}

RULES = """check-discovery-owner.py - no checker re-implements profile discovery.

what it checks:

  no file under tests/ decides WHICH PROFILES ARE REAL on its own. the signal
  is a path that resolves to the profiles/ directory itself - or to
  profiles/<wildcard> - handed to an enumeration primitive: listdir, scandir,
  walk, glob, iglob, iterdir or rglob.

  tests/profile_discovery.py is the one owner of that question and is declared
  below with its reason. tests/check-verdict-commands.sh is declared too: it is
  shell, and it globs the roster deliberately.

  a path whose base is an identifier the module itself sources from a scratch
  root - tempfile.mkdtemp or tempfile.TemporaryDirectory - is that module's
  own planted tree rather than this repository's profiles/, and a walk over it
  is not reported. every other base, resolvable or not, is unchanged.

  it reports the number of files scanned and the enumeration sites found in
  the declared owners, counted per mechanism - parsed and matched separately -
  and the number of scratch-rooted sites declassified. no file scanned, no
  owner declared, and a mechanism recognising no walk though an owner is
  declared for it are each an error: the states in which it would pass
  vacuously.

what it is written against:

  check-profile-literals.py refuses a checker that writes a profile NAME down.
  nothing refused one that re-implemented the DISCOVERY - walking profiles/
  itself to decide which profiles are real - so the roster failure had one
  route left open, and it had already been used four times before OLY-282
  converted those copies. every existing check stayed green throughout,
  because each copy's paths all existed and each copy simply carried its own
  guards, or lacked them.

  that is the fourth time this repo has replaced a hand-maintained roster with
  discovery, and the second guard written to stop one coming back. converting
  the instances fixes the instances and pins nothing: a checker written next
  week with its own walk would not be caught.

why the signal is NOT "joins 'profiles' onto a path"

  that was the signal originally proposed, and it was measured against the tree
  before it was written: it matches 24 of the 33 python files under tests/, and
  23 of those are correct usage. os.path.join(REPO, 'profiles') is the ordinary
  way to build a prefix you then join an ALREADY-DISCOVERED profile onto, which
  is exactly what a checker is supposed to do. a guard on that signal is the
  fires-on-correct-runs failure this repo keeps rediscovering, and it would
  fire on almost every checker in the suite.

  the property is narrower: DECIDES WHICH PROFILES ARE REAL, rather than JOINS
  A PATH UNDER profiles/. the enumeration is what makes it the first thing.
  measured on the same tree, the narrow signal fires on profile_discovery.py
  alone, at its two os.listdir(root) sites.

why a scratch root is not this repository's profiles/

  the sentence above used to end "with no false positive anywhere else in the
  suite", and that was true for a reason it did not give: no fixture ENUMERATED
  a planted profiles/ yet, not that the classifier could tell the two roots
  apart. it could not. segments() returns ['?'] for any base it cannot resolve
  to a constant, so os.path.join(<anything>, 'profiles') was a roster path
  whatever the base was - and a planted tree in a tempfile directory is
  exactly that shape. check-rc-discovery.py builds it today; the natural next
  assertion in that file, os.listdir of the planted profiles/, was reported as
  deciding which profiles are real, on a fixture that performs no discovery
  and asserts about a tree with no real profiles in it. reproduced before it
  was fixed.

  THE OBVIOUS FIX IS THE ONE MEASUREMENT RULES OUT. teaching segments() to
  stop resolving an unknown base takes the owner with it: profile_discovery.py
  builds its own roster path off REPO, which is an os.path.dirname call rather
  than a string constant, so lines 97 and 122 classify as ['?', 'profiles'] -
  BYTE-IDENTICAL to the fixture's. a classifier that declassifies unknown
  bases therefore declassifies the detector, and the liveness guard below goes
  with it. that is why the distinction is drawn from provenance instead.

  measured across tests/, exactly three files join 'profiles' onto a
  non-REPO base - check-profile-discovery.py, check-rc-discovery.py and
  check-transform-derive.py - and in all three the base identifier is one that
  same module binds from tempfile.mkdtemp or tempfile.TemporaryDirectory.
  nothing in the suite binds REPO from a scratch root, and neither
  profile_discovery.py nor rc_discovery.py imports tempfile at all. so the
  answer is derivable from each module's own source and needs no roster.

  THE DECLARED WHOLE-FILE EXEMPTION WAS THE OTHER CANDIDATE AND IS WORSE HERE.
  none of those three files violates today, so declaring them would be an
  exemption for a violation that does not exist - and it would stop a genuine
  roster walk in them being reported, which is the case that is actually in
  danger. the provenance rule leaves every REPO-rooted path in those same
  files reported, which is the measurement that makes it strictly narrower
  rather than merely tidier.

  SCRATCH is a tuple of stdlib primitives rather than a list of files, which
  is the distinction that keeps it from being the hand-maintained roster this
  file exists against. only an Assign and a `with ... as` binding are read: a
  `for` target bound from mkdtemp would iterate the characters of a path, so
  recognising it would be code for a case that cannot arise.

  the limit is stated rather than left to be found. a module that sources one
  identifier from a scratch root AND uses that same identifier for the real
  repository root is declassified wrongly. no file does, and REPO is the
  identifier every real caller uses. a fixture that renames its factory's
  result - work = tree() rather than root = tree() - gets a loud false
  positive rather than a silent miss, which is the safe direction for a rule
  that over-approximates towards NOT reporting where bound() over-approximates
  towards reporting.

  rc_discovery.py therefore needs no exemption, which is worth stating because
  it was expected to need one. it enumerates a profile's INTERIOR having taken
  the profile list from profile_discovery.names(), so it is a legitimate caller
  of the owner and the narrow signal does not see it. the same goes for
  check-transform-derive.py, which performs no discovery at all.

why it parses rather than greps

  the defect's own shape spans two statements:

      root = os.path.join(REPO, 'profiles')
      for name in os.listdir(root):

  no line-based pattern sees that, and it is the shape a copier copies, being
  the owner's own. so the python half parses each module and asks whether a
  roster path - written out, or one assignment away - reaches an enumerator.
  a module-level string constant is resolved too, so hiding the literal behind
  a name does not hide the walk.

  the tracking is deliberately an over-approximation in the safe direction: a
  name bound to a roster path anywhere in the module is treated as one
  everywhere, so a name later rebound to something else is still reported. a
  false positive here is a reviewable line in one file; a false negative is the
  defect this guard exists for.

  shell gets a regex instead, because a glob is syntactically visible in shell
  and the python half has nothing to parse there. measured on the same tree,
  the shell pattern matches one line - the declared one.

what this buys over its sibling:

  AN AST WALK CANNOT FIRE ON PROSE. it only ever sees a real Call node, so a
  comment, a RULES paragraph, a fenced example and a planted-tree fixture
  written as a string are all invisible to it. that is why this file is not
  scoped to a slice and needs no slice: there is nothing to bound.

  check-profile-literals.py had to pay that cost the other way. it greps whole
  files on purpose, having considered masking comments and fences and rejected
  it as fragile - the measured slice defects in check-swarm-opt-in-rule.py are
  the argument - and it pays for the simplicity with a declared exemption for a
  file that names a profile in prose only. this file pays nothing, because the
  parser draws the line the mask could not.

why it is a file of its own rather than an assertion in its sibling:

  check-profile-literals.py is about NAMES. its mechanism is one regex over
  every line, its RULES text scopes it to names, and its exemption list is
  about names - check-transform-derive.py is exempt there and is not a
  violator here. two subjects, two mechanisms, two disjoint exemption lists.

  check-review-kludge-git-shape.py is the precedent: it was written as a file
  of its own rather than widening its sibling, because its sibling's name and
  whole rationale were a different skill's slices.

why the owners are a SET:

  so a second owner is a one-line edit. OLY-327 hoists fenced_mask and the
  slice helpers into a third helper under tests/, and the hole this file closes
  will apply to it the day it lands.

  the ASSERTION is deliberately not widened to match. this file asserts about
  profile discovery, because that is the walk that has actually been copied and
  the one whose link guards go missing. asserting about a helper that does not
  exist yet would be asserting about nothing.

what makes it impossible to pass vacuously:

  A DECLARED OWNER THAT NO LONGER FIRES IS AN ERROR. that is the sharp guard
  rather than the file count: a signal broken by an editing mistake, a renamed
  ast node or a python upgrade would otherwise report ok over a suite it had
  silently stopped reading, which is the exact failure mode of every roster
  this repo has replaced. the owner walking profiles/ is the one thing known to
  be true, so it is used as the detector's own test.

  an exemption cannot outlive its reason in either direction, which is the
  pattern check-profile-literals.py already uses: one whose file has stopped
  enumerating the roster is reported, and so is one whose file no longer
  exists - the second being silent otherwise, because a deleted file is absent
  from the directory listing and so never reaches the check.

  THE VACUITY COUNT IS PER MECHANISM, AND SUMMING IT WAS A MEASURED DEFECT.
  the first draft kept one total across both halves, and a mutation run found
  that blinding roster() - with the per-owner liveness check also removed -
  reported ok at "1 site(s)": the shell half uses a regex and never calls
  roster(), so its one match kept the total non-zero and a completely blind
  parser read as healthy. one working mechanism masking another's blindness is
  this file's own subject arriving one level down, so each half must now
  demonstrate a firing owner of its own.

  the two guards are deliberately not redundant. removing either one alone is
  caught by the other; removing BOTH is caught by nothing, which is the
  measurement that establishes they are the things doing the catching rather
  than decoration.

  THE DECLASSIFIER HAS A THIRD GUARD OF ITS OWN, BECAUSE THE DECLARED OWNERS
  CANNOT DEMONSTRATE IT. nothing in the real tree is scratch-rooted AND
  enumerated, so the count it reports is 0 and will stay 0 until a fixture
  grows the assertion this change exists to permit - an honest number that
  proves nothing. so main() drives sites_in over a planted SOURCE STRING,
  parsed in memory, carrying one scratch-rooted walk and one over an
  unresolvable non-scratch base, and asserts BOTH halves: the first is
  declassified, and the second is still reported. a string needs no temporary
  directory, so the fix introduces no new instance of the shape it is about,
  and the AST walk cannot see its own fixture.

  the second half is the sharp one. a rule wide enough to exempt the whole
  file passes every assertion about the first half and fails only that one,
  so dropping it would leave a check named for narrowness unable to observe
  it. the planted source losing either walk is itself a problem, since that
  is the state in which the demonstration demonstrates nothing.
"""


def constants(tree):
    found = {}
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1:
            continue
        target = node.targets[0]
        if not isinstance(target, ast.Name):
            continue
        if isinstance(node.value, ast.Constant) and \
                isinstance(node.value.value, str):
            found[target.id] = node.value.value
    return found


def scratch_names(tree):
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) \
                and called(node.value) in SCRATCH:
            for target in node.targets:
                if isinstance(target, ast.Name):
                    names.add(target.id)
        if isinstance(node, ast.withitem) and \
                isinstance(node.context_expr, ast.Call) and \
                called(node.context_expr) in SCRATCH and \
                isinstance(node.optional_vars, ast.Name):
            names.add(node.optional_vars.id)
    return names


def segments(node, known, scratch):
    if isinstance(node, ast.Constant):
        if not isinstance(node.value, str):
            return None
        return [part for part in node.value.split('/') if part]
    if isinstance(node, ast.Name):
        if node.id in known:
            return [part for part in known[node.id].split('/') if part]
        if node.id in scratch:
            return [PLANTED]
        return ['?']
    if isinstance(node, ast.Attribute):
        return ['?']
    if isinstance(node, ast.JoinedStr):
        parts = []
        for value in node.values:
            if isinstance(value, ast.Constant) and \
                    isinstance(value.value, str):
                parts.extend(one for one in value.value.split('/') if one)
            else:
                parts.append('?')
        return parts
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = segments(node.left, known, scratch)
        right = segments(node.right, known, scratch)
        if left is None or right is None:
            return None
        return left + right
    if isinstance(node, ast.Call):
        if called(node) not in BUILDERS:
            return None
        parts = []
        for argument in node.args:
            one = segments(argument, known, scratch)
            parts.extend(one if one is not None else ['?'])
        return parts
    return None


def called(node):
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return getattr(node.func, 'id', '')


def roster(node, known, scratch):
    parts = segments(node, known, scratch)
    if not parts or 'profiles' not in parts:
        return False
    where = parts.index('profiles')
    if PLANTED in parts[:where]:
        return False
    rest = parts[where + 1:]
    return not rest or '*' in rest[0]


def bound(tree, known, scratch):
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and \
                isinstance(node.targets[0], ast.Name) and \
                roster(node.value, known, scratch):
            names.add(node.targets[0].id)
        if isinstance(node, ast.NamedExpr) and \
                roster(node.value, known, scratch):
            names.add(node.target.id)
    return names


def walks(node, known, names, scratch):
    if not isinstance(node, ast.Call) or called(node) not in ENUMERATORS:
        return None
    targets = []
    if isinstance(node.func, ast.Attribute):
        targets.append(node.func.value)
    if node.args:
        targets.append(node.args[0])
    for target in targets:
        if roster(target, known, scratch):
            return called(node)
        if isinstance(target, ast.Name) and target.id in names:
            return called(node)
    return None


def enumerations(tree, known, scratch):
    names = bound(tree, known, scratch)
    sites = []
    for node in ast.walk(tree):
        enumerator = walks(node, known, names, scratch)
        if enumerator:
            sites.append((node.lineno, f'{enumerator}() over profiles/'))
    return sorted(set(sites))


def sites_in(source):
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return None, 0, f'does not parse ({error.msg} at line {error.lineno})'
    known = constants(tree)
    scratch = scratch_names(tree)
    found = enumerations(tree, known, scratch)
    if not scratch:
        return found, 0, None
    blind = enumerations(tree, known, set())
    return found, len(blind) - len(found), None


def python_sites(path):
    with open(path, encoding='utf-8') as handle:
        return sites_in(handle.read())


def shell_sites(path):
    with open(path, encoding='utf-8') as handle:
        lines = handle.read().split('\n')
    sites = []
    for number, text in enumerate(lines, 1):
        if SHELL_ROSTER.search(text):
            sites.append((number, f'globs the roster ({text.strip()!r})'))
    return sites, 0, None


SELFTEST = '''
import os
import tempfile


def tree():
    root = tempfile.mkdtemp()
    os.makedirs(os.path.join(root, "profiles"), exist_ok=True)
    return root


def fixture(root):
    return os.listdir(os.path.join(root, "profiles"))


def copier(repo):
    return os.listdir(os.path.join(repo, "profiles"))
'''


def selftest():
    problems = []
    lines = SELFTEST.split('\n')

    def lineof(fragment):
        for number, text in enumerate(lines, 1):
            if fragment in text:
                return number
        return 0

    planted = lineof('os.listdir(os.path.join(root,')
    unresolved = lineof('os.listdir(os.path.join(repo,')
    if not planted or not unresolved:
        problems.append(
            'the planted source no longer carries both walks it is meant to '
            'tell apart, so the declassifier is demonstrated by nothing and '
            'every scratch-rooted site it drops passed unexamined')
        return problems

    sites, dropped, failure = sites_in(SELFTEST)
    if failure:
        problems.append(f'the planted source {failure}, so neither half of '
                        f'the declassifier was demonstrated')
        return problems

    if dropped != 1:
        problems.append(
            f'the planted source has one scratch-rooted walk at line '
            f'{planted} and {dropped} were declassified. a tempfile root is '
            f'not this repository\'s profiles/, so a walk over it must not '
            f'be reported as deciding which profiles are real')

    reported = [line for line, _ in sites]
    if reported != [unresolved]:
        problems.append(
            f'the planted source walks an unresolvable non-scratch base at '
            f'line {unresolved} and the lines reported were {reported}. the '
            f'declassifier must drop a scratch root and nothing else - a file '
            f'that plants a tree is not thereby exempt, which is the half an '
            f'over-wide rule passes')

    return problems


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    declared = dict(OWNERS)
    declared.update(SHELL_OWNERS)
    if not declared:
        print('1 problem(s):')
        print('  no owner declared, so there is nothing to prove this check '
              'can still see a walk and it would pass vacuously')
        return 1

    present = sorted(name for name in os.listdir(TESTS)
                     if name.endswith(('.py', '.sh')))
    if not present:
        print('1 problem(s):')
        print('  no .py or .sh file found under tests/, so this check would '
              'pass vacuously')
        return 1

    problems = selftest()
    scanned = 0
    dropped = 0
    owned = {'parser': 0, 'pattern': 0}
    declared_by = {'parser': set(), 'pattern': set()}
    for name in declared:
        declared_by['pattern' if name.endswith('.sh') else 'parser'].add(name)
    seen = set()
    for name in present:
        path = os.path.join(TESTS, name)
        if not os.path.isfile(path):
            continue
        scanned += 1
        shell = name.endswith('.sh')
        mechanism = 'pattern' if shell else 'parser'
        reader = shell_sites if shell else python_sites
        sites, declassified, failure = reader(path)
        if failure:
            problems.append(f'{name}: {failure}')
            continue
        dropped += declassified
        if name in declared:
            seen.add(name)
            owned[mechanism] += len(sites)
            if not sites:
                problems.append(
                    f'{name}: declared an owner of profile discovery but '
                    f'walks profiles/ nowhere. either it stopped being the '
                    f'owner - drop it so the exemption cannot outlive its '
                    f'reason - or this check has stopped recognising a walk '
                    f'and is reporting ok over a suite it cannot read '
                    f'({declared[name]})')
            continue
        for line, what in sites:
            problems.append(
                f'{name}:{line}: decides which profiles are real on its own '
                f'- {what}. call profile_discovery.discover(<capability>) or '
                f'names() instead, or declare this file as an owner with the '
                f'reason')

    for name in sorted(set(declared) - seen):
        problems.append(
            f'{name}: declared an owner of profile discovery but no such file '
            f'under tests/; drop it so the exemption cannot outlive the file '
            f'it excused ({declared[name]})')

    for mechanism, names in declared_by.items():
        if names and not owned[mechanism]:
            problems.append(
                f'the {mechanism} recognises no walk anywhere, though '
                f'{len(names)} file(s) are declared owners it should fire on '
                f'({", ".join(sorted(names))}). nothing demonstrates this '
                f'half can still see a walk, so every assertion it makes '
                f'passed vacuously')

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    print(f'ok: {scanned} file(s) under tests/ parsed or scanned, '
          f'{len(declared)} declared owner(s) walking profiles/ at '
          f'{owned["parser"]} parsed site(s) and {owned["pattern"]} matched '
          f'site(s), none else decides which profiles are real, '
          f'{dropped} scratch-rooted site(s) declassified with the '
          f'declassifier demonstrated on a planted source')
    return 0


if __name__ == '__main__':
    sys.exit(main())
