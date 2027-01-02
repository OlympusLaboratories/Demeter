# `tests/` rules

Each bullet is an invariant, then the doc that explains why, as a path from the repository root.
Read that doc before you change what the bullet covers.

## The checks

```
tests/
  run-all.sh            # the suite's only entry point; skips declared helpers; `rules`, `list`
  check-link-roots.sh   # every link_file dest is under a declared root; `rules` prints what it checks
  check_link_roots.py   # the static half of the above
  skip_unless_os.sh     # skip_unless_os <uname -s name> <what needs it>, sourced by the checkers that run on one OS only; a declared HELPER
  profile_discovery.py  # sole owner of "which profiles are real": discover(), names(), merge_claim_label(); also unreadable_skills(); a declared HELPER; `rules` prints it
  check-profile-discovery.py # drives discover(), names() and unreadable_skills() against planted trees; `rules` prints it
  rc_discovery.py       # sole owner of rc copies, region spans and the shell roster; a declared HELPER; `rules`, `list`, `shells`
  check-rc-discovery.py # drives rc_copies(), span() and resolve_shells() on planted trees; `rules` prints it
  check-profile-literals.py # no file under tests/ hardcodes a profile name, bar declared exemptions; `rules` prints it
  check-discovery-owner.py # no file under tests/ decides which profiles are real, bar declared owners; `rules` prints it
  uninstall-roundtrip.sh # plant a link under every root, sweep, assert none survive
  check-change-request.py # the ping's link resolution order, over every profile copy; `rules` prints it
  check-publish-artifact.sh # the artifact publish seam's exit codes, visibility and args, under every shell; `rules` prints it
  check-run-checklist.py  # the run checklist's schema, flag gating, rendering, the agent ID that stays off the page, record, concurrent ticks and a tick during a publish, the plan tick arming the gate, and autopilot Step 4b links; `rules` prints it
  check-plan-gate.py      # the plan gate's Stop-hook interlock, the question hook's link hold, its TTL and its url validation; `rules` prints it
  check-quota-gate-rule.py # the pause gate reads every provider through quota.py and derives its meter by `group`, across autopilot, pause and unpause; `rules` prints it
  check-quota-script.py   # quota.py on planted readings, a stub codex and a local server: the floor, the return, the request limits; `rules` prints it
  check-next-task.py      # next-task.py on planted tickets and sessions: the order, the triage switch, the phase gate, each way a session has a ticket, both error exits; `rules` prints it
  check-checklist-gate.py # the run checklist's Stop-hook interlock and reconcile's blocker ladder; `rules` prints it
  check-notify-body.py    # when a notification body earns a change-request link or, on an unarmed or threshold ping, a checklist link; `rules` prints it
  check-ping-threshold.py # the ping threshold in handle() and in --ping, the pings that always send, and both fix skills passing it; `rules` prints it
  check-verdict-commands.sh # the forge helpers' verdict-clearing subcommands
  check-merge-head.py     # each merge command driven against a stubbed forge: the head SHA is required and sent, and a refusal exits non-zero, also from GitLab's auto-merge cancel and rebase. also `pr-checks` on a planted repo: it refuses a head that lacks the newest local commit; `rules` prints it
  check-merge-claim.py    # the merge queue driven against planted bare repos; the lease is load-bearing; `rules` prints it
  check-merge-queue.py    # queue.py driven against planted bare repos and a stub store, and the page's prose gated on each profile's own label; `rules` prints it
  check-vendor-skills.sh  # lib/vendor.sh driven against planted repos: update, offline, collision; `rules` prints it
  check-org-repos.sh      # step 20 against planted repos, on the Mac and the Pi path; `rules` prints it
  check-installer-mise.sh # the mise step under `set -e` must not abort the installer, every `npm:` tool has `node` declared, no tool is in both mise files, and no tool may prompt under `-y`; `rules` prints it
  check-installer-failures.sh # failed steps are recorded, repeated at the end, and exit 1 only after the last step; the failure push and record; `rules` prints it
  check-install-tools.sh  # shell/install-tools.sh run whole on stub commands: no brew, sudo or apt-get under another HOME, both under the account's own, and the exit status of each; `rules` prints it
  check-installer-profiles.sh # install.sh's help, menu and single-profile choice leave out profiles/__pycache__; `rules` prints it
  check-dead-skill-links.py # a session start removes dead skill links into this repo, and nothing else; `rules` prints it
  check-stale-installs.sh # lib/stale.sh and the stale-install step against planted fake installs; `rules` prints it
  check-rdev-bootstrap-size.sh # the rdev bootstrap under a scratch HOME: under 4 CPUs or 4 GiB it clones only Demeter and writes no done marker; skipped off Linux; `rules` prints it
  check-rdev-refresh.sh   # the rdev refresh against planted repos: once per start, local edits carried over or parked under refs/rdev-refresh/, never the shared stash; skipped off Linux; `rules` prints it
  check-claude-wrapper.sh # the editor wrapper takes the passed binary off argv, never as a prompt; `rules` prints it
  check-merge-claude-settings.py # the Pi's model-key merge into a settings.json Gaia owns, and one advisorModel in every shipped settings.json that the merge lands; `rules` prints it
  check-advisor-gate.py   # notify.py's advisor gate: the hold, systemMessage and push when a reply ran without the profile's advisor; `rules` prints it
  check-advisor-restate.py # advisor-restate.py's notice for a restatement in a Bash description, its once-per-call reminder, notify.py's Stop judgement through it, its pattern against agent-watch's, and its registration; `rules` prints it
  check-seed-fable-consent.py # lib/seed-fable-consent.py on planted ~/.claude.json files, its agreement with notify.py and its installer wiring; `rules` prints it
  check-api-help-shape.py # each forge adapter's `help` output-shape column against an oracle table; `rules` prints it
  check-body-len.py       # every length a forge adapter emits describes the text it sent; `rules` prints it
  check-worktree-rcs.py   # the worktree regions in every profile rc stay byte-identical; `rules` prints it
  check-wtclean-counts.py # wtclean driven under bash and zsh over planted repos; `rules` prints it
  check-forge-watch.sh    # the watcher's terminal-state classification, the hold on a head that lacks the newest local commit, the second poll that green needs, stale-verdict ageing, which review threads count as open, its GH_TOKEN hand-off and a run under /bin/bash; `rules` prints it
  check-forge-token.py    # forge-token.py and both forge helpers read ~/.secrets from a planted HOME and never run a line; `rules` prints it
  check-migrate-credentials.py # migrate-credentials.sh against planted HOMEs: dry run, apply, skip, no value printed; `rules` prints it
  check-merge-staged-secrets.py # lib/merge-staged-secrets.py against planted HOMEs, its agreement with forge-token.py and its installer wiring; `rules` prints it
  check-seed-gh-auth.py   # lib/seed-gh-auth.py against a planted HOME and a stub gh: the login, git's credential helper, its agreement with forge-token.py and its installer wiring; `rules` prints it
  check-forge-by-host.py  # skill-env.sh applies by_host only where the origin host matches; a non-GitHub profile ships the GitHub adapter and the hand-over of fix-feedback and changes-explain; `rules` prints it
  check-diagram-template.py # the diagram page's viewport and view maths; copies byte-identical; `rules` prints it
  check-py-root.py        # changes-diagram's py_root derivation, driven end to end, and its type hints left unevaluated so Python 3.9 loads it; `rules` prints it
  check-transform-derive.py # the derive guard's refusal, --force report and allowlist liveness; `rules` prints it
  check-profile-transform.sh # runs profiles/check-transform.py check inside the suite; `rules` prints it
  check-tracked-ignored.sh # no tracked file is named by .gitignore; `rules` prints it
  check-transform-sections.py # profile-only sections: parsing, stripping, marker errors, derive refusal; `rules` prints it
  check-stdin-body-rule.py  # the stdin seam for skills that post prose through a helper; `rules` prints it
  check-worktree-home-rule.py # the scratch-HOME seam in both fix skills; `rules` prints it
  check-swarm-opt-in-rule.py # the swarm-budget seam: Workflow is offered, a flag authorises one run; `rules` prints it
  check-serialized-merge-rule.py # autopilot Step 9's base check, the direct-merge fallback rules and the commit that a merge call names in every profile, and the merge-claim sections required or refused per profile by its own label; `rules` prints it
  check-workflow-scripts.py # the prose/script seam for the Workflow skills' workflow.js; `rules` prints it
  check-kludge-synthesis.py # review-kludge's Stage 2 executed under node with stubs; `rules` prints it
  check-review-mutation-rule.py # the write prohibition in every swarm skill's delivered agent prompts; `rules` prints it
  check-swarm-payload-rule.py # review-code never trims its diff, changes-description's payload sizing, and the collapse of identical copies; `rules` prints it
  check-swarm-verify-loop.py # review-code's per-file panels, scale floor, whole-diff refusal and repeated asks, the bounded fix re-check, model pins, the advisor rule, messages sent to the agent ID and never to a name, the ban on a kill by name or pattern, the --spec round, what /spec and /refine-brief may write, --approve-plan, the skill a resumed run loads, the repository a fix run stands in, the path of work that needs no commit, human steps, the phase label, the re-auth question, the apply that counts only after the last push, the main rules of eight autopilot step files and the move to In Progress; `rules` prints it
  check-no-repository-run.py # a fix run asks for a checkout only after Step 2 has decided that a file must change, each git block before that has its own skip, and a whole run's commands driven in a folder outside every repository, then moved to a checkout; `rules` prints it
  check-slack-mention.py    # the Slack mention's position in the sent payload, on a thread's root only; `rules` prints it
  check-feedback-superset-rule.py # the superset rule across fix-feedback and autopilot branch 1; `rules` prints it
  check-review-code-git-shape.py # no $(git ...) in review-code's Step 0/1 fences, single quotes around branch names, whole diffs; `rules` prints it
  check-review-kludge-git-shape.py # review-kludge Step 1 resolves no default branch; `rules` prints it
  check-watcher-cwd-rule.py # autopilot Step 5's watcher runs from outside the worktree; `rules` prints it
  check-scoped-variant-rule.py # the scoped-variant rule agrees across its three files; `rules` prints it
  check-verdict-provenance-rule.py # a review's commit_sha is not the commit its verdict was on; `rules` prints it
  check-render-plan.py    # render-plan.py: schema caps refuse, fixed section order, hostile text inert, items round trip, the --requirements block; `rules` prints it
  check-review-provider.py # run-codex.js against a stub codex and claude: schemas, the payload from git, the hidden home folder, every exit, resume, the run record Agent Watch reads, the `wfwatch` counts, no Claude stand-in, and the provider defaults and skill text; `rules` prints it
  check-usage-shared.py   # the files that claude-usage and codex-usage share are identical and name no provider; `rules` prints it
  check-page-determinism.py # plan, checklist, queue and diagram render byte-identical across hash seeds, time zones and locales; `rules` prints it
  check-page-theme.py     # pagekit.py: token parity, 4.5:1 text contrast, system fonts, icons, no style in a renderer; `rules` prints it
  check-oversize-review-rule.py # autopilot replaces a reviewer that declined a too-large change with one --scale 2 swarm and never re-triggers it, and each forge helper's status call prints the label that marks the skip; `rules` prints it
  check-claude-md-roster.py # this file's own tests/ roster matches the suite, both directions; `rules` prints it
  check-claude-md-size.py # every CLAUDE.md and .claude/rules/ file stays under a 40k-char budget, is linked from the root, and names paths that exist; `rules` prints it
  check-skill-size.py     # every SKILL.md has a description and stays under its budget, and so does each .md file beside it. autopilot, fix-linear and fix-freeform have a smaller budget, and a table row for each of those files and for no other, and each of those files ends with a `## Next` section unless `NO_FOOTER` names it. no .md, .py, .js, .sh or .html file of any skill, a linked one included, no script in `hooks/` or `scripts/`, and none of `settings.json`, `environment.json.example`, `skills/AGENTS.md` and `hooks/AGENTS.md` names a path to a skill, script, hook or tool file that does not exist, unless the root .gitignore names that file or its folder; `rules` prints it
  check-agents-md-size.py # every AGENTS.md under a 75k-char budget, every .md file in docs/ and every file in docs/rationale/ under the Read limit, each docs/ conventions-* file under 70,000 bytes, and the docs/ half driven on a planted tree; `rules` prints it
  check-commit-signing-rule.py # the commit-signing prohibition in the commit steps; `rules` prints it
  check-staging-rule.py   # the staging policy, the index refresh and the dirty-path stop in the commit steps, the flag checkpoint and commit-msg Step 1c, and the stray-write read; `rules` prints it
  check-dependency-install-rule.py # the fix skills install dependencies and run `mise trust` in a fresh worktree without asking, and every implementer brief carries the trust rule; `rules` prints it
```

## Conventions

- **A roster of checkers is a list that goes stale, so CI derives it**: CI calls only `tests/run-all.sh`, which discovers every `tests/*.py` and `tests/*.sh`; never hand-list checkers or add a `paths:` filter. Declare non-checker helpers in `HELPERS`. Every checker runs even after one fails, and executability is checked first. `check-transform.yml` stays a separate workflow. → `tests/run-all.sh rules`
- **`tests/` discovers profiles and never names one**: never name a profile literally in `tests/`; discover through `tests/profile_discovery.py`'s `discover(capability)` (`skills`, `hooks`, `scripts`, naming every capability the checker drives) or `names()`. Zero discovered profiles is an error, and a missing artefact is reported per profile, never skipped or raised. `tests/check-profile-literals.py` enforces this with declared, reasoned exemptions. → `tests/check-profile-literals.py rules`
- **`rc_discovery.py` owns the span anchors**: `tests/rc_discovery.py` is the one owner of the `wtclean` span anchors, `rc_copies()` and `span()`; a checker must not locate the span itself or `importlib`-load a sibling checker. The vacuous guard counts copies, not extracted spans, and `REGIONS` stays the owner of which regions exist. → `tests/rc_discovery.py rules`
- **This file's `tests/` roster matches the suite**: `tests/check-claude-md-roster.py` requires every discovered `tests/` checker to have an entry in this file's `tests/` roster, and every entry to name a file under `tests/`. Add a roster line with every new checker, and keep its description accurate, since the checker cannot see a stale description. → `tests/check-claude-md-roster.py rules`
- **The shellcheck targets are derived**: the shellcheck step derives its targets from `git ls-files` filtered on a tokenised shell shebang (so `zsh` and `fish` are excluded), never a hand-written path or extension list. Zero derived scripts is an error, and the step prints what it linted and every skipped `*.sh`. → `.github/workflows/shell-checks.yml`
- **The suite passes on Python 3.9 and 3.12**: macOS ships 3.9 as `/usr/bin/python3`, so CI runs `tests/run-all.sh` on both. The 3.9 job also links `/usr/bin/python3` to 3.9, because a checker that sets `PATH=/usr/bin:/bin` would otherwise get Ubuntu's own Python. It names `ubuntu-24.04`, because GitHub builds no Python 3.9 for Ubuntu 26.04; never move it to `ubuntu-latest`. → `.github/workflows/shell-checks.yml`
- **Every slice helper masks fences at both ends**: every `tests/` checker that slices prose by anchor (`slice_at`, `find_one`, `slice_from` or `commit_slice`) must apply `fenced_mask` to the start-anchor search as well as the terminator search. A fix to one copy must reach all of them; one shared `slice_at` declared in `HELPERS` is owed its own ticket
- **`check-discovery-owner.py` exempts only scratch-tree bases**: `check-discovery-owner.py` exempts a `profiles` path only when its base identifier is bound in that module from `tempfile.mkdtemp` or `TemporaryDirectory`; every `REPO`-rooted path stays reported. Never exempt a whole file to admit a planted fixture, and never stop resolving unknown bases. → `tests/check-discovery-owner.py rules`
