# Demeter — Shared Dotfiles

## Project Overview

Demeter is a shared dotfile repo. Each machine setup lives in its own profile directory under `profiles/`. An interactive install script symlinks everything to the right places on any machine (macOS or Linux).

**Every rules file has a size budget.** On a 200K context window, Claude Code warns when a
file loaded at session start passes 40,000 characters, and cuts one loaded on demand there.
`tests/check-claude-md-size.py` fails CI above that. Add a rule to the file that covers the
code it governs, by the map below. This file is only for rules true across the repository.
Put the history and reasoning in the doc that owns the code, or in the file that
[docs/conventions-rationale.md](docs/conventions-rationale.md) names for the rule.

## Where the rules are

| Before you change | Read |
|---|---|
| `tests/`, or a check that CI runs | [tests/CLAUDE.md](tests/CLAUDE.md) |
| `tools/` | [tools/CLAUDE.md](tools/CLAUDE.md) |
| `shell/` | [shell/CLAUDE.md](shell/CLAUDE.md) |
| `vscode/` | [vscode/CLAUDE.md](vscode/CLAUDE.md) |
| `lib/`, or an installer step that calls it | [lib/CLAUDE.md](lib/CLAUDE.md) |
| `profiles/<p>/.claude/`, or `profiles/check-transform.py` | [skills.md](profiles/.claude/rules/skills.md) |
| `autopilot`, the fix skills, `commit-msg`, `plan-tasks`, `refine-brief`, `pause`, `unpause`, `spec`, `changes-diagram`, a script a run calls | [runs.md](profiles/.claude/rules/runs.md) |
| `review-code`, `review-kludge`, `changes-description`, `docs-humanize`, `workflow-resume` | [reviews.md](profiles/.claude/rules/reviews.md) |
| `.claude/hooks/`, `ping`, the notification transports | [hooks.md](profiles/.claude/rules/hooks.md) |
| A profile's `.zshrc`, `.zshrc.local` or `.bashrc` | [shell-rcs.md](profiles/.claude/rules/shell-rcs.md) |

**Claude Code loads each of these when you open a file it covers with the Read, Edit or Write
tool.** A `sed` or a script loads nothing, so read the file yourself first.

## Repo Structure

```
Demeter/
  install.sh              # Interactive symlink installer (idempotent)
  uninstall.sh            # sweeps every declared link root; -y answers prompts
  migrate-credentials.sh  # moves both forge tokens from ~/.claude/.mcp.json into ~/.secrets; a dry run unless --apply
  .github/
    workflows/
      ai-review.yml       # Hephaestus AI review on every PR
      check-transform.yml # profile drift check, on any PR touching profiles/
      shell-checks.yml    # shellcheck + tests/run-all.sh on Python 3.12 and 3.9 + make check in tools/, on every PR
  _vendor/skills.txt      # third-party skills the installer fetches into _vendor/.cache/
  lib/                    # Shell libraries sourced by the installer and its siblings
    paths.sh              # git_excludes_path + demeter_link_roots
    vendor.sh             # fetches and plans the skills _vendor/skills.txt names
    stale.sh              # finds other installs of a mise tool and the command that removes each
    seed-fable-consent.py # records Fable usage consent in ~/.claude.json when Claude Code's cached flags ask for it
    merge-staged-secrets.py # merges rdev's staged secrets file into ~/.secrets by variable name
    seed-gh-auth.py       # logs gh in to github.com with the GitHub token in ~/.secrets; with --git, makes gh git's credential helper
  tests/                  # Mechanical checks over the installer and its siblings; tests/CLAUDE.md lists each one
  tools/                  # First-party projects shared by every profile
    claude-usage/         # VS Code extension, linked into ~/.claude/tools/
    codex-usage/          # VS Code extension, the same for Codex
    worktree-sync/        # VS Code extension, linked into ~/.claude/tools/
    forge-watch/          # watch.sh — the change-request watcher autopilot Step 5 arms
    merge-queue/          # queue.py — draws the merge claim refs as one public page per repository
  git/                    # Git config shared by every profile
    ignore                # machine-wide gitignore, linked to core.excludesFile
  shell/                  # Terminal experience shared by every profile
    terminal.zsh          # gap-filling zsh fragment, sourced last from each rc
    starship.toml         # prompt config (copy of rdev's)
    tmux.conf             # ~/.tmux.conf, or ~/.tmux.conf.local on rdev
    install-tools.sh      # installs the tools + zsh plugins terminal.zsh uses
  mise/                   # System CLIs managed by mise, shared by every profile
    global.toml           # linked to ~/.config/mise/conf.d/demeter.toml; upgraded on every run
  vscode/                 # Editor settings shared by every profile
    lib.sh                # editor CLI + path resolution, shared with install.sh
    settings.json         # symlinked over VS Code's user settings.json
    extensions.txt        # extension ids the installer keeps present
    extensions-keep-updated.txt  # extension ids the installer also updates to latest on every run
    sync-extensions.sh    # rewrites extensions.txt from the current machine
  profiles/               # One directory per machine profile
    .claude/rules/        # Rules for profile files, loaded by path; never installed
    check-transform.py    # enforces the work<->home transform and the work pair; `rules` prints what it checks
    larrabeedylan_home_pi/  # Raspberry Pi app host; skills/hooks/scripts symlink to home_darwin's
    <profile>/            # e.g. larrabeedylan_work_linux
      .zshrc
      .bash_profile
      .mise-tools.toml    # optional: its own mise tools
      .github-org         # optional: the GitHub organization whose repos step 20 clones
      .claude/
        CLAUDE.md         # global agent instructions, synced to ~/.claude/CLAUDE.md
        settings.json     # permissions, hook registrations, model tiering
        notify.json.example       # notification transport template; seeded to ~/.claude/notify.json
        environment.json.example  # forge/reviewer/artifact-store overrides; seeded to ~/.claude/environment.json
        skills/           # Claude Code skills, synced to ~/.claude/skills/
          <skill-name>/
            SKILL.md
            workflow.js   # the four Workflow skills only: the swarm script, passed by path
            run-codex.js  # review-code only: runs its workflow.js with `codex exec` as the agents
            fallback.md   # fix-freeform, fix-linear, review-kludge: the rare-path steps, read on demand
            github.md     # fix-feedback and changes-explain, work profiles only: a link to the home copy, read for a GitHub change
            <step>.md     # autopilot, fix-linear and fix-freeform only: one file for each step, named by the table in its SKILL.md; autopilot's merge-queue.md and filing.md are home only
            questions.md  # spec only: the question rules /spec, /refine-brief and both fix skills' --spec read
            templates.md  # refine-brief only: the shape of a brief and of the phase overview
            create.md     # plan-tasks only: Steps 8 and 9, read once the user approves the plan
        hooks/            # Hook scripts, synced to ~/.claude/hooks/
        scripts/          # Helper scripts used by skills
          skill-env.sh    # the per-machine seam; `check` prints what a skill will see
          publish-artifact.sh # publishes HTML to the self-hosted store; exits 3 if absent
          pagekit.py          # the design system every published page is drawn from
          render-plan.py      # validates a plan's JSON and renders the plan page; `schema`, `rules`
          quota.py            # `pause` or `carry on`, from the limits of every provider a run uses; `help`
          next-task.py        # which tickets can start now, in what order, and which a live session has; `help`
          run-checklist.py    # renders and publishes a fix/autopilot run's checklist; `rules` prints it
```

## Context Discovery

Before planning or making changes in a directory, **read the `README.md`, `AGENTS.md` and `CLAUDE.md`** at the root of that directory (and any parent directories up to the repo root) if they exist. Skip the repo root's own `README.md`: it is the human install guide, and this file summarises the installer. Read its section only where a rule points at it, as the rdev tokens rule in `lib/CLAUDE.md` does for *Forge tokens on rdev*. These files contain important context about the directory's purpose, conventions, constraints, and how components interact. This applies to research, planning, and implementation — not just code changes.
**The rationale lives in those docs, not in a rules file.** A `CLAUDE.md` and a file under
`profiles/.claude/rules/` carry the invariants. The reasoning behind each — the failure it was
written against, the traps it leaves — lives in the doc that owns the code, named at the end of
each bullet, and in the files that
[docs/conventions-rationale.md](docs/conventions-rationale.md) lists: `lib/`, `git/`,
`shell/`, `vscode/`, `profiles/`, `tools/` and its tools, and each profile's
`.claude/skills/` and `.claude/hooks/`. Each `AGENTS.md` keeps the rules and indexes its
history in [docs/rationale/](docs/rationale/): read the indexed section before you change
the mechanism it names.


## Install Script (`install.sh`)

The installer does the following in order:

1. Selects the profile to install — from the first CLI argument (a `profiles/` subdirectory name or a path), else auto if only one profile exists, else prompts. `install.sh --help` lists available profiles, and `-y`/`--yes` answers every prompt.
2. Detects machine type — macOS = `mac`, a Raspberry Pi (`/etc/rpi-issue` present) = `pi`, any other Linux = `linux`. The Pi needs a type of its own rather than sharing `linux` with the rdev box: `SKIP_LIST` is keyed by machine, and the two need opposite treatment
3. Initializes no git submodules. The repo has none, and third-party skills are fetched at step 11
4. Symlinks dotfiles from `profiles/<profile>/` to `~/` (skipping `.claude/`, `.mise-tools.toml`, `.github-org`, and any path listed in `~/.rdev-managed.json` on an rdev box)
5. Symlinks `shell/` config (`terminal.zsh` to `~/.config/zsh/`, `starship.toml`, `tmux.conf`) and offers to install any missing terminal tool or zsh plugin. Under a `HOME` that is not the account's home folder it calls neither `brew` nor `apt-get`, prints the packages it skipped, and does not fail the run for them. Then symlinks `mise/global.toml` to `~/.config/mise/conf.d/demeter.toml`, and the profile's optional `.mise-tools.toml` beside it as `demeter-profile.toml`, removing that link when the profile has none. Then prompts to `mise install` and `mise upgrade` the tools both name, and only those. No tool may be in both: mise releases disagree on which file wins (→ `profiles/AGENTS.md`). mise reads all of `conf.d` as global config, which leaves `~/.config/mise/config.toml` to the user. The file is not named `mise/config.toml`, which mise loads as a project config inside the repo. Then, whenever mise is present and even when that prompt is declined, looks for other installs of each tool except `node`, and for old mise versions. `lib/stale.sh` names each copy's owner from its path, and the commands that remove it. Once the mise shim runs `--version` with a bare `PATH`, the installer removes every copy of the tool's own package (npm, Homebrew cask or formula, Claude's installers, pipx, uv tool, cargo) and moves a loose file in a user bin directory to `<path>.stale`, with no prompt, inside one `STALE_STEP_BUDGET` (180 s) for all removals. A formula that will not uninstall is unlinked. It then searches again, and every copy still found is a failed step with its command or `remove it by hand`: an unknown owner, another package's copy, or a `sudo` command it never runs. Copies in `/usr/bin`, `/bin`, `/usr/sbin` and `/sbin` are ignored. The step, and each tool's check inside it, runs under `run_contained`, so a crash or a scan that stopped is one failed step, a removal that hangs is cut off by the budget, and the later steps still run. `node` is skipped: another node, such as Homebrew's, is a runtime in its own right rather than a stale copy, and would otherwise be listed in red on every run. A tool with no mise copy, a mise copy that does not run and a declined prune of old mise versions are listed in red at the end without failing the run. Under a `HOME` that is not the account's home folder nothing is searched, removed or pruned, and that is listed in red without failing the run. Report-only on the Pi, where a scan that stopped is still a failed step. Warns and continues when mise is absent. Runs on the Pi too, where nothing uses the mise binary yet: Gaia owns the PATH of the `jarvis` services
6. Symlinks `.claude/` contents individually (skills linked per-directory into `~/.claude/skills/`)
7. Unifies worktree project dirs into their main checkout's by running `.claude/hooks/link-worktree-session.py --backfill`, first probing it under a bare `PATH` (`/usr/bin:/bin`) — the environment Claude Code actually spawns hooks in
8. Copies the staged `~/.config/nvim/notify.json` to `~/.claude/notify.json` at mode 600 when it exists (the rdev persisted-files slot, overwritten on every run). Otherwise seeds `~/.claude/notify.json` (mode 600) from the profile's `notify.json.example` when absent. Then probes `notify.py` under the same bare `PATH` and names the fields still set to `REPLACE_ME`. Never overwrites a filled-in config unless a staged copy exists. Then probes `advisor-restate.py --check` under the same bare `PATH`
9. Seeds `~/.claude/environment.json` from the profile's `environment.json.example` when absent, then runs `skill-env.sh check` and reports whether the forge API helper it resolves to is actually installed. Never overwrites an existing config, and a malformed one is a warning rather than a failure — the skills fall back to the defaults compiled into `skill-env.sh`
10. Merges the staged secrets file into `~/.secrets` by variable name with `lib/merge-staged-secrets.py`, at mode 600, when `~/.config/nvim/.secrets` exists. That path is an allowlisted slot in rdev's persisted-files service — not an nvim integration — which restores the file from GCP at instance provision, so this step puts the forge tokens where the forge helpers read them. A staged name replaces that name's line, and every other line stays. The merge is unconditional on purpose: the staged file is the source of truth, so a rotated token propagates on every run. A no-op on every machine without that path. Then runs `lib/seed-fable-consent.py` on `~/.claude.json` on every machine, work profiles included, unless `SKIP_LIST` names `fable-consent`. It records Fable usage consent only when Claude Code's cached flags ask for it, prints the organization it recorded for, never creates the file and never changes a present key. Then runs `lib/seed-gh-auth.py` on `linux`, the rdev box; `SKIP_LIST` carries `gh-auth:mac` and `gh-auth:pi`, so it is skipped on `mac` and `pi` by default. When `gh` is on `PATH` or in `~/.local/share/mise/shims` and `~/.secrets` sets `GITHUB_PERSONAL_ACCESS_TOKEN`, it logs `gh` in to github.com with that token on stdin when gh's stored token differs. It strips `GH_TOKEN` and `GITHUB_TOKEN` from every `gh` call, never prints the token, and skips when `gh` or the token is absent. Then runs `lib/seed-gh-auth.py --git` on `mac` and `linux`; `SKIP_LIST` carries `git-credential:pi`. When `gh` holds a login for github.com, it sets git's credential helper for github.com and gist.github.com to a line that finds `gh` each time git runs it, so a `gh` upgrade cannot break it. It never logs in, and skips when `gh` is absent or logged out
11. Fetches the latest commit of every repository in `_vendor/skills.txt` into the gitignored `_vendor/.cache/` (sparse, depth 1) and symlinks each listed skill into `~/.claude/skills/`. A failed fetch warns and keeps the previous copy; a skill with no copy at all is a failed step. A skill the profile already ships is never replaced. Links to vendor skills no longer listed are removed
12. Symlinks shared tools from `tools/*` into `~/.claude/tools/`
13. Prompts to build and install shared tools exposing an `install` target in their Makefile. Runs through `mise exec` when the tool has a `.mise.toml`, so a pinned toolchain resolves in a non-interactive shell. Skipped without prompting when no editor CLI answers `--list-extensions`; otherwise the CLI it resolved is passed to `make install` as `CODE=`, since the Makefile's own `code` lookup fails outside the integrated terminal. Verifies afterwards that the tool's extension id is registered, since a build can succeed without the editor picking it up. Honours `SKIP_LIST` by tool directory name.
14. Symlinks `vscode/settings.json` over VS Code's user settings, on every editor user directory that already exists
15. Sweeps repo workspace `.vscode/settings.json` files for color keys the shared settings own, via `vscode/strip-stale-peacock-keys.sh`
16. Symlinks `git/ignore` to the machine-wide gitignore git actually reads, and verifies it took
17. Prompts to install any extension in `vscode/extensions.txt` missing from the editor. Each `--install-extension` runs under a timeout (`EXTENSION_INSTALL_TIMEOUT`, default 180s) and is then judged by `--list-extensions`, because the server CLI can finish installing and never exit. Then prompts to update every extension in `vscode/extensions-keep-updated.txt` to its latest version with `--install-extension --force`, and reports each one's version before and after. That list is a separate file because `vscode/sync-extensions.sh` rewrites `extensions.txt` from scratch
18. Cleans stale skill symlinks (removes symlinks pointing to deleted repo paths)
19. Creates data directories for skills that accumulate context, gated on the skill being linked — a profile that ships no `reflect-*` gets no `reflect-*/context`
20. When the profile ships `.github-org`, prompts, clones that organization's missing repos beside this checkout and fast-forwards the clean clones, never this one. The Pi runs Gaia's `repos-sync` instead, and a failure there only warns. → `profiles/AGENTS.md`
21. Runs `profiles/check-transform.py` to report profile drift — **warning-only**, and skipped without complaint when `python3` is absent
22. Repeats every failed step in red with how to retry it, then exits 1. A failed step is a promised result that did not happen: a mise install or upgrade, terminal tools still missing, the Pi's settings merge, a hook that fails its bare-`PATH` probe, a vendor skill with no copy, a tool build or extension that did not register, an extension install or update, the color sweep, the git ignore probe, a staged secrets file that could not be merged, a Fable consent record that could not be written, a `gh` login or a git credential helper that could not be set, another install of a mise tool still found, a stale-install check that stopped, a prune of old mise versions, or, off the Pi, an organization repo not listed, cloned or fetched. A decline, a missing editor CLI, a dormant `notify.json`, the skill environment report and the drift report are not failures. Before that report, a failed run writes its failures to `install-failed` under `${XDG_STATE_HOME:-~/.local/state}/demeter`, and a clean run removes it. With no terminal attached, it pushes them once per changed list through `~/.claude/hooks/notify.py --ping`, bounded by `NOTIFY_TIMEOUT`, unless `SKIP_LIST` names `failure-ping` (the Pi, where Gaia alerts). Neither changes the exit code

Key behaviors:
- `-y`/`--yes` answers every prompt instead of reading stdin, and is propagated to `vscode/strip-stale-peacock-keys.sh`, the only sub-script that prompts. **No tool the installer runs may ask either**: `prevent_tool_prompts` makes mise trust this checkout by path and read no config above it, in every mode, and mise's output is piped because it asks only on a terminal; never set `MISE_YES`, which trusts any config for good. Under `-y` it also points stdin at `/dev/null` and makes a password request fail at once. It **refuses to run without an explicit profile** when more than one exists: profile selection is the one prompt with no safe default, and defaulting it links another machine's dotfiles over yours. It consumes no stdin, so `yes | ./install.sh <profile>` still works, but can exit `141` when `yes` catches a `SIGPIPE`
- Never copies `~/.claude` aside; it only replaces symlinks, leaving your session data in place
- Backs up existing real files before replacing
- Skips already-correct symlinks
- Removes stale skill symlinks that point into the repo but whose target no longer exists
- Respects `SKIP_LIST` for machine-specific files (format: `"filename:machine"`, machine = `mac` | `linux` | `pi` | `both`). It is honoured by the dotfile loop, both `.claude/` loops, `link_directory_contents`, and every `vscode`/`shell`/`mise`/`tools`/`gitignore`/`fable-consent`/`gh-auth`/`git-credential`/`failure-ping` step gate — a new step that skips none of those will fire on a box with no editor
- `.claude/CLAUDE.md` is symlinked to `~/.claude/CLAUDE.md` — the user-level instruction file loaded in every repository (no installer change was needed; the top-level `.claude/` file loop already handles it)
- `settings.json` is **symlinked** like everything else, and only *copied* with `__DEMETER_REPO__` path templating when the profile's copy actually contains that token — templating cannot write through a symlink. No profile uses the token today, so in practice every profile's `settings.json` is a symlink, which is what lets `/config` edits land back in the repo as a tracked diff. The `pi` profile ships none
- Model tiering lives in each profile's `settings.json`: `model: sonnet`, `advisorModel: fable`, `env.CLAUDE_CODE_SUBAGENT_MODEL: opus` so unpinned subagents stay on Opus, `env.CLAUDE_CODE_SUBAGENT_EFFORT: high`, and `modelSettings.<model>.effortLevel: high` per model, because a top-level `effortLevel` is ignored for the current models. Swarm scripts pin `model` per stage. On `pi`, where `settings.json` is skipped, the installer merges only those keys into the Gaia-owned file with `lib/merge-claude-settings.py`, reading them from the profile its `skills/` symlink resolves to. → `profiles/larrabeedylan_home_pi/AGENTS.md`
- `settings.local.json` lives at `.claude/.claude/` and is symlinked normally
- `~/.secrets` holds the forge tokens and is **never committed**. GitHub is `GITHUB_PERSONAL_ACCESS_TOKEN`, one export line in `~/.secrets`, and is required. GitLab is `GITLAB_PERSONAL_ACCESS_TOKEN`, one export line in `~/.secrets`, and is required wherever `gitlab-api.sh` runs. `migrate-credentials.sh` moves both out of an old `~/.claude/.mcp.json`.
- `.claude/hooks/` is linked per-file into `~/.claude/hooks/` by the same `.claude/` directory loop; the hooks that run from there are registered in each profile's `settings.json`
- `tools/` is profile-independent and linked per-directory into `~/.claude/tools/`. Linking only makes the source available, so a tool exposing a Makefile `install` target is then offered a build (step 13) — the symlink alone gives no signal that an installed artefact is older than the source
- `vscode/extensions.txt` is the companion to `settings.json`: a theme named in settings does nothing until its extension exists, and VS Code falls back silently. The installer only ever **adds** — a locally-installed extension missing from the list is left alone. `vscode/sync-extensions.sh` writes the list back from a machine; it excludes extension ids published from `tools/*/package.json`, which are not on the Marketplace and are installed by their own make target. `editor_cli()` resolves the CLI and `read_extension_list()` parses the file (`#` comments and blanks ignored) — both from `vscode/lib.sh`, shared with the installer
- `vscode/settings.json` is profile-independent and symlinked **wholesale** over the editor's user settings (`~/Library/Application Support/Code/User/` on mac, `~/.config/Code/User/` on linux, plus Insiders and VSCodium when present). Because it is a symlink, VS Code writes UI changes back into the repo — machine-specific keys (`claudemeter.debugLogFile`) are kept last in the file so they stand out in a diff. `vscode_user_dirs()` in `vscode/lib.sh` resolves the paths; `should_skip "vscode" "$machine"` opts a platform out
- `vscode/strip-stale-peacock-keys.sh` is the counterpart to `peacock.excludedSettings`: an exclusion stops Peacock writing a key but never removes the copies it wrote before, and a workspace file outranks the shared settings, so the pin loses silently in exactly the repos nobody thinks to check. The sweep reads the owned-key list out of `vscode/settings.json` (never hardcodes it), scans `$HOME` five deep with `PEACOCK_SCAN_ROOT`/`PEACOCK_SCAN_DEPTH` overrides, prompts once with what it found, and re-parses every file it edits to prove only the owned keys left — a file whose keys share a line is reported, not rewritten. Run standalone or let step 15 run it
- `git/ignore` is profile-independent and linked to **`core.excludesFile` when it is set, else `$XDG_CONFIG_HOME/git/ignore`** — `git_excludes_path()` in `lib/paths.sh` resolves that, expanding a leading `~`/`$HOME`. Linking the XDG default is what makes it need no `git config` at all, and linking the configured path instead is what keeps a machine that sets `core.excludesFile` (an rdev image, say) from leaving the file inert. `is_rdev_managed` opts that path out, `should_skip "gitignore" "$machine"` opts a platform out. The step then runs `git check-ignore` in a throwaway `git init` (`git_ignores_probe()`) rather than trusting the symlink, because every failure mode here is silent
- Idempotent — safe to re-run after pulling changes

## When Making Changes

- **Shell scripts**: Use `shellcheck` on any changed `.sh` files if available
- **README**: Keep `README.md` up to date when adding features or changing the installer workflow
- **AGENTS.md**: Keep `AGENTS.md` files up to date when directory structure, patterns, or conventions change
- **CLAUDE.md**: Keep this file up to date when repo structure, installer behavior, or conventions change, and the rules file that covers the code when its rule changes. Check the size with `wc -m <file>` first: the budget is 40,000 characters for each one
- **Test the installer**: After modifying `install.sh`, verify it still works on a clean run — the script must remain idempotent

## Conventions

These hold across the repository, or cover the installer. The rest are in the files that
*Where the rules are* lists. Each bullet is an invariant, then the doc that explains why. Read
that doc before changing anything in its subtree. The full text of every bullet, wherever it
lives now, is in the file that [docs/conventions-rationale.md](docs/conventions-rationale.md)
names for its rules file, under the bullet's old heading;
[docs/rationale/claude-md.md](docs/rationale/claude-md.md) maps each renamed heading to its old one.

- **One profile directory per machine setup**, under `profiles/` (e.g. `larrabeedylan_work_linux`)
- **Dotfiles only**: Files in profile directories should be dotfiles (prefixed with `.`) or inside `.claude/`
- **No secrets in repo**: Sensitive values (API keys, tokens) belong in `~/.secrets` or similar, sourced from shell config — never committed
- **Machine-specific skipping**: Use the `SKIP_LIST` array in `install.sh` to control per-platform linking
- **A glob with no match is a filename**: guard every glob feeding `link_file` with `[[ -e "$src" ]] || continue`, or it creates a dangling symlink named after the pattern (e.g. `.*` in `~/.claude`). `link_directory_contents` skips `__pycache__` outright; never publish it into `~/.claude`
- **No step may abort the installer, and no failure may pass silently**: any step that can fail for a reason outside the repo (e.g. the vendor skill fetch under `set -e`) must never stop the run, because the Pi's timer has no one watching it. A real failure goes through `fail_step`, which repeats it at the end and exits 1 after the last step
- **Verify an installer change outside the worktree**: every `HOME=<scratch>` form is refused inside a worktree. To verify an installer change, leave with `ExitWorktree` `action: "keep"` and run the worktree's `install.sh` by absolute path under a scratch `HOME`; never the real `HOME`, never a wrapper script. Both fix skills list `HOME=` in their catalogue, pinned by `tests/check-worktree-home-rule.py`. → `profiles/<p>/.claude/skills/AGENTS.md`
- **Vendor skills**: a third-party skill is a row in `_vendor/skills.txt`, tracked at upstream HEAD and never a submodule or a copy. Never edit the fetched text. Add its routing line to every profile `.claude/CLAUDE.md`. → `lib/AGENTS.md`
- **A skill directory with no `SKILL.md` is not a skill**: Claude Code lists it but cannot load it. The installer's sweep removes that link and reclaims the leftover directory **only when it holds no files anywhere**. → `install.sh`
- **Global git ignore**: an entry belongs in `git/ignore` only when it is true of every repo on every machine. Ignore the **file**, never the directory. → `git/AGENTS.md`
