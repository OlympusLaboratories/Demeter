#!/usr/bin/env python3

import argparse
import difflib
import os
import re
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WORK_DARWIN = 'profiles/larrabeedylan_work_darwin/.claude'
WORK_LINUX = 'profiles/larrabeedylan_work_linux/.claude'
HOME_DARWIN = 'profiles/larrabeedylan_home_darwin/.claude'

PROFILES = {
    'work_darwin': WORK_DARWIN,
    'work_linux': WORK_LINUX,
    'home_darwin': HOME_DARWIN,
}

SECTION_TAGS = {
    'work': {'work_darwin', 'work_linux'},
    'home': {'home_darwin'},
    'work_darwin': {'work_darwin'},
    'work_linux': {'work_linux'},
    'home_darwin': {'home_darwin'},
}

SECTION_OPEN = re.compile(
    r'^\s*(?:<!--\s*profile-only:\s*(?P<html>.*?)\s*-->'
    r'|(?:#|//)\s*profile-only:\s*(?P<line>(?:(?!-->).)*?))\s*$')
SECTION_CLOSE = re.compile(r'^\s*(?:<!--\s*end profile-only\s*-->|(?:#|//)\s*end profile-only)\s*$')
SECTION_NEAR_MISS = re.compile(r'^\s*(?:<!--|#|//)\s*(?:end\s+)?profile-only\b')

SUBSTITUTIONS = [
    (r'an MR', 'a PR'),
    (r'An MR', 'A PR'),
    (r'merge requests', 'pull requests'),
    (r'merge request', 'pull request'),
    (r'Merge Request', 'Pull Request'),
    (r'Merge request', 'Pull request'),
    (r'GitLab', 'GitHub'),
    (r'\bMR(?=\d)', 'PR'),
    (r'\bMRs\b', 'PRs'),
    (r'\bMR\b', 'PR'),
    (r'gitlab-api\.sh', 'github-api.sh'),
]

TRANSFORM_EXEMPT = {
    'environment.json.example':
        'the per-profile forge, reviewer and store values skill-env.sh exists to carry',
    'scripts/notify-send.sh':
        'the home copy also speaks Telegram, which the Pi reaches through its '
        'scripts/ symlink; the Slack half is this file',
    'skills/fix-feedback/SKILL.md':
        "documents the forge adapter's response shape, which is per-forge",
    'skills/AGENTS.md':
        'documents the adapter contract, the per-profile skill inventory, and rationale '
        'that contrasts the two forges by name',
    'skills/changes-diagram/SKILL.md':
        'the frontmatter trigger list is deliberately bilingual on both profiles',
}

PRESENCE_EXEMPT = {
    'scripts/gitlab-api.sh':
        'the GitLab adapter; github-api.sh is a separate implementation, not its transform',
    'skills/fix-feedback/github.md':
        'a link to the home copy, which the work copy hands over to in a GitHub repository',
    'skills/changes-explain/github.md':
        'a link to the home copy, which the work copy hands over to for a GitHub change',
    'skills/autopilot/filing.md':
        'files tickets in the Linear workspace only the home machines use; home-only by design',
    'skills/autopilot/merge-queue.md':
        'the merge queue, which only the forge the home machines use needs; home-only by design',
    'skills/reflect-week/SKILL.md':
        'reads Slack; work-only by design',
    'skills/reflect-peer/SKILL.md':
        "consumes reflect-week's peer profiles; work-only by design",
    'skills/reflect-self/SKILL.md':
        "consumes reflect-week's weekly reports; work-only by design",
}

WORK_PAIR_EXEMPT = {}

DERIVE_GUARDS = (
    ('TRANSFORM_EXEMPT', TRANSFORM_EXEMPT),
    ('PRESENCE_EXEMPT', PRESENCE_EXEMPT),
)

ALL_ALLOWLISTS = (
    ('WORK_PAIR_EXEMPT', WORK_PAIR_EXEMPT),
    ('TRANSFORM_EXEMPT', TRANSFORM_EXEMPT),
    ('PRESENCE_EXEMPT', PRESENCE_EXEMPT),
)


def allowlisted_for_derive(rel):
    return [(name, table[rel]) for name, table in DERIVE_GUARDS if rel in table]


def allowlist_status(work_exempted, home_exempted):
    diverging = {('WORK_PAIR_EXEMPT', rel) for rel, _kind, _first, _total in work_exempted}
    for rel, kind, _first, _total in home_exempted:
        table = 'TRANSFORM_EXEMPT' if kind == 'differs' else 'PRESENCE_EXEMPT'
        diverging.add((table, rel))
    declared = [(name, rel) for name, table in ALL_ALLOWLISTS for rel in table]
    settled = sorted((e for e in declared if e not in diverging), key=lambda e: (e[1], e[0]))
    return len(diverging), len(declared), settled


def transform(text):
    for pattern, replacement in SUBSTITUTIONS:
        text = re.sub(pattern, replacement, text)
    return text


def parse_sections(text, profile):
    sections = []
    errors = []
    open_at = None
    open_profiles = set()
    for index, line in enumerate(text.split('\n')):
        opened = SECTION_OPEN.match(line)
        if opened:
            if open_at is not None:
                errors.append((index + 1, 'a section opens inside the one opened on '
                                          f'line {open_at + 1}'))
                continue
            tags = opened.group('html')
            if tags is None:
                tags = opened.group('line')
            names = [name.strip() for name in tags.split(',') if name.strip()]
            unknown = [name for name in names if name not in SECTION_TAGS]
            open_at = index
            open_profiles = set()
            for name in names:
                open_profiles |= SECTION_TAGS.get(name, set())
            if not names:
                errors.append((index + 1, 'the section names no profile'))
            elif unknown:
                errors.append((index + 1, f'unknown profile tag {", ".join(unknown)}; '
                                          f'known: {", ".join(SECTION_TAGS)}'))
            elif profile not in open_profiles:
                errors.append((index + 1, f'the section is tagged {", ".join(names)} '
                                          f'but sits in the {profile} copy'))
            continue
        if SECTION_CLOSE.match(line):
            if open_at is None:
                errors.append((index + 1, 'closes a section that was never opened'))
                continue
            sections.append((open_at, index, open_profiles))
            open_at = None
            continue
        if SECTION_NEAR_MISS.match(line):
            errors.append((index + 1, 'malformed marker; an HTML marker must close with --> '
                                      'on the same line, and a # or // marker must not'))
    if open_at is not None:
        errors.append((open_at + 1, 'the section is never closed'))
    return sections, errors


def strip_sections(text, sections, other):
    lines = text.split('\n')
    drop = set()
    for start, end, profiles in sections:
        if other not in profiles:
            drop.update(range(start, end + 1))
    if not drop:
        return text, False
    return '\n'.join(line for index, line in enumerate(lines) if index not in drop), True


def marker_errors():
    found = []
    for profile, prefix in PROFILES.items():
        for rel, path in sorted(tracked(prefix).items()):
            text = None if os.path.islink(path) else read(path)
            if text is None:
                continue
            _sections, errors = parse_sections(text, profile)
            for line, reason in errors:
                found.append((profile, rel, line, reason))
    return found


def tracked(prefix):
    names = []
    try:
        result = subprocess.run(
            ['git', '-C', REPO, 'ls-files', '-z', '--', prefix],
            capture_output=True, check=True)
        names = [n for n in result.stdout.decode('utf-8').split('\0') if n]
    except (OSError, subprocess.CalledProcessError):
        for dirpath, dirnames, filenames in os.walk(os.path.join(REPO, prefix)):
            dirnames[:] = [d for d in dirnames if d != '__pycache__']
            for name in filenames:
                full = os.path.join(dirpath, name)
                if not os.path.islink(full):
                    names.append(os.path.relpath(full, REPO))
    return {os.path.relpath(n, prefix): os.path.join(REPO, n) for n in names}


def read(path):
    try:
        with open(path, encoding='utf-8') as handle:
            return handle.read()
    except (UnicodeDecodeError, OSError):
        return None


def first_difference(want, got):
    want_lines = want.split('\n')
    got_lines = got.split('\n')
    matcher = difflib.SequenceMatcher(None, want_lines, got_lines, autojunk=False)
    changed = 0
    first = None
    for tag, want_start, want_end, got_start, got_end in matcher.get_opcodes():
        if tag == 'equal':
            continue
        changed += max(want_end - want_start, got_end - got_start)
        if first is None:
            first = (
                want_start + 1,
                want_lines[want_start] if want_start < want_end else '<absent>',
                got_lines[got_start] if got_start < got_end else '<absent>',
            )
    return first, changed


def compare(left_name, right_name, content_exempt, presence_exempt, apply_transform):
    left = tracked(PROFILES[left_name])
    right = tracked(PROFILES[right_name])
    enforced = []
    exempted = []

    for rel in sorted(set(left) | set(right)):
        if rel not in right:
            entry = (rel, 'missing from the right-hand profile', None, 0)
            (exempted if rel in presence_exempt else enforced).append(entry)
            continue
        if rel not in left:
            entry = (rel, 'present only in the right-hand profile', None, 0)
            (exempted if rel in presence_exempt else enforced).append(entry)
            continue

        want = read(left[rel])
        got = read(right[rel])
        if want is None or got is None:
            continue
        want_sections, want_errors = parse_sections(want, left_name)
        got_sections, got_errors = parse_sections(got, right_name)
        if want_errors or got_errors:
            continue
        want, want_stripped = strip_sections(want, want_sections, right_name)
        got, got_stripped = strip_sections(got, got_sections, left_name)
        if apply_transform:
            want = transform(want)
        if want == got:
            continue

        first, total = first_difference(want, got)
        entry = (rel, 'differs', first + (want_stripped or got_stripped,), total)
        (exempted if rel in content_exempt else enforced).append(entry)

    return enforced, exempted


def render(title, enforced, exempted, reasons, quiet):
    lines = [f'## {title}', '']
    if enforced:
        for rel, kind, first, total in enforced:
            if kind == 'differs':
                lines.append(f'DRIFT  {rel}  ({total} differing lines)')
                line, want, got, stripped = first
                where = (f'line {line}, counted with the profile-only sections removed'
                         if stripped else f'line {line}')
                lines.append(f'       {where}')
                lines.append(f'         expected: {want[:160]}')
                lines.append(f'         found:    {got[:160]}')
            else:
                lines.append(f'DRIFT  {rel}  ({kind})')
            lines.append('')
    else:
        lines += ['clean', '']

    if exempted and not quiet:
        lines.append('allowed exceptions, reported but not enforced:')
        for rel, kind, first, total in exempted:
            extent = f'{total} differing lines' if kind == 'differs' else kind
            lines.append(f'  {rel}  ({extent})')
            lines.append(f'      {reasons.get(rel, "")}')
        lines.append('')
    return lines


def cmd_check(args):
    markers = marker_errors()
    work_enforced, work_exempted = compare(
        'work_darwin', 'work_linux', WORK_PAIR_EXEMPT, {}, False)
    home_enforced, home_exempted = compare(
        'work_darwin', 'home_darwin', TRANSFORM_EXEMPT, PRESENCE_EXEMPT, True)

    lines = ['Demeter profile transform check', '', '## profile-only markers', '']
    if markers:
        for profile, rel, line, reason in markers:
            lines.append(f'MARKER  {profile}  {rel}  line {line}: {reason}')
        lines.append('')
    else:
        lines += ['clean', '']
    lines += render('work_darwin vs work_linux (byte-identical)',
                    work_enforced, work_exempted, WORK_PAIR_EXEMPT, args.quiet)
    reasons = dict(TRANSFORM_EXEMPT)
    reasons.update(PRESENCE_EXEMPT)
    lines += render('transform(work_darwin) vs home_darwin',
                    home_enforced, home_exempted, reasons, args.quiet)

    total = len(work_enforced) + len(home_enforced) + len(markers)
    diverging, declared, settled = allowlist_status(work_exempted, home_exempted)
    lines.append(f'{total} file(s) drifted outside the allowlist.' if total
                 else 'No drift outside the allowlist.')
    lines.append(f'{diverging} of {declared} allowlist entries still diverging.')
    if settled:
        lines.append(
            '1 entry no longer diverges — re-check whether it is still needed:'
            if len(settled) == 1 else
            f'{len(settled)} entries no longer diverge — re-check whether each is '
            'still needed:')
        for name, rel in settled:
            lines.append(f'  {rel}  ({name})')
    if total:
        lines += [
            '',
            'Re-derive a home file with:',
            '  profiles/check-transform.py derive <path-inside-.claude> --apply',
            'An allowlisted path is refused there, because deriving it would overwrite',
            'the divergence the entry records; --force overrides that.',
            'If the divergence is deliberate, wrap each passage that belongs to one',
            'side in a profile-only section in that copy (see: rules), or add the',
            'whole file to the allowlist in this script with a one-line reason.',
        ]

    report = '\n'.join(lines)
    print(report)

    if args.summary:
        try:
            with open(args.summary, 'a', encoding='utf-8') as handle:
                handle.write(f'```\n{report}\n```\n')
        except OSError as err:
            print(f'could not write the summary file: {err}', file=sys.stderr)

    if total and not args.warn_only:
        return 1
    return 0


def report_forced_overwrite(target, derived, entries):
    rel = os.path.relpath(target, REPO)
    existing = read(target)
    if existing is None:
        print(f'--force: {rel} has no home copy; creating one from work_darwin')
    else:
        _first, changed = first_difference(existing, derived)
        print(f'--force: replacing the allowlisted divergence in {rel} '
              f'({changed} differing lines)')
    for name, reason in entries:
        print(f'  discarding {name}: {reason}')


def cmd_derive(args):
    entries = allowlisted_for_derive(args.path)
    if entries and args.apply and not args.force:
        print(f'refusing to derive {args.path}: it is allowlisted, which records that '
              "home_darwin's copy is deliberately not transform(work_darwin).",
              file=sys.stderr)
        for name, reason in entries:
            print(f'  {name}: {reason}', file=sys.stderr)
        print('Overwriting it would destroy that divergence, and check would then pass '
              'because it did.', file=sys.stderr)
        print('Pass --force to overwrite anyway, and drop the allowlist entry if it is '
              'being retired.', file=sys.stderr)
        return 1

    source = os.path.join(REPO, WORK_DARWIN, args.path)
    target = os.path.join(REPO, HOME_DARWIN, args.path)
    text = read(source)
    if text is None:
        print(f'cannot read {source}', file=sys.stderr)
        return 1
    sections, errors = parse_sections(text, 'work_darwin')
    if errors:
        print(f'refusing to derive {args.path}: its profile-only markers are malformed',
              file=sys.stderr)
        for line, reason in errors:
            print(f'  line {line}: {reason}', file=sys.stderr)
        return 1
    derived = transform(strip_sections(text, sections, 'home_darwin')[0])

    existing = read(target)
    home_only = 0
    if existing is not None:
        home_sections, _home_errors = parse_sections(existing, 'home_darwin')
        home_only = sum(1 for _s, _e, profiles in home_sections
                        if 'work_darwin' not in profiles)
    if home_only and args.apply and not args.force:
        print(f"refusing to derive {args.path}: home_darwin's copy carries {home_only} "
              'home-only section(s), and the derived text has none of them.',
              file=sys.stderr)
        print('Pass --force to overwrite anyway, then restore the sections by hand.',
              file=sys.stderr)
        return 1
    if args.apply:
        if home_only:
            print(f'--force: discarding {home_only} home-only section(s) in '
                  f'{os.path.relpath(target, REPO)}')
        if entries:
            report_forced_overwrite(target, derived, entries)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, 'w', encoding='utf-8') as handle:
            handle.write(derived)
        print(f'wrote {os.path.relpath(target, REPO)}')
    else:
        sys.stdout.write(derived)
    return 0


def cmd_rules(args):
    print('substitutions, in order:')
    for pattern, replacement in SUBSTITUTIONS:
        print(f'  {pattern:<20} -> {replacement}')
    print()
    print('exempt from the transform comparison:')
    for rel, reason in TRANSFORM_EXEMPT.items():
        print(f'  {rel}\n      {reason}')
    print()
    print('exempt from the presence comparison:')
    for rel, reason in PRESENCE_EXEMPT.items():
        print(f'  {rel}\n      {reason}')
    print()
    print('exempt between the two work profiles:')
    for rel, reason in WORK_PAIR_EXEMPT.items():
        print(f'  {rel}\n      {reason}')
    print()
    print('derive --apply refuses a path in either of these, since the entry records')
    print('that the home copy is deliberately not transform(work_darwin):')
    for name, _table in DERIVE_GUARDS:
        print(f'  {name}')
    print('--force overrides the refusal and prints what it replaced.')
    print('WORK_PAIR_EXEMPT is not consulted: derive only ever writes home_darwin.')
    print()
    print('profile-only sections, for a deliberate difference inside an enforced file:')
    print('  <!-- profile-only: home -->      or  # profile-only: work_darwin')
    print('  ...lines only those profiles carry...')
    print('  <!-- end profile-only -->        or  # end profile-only')
    print('  leaders: <!-- -->, #, //. tags, comma-separated:')
    for name, profiles in SECTION_TAGS.items():
        print(f'    {name:<12} -> {", ".join(sorted(profiles))}')
    print('  comparing profile A with B removes, on each side, every section whose tags')
    print('  do not include the other profile, then compares the rest as usual.')
    print('  a section that is unclosed, nested, has an unknown tag, or sits in a copy')
    print('  its tags do not include is drift. a link is not read for markers: they are')
    print('  checked in the copy it points to. derive --apply refuses a home copy that')
    print('  carries home-only sections, since the derived text drops them; --force')
    print('  overrides.')
    return 0


def main():
    parser = argparse.ArgumentParser(
        description='Check that the two work profiles are byte-identical and that '
                    'home_darwin is the mechanical transform of work_darwin.')
    sub = parser.add_subparsers(dest='command')

    check = sub.add_parser('check', help='compare the profiles and report drift')
    check.add_argument('--warn-only', action='store_true',
                       help='always exit 0, for callers that must not fail')
    check.add_argument('--quiet', action='store_true',
                       help='leave the allowed exceptions out of the report')
    check.add_argument('--summary', metavar='FILE',
                       help='also append the report to FILE as a fenced block')
    check.set_defaults(func=cmd_check)

    derive = sub.add_parser(
        'derive', help="print home_darwin's copy of a file, derived from work_darwin")
    derive.add_argument('path', help='path inside .claude, e.g. skills/aidr/SKILL.md')
    derive.add_argument('--apply', action='store_true',
                        help="overwrite home_darwin's copy with the derived text")
    derive.add_argument('--force', action='store_true',
                        help='apply to an allowlisted path anyway, destroying the '
                             'divergence the entry records')
    derive.set_defaults(func=cmd_derive)

    rules = sub.add_parser('rules', help='print the substitutions and the allowlist')
    rules.set_defaults(func=cmd_rules)

    args = parser.parse_args()
    if not args.command:
        args = parser.parse_args(['check'])
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
