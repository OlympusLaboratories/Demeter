#!/usr/bin/env python3
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from profile_discovery import discover, vacuous

GLOBAL_START = re.compile(
    r'^## Never invoke a directory-scoped copy of a skill this repo ships\s*$')
RULE_18_START = re.compile(r'^18\.\s')
RULE_19_START = re.compile(r'^19\.\s')
SCALE_START = re.compile(r'^## Step 2:')
HEADING = re.compile(r'^#')
FENCE = re.compile(r'^\s*```')

DECLINE_IT = re.compile(r'\*\*Decline it\.', re.I)
UNSCOPED_WINS = re.compile(
    r'unscoped\s+skill\s+is\s+always\s+the\s+one\s+to\s+invoke', re.I)
TRANSFORM_NAMED = re.compile(r'`profiles/check-transform\.py`')
LIVE_COPY_NAMED = re.compile(r'`~/\.claude/skills/<name>`')
BRANCH_COPY = re.compile(
    r'middle\s+of\s+changing', re.I)
RULE_18_CITED = re.compile(r'`autopilot`\s+Rule\s+18')
CANNOT_SEE_IT = re.compile(r'Rule\s+18\s+cannot\s+see\s+it', re.I)
ONE_PANEL = re.compile(
    r'one\s+panel,\s+on\s+the\s+unscoped\s+skill', re.I)
NOT_SKIPPING = re.compile(
    r'never\s+permission\s+to\s+skip\s+a\s+swarm', re.I)
NOT_A_JUDGMENT_CALL = re.compile(
    r'not\s+a\s+judgment\s+call\s+to\s+re-make', re.I)
COST_BUILD_NAMED = re.compile(r'Claude\s+Code\s+\d+\.\d+\.\d+')
COST_CAN_BE_ZERO = re.compile(r'registered\s+none', re.I)
COST_RULE_SURVIVES = re.compile(
    r'retires\s+the\s+cost\s+and\s+never\s+the\s+rule', re.I)

ANTI_SKIP_CLAUSE = re.compile(
    r'not\s+permission\s+to\s+skip\s+one', re.I)
VARIANT_NOT_A_SWARM = re.compile(
    r'directory-scoped\s+variant\s+is\s+not\s+a\s+swarm\s+the\s+flags\s+named',
    re.I)
MULTIPLIED = re.compile(
    r'one\s+swarm\s+multiplied\s+by\s+the\s+variant\s+count', re.I)
FIRST_CLAUSE_GAP = re.compile(
    r"first\s+clause\s+does\s+not\s+reach\s+that\s+case", re.I)
SKIPPING_A_COPY = re.compile(
    r'skipping\s+a\s+scoped\s+copy\s+is\s+not\s+skipping\s+a\s+swarm', re.I)
DEFERS_TO_GLOBAL = re.compile(
    r'user-level\s+`CLAUDE\.md`\s+carries\s+the\s+mechanism', re.I)
DECLINE_AND_RUN = re.compile(
    r'Decline\s+the\s+variants\s+and\s+run\s+the\s+unscoped\s+skill\s+once',
    re.I)

ONE_SWARM_HEADING = re.compile(
    r'\*\*One\s+swarm,\s+whatever\s+the\s+harness\s+lists\.\*\*')
DECLINE_AND_SIZE = re.compile(
    r'Decline\s+the\s+variants,\s+size\s+one\s+swarm\s+here', re.I)
NOT_A_SCALE_DECISION = re.compile(
    r'neither\s+makes\s+the\s+variants\s+a\s+scale\s+decision', re.I)
PANEL_PER_VARIANT = re.compile(
    r'once\s+per\s+variant\s+over\s+one\s+diff', re.I)

RULES = """check-scoped-variant-rule.py -- a scoped copy of a skill this repo
ships is never the one to invoke.

the rule spans three files per profile and the AGREEMENT between them is the
property. the user-level CLAUDE.md carries the mechanism, autopilot Rule 18
carries the swarm budget, and review-code Step 2 is where a swarm is sized.
each is read at a different moment, and the rule only works if none of them
drifts away from the other two.

what was observed

  WT_ROOT puts worktrees at .claude/worktrees inside the repo, and this repo
  ships a full .claude/skills tree per profile. so a session in a worktree is
  offered a directory-scoped variant of every skill, named by its path from the
  project root, and then a reminder on every skill call saying that if the
  changes span more than one variant's directory, each matching variant should
  be run.

  one run editing all three profiles was offered roughly seventy of these. the
  run that wrote this checker had edited nothing and was offered twenty-four.

  the instruction is wrong three ways at once. the work-profile copies are
  written for the other forge, which is the whole reason
  profiles/check-transform.py exists -- one of them is displayed under a title
  naming the other forge's term for a change request. they are the BRANCH's
  copies, so a run editing a skill would be invoking the version it is in the
  middle of changing. and it costs a few thousand tokens per run.

why the swarm case is the sharp edge

  changes-description and review-code each size a fleet against the diff in
  front of them. obeying the reminder launches the SAME panel once per variant
  -- three identical panels over one diff.

  autopilot Rule 18 cannot see that. Rule 18 bounds several DIFFERENT swarms
  running at once; this is one swarm multiplied. worse, Rule 18's own first
  clause says it is not permission to skip a swarm, so a run holding both the
  reminder and the rule has one telling it to triple and the other telling it
  not to skip. the run that reported this resolved the collision correctly by
  judgment, every time, and said so -- which is the signal rather than the fix.
  declining by judgment works until the run that does not.

why a test is owed

  check-transform.py compares each copy against its COUNTERPART across
  profiles. a clause deleted, or softened, identically in all three profiles is
  therefore not drift and passes every existing check. that is the same hole
  check-swarm-opt-in-rule.py was written against, and the same answer.

  nothing reachable from a test observes a swarm launch, so this checker pins
  what the prose INSTRUCTS and never whether a run obeyed it -- the reason the
  re-auth gate also shipped without an interlock.

the one assertion that is not about the new clause

  the ticket that reported this said, in as many words, do not fix it by
  weakening Rule 18. Rule 18 is correct as written and is the thing that
  stopped the triple launch. so this checker requires Rule 18 to STILL carry
  its own first clause -- that it is not permission to skip a swarm -- inside
  the same slice as the new text.

  that is the reversion with the best disguise. appending a decline-the-
  variants clause while deleting the anti-skip clause would satisfy every
  other assertion here, read as a tidy simplification in review, and restore
  the skipping defect the anti-skip clause exists to prevent. the new clause
  has to sit BESIDE it, not in place of it.

why the global section asserts the mechanism and not just the verdict

  "decline the variants" alone is an instruction a later reader deletes as
  obvious or softens to a preference. the three reasons are what make it
  survive contact with a reminder that looks authoritative, so each is pinned
  by the thing it names rather than by its wording: check-transform.py for the
  forge reason, ~/.claude/skills/<name> for the staleness reason, and the
  Rule 18 collision for the swarm reason.

  the resolution is pinned as a sentence rather than a word -- "one panel, on
  the unscoped skill" -- because "one" and "panel" each appear elsewhere in
  that section and neither could carry the assertion alone.

why the cost reason is pinned too, and what changed

  the cost reason was the one of the three bullets pinned by nothing. that was
  tolerable while it carried two numbers, a wrong count being a stale fact
  rather than a reason to obey the reminder.

  it stopped being tolerable when the count became build-dependent. a later
  session drove both worktree arms on a named Claude Code build -- the out-of-
  repo one FIRST, so it held the only un-cached entry of a fresh session, and
  the in-repo one second where the cache works against it -- and registered
  none in either. the in-repo arm is the arm known to reproduce, so that is
  the second void A/B on this question and location is still not shown to be
  the trigger. what it does establish is that the bill can be zero, which is
  why the move that would have removed it stays declined.

  so the bullet now carries the build, the zero reading and the counterweight,
  and all three are asserted. the build is matched on version SHAPE rather than
  on a version, so re-measuring on a newer build is an ordinary edit rather
  than a checker change. the zero reading is asserted because it is the half a
  reader deletes to tidy the section. the counterweight -- that the zero
  retires the COST and never the RULE -- is asserted because without it the
  bullet can carry the zero and still tell its next reader the section is
  obsolete, which is the one outcome recording a zero was supposed to prevent
  and the way the rule gets removed on the build where the behaviour comes
  back.

  the rule itself is unchanged in force, and that is the point of recording a
  zero rather than softening anything. it is inert while nothing registers and
  correct the moment anything does.

why these three are scoped to the bullet and the other ten are not

  the first draft put them in the section-wide require() alongside the other
  ten, reasoning that the other ten are scoped that way too. that reasoning is
  wrong and the review reproduced the consequence: restore the verbatim
  pre-change bullet in all three profiles and append one sentence naming a
  build and "registered none" to the section's closing paragraph, and the
  checker prints its ok line and exits 0 with the bullet in exactly the state
  COST_BUILD_NAMED's complaint forbids.

  the asymmetry is what the first draft missed. each of the other ten is
  pinned by a referent that occurs in ONE place in the section --
  check-transform.py, ~/.claude/skills/<name>, "one panel, on the unscoped
  skill" -- so a section-wide search and a bullet-scoped search cannot
  disagree for them. a version shape and the words "registered none" are
  satisfiable by any sentence anybody adds, so for these three the scope is
  the whole assertion.

  cost_bullet bounds the span at BOTH ends on anchors the checker
  INDEPENDENTLY REQUIRES -- BRANCH_COPY's "middle of changing" below and
  CANNOT_SEE_IT's "Rule 18 cannot see it" above -- which is what stops the
  span silently widening: either anchor disappearing already fails its own
  assertion loudly rather than quietly enlarging this one. that is
  check-worktree-home-rule.py's recorded rule, and inventing a new anchor for
  the bullet would have been the weaker fix, since nothing else would require
  it to stay.

  a missing or inverted anchor is an ERROR rather than a skipped check, for
  slice_at's reason one level down: a span that cannot be located must not
  degrade into a search over the whole section.

  the span is matched over WHITESPACE-FLATTENED text, because the bullet wraps
  across seven lines in the shipped file and both anchors wrap mid-phrase.

every section needs one assertion over an INSTRUCTION, not only reasoning

  the first draft of check_autopilot shipped six assertions and every one of
  them was over a sentence that explains. the review panel reproduced the
  consequence by mutation: replacing "Decline the variants and run the
  unscoped skill once." with "Run each variant whose directory the changes
  touch." in all three profiles left this checker printing its ok line and
  exiting 0, and deleting the sentence outright did too. Rule 18 would then
  instruct the multiplied launch the rule exists against, in the file a run
  reads at the moment it sizes a swarm.

  what made it survive a 20-mutation harness is worth naming, because the
  harness was not thin: it mutated the bold classification sentence, the
  anti-skip clause, the harm, the carve-out, the reconciliation and the
  pointer. it never mutated the imperative, because the imperative was not
  asserted, and a mutation harness can only ever probe the assertions somebody
  thought to write. reasoning is easy to enumerate and an instruction is easy
  to forget, which is the asymmetry to watch for.

  the tell was available without the panel and was missed: review-code's
  counterpart imperative was already pinned by DECLINE_AND_SIZE. one of two
  sibling sections pinning its verdict and the other not is an inconsistency
  rather than a design, and this docstring gave a reason for every other
  assertion and none for that gap.

why both skills must point back at the global section

  the global file is loaded in every conversation and the skill is what is in
  context at the moment of the decision. a skill clause that stops naming the
  global section is a clause whose reasoning has to be re-derived by whoever
  reads it next, which is how a rule becomes a fight to win at runtime. so
  each skill clause is required to defer to the mechanism rather than restate
  it, and review-code is additionally required to say that the variants are
  not a scale decision -- that being the specific wrong answer available at
  the step that chooses a scale.

why a slice, and bounded at both ends

  an assertion scoped to a slice is only as strong as the slice. a terminator
  is never allowed to be MISSING here: a slice that reached end of file could
  be satisfied by unrelated prose further down, which is check-worktree-home-
  rule.py's recorded defect.

  NEITHER END is looked for inside a fenced block, and the second half of that
  was a shipped defect rather than a precaution. the mask was applied to the
  terminator search only -- a shell comment in a fence ends a slice early, so
  that half was deliberate -- while the start search ran unmasked one line
  above it. a fenced example quoting `18. `, `## Step 2:` or the global
  heading therefore counted as a second anchor and failed a repo whose prose
  was correct, with the message "2 ... opener(s); expected exactly 1".
  autopilot/SKILL.md already carries fenced blocks, so an ordinary
  documentation edit reached it, and a gate that fires on correct behaviour is
  a gate people switch off. the mask is now computed once, before the start
  search, and both searches consult it.

  Rule 18 is bounded by rule 19 rather than by a blank line, so reflowing the
  rule cannot widen it.

why the profile list is derived

  profile_discovery owns it, so a profile added under profiles/ is covered
  without anyone remembering to edit this file. the global section comes from
  discover("instructions") and the two skills from discover("skills"), because
  a checker must name every capability it drives -- a profile shipping
  CLAUDE.md and no skills is still checked for the half it has.

  zero discovered profiles is an ERROR, that being the one state in which
  every assertion above would pass vacuously.
"""


def fenced_mask(lines):
    mask = []
    inside = False
    for line in lines:
        if FENCE.match(line):
            mask.append(True)
            inside = not inside
            continue
        mask.append(inside)
    return mask


def read_lines(problems, label, path):
    if not os.path.isfile(path):
        problems.append(f'{label}: no file at {path}')
        return None
    with open(path, encoding='utf-8') as handle:
        return handle.read().split('\n')


def slice_at(problems, label, what, lines, start_re, end_res):
    mask = fenced_mask(lines)
    starts = [i for i, line in enumerate(lines)
              if not mask[i] and start_re.match(line)]
    if len(starts) != 1:
        problems.append(f'{label}: {len(starts)} {what}; expected exactly 1')
        return None
    start = starts[0]
    for i in range(start + 1, len(lines)):
        if mask[i]:
            continue
        if any(end.match(lines[i]) for end in end_res):
            return '\n'.join(lines[start:i])
    problems.append(f'{label}: the {what} slice reaches end of file with no '
                    f'terminator, so its assertions could be satisfied by '
                    f'unrelated prose further down')
    return None


def require(problems, label, section, checks):
    for pattern, complaint in checks:
        if not pattern.search(section):
            problems.append(f'{label}: {complaint}')


def cost_bullet(problems, label, section):
    flat = ' '.join(section.split())
    opener = BRANCH_COPY.search(flat)
    closer = CANNOT_SEE_IT.search(flat)
    if opener is None or closer is None or closer.start() <= opener.end():
        problems.append(
            f'{label}: the cost bullet cannot be located between the '
            f'branch-copies reason and the Rule 18 paragraph, so its '
            f'assertions would be satisfied by prose anywhere in the section')
        return None
    return flat[opener.end():closer.start()]


def check_global(problems, profile):
    label = f'{profile}/.claude/CLAUDE.md'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'CLAUDE.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return False
    section = slice_at(
        problems, label, '"Never invoke a directory-scoped copy" heading(s)',
        lines, GLOBAL_START, (HEADING,))
    if section is None:
        return False

    require(problems, label, section, (
        (DECLINE_IT,
         'does not tell the run to decline the reminder in so many words. a '
         'section that explains the hazard and stops is a section a run reads '
         'and then obeys the reminder anyway'),
        (UNSCOPED_WINS,
         'does not say the unscoped skill is always the one to invoke. the '
         'rule has to answer "which one" and not only "not that one"'),
        (TRANSFORM_NAMED,
         'does not name `profiles/check-transform.py` as the reason the '
         'copies differ. without the mechanism the forge reason reads as a '
         'preference about which copy is tidier'),
        (LIVE_COPY_NAMED,
         'does not name `~/.claude/skills/<name>`, so nothing says where the '
         'live copy actually is and the staleness reason has no referent'),
        (BRANCH_COPY,
         'does not say a run editing a skill would invoke the version it is '
         'in the middle of changing. that is the staleness reason itself '
         'rather than the path it is argued from'),
        (RULE_18_CITED,
         'does not cite `autopilot` Rule 18, so the budget rule and this one '
         'are left to be reconciled by whoever reads them together'),
        (CANNOT_SEE_IT,
         'does not say Rule 18 cannot see this case. a reader who believes '
         'Rule 18 already covers it will look no further'),
        (ONE_PANEL,
         'does not resolve the collision to one panel on the unscoped skill. '
         'naming a conflict without settling it leaves the judgment call that '
         'was already being made correctly by luck'),
        (NOT_SKIPPING,
         'does not say declining the variants is never permission to skip a '
         'swarm. the over-correction is a second defect and a rule written '
         'against only one of them manufactures the other'),
        (NOT_A_JUDGMENT_CALL,
         'does not say this is not a judgment call to re-make per reminder. a '
         'rule re-argued on every skill call is the state this replaced'),
    ))

    bullet = cost_bullet(problems, label, section)
    if bullet is None:
        return True

    require(problems, label, bullet, (
        (COST_BUILD_NAMED,
         'the cost bullet attributes its reading to no Claude Code build, so '
         'whatever it reports reads as a standing property of this repo '
         'rather than as what one build was measured to offer'),
        (COST_CAN_BE_ZERO,
         'the cost bullet does not record that a later build registered none '
         'of the variants. that is the half a reader deletes to tidy the '
         'section, and deleting it leaves a run that sees no listing holding '
         'counts it cannot reconcile and a rule it concludes is obsolete'),
        (COST_RULE_SURVIVES,
         'the cost bullet does not say the zero reading retires the cost and '
         'never the rule. without that clause the bullet can carry the zero '
         'and still tell its next reader the section is obsolete, which is '
         'the one outcome recording a zero was supposed to prevent'),
    ))
    return True


def check_autopilot(problems, profile):
    label = f'{profile}/autopilot Rule 18'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'autopilot', 'SKILL.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return False
    section = slice_at(problems, label, '"18." rule opener(s)', lines,
                       RULE_18_START, (RULE_19_START,))
    if section is None:
        return False

    require(problems, label, section, (
        (ANTI_SKIP_CLAUSE,
         'no longer says the rule is not permission to skip a swarm. the '
         'ticket reporting the scoped-variant defect said in as many words '
         'not to fix it by weakening Rule 18, and appending a decline clause '
         'while deleting this one satisfies every other assertion here while '
         'restoring the defect Rule 18 exists against'),
        (VARIANT_NOT_A_SWARM,
         'does not say a directory-scoped variant is not a swarm the flags '
         'named. without it the harness reminder and this rule are two '
         'instructions about swarm count with nothing ranking them'),
        (MULTIPLIED,
         'does not name the harm as one swarm multiplied by the variant '
         'count. "several swarms" is the shape this rule already bounds, and '
         'the whole reason it cannot see this case is that the count comes '
         'from the variant list rather than from the flags'),
        (DECLINE_AND_RUN,
         'carries no instruction to decline the variants and run the unscoped '
         'skill once. every other assertion here is over a sentence that '
         'explains, so without this one the operative sentence can be deleted '
         'or inverted to "run each variant whose directory the changes touch" '
         'in all three profiles and this checker still exits 0 - which is the '
         'multiplied launch the rule exists against, instructed by the file a '
         'run reads at the moment it sizes a swarm'),
        (FIRST_CLAUSE_GAP,
         "does not say this rule's own first clause does not reach the "
         'variant case. that clause is what pushed the reported run toward '
         'obeying the reminder, so the exemption has to be written down here '
         'rather than inferred'),
        (SKIPPING_A_COPY,
         'does not say skipping a scoped copy is not skipping a swarm. that '
         'is the sentence that keeps the anti-skip clause and the new clause '
         'from reading as a contradiction'),
        (DEFERS_TO_GLOBAL,
         'does not defer to the user-level `CLAUDE.md` for the mechanism, so '
         'a reader here cannot find out why the variants are wrong rather '
         'than merely redundant'),
    ))
    return True


def check_review_code(problems, profile):
    label = f'{profile}/review-code Step 2'
    path = os.path.join(REPO, 'profiles', profile, '.claude', 'skills',
                        'review-code', 'SKILL.md')
    lines = read_lines(problems, label, path)
    if lines is None:
        return False
    section = slice_at(problems, label, '"Step 2" heading(s)', lines,
                       SCALE_START, (HEADING,))
    if section is None:
        return False

    require(problems, label, section, (
        (ONE_SWARM_HEADING,
         'the scale step does not carry the one-swarm clause. the global '
         'rule is only read if it is read, and this step is what is in '
         'context at the moment a fleet is sized'),
        (PANEL_PER_VARIANT,
         'does not say obeying the reminder launches this panel once per '
         'variant over one diff. the cost is the argument, and a step about '
         'scale that omits it has nothing to weigh'),
        (DECLINE_AND_SIZE,
         'does not tell the run to decline the variants and size one swarm '
         'here. the two halves belong together: declining without sizing '
         'reads as a reason to run nothing'),
        (NOT_A_SCALE_DECISION,
         'does not say the variants are not a scale decision. that is the '
         'specific wrong answer available at this step -- treating the '
         'variant count as an input to `scale` rather than as noise'),
        (DEFERS_TO_GLOBAL,
         'does not defer to the user-level `CLAUDE.md` for the mechanism'),
    ))
    return True


def main():
    if len(sys.argv) > 1 and sys.argv[1] == 'rules':
        print(RULES, end='')
        return 0

    instructions = discover('instructions')
    skills = discover('skills')
    if not instructions and not skills:
        print('1 problem(s):')
        print(f'  {vacuous("instructions")}')
        return 1

    problems = []
    checked = 0

    for profile in instructions:
        if check_global(problems, profile):
            checked += 1

    for profile in skills:
        for check in (check_autopilot, check_review_code):
            if check(problems, profile):
                checked += 1

    if problems:
        print(f'{len(problems)} problem(s):')
        for problem in problems:
            print(f'  {problem}')
        return 1

    covered = sorted(set(instructions) | set(skills))
    print(f'ok: {checked} section(s) across {len(covered)} discovered '
          f'profile(s): {", ".join(covered)} '
          f'({len(instructions)} with CLAUDE.md, {len(skills)} with skills)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
