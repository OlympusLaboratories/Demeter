# shell/ — the shared terminal experience

Profile-independent shell configuration, linked by `install.sh` the same way `vscode/` and
`tools/` are. One terminal on every machine: same prompt, same history, same completion and
line-editing behaviour, whether the box is a Mac or an rdev instance.

| File | Linked to | Notes |
|---|---|---|
| `terminal.zsh` | `~/.config/zsh/terminal.zsh` | Sourced **last** from each profile's shell rc |
| `starship.toml` | `~/.config/starship.toml` | Byte-for-byte rdev's own prompt config |
| `tmux.conf` | `~/.tmux.conf`, or `~/.tmux.conf.local` on rdev | rdev owns `~/.tmux.conf` and sources `.local` |
| `install-tools.sh` | — | Installs what `terminal.zsh` needs; `--check` lists what is missing |

## The design rule: fill gaps, never redo

This config was reverse-engineered from rdev's, which lives at
`apps/rdev/internal/homedir/dotfiles/` in the gridmatic-dev repo. On an rdev box, rdev already
loads the plugins, starts starship, wires fzf and sets the history options — and it owns
`~/.zshrc`, refreshing it on every image update. Demeter must not fight that, and must not
double-load anything.

So **every block in `terminal.zsh` is guarded on whether the feature is already active**, and
the guard is per-feature, not per-machine:

- `(( ! $+functions[_zsh_autosuggest_start] ))` — autosuggestions
- `(( ! $+functions[prompt_starship_precmd] ))` — prompt. Note the name: `starship init zsh` defines `prompt_starship_precmd`/`prompt_starship_preexec`, and nothing called `starship_precmd`. Guarding on the wrong name silently loads starship and then overwrites its `PROMPT` with the fallback, which looks exactly like the config never took effect. A function, not `$STARSHIP_SHELL` — that env var is inherited by nested interactive shells, which do need their own init
- `(( ! $+functions[fzf-history-widget] ))` — fzf keybindings
- `(( ! $+functions[compdef] ))` — whether `compinit` has run
- `: "${VAR:=default}"` for every exported setting, so an rdev or user value wins

The upshot: on rdev the file is very nearly a no-op, on a fresh Mac it does everything, and on
a half-configured machine it does exactly the missing part. Never replace these with a single
`is_rdev` switch — that breaks the half-configured case, which is the common one.

## Load order — the three constraints that bite

1. **`fpath` must be extended before `compinit` runs.** `compinit` scans `fpath` once; a
   directory added afterwards contributes nothing. The profile rc files run their own
   `compinit` early (nvm and gcloud completion scripts call `compdef` and need it), so
   `terminal.zsh` re-runs `compinit -C` when — and only when — it actually added
   `zsh-completions` to `fpath`.
2. **`zsh-syntax-highlighting` must be sourced after every widget is defined**, or later
   widgets go unhighlighted. It is therefore loaded from a **one-shot `precmd` hook** rather
   than inline, which puts it after *all* rc files including rdev's. That also makes the
   double-load guard work on rdev, where rdev sources the plugin at `.zshrc:191` — after it
   sources `~/.zshrc.local`, and so after `terminal.zsh` was read but before the first prompt.
   An inline load would fire first and rdev would then load it a second time.
3. **The `source` line must stay last in each profile rc.** Everything above depends on
   widgets and keybindings already existing. If you add a section to a profile `.zshrc`, add
   it above that line.

## Entry points per profile

- `profiles/*_darwin/.zshrc` — Demeter owns the whole file; the source line is the last line.
- `profiles/larrabeedylan_work_linux/.zshrc.local` — rdev owns `~/.zshrc` and sources
  `~/.zshrc.local` near its end, in login and non-login shells alike. The source line is the
  last line there too. Never add this to that profile's `.zshrc`; there isn't one, by design.

## Tools

`terminal.zsh` degrades quietly when a binary is absent — no starship means the fallback
prompt, no fzf means the builtin `^R`. That is deliberate but it also means a missing tool
looks like nothing happened, so `install.sh` runs `install-tools.sh --check` and offers to
install what is missing. The script is idempotent, skips anything already present, and exits
immediately on an rdev box because the image ships all of it. It exits 1 when anything is still
missing at the end, and `install.sh` records that as a failed step instead of aborting.

**`brew` and `apt-get` run only when `HOME` is the account's own home folder.** Both install for
the whole machine whatever `HOME` is, so an installer test under a scratch `HOME` could install
real packages. `packages_allowed` compares `HOME` with `stale_account_home` from `lib/stale.sh`
before either call. Under another `HOME` it names the packages it skipped, and only those do not
make the script exit 1: a plugin or a starship or fzf download that failed still does. Both still
run there, because they write only under `HOME`. `packages_allowed` then adds that `HOME`'s
`.local/bin` to `PATH`, or a good download would count as missing. Put any new machine-wide
install behind `packages_allowed`.

The `apt-get` calls go through `apt_get`, a plain `sudo apt-get` unless `install.sh --yes` set
`DEMETER_ASSUME_YES`. Then it passes `-A`, with `SUDO_ASKPASS` set to a program that fails,
because `sudo` reads the terminal even when stdin is closed, and the run would wait for a
password nobody types. It also sets `DEBIAN_FRONTEND=noninteractive`. Never key either on
`SUDO_ASKPASS` alone: a user can have a working one, and a strict sudoers file can refuse the
assignment.

Plugins are cloned to `~/.local/share/zsh/<name>` — **the same paths rdev uses**, which is
what lets one code path serve both kinds of machine. Override with `$DEMETER_ZSH_PLUGINS`.
Homebrew's own plugin locations (`/opt/homebrew/share/...`) are searched as a fallback, so a
`brew install zsh-autosuggestions` is picked up too.

## VS Code shell integration

`vscode/settings.json` turns automatic injection off and `terminal.zsh` sources
`shellIntegration-rc.zsh` itself, guarded on `TERM_PROGRAM == vscode` and on
`$VSCODE_SHELL_INTEGRATION` being unset (a terminal still running on an old injected
environment already has it). Injection rewrites `ZDOTDIR` into the environment VS Code saves
for terminal revival, and a revive re-injects on that environment with
`USER_ZDOTDIR=$ZDOTDIR` — VS Code's own temp directory — so the user rc never runs. Read the
README's Terminal section before turning injection back on.

Two rules for the block:

- **Source at top level, never inside a function.** The script relies on global assignments; a
  function body would scope some of them away. Only the path lookup is a function.
- **Unset `VSCODE_INJECTION` and `USER_ZDOTDIR` first.** They are meaningless in manual mode
  but can be inherited from a saved environment, and with `VSCODE_INJECTION=1` the script
  points `HISTFILE` at the temp directory and sources `~/.zshrc` a second time.

## When rdev changes

`starship.toml` is a copy, so the prompts match. If rdev's changes, re-copy it rather than
editing ours — a divergence here is the one thing that makes the two machines feel different,
and on the rdev box our copy is not even installed (rdev's file wins; the installer skips the
path when `~/.rdev-managed.json` claims it).

Worth re-checking after an rdev image bump: the plugin list and paths in
`FirstBootSteps()` (`internal/homedir/init.go`), and the zshrc's own ordering around
`compinit` and syntax highlighting.

## The worktree helpers in the rcs

- **`freshen` runs `wtclean` and `git status` after `;`, so a refused pull never skips the sweep.** `update && git rebase` stays chained. Its one `||` fallback, `git merge --ff-only "origin/$DEFAULT_BRANCH"`, runs only when HEAD is the default branch.
- **Never use `--autostash`.** The stash stack is shared across every worktree and concurrent session.
- **All four rc copies of the block match byte for byte.** `tests/check-worktree-rcs.py` pins them.

## Before changing a mechanism, read its history

The reasoning and the incidents behind the rules here are in [agents-shell.md](../docs/rationale/agents-shell.md), one copy for every profile. Each line names the rule as [CLAUDE.md](CLAUDE.md) or, for the worktree helpers, [shell-rcs.md](../profiles/.claude/rules/shell-rcs.md) does.

- **Shared terminal**: before changing `terminal.zsh`'s guards or the `source` line, read [Shared terminal](../docs/rationale/agents-shell.md#shared-terminal).
- **rdev boxes**: before changing anything rdev regenerates, read [rdev boxes](../docs/rationale/agents-shell.md#rdev-boxes).
- **VS Code shell integration is manual**: before changing the shell-integration block, read [VS Code shell integration is manual](../docs/rationale/agents-shell.md#vs-code-shell-integration-is-manual).
- **A cleanup command is only as complete as the thing it iterates**: before changing `wtclean`, read [A cleanup command is only as complete as the thing it iterates](../docs/rationale/agents-shell.md#a-cleanup-command-is-only-as-complete-as-the-thing-it-iterates).
- **The rc span is driven under every shell**: before changing `check-wtclean-counts.py` or the shell roster, read [Driving the span under zsh, which is the class the parse check cannot reach](../docs/rationale/agents-shell.md#driving-the-span-under-zsh-which-is-the-class-the-parse-check-cannot-reach).
- **`wtclean`'s preview never under-reports the apply**: before changing `wtclean`'s preview or `_wt_absorbed`, read [A preview that under-reports what the apply destroys](../docs/rationale/agents-shell.md#a-preview-that-under-reports-what-the-apply-destroys).
- **`wtclean` keeps a worktree that a running process works in**: before changing `_wt_cwds`, `_wt_occupant` or a skip in `wtclean`, read [A worktree that a running process works in](../docs/rationale/agents-shell.md#a-worktree-that-a-running-process-works-in).
- **`freshen` never skips the sweep on a refused pull**: before changing `freshen` or `update`, read [`freshen`'s sweep and catch-up are not gated on its pull](../docs/rationale/agents-shell.md#freshens-sweep-and-catch-up-are-not-gated-on-its-pull).
