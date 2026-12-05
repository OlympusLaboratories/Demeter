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

---

## The reasoning behind the fragment and the shell rcs

The root `CLAUDE.md` states the invariants — fill gaps only, per-feature guards, the
`source` line last. The full reasoning for each is below: the guard names that were gotten
wrong, what rdev owns and how a profile customizes around it, and why `wtclean` sweeps
branches rather than worktrees. The last of those lives in the rcs rather than in
`terminal.zsh`, and the sections here repeat some of what is above in longer form, because
this is the account the root file used to carry.

### Shared terminal

`shell/` holds one terminal experience for every machine — starship, zsh-autosuggestions/completions/syntax-highlighting, fzf, prefix history search — sourced as the **last** line of each profile's shell rc (`.zshrc` on Darwin, `.zshrc.local` on rdev). It **fills gaps only**: every block is guarded on whether the feature is already active (`$+functions[prompt_starship_precmd]` — that exact name; starship defines no `starship_precmd`, and the wrong guard loads starship then clobbers its prompt with the fallback, which reads as the config doing nothing — `$+functions[_zsh_autosuggest_start]`, `$+functions[compdef]`), verified against each tool's real init output rather than assumed, because rdev already builds this on its own boxes and owns the files it does it in. Per-feature guards, never one `is_rdev` switch — the half-configured machine is the common case. Three ordering rules are load-bearing and explained in `shell/AGENTS.md`: `fpath` before `compinit`, syntax highlighting from a one-shot `precmd` hook (after every widget, and after rdev's own load, so it can never double-load), and the `source` line staying last. Plugins live at `~/.local/share/zsh/<name>`, the same paths rdev clones to, which is what lets one code path serve both

### rdev boxes

rdev regenerates `~/.zshrc` and `~/.tmux.conf` from its image and lists them in `~/.rdev-managed.json`; `is_rdev_managed` keeps the installer from linking over them. The login shell there is zsh, so `.bashrc` is never read — a profile customizes rdev through `~/.zshrc.local` (sourced near the end of rdev's `.zshrc`, in login and non-login shells alike, unlike `~/.zlogin`), `~/.zshrc.pre` (before `compinit`), and `~/.tmux.conf.local`. `larrabeedylan_work_linux/.zshrc.local` is the zsh port of its `.bashrc`; it leaves history, completion, direnv, mise and the starship prompt to rdev

### VS Code shell integration is manual

`terminal.integrated.shellIntegration.enabled` is `false` (in both `vscode/settings.json` and `vscode/machine-settings.json`, since over Remote-SSH the user settings come from the client) and `shell/terminal.zsh` sources `shellIntegration-rc.zsh` itself (path derived from `$VSCODE_GIT_ASKPASS_MAIN`, `code --locate-shell-integration-path zsh` as fallback). Automatic injection breaks revived terminals: VS Code saves the injected `ZDOTDIR` into the terminal's launch environment and re-injects on revive with `USER_ZDOTDIR=$ZDOTDIR`, so its `.zshrc` sources itself and the user rc never runs — a revived terminal shows zsh's bare `host%` prompt. Source the script at top level, and unset `VSCODE_INJECTION`/`USER_ZDOTDIR` before it, or a stale saved environment re-sources `~/.zshrc` and moves `HISTFILE`

### A cleanup command is only as complete as the thing it iterates

`wtclean` walked `git worktree list`, so it could only ever see a branch some worktree had checked out — and a branch whose worktree was removed earlier, or that never had one, was invisible to it and survived every run. `dylan/pi-profile` sat merged and unreferenced that way. The sweep that fixes it must not use the two obvious tests, and the second one shipped broken for a day. `git branch -d` is wrong because it compares against the branch's **upstream** when one is set and against **HEAD** otherwise — never against the default branch. With no upstream to read it refuses a branch that is merged upstream whenever the local default is behind, the normal state after somebody else merges; and in the other direction, measured later and worse, it *accepts* any branch equal to its own upstream however absent from the default branch that branch is. And **ancestry** (`merge-base --is-ancestor`) is wrong because a **squash merge rewrites the commit**, so the branch tip is never an ancestor of the default branch: on a squash-only repo, which is every repo here, an ancestry test calls *every* merged branch unmerged and the sweep cleans nothing it was built for. The test that works is `git merge-tree --write-tree origin/<default> <branch>` compared against the default branch's own tree — merging in memory and asking whether the result differs, which sees a squash, a rebase and a plain merge alike. It needs git 2.38, so ancestry stays as the fallback and that machine degrades to the old behaviour rather than to a wrong answer. Only one shape is refused outright: a branch with **no upstream** that the default branch does not contain is work in progress, so it is left alone and unmentioned. A branch gone from the remote that is genuinely absent from the default branch *is* deleted, because that is the signal the whole feature is built on, but its line says so and names `git reflog` — verified that the commit and its file contents survive the `-D` and come back with `git branch <name> <sha>`. The block lives byte-identical in four shell rcs across three profiles, so an edit that patches three of them is a silent divergence, and one of the four is `.bashrc`, which is why nothing in it may be zsh-only. `tests/check-worktree-rcs.py` is the check: it discovers every rc under `profiles/` defining `alias freshen=` and compares **five named regions** across all of them — the `alias update=` line, the worktree preamble (`alias f=` to the `WT_ROOT` default), the `WT_ROOT`/`WT_STALE_DAYS` defaults, the `_wt_in_repo`-to-`alias wtc=` span, and `go()` with its four-case contract — each located by its own anchors and reported under its own name, so a divergence says which region drifted. That used to be an `md5` run by hand, which is the same roster defect in a different costume — it runs when somebody remembers, and nothing reports the run that did not happen. `check-transform.py` cannot stand in for it, because it walks only `profiles/<profile>/.claude` and these are dotfiles beside that directory rather than inside it.

**Identity is only half of it, and the other half is why the regions are named rather than merged into one span.** Byte-identity across copies cannot see a change applied identically to all four — the copies stay identical to each other — and that hole was in the span from the day it was pinned. So each region also carries one property that must stay true, each drawn from a reason already recorded here: `update` **fetches before it pulls**, since its `git fetch --prune` has to complete before the pull refuses for the refs `wtclean` reads to be current on exactly the run that failed; the two WT values stay **`: "${NAME:=value}"` defaults** the environment can override rather than bare assignments that overwrite one; and the span and `go()` must both stay **portable across bash and zsh**, which is the rule this section already stated and nothing enforced; the **preamble keeps the statement of that rule** — the sentence naming bash and zsh and the note that a local called `path` shadows `$PATH` — because the rule was enforced while its own statement was pinned by nothing, so all four copies could have lost the sentence with every checker green; and **`go()`'s contract names every outcome its body performs**, a set *derived* from the body rather than listed, so the body running `git checkout` and `cd` is what obliges the contract to mention both. A *value* is not a property — changing `WT_ROOT` identically in every copy passes, because the checker has to guard these regions without forbidding edits to them. The regions are deliberately not one wide span: the text between them is per-machine by design, two of the rcs carrying 136 differing lines entirely outside all five.

**Four regions still left a window between them covered by nothing, and the drift inside it had already happened.** Measured over the window from the first anchor to the end of `go()`: **13** non-blank lines per copy fell outside every region, **12** net of the `alias freshen=` line that the identity and stage assertions already cover. One of those 12 had diverged **2-of-4** — the comment above `alias gol=`, reading `# Go (alias 'go' …)` in two copies and `# Go the language …` in the other two — and nothing in the repo could see it, since `check-transform.py` walks only `profiles/<profile>/.claude` and these are dotfiles beside it. It was reconciled in the same change that added the region, because the region fails on the divergence otherwise. **The two sharp lines were the ones a comment looks least like**: the portability sentence and the `path` note are the *statement* of the rule the span and `go()` are held to, so the rule was checked and its own reason was not; and `go()`'s five-line contract is the four-case list a reader uses, left outside by the original region's `go() {` anchor by construction.

**The anchoring tension is real and neither horn was taken.** A comment anchor moves when the comment is reworded, so the checker would fail on a repository whose prose is correct — pulling directly against *an identical cosmetic edit across all four still passes*; a code anchor leaves the comment above it uncovered, which for the contract means not pinning it at all. `span()` takes **two** anchors, and the uncovered text sits in exactly two contiguous blocks each bounded by code that was already an anchor: `alias f=` → `: "${WT_ROOT:=` and `alias wtc=` → a column-0 `}`. So every one of those comments is covered with **no comment anchor anywhere**, and rewording any of them passes. Two consequences are worth knowing before touching this. Adjacent regions now **share a boundary line** on purpose, so a divergence there reports under two region names — the price of code anchors at both ends, and what it buys is that a gap between adjacent regions is unrepresentable. And the contract region had to **absorb** the old `go()` region rather than sit beside it: a region ending *at* `go() {` is an unterminated function, so the universal parse check rejects it under both shells (`bash -n`: `syntax error: unexpected end of file`; `zsh -n`: `parse error near '\n'`), measured on the real text. One-line regions on `alias f=` and `alias gol=` were the cheaper shape and cover the wrong thing — they pin the two alias lines and leave every comment between them out, which is the whole of what was missing.

**The portability half of that was a seven-string denylist, so it enforced only what somebody had thought to write down.** Nothing anywhere ran the span under zsh — `check-wtclean-counts.py` drove it against planted repositories under `bash` alone, and said so in its own RULES — so a construct nobody had met yet passed the checker and broke the `.bashrc`, or the three zsh copies, with nothing reporting it. The checker now runs **`bash -n` and `zsh -n` over every extracted region of every copy**, fed on stdin so no temp file is written and the failure message carries the shell's own first stderr line. It covers every named region rather than the two that declare the portability rule, because the `alias update=` line and the WT defaults sit in that same `.bashrc` and are equally capable of carrying a zsh-only construct — and it is applied at the extraction site rather than listed per region, since a list of which regions get it is one more thing a further region can be left off. Measured at the time: 16 extracted regions × 2 shells, all parse, taking the checker from **0.03s to 0.19s** — 0.15s added, against a suite measured at 88s. **`NON_PORTABLE` is kept, and the measurement is why rather than caution** — all seven of its entries exit `0` under both `bash -n` and `zsh -n`, because bash parses `setopt nullglob` perfectly well as a command it does not have and the two bash-only entries fail the mirror way. Run rather than parsed, the same seven split exactly as the list claims. **The overlap is therefore zero**: the denylist is the runtime half, `-n` is the syntax half, and deleting either loses coverage outright rather than deduplicating it. A missing shell is a **failure** and never a skip, the tempting `command -v zsh || continue` being a run that exits `0` having asserted nothing, so `shell-checks.yml` installs zsh before it calls the suite.

**Two things about `-n` were measured by planting mutations into the real span, and the first one broke the first draft.** `zsh -n` **reports a parse error inside a function body on stderr and then exits `0`** — `coproc mine { cat; }` planted into the span prints `zsh: parse error near '}'` with status `0`, because the status reflects the last construct parsed rather than whether anything failed, and the identical input at top level exits `1`. A check keyed on the status alone let through both of the mutations it exists for. So **a shell that prints to stderr fails whatever it exited**, and the risk is deliberately taken in the loud direction: a shell that chattered on legitimate input would be a false positive visible on its first run, where a false negative is the silence this checker is about. Second, and narrower than the usual "a runtime difference still passes": **inside a function body the shells catch grammar errors and not parameter-expansion errors.** `coproc` and a `;;&` case arm are bash-only *grammar* and zsh rejects both; `${v^^}` and `${!v}` are bash-only *expansions* and zsh accepts them inside a function while rejecting them at top level, the expansion not being evaluated until the function runs. The span is almost entirely function bodies — `_wt_in_repo`, `wt`, `wtl`, `wtclean`, `go` — so the missed class is the class most of this code is written in, and a bash-only expansion absent from the denylist is unreachable from `-n`. That hole is closed by driving the span, and the next section is how.

### Driving the span under zsh, which is the class the parse check cannot reach

`check-wtclean-counts.py` now drives every copy's helper span under **zsh as well as bash**, which closes the hole above by *evaluating* the expansion rather than parsing it. `${v^^}` and `${!v}` planted inside `wtclean` exit `1` under zsh with `wtclean:2: bad substitution`, while both pass `bash -n`, pass `zsh -n` in silence, pass the denylist — whose only expansion entry is `${(` — and survive byte-identity when applied to all four copies.

**The second shell needed a new assertion, and which one was settled by mutation rather than by argument.** The plan was that nothing new had to be asserted, since a broken sweep prints no summary line and an absent summary line is already a failure. `${v^^}` planted into each of eight sites in one copy's span says otherwise: `wtclean`'s own body, `_wt_list`, `_wt_default_branch`, `_wt_absorbed` and `_wt_upstream_state` are all caught by the two counts; **`_wt_main_root` is caught by stderr alone**; `wt` and `wtl` are caught by neither. The one that slips through is specific rather than general — its failure leaves `root` empty, and **`git -C "" ` is a no-op**, so every later `git -C "$root"` runs in the cwd, which is already the checkout. Both counts, the agreement between the two paths and the branch's fate all come out identical to a correct run, and the only difference anywhere is one stderr line. One site is enough, because the question is whether a broken sweep can reach a clean summary. So the sweep's **own stderr** is now read: the identical decision the `-n` check took one paragraph above, with the same risk accepted in the same loud direction, and empty today across 32 sweep pairs — four copies × two shells × four states. The first draft of this paragraph named the wrong two sites, having been written from three exploratory runs rather than the eight: a measurement stated from the wrong runs reads exactly like one stated from the right ones.

**The planted state is per shell, not shared between them.** The apply destroys it, so one state driven by both shells gives the second shell only the dry run — half the coverage, and the equality between the two runs is the property that checker is named for. That doubling is the whole cost: **10.8s to 21-24s** measured, planting scaling with the shell rather than dominating it, and the whole suite from **86.5s to 108s**.

**The reach is narrower than the span, and is stated rather than implied.** The driver evaluates only what a `wtclean` sweep calls, so `go()` — a region of its own, called by nothing — and the `wt` and `wtl` bodies, defined by the sourcing and never invoked, stay covered by `-n` and the denylist alone; those are the two *caught by neither* rows above. The three mechanisms are still disjoint rather than nested, so none of them supersedes another.

**The `ok` line is read off what was swept rather than off what was resolved**, which the mutation round found rather than the design: it joined the resolved list, so cutting the driver loop to the first shell still printed *under bash and zsh* at exit `0` with the second shell's entire coverage gone — a report asserting from a constant it was handed instead of from what it did. The shells are collected as they are swept, the line names those, and a shell that resolved and then drove nothing is now a problem of its own.

**`SHELLS` moved into `rc_discovery.py` beside `HELPER_SPAN`, for that constant's reason.** It lived in `check-worktree-rcs.py` alone until a second checker needed it, and a second copy of a two-element tuple is where the hand-maintained roster begins. It belongs there because the fact is about the **copy set** — one discovered copy is a `.bashrc` and the rest are zsh — and that file is what answers which copies exist. `resolve_shells` went with it, since *a missing shell is reported and never skipped* is one decision and both callers would otherwise hold a copy of it; what stays per caller is the consequence clause, one checker parsing regions and the other sweeping planted states. **Deriving the list per copy from its filename was rejected**: that answers which shell reads each copy, where the property is that **every** copy works under **both**, because the set spans them. `tests/check-rc-discovery.py` gained the four present/absent combinations including **both missing** — the one state in which a caller drives nothing and could still exit `0`.

**A third copy exists and is named rather than removed**, which is worth stating beside the argument above rather than leaving the argument looking contradicted by the tree. `check-publish-artifact.sh` carries its own `SHELLS=(zsh bash)` and the same *a missing shell is never a skip* rule, being shell and unable to import a Python helper. **Nothing compares the two**, so adding a shell, dropping one, or changing how an absent one is reported moves in both places with the suite green either way.

**That third copy is avoidable, and saying so is the honest version** — an earlier draft of this paragraph excused it by citing an exemption `check-discovery-owner.py` declares for that file's profile discovery, and there is no such exemption: that checker declares `profile_discovery.py` in `OWNERS` and only `check-verdict-commands.sh` in `SHELL_OWNERS`. What that file actually does for profile discovery is the opposite of carrying a copy — it **shells out**, `profile_discovery.py discover scripts`, precisely so it holds none of those guards. So the no-duplication route exists, in that file, for the neighbouring fact, and the shell list simply did not take it. Closing that is a change to that checker rather than to this subtree, which is why this is a note. The hoist still earns its keep on its own terms: it took the Python side from two copies to one.

### A preview that under-reports what the apply destroys

`wtclean`'s worktree loop removed the worktree, incremented `removed`, deleted the branch, echoed `branch <name> deleted` — and never touched `branches`, which was incremented only in the second loop. A branch deleted *alongside its worktree* was therefore reported in prose and counted nowhere, and one run printed `branch <name> deleted` two lines above `1 worktree(s) removed, 0 branch(es) deleted`: two halves of one run contradicting each other.

**The dangerous half was the preview, not the summary.** The dry-run fork echoed `would remove`, incremented `removed` and `continue`d, so it never reached the branch block at all — a bare `wtclean` previewed `0 branch(es) to delete`, and `wtclean -y` on the same state then deleted that branch. A branch delete is recoverable through `git reflog`, which this section already verifies for the `-D` case, but the point of a dry run is that you never have to need the reflog. The summary also happens to be the line `autopilot` Step 10d is told **in bold** to trust in preference to `freshen`'s exit status, because the pull half prints two error lines above a sweep that succeeded — so the one number a skill was explicitly instructed to read was wrong on every run that reclaimed a worktree-attached branch.

**The counter could not be fixed without the predicate.** The two paths cannot report the same number while the apply decides by *running* `git branch -d`, since that command's outcome is unknowable without running it and running it is exactly what a dry run may not do. So the fate is settled once, ahead of the fork, and both paths act on it: `--keep-branches` touches nothing, a branch gone from the remote is deleted, and otherwise `_wt_absorbed` — the sweep's own in-memory merge test — decides. The two loops now agree about what *merged* means, which they did not before.

**That corrected a second bug, and measurement rather than reading is what found it.** The paragraph above used to say `-d` compares against HEAD; it compares against the upstream when one is set. A pushed branch equals its own upstream, so `-d` succeeded on essentially anything that had been pushed — including a stale branch genuinely absent from the default branch. Driven in a planted repository: the old code **deleted** a pushed, stale, unmerged branch, while `wtclean`'s own header comment says *unmerged stale ones are kept and reported*. The old predicate contradicted the function's documented contract, so sharing the sweep's predicate is what makes the code do what it already said it did, and the new behaviour keeps that branch and names why. The change is in the conservative direction, which is the only direction a silent widening of a delete would have been acceptable in.

**`tests/check-wtclean-counts.py` is driven rather than textual, and that is a deliberate departure from its sibling.** The property is an equality between two *executions* of one function over one state, which no pattern over the source establishes. `check-worktree-rcs.py` pins these four copies byte-identical and therefore cannot see a regression applied identically to all of them, and `check-transform.py` cannot see them at all. That sibling's own rules decline a driven harness for the `freshen` gate, on the grounds that standing up a throwaway repository on every suite run costs more than it buys when an inverted gate is loud on its first invocation — **the reasoning inverts here**, because an undercounting summary is silent forever, and this one drifted until somebody read two adjacent lines of one run's output and saw them disagree. Four planted states per copy, four copies, about eleven seconds. It asserts over the two summary numbers and over what `refs/heads` holds afterwards, never over the prose, so any message may be reworded freely; a first draft did carry one text assertion and it matched the *worktree* line, whose own reason text reads `branch deleted on remote`.

### `freshen`'s sweep and catch-up are not gated on its pull

`freshen` chained every stage with `&&`, and `update` ends in `git pull <branch> --rebase`, which refuses outright on any unstaged tracked change — so the chain short-circuited and `wtclean` never ran. On this repo that is the *normal* state rather than an edge case, because `vscode/settings.json` is symlinked in and the editor writes UI changes back to it as a tracked diff. Observed twice, both times leaving a merged worktree and branch behind for `autopilot` Step 10d to reclaim by hand. The sweep and the closing `git status` are now separated by `;`, while `update && git rebase` stays chained so a failed fetch never rebases onto a stale ref. Two things make that safe, and both were measured rather than argued. **The fetch is the first thing in the chain**, so it completes before the pull can refuse and the remote-tracking refs the sweep reads are current on exactly the run that failed — which is why the sweep is correct rather than merely reached. And **a failed fetch under-cleans**: `_wt_upstream_state` reports `gone` only when the remote ref is absent, so stale refs make it report *not gone* and the worktree is skipped, which is the harmless direction and is why decoupling needs no network guard. What the decoupling did *not* fix was the pull itself: on a dirty checkout the default branch still did not move, and `git merge --ff-only origin/<default>` is the one command that gets it done, refusing only when the incoming commits would overwrite the dirty file. That now runs as part of the alias, as a `||` branch on the pull chain, which matters more here than it sounds: on this box the pull **is the deploy**, since `~/.claude/skills/<name>` are per-directory symlinks into the clone and a merged skill change is live only once the working tree holds it. Replacing the pull *outright* with that `--ff-only` merge was the other candidate fix and is still wrong, because `freshen` is documented as runnable from inside a worktree, where `update` has to rebase the *current* branch rather than fast-forward to the default one — and that is exactly why the fallback is **gated on HEAD being the default branch**. Ungated it would attempt a fast-forward that is not one and print `Not possible to fast-forward` on every dirty worktree run, which is a gate firing on correct behaviour. The branch test is also preferred over comparing the toplevel against `_wt_main_root`, because `A && B && C || D` fires `D` when the *rebase* fails too and a conflicted rebase detaches HEAD, so the branch test declines a merge mid-rebase where a toplevel test would attempt one. Measured on one scenario before and after: the old alias swept correctly and left the branch a commit behind, the new one fast-forwards it with the dirty file untouched, an incoming commit touching that file is refused rather than overwritten, and a dead origin still under-cleans. `--autostash` is rejected outright — the stash stack is shared across every worktree and concurrent session, and several runs in flight is normal here. `tests/check-worktree-rcs.py` pins the `||`, the `merge --ff-only` behind it and the gate's two tokens, which is the hole byte-identity cannot cover: all four copies losing the fallback together
