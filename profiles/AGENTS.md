# `profiles/` — one directory per machine setup

Each machine's dotfiles and agent configuration live in their own directory here. Three
are real copies — `larrabeedylan_work_darwin`, `larrabeedylan_work_linux` and
`larrabeedylan_home_darwin` — and `larrabeedylan_home_pi` symlinks `skills/`, `hooks/`
and `scripts/` into the home profile rather than being a fourth copy; see its own
`AGENTS.md`.

The two work profiles are **byte-identical**, and the home profile is the work profile
put through a fixed substitution list. `profiles/check-transform.py` is the authority for
that list and for both comparisons; [skills.md](.claude/rules/skills.md) states the rule, and this file
records why the checker exists and what its allowlist is for. Run it with
`profiles/check-transform.py check`, and `rules` to print what it checks.

## Where the rules for profile files are

`profiles/.claude/rules/` holds them, one file for each area. Claude Code loads a file when
you open a path that its `paths:` list matches. The patterns are relative to `profiles/`.
Nothing there is installed, and neither `.claude` nor `__pycache__` is a profile: the
installer and `tests/profile_discovery.py` both skip them.

They are here and not in a `.claude/rules/` at the repository root, because a subagent in a
worktree under `.claude/worktrees/` does not load that folder. They are not a `CLAUDE.md` in
a profile's `skills/` or `hooks/`, because the installer would link it into `~/.claude/`, where
it loads in other repositories.

## Profile-only sections: a deliberate difference without exempting the file

Wrap a passage that only some profiles should carry in a section:

```
<!-- profile-only: home -->
…
<!-- end profile-only -->
```

Use `#` or `//` as the leader in a script. The tags are `work`, `home`, `work_darwin`,
`work_linux` and `home_darwin`. The Pi has no tag of its own, because it reads the home
copy through its symlinks.

When the checker compares profile A with profile B, it removes each section whose tags
do not include the other profile. It then compares the rest exactly as before. Every line
outside a section stays enforced. A whole-file allowlist entry gives that up for the
whole file.

The checker does not read a link for markers. It checks them in the copy the link points to,
because a work profile links the home `changes-explain`, whose sections are tagged `home`.

**Prefer a section to an allowlist entry** wherever the difference is a few separate
passages. `skill-env.sh`, `changes-explain`, `stage1_recon.md` and the `reflect-week`
work pair moved from the allowlist to sections for this reason. The close-out step in
`fix-linear` and `fix-freeform` is in every profile; its ticket-filing paragraph is a
home section that points at `autopilot/filing.md`, which only the home profile ships
(`autopilot/merge-queue.md` is the second file of that kind), and
the work copies' shorter report is a work section. Keep the allowlist for files
that are two implementations rather than one file with a few variants: `fix-feedback`,
`notify-send.sh`, `skills/AGENTS.md`. Keep it also for files that cannot carry a comment
in the right place: the JSON example, and YAML frontmatter such as `changes-diagram`'s.

Each section costs two lines of loaded context in the copy that carries it, and none in
the copies that do not. Put the blank line that separates a section from the next heading
**inside** the section. A blank line outside it is left behind in the stripped copy and
reads as drift.

## Mise tools for one profile

`mise/global.toml` lists the tools every profile installs. A profile that needs more ships
`.mise-tools.toml` in its own directory, with a `[tools]` table. The installer links it to
`~/.config/mise/conf.d/demeter-profile.toml`, never into `~`, and removes that link when the
selected profile has no such file. The file sits outside `.claude/`, so the transform check
does not compare it between profiles.

**Never declare one tool in both files.** mise 2026.4.28 lets the alphabetically first
`conf.d` file win and 2026.12.18 the last, so an override would depend on the mise release.
To give one profile another version, move the tool out of `mise/global.toml` and into the
file of every profile that needs it. `tests/check-installer-mise.sh` fails on a tool in both
files, and on an `npm:` tool with `node` in neither.

## The GitHub organization a profile clones

A profile that ships `.github-org`, one line that names a GitHub organization, gets the
installer's organization step. The step clones every unarchived repo the machine lacks and
fast-forwards the clean clones. The file is the only gate, because `SKIP_LIST` is keyed by
machine and cannot tell a home Mac from a work Mac. A profile without it prints nothing. Both
home profiles ship it, and the Pi's is a link to the home Mac's.

- **Clones land beside the main Demeter checkout**, found through `--git-common-dir`, so a run
  from a worktree never clones into it. A checkout outside `$HOME` skips the step: a
  scratch-`HOME` run would otherwise move the real clones.
- **Your own work is a warning, and GitHub is a failure.** A clone that is dirty, diverged,
  without an upstream branch or of another repo is named and left where it is. Only a listing,
  a clone or a fetch that fails is a failed step.
- **The checkout the installer runs from never moves**, or an old installer would finish on new
  files.
- **ssh may not ask.** `prevent_tool_prompts` does not reach ssh, which reads the terminal
  itself, so the step sets `BatchMode=yes`.
- **The Pi runs Gaia's `repos-sync` instead.** See
  [its `AGENTS.md`](larrabeedylan_home_pi/AGENTS.md).

`tests/check-org-repos.sh` drives all of it against planted repos.

## Two things the transform never touches

- **URLs.** Never add a URL-rewriting rule. An allowlisted file is hand-maintained per forge, so a literal example URL in it is correct where it sits.
- **A quoted trigger phrase in frontmatter.** `changes-diagram`'s `description:` carries both "visualize the MR" and "visualize the PR" on every profile, because a user on either machine types either word. Prose in a description still transforms.

A work copy that says the neutral "change request" transforms to "change request". Never hand-edit the home copy to "pull request": it reads as drift.

## Before changing a mechanism, read its history

The reasoning and the incidents behind the rules here are in [agents-profiles.md](../docs/rationale/agents-profiles.md), one copy for every profile. Each line names the rule as [skills.md](.claude/rules/skills.md) does.

- **An asserted guarantee is not a guarantee**: before changing `check-transform.py check`, read [An asserted guarantee is not a guarantee, and this one had already failed on both halves before anybody looked](../docs/rationale/agents-profiles.md#an-asserted-guarantee-is-not-a-guarantee-and-this-one-had-already-failed-on-both-halves-before-anybody-looked).
- **`derive --apply` refuses an allowlisted path**: before changing `derive --apply` or the allowlists, read [`derive --apply` destroyed the thing the allowlist protects, and `check` went green because it did](../docs/rationale/agents-profiles.md#derive---apply-destroyed-the-thing-the-allowlist-protects-and-check-went-green-because-it-did).
- **Profile divergence is a mechanical transform, not prose rewriting**: before changing the substitution list in `check-transform.py`, read [How the transform rule was arrived at, and its two never-transform cases](../docs/rationale/agents-profiles.md#how-the-transform-rule-was-arrived-at-and-its-two-never-transform-cases).
