# `lib/` — the resolvers the three scripts share

`install.sh` creates links, `uninstall.sh` sweeps them, and `tests/` proves the two agree.
They agree because all three consume one set of resolvers rather than each computing paths
for itself: `lib/paths.sh` owns `git_excludes_path` and `demeter_link_roots`, and
`vscode/lib.sh` owns the editor concern.

Two rules bind anything added here. **A lib must be pure** — it computes and echoes,
never prints through `info`/`warn`/`success`/`error`/`bold`/`ask`, because those are
defined separately in each of the three callers. And **the include guard needs `if`, not
`&&`**, since `[[ -n "$x" ]] && return 0` returns 1 when unset and aborts the sourcing
script under `set -e`.

Adding a link root to `install.sh` means adding it to `demeter_link_roots`.
`tests/check-link-roots.sh` fails CI otherwise, which is the only guard that would have
caught the bug this file exists because of.

## `vendor.sh` and the third-party skills

`_vendor/skills.txt` names each skill, its repository and its path. `vendor.sh` clones each
repository at upstream HEAD into `_vendor/.cache/`, sparse and at depth 1, and replaces the
cached copy only after every listed path holds a `SKILL.md`.

These are not submodules for two measured reasons. `meta/astryx` checks out at about 700 MB
for a 3 KB skill, and about 3 MB sparse. A submodule moved to upstream HEAD also leaves the
clone dirty, which stops the Pi's fast-forward and escalates every fix run's branch mode.
The pinned `impeccable` submodule had fallen 3,562 commits behind upstream.

The cost is that upstream text and scripts reach every agent without review. The Pi's
`demeter-sync` timer runs the installer every day at 04:30 Pacific, so its copies are at
most a day behind upstream.

## `seed-fable-consent.py` and the Fable usage consent

Every shipped `settings.json` names `fable` as the advisor. Claude Code drops that advisor
without a visible message until the Fable usage consent is recorded. The user grants that
consent on every machine, so the installer records it the way Claude Code's own dialog
does: `fableOverageConsentV2` keys in `~/.claude.json`, set to `true`. Each key is
`<organizationUuid>` (else `acct:<accountUuid>`), bare and with `:r<consentRound>`. The
`:2` forms are added only when the cached flags can make them apply.

Rules for any change here:

- **Write only when the cached flags ask.** `tengu_saffron_lattice` in
  `cachedGrowthBookFeatures` must require consent. When this was written it did not on the
  Mac or the Pi, so the step writes nothing there today.
- **Never create `~/.claude.json`**, and never change a key that is already present,
  whatever its value.
- **Take Claude Code's own lock.** It is the `~/.claude.json.lock` directory, made with
  `mkdir` the way proper-lockfile makes it. Claude Code treats one older than 10 s as stale.
  The seed waits at most 5 s, re-reads the file under the lock, and writes a mode-600
  temporary file beside it. It renames that file over the config only if the config did
  not change meanwhile.
- **Exit codes are the installer's contract.** `0` is recorded or nothing to do. `1` is a
  refusal: a symlink, a non-regular file, malformed JSON or a consent field that is no
  object, each left untouched. `2` is busy: the lock was held or the file changed. The
  installer sends `1` and `2` to `fail_step` with the retry command.
- **It runs on every machine**, work profiles included, because the user chose that.
  `SKIP_LIST` has no default entry; `"fable-consent:<machine>"` opts a machine type out.
- **Test only on planted files.** `tests/check-seed-fable-consent.py` never touches the real
  `~/.claude.json`, and checks that `notify.py`'s `fable_consent_missing()` agrees with
  the seed.

Neither the seed nor the hook reads per-model overrides in the cached flags. Whether a
running Claude Code process sees the seed before it restarts is unverified. Claude Code
re-reads the file under its lock before each write, which is why the seed takes that lock.

## `merge-staged-secrets.py` and rdev's staged secrets

rdev restores `~/.config/nvim/.secrets` from GCP on every new instance, and installer step
10 merges it into `~/.secrets`. The step used to copy the file over `~/.secrets` whole,
which deleted every line added by hand.

Rules for any change here:

- **Merge by name, never copy.** For each name the staged file sets, replace the first
  line in `~/.secrets` that sets it, drop every later one, or append the staged line.
  Every other line keeps its bytes and its place. When a name is set twice in the staged
  file, the last line wins, as `forge-token.py` reads it. A staged line that sets no
  variable is ignored.
- **The staged file wins on every run.** Never gate the step on `! -e`: that is how a
  rotated token stops propagating.
- **Parse with the token reader's rules, never source.** The helper loads
  `forge-token.py` by glob, as `migrate-credentials.sh` does, and uses its `ASSIGNMENT`
  and `literal()`. A staged line the reader refuses stops the run with nothing written.
  So does a `~/.secrets` line for a staged name in such a form, because replacing the
  first line of a multi-line value would leave its tail behind as a broken line.
- **Write only when the bytes change**, through a temporary file beside `~/.secrets` and
  a rename, at mode 600. Set the mode to 600 even when no line changes. Refuse a symlink
  or any other non-regular `~/.secrets`.
- **Never print a value.** A message names the file, the line number and the variable.
- **Exit codes are the installer's contract.** `0` is merged or nothing to do, `1` is a
  refusal with `~/.secrets` untouched, and `2` is a usage error. The installer sends a
  nonzero exit, and a missing `python3`, to `fail_step`: the token reader needs `python3`
  too, so a skipped merge would leave an old token with no report.
- **Test only on planted files.** `tests/check-merge-staged-secrets.py` never touches the
  real `~/.secrets`.

## `seed-gh-auth.py` and gh's login to github.com

A fresh rdev instance has the GitHub token in `~/.secrets` after step 10's merge, but `gh`
is not logged in and `git push` to github.com stops at `could not read Username`. The
installer step after the Fable consent runs `seed-gh-auth.py <home>`, which logs `gh` in
with `GITHUB_PERSONAL_ACCESS_TOKEN`. The step after that runs `seed-gh-auth.py --git <home>`,
which makes `gh` git's credential helper for github.com and gist.github.com.

Rules for any change here:

- **The token goes to `gh` on stdin only.** `gh auth login --with-token` reads it there.
  Never put it in an argument, a message or a log, and scrub it from any `gh` output the
  script relays.
- **Log in only when the stored token differs.** `gh auth token --hostname github.com` is
  compared with the file's token, and neither is printed. The comparison is local, so an
  offline start on a logged-in box is not a failure. `gh auth status` is not used: it
  checks the token over the network. A different stored token is replaced, which is how a
  rotated token propagates; the output then says `replaced the stored token`.
- **The helper line finds `gh` when git runs it.** It is
  `!cd && PATH="$PATH:$HOME/.local/share/mise/shims" gh auth git-credential`, after an empty
  helper that clears the system's own, such as the macOS keychain. `gh auth setup-git` is not
  used: it writes the absolute path of the `gh` that runs it, a versioned mise path that goes
  stale at the next upgrade. A Mac that moved `gh` from Homebrew to mise kept the Homebrew path,
  and every HTTPS read of a private repository failed.
- **Keep both halves of that line.** The shims on `PATH` serve a caller with a bare `PATH`.
  The `cd` goes to the home folder, because a mise shim refuses to run in a directory whose
  mise config is not trusted, such as a fresh worktree.
- **`--git` writes only when `gh auth token --hostname github.com` finds a login.** The empty
  helper would otherwise take away a keychain login that works. It never logs in and never
  reads `~/.secrets`.
- **Strip `GH_TOKEN` and `GITHUB_TOKEN` from every `gh` call.** With either set, `gh` uses
  that value in place of its stored login, so the comparison would read the wrong token.
- **Parse `~/.secrets` with a copy of `forge-token.py`'s rules, never source it.** A
  value the reader refuses is exit 1. `tests/check-seed-gh-auth.py` checks the copy against
  every discovered profile's `forge-token.py`.
- **Exit codes are the installer's contract.** `0` is logged in, already logged in, or
  `skipped:` because `gh` is on neither `PATH` nor `<home>/.local/share/mise/shims`, or
  `~/.secrets` sets no token, or, with `--git`, because `gh` is not logged in. `1` is a
  refused value or a `gh` or `git config` command that failed or timed
  out after 60 s. `2` is a usage error. The installer sends `1` to `fail_step` with the
  retry command.
- **The login runs on `linux`, the rdev box, and is skipped on `mac` and `pi` by default.**
  `SKIP_LIST` carries `"gh-auth:mac"` and `"gh-auth:pi"`. On a Mac the login would take
  the place of a browser `gh` login without asking, and the Pi runs the installer from an
  unattended timer. Remove an entry to run the step on that machine type. The helper has a
  gate of its own, `git-credential`, skipped on `pi` alone.
- **Test only with a stub `gh`.** The checker plants `HOME`, `GH_CONFIG_DIR` and a `PATH`
  holding only the stub and `git`, and clears `GIT_CONFIG_GLOBAL`, so the real `gh`, its
  config, `~/.secrets` and `~/.gitconfig` are never touched. It also drives both installer
  blocks with the real `SKIP_LIST`, so a login that skips `linux` or runs on `mac` or `pi`
  fails, and so does a helper that skips `mac` or `linux` or runs on `pi`.

## `stale.sh` and other installs of the mise tools

A CLI that moves into mise often leaves its old copy behind: a Homebrew formula, an npm
global, a pipx tool. Whichever copy comes first on a `PATH` wins, so an old copy decides
what a non-interactive shell runs. `stale.sh` finds each copy and names its owner;
`install.sh` removes what it can and fails the run on the rest.

Rules for any change here:

- **The owner comes from the path, in one ordered table in `stale_classify`.** First match
  wins: another mise install (unknown), Homebrew cask (`Caskroom`) or formula (`Cellar`),
  npm (`lib/node_modules`), Claude's native and local installers, pipx, uv tool. Then rows
  on the found path: cargo (`.crates.toml` lists the binary), apt (`dpkg-query -S` on the
  found path, never the real one, under `timeout 10`), a system directory (dropped), and a
  regular file in `/usr/local/bin`, `/opt/homebrew/bin`, `~/.local/bin`, `~/bin` or
  `~/go/bin`. Anything else is unknown. Name no tool inside a row: the tool decides only
  whether a package is its own.
- **Removal needs the tool's own package by name.** `stale_owner_matches` accepts the npm
  package for an npm tool, else the short name or `name@version`. A desktop `claude` cask
  is not `claude-code`'s, so it is a failed step, never uninstalled. Native, local and loose
  files need no match.
- **`stale_remove_command` prints the commands in order, one per line.** A formula gets
  `uninstall --formula`, then `unlink`, with the prefix's own `brew` when it has one. An
  apt package, and a loose file in a directory the user cannot write, get a `sudo` command.
  The installer stops at a `sudo` command and never runs it.
- **Every capture proves it finished.** `stale_capture` appends a marker only after its
  function returns 0, and a capture with no marker is a stop. Measured on bash 3.2 and 5.2:
  a crash reads as success in a capture used as a command's argument, in `< <(...)`, or in
  a nested capture whose function then returns 0, and bash 5.2 ignores even an explicit
  `set -e` inside `$(...)` when the capture sits under `||`. A plain assignment does fail
  on an unset variable, but an early `exit 0` in the captured function still reads as
  success there, and only the marker catches it. Never read a helper through `< <(...)` or
  rely on `set -e` inside a capture. An empty bin list or a row with no known owner is a
  stop too.
- **The step runs under `run_contained` in `install.sh`, per tool and around the step.**
  The subshell runs with `set -euo pipefail` and the parent with `set -e` off around it.
  A `D` line marks a finish, because bash 3.2 exits 0 after an unset variable, and failures
  come back as `F` and `L` lines in a temp file. Call it as a plain statement, never under
  `if`, `||` or `&&`, which turn `set -e` off inside. `tests/check-installer-failures.sh`
  checks the call sites.
- **Only the account's own `HOME` is checked.** The search covers the real `PATH` and
  `/opt/homebrew/bin` whatever `HOME` is, so a scratch-`HOME` run could remove real tools.
  The guard is at the top of `check_stale_installs`, before the search. It compares `HOME`
  with `stale_account_home` by `-ef`, which accepts a symlink and is false for a missing
  folder, so an unknown home folder skips too. A skip is listed and never fails the run.
  `shell/install-tools.sh` makes the same comparison before `brew` and `apt-get`.
- **Removal has one budget.** `STALE_STEP_BUDGET` (180 s) covers every removal command in
  a run, and each command gets what is left through `run_with_timeout`. rdev kills the whole
  installer at 1200 s, so a limit per command would not hold. Where neither `timeout` nor
  `gtimeout` exists, the budget only stops new commands.
- **The end-of-run push uses `notify.py --ping --level failure --title … --body -`.**
  `record_run_result` writes the failures to `install-failed` and pushes only with no
  terminal, a changed list, and no `failure-ping` entry for the machine. It strips
  `CLAUDE_CODE_SESSION_ID` and `CLAUDE_SESSION_ID`, so the push never arms a session. A
  changed `--ping` interface fails the checker, which runs every shipped `notify.py` with
  these arguments.
- **Test only on planted trees.** `tests/check-stale-installs.sh` refuses to remove
  anything until every searched directory, prefix and path is inside its scratch tree.

## Why the resolvers were hoisted

### One owner per path family, and the uninstaller sweeps a declared list rather than guessing at trees

`uninstall.sh` scanned exactly two trees — top-level `$HOME` dotfiles and `~/.claude` recursively — while the installer kept gaining link roots outside both. By November it could not reach `~/.config/zsh/terminal.zsh`, `~/.config/starship.toml`, `~/.config/git/ignore` or `~/.vscode-server/data/Machine/settings.json`, so an uninstall left a machine **still sourcing repo files** and printed `Done. Removed N symlink(s)` while doing it. The drift ran from September to November with nothing reporting it, and the mechanism was duplication rather than a missing path: the uninstaller hardcoded the six editor directories the installer computes in `vscode_user_dirs()`, so the two directions could not help diverging. Two libs now own the resolvers and all three scripts consume them — `vscode/lib.sh` for the editor concern (`editor_cli` and its candidate probe, `editor_has_extension`, `tool_extension_id`, `read_extension_list`, `vscode_user_dirs`) and `lib/paths.sh` for `git_excludes_path` and the new `demeter_link_roots`. Five things are load-bearing. **A lib must be pure**: `info`/`warn`/`success`/`error`/`bold`/`ask` are defined separately in each of the three scripts, so a lib that printed through one would work in some callers and break in others — every function here only computes and echoes. **The include guard needs `if`, not `&&`**: `[[ -n "$x" ]] && return 0` returns 1 when unset, and under `set -e` that aborts the script doing the sourcing, so the guard is a real `if` block; the same trap bites `cmd && var=()` as the last statement of a loop body, which silently exits a command-substitution subshell. **`demeter_link_roots` emits both platforms' editor directories**, because the uninstaller detects no machine type and a path that does not exist is simply skipped. **A declared list can still go stale, so it is checked mechanically**: `tests/check-link-roots.sh` parses every `link_file` destination out of `install.sh` and fails when one falls under no declared root, or when a destination leads with a shell variable the checker does not know — a new link root therefore fails CI instead of going quietly unreachable, which is the only guard that would have caught the original bug. And **the round-trip is tested on a scratch `HOME`, not on the real installer**: driving `install.sh` for real would pull submodules, install terminal tools and build three VS Code extensions, so the test plants a symlink under every declared root and asserts `uninstall.sh --yes` leaves none — with two controls, a nonzero planted count so it cannot pass vacuously, and a link pointing outside the repo that must survive so a sweep deleting everything cannot pass either. Measured against the old script, 11 of 12 planted links survived; one of those was at `$HOME` top level, because the old loop globbed `"$home"/.*` and could not see a symlink without a leading dot. `uninstall.sh` gained `-y`/`--yes` for that test, mirroring the installer's flag, because `yes |` under `pipefail` exits `141` on `SIGPIPE` and the test could not tell a pass from a crash. Three consequences are deliberate rather than incidental. The uniform `find -maxdepth 1` **widens the `$HOME` pass from dotfiles to every symlink there**, since the old loop globbed `"$home"/.*` and could not see a link without a leading dot — a real behaviour change, accepted because it is what makes a `core.excludesFile` of `~/gitignore_global` reachable, and documented in `README.md` rather than special-cased. The **backup restore is offered only where the sweep actually removed our link**, tracked in `REMOVED_LINKS`, or a `-y` run would copy an old `settings.json.bak.<ts>` over a file this repo never owned. And **the test must prove its sandbox before it creates anything**: `git_excludes_path` reads `core.excludesFile` and `XDG_CONFIG_HOME` from the environment, so a root resolving outside the scratch `HOME` would mean the test plants symlinks in the developer's real config directory — it asserts every declared root is inside the scratch tree first, and that assertion was verified to fire by pointing `GIT_CONFIG_GLOBAL` at a config with an absolute `excludesFile`
