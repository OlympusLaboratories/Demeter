### 2d. `--branch new` — branch and worktree

This path works in its own **git worktree**, so several fixes can run in parallel, one session per worktree. If the repo cannot host worktrees, follow `~/.claude/skills/fix-freeform/fallback.md` instead.

1. Check whether you are already there:
   ```bash
   git rev-parse --abbrev-ref HEAD
   ```
   If the current branch already matches `BRANCH_NAME` (case-insensitive), fetch and merge the latest default branch, then skip to Step 3:
   ```bash
   git fetch origin <DEFAULT_BRANCH> --quiet
   git merge origin/<DEFAULT_BRANCH> --no-edit
   ```
   If the merge has conflicts, stop and tell the user so they can resolve them before continuing.
2. Otherwise set `WORKTREE_PATH` to `.claude/worktrees/<BRANCH_NAME>` (relative to the repo root) and run the rest from the **main repo root**. Fetch the latest default branch:
   ```bash
   git fetch origin <DEFAULT_BRANCH> --quiet
   ```
3. Check whether a worktree for this branch already exists:
   ```bash
   git worktree list --porcelain
   ```
   If `BRANCH_NAME` (or `WORKTREE_PATH`) is already listed, **enter it** with the `EnterWorktree` tool (`path:` = that worktree's path), merge `origin/<DEFAULT_BRANCH>` (`--no-edit`), then skip to Step 3 — its dependencies are already installed, so skip the install below too.
   **A worktree that already exists may also already have an open merge request** from an interrupted run. Before re-planning anything, check: run `$(~/.claude/scripts/skill-env.sh get api_script) help` and use whichever of its subcommands lists merge requests for a branch head. If one is open, read its diff, its description and its CI state *first*: they record what that run completed. Do not re-implement a change the diff already contains, do not open a second merge request, and do not cut a new branch.
4. **If the branch exists** (locally or remotely) but has no worktree, add a worktree on it:
   ```bash
   git worktree add <WORKTREE_PATH> <BRANCH_NAME>
   ```
   Then call `EnterWorktree` with `path: <WORKTREE_PATH>`, and merge in the latest default branch:
   ```bash
   git merge origin/<DEFAULT_BRANCH> --no-edit
   ```
   If the merge conflicts, stop and tell the user.
5. **If the branch does not exist**, create it in a fresh worktree off the up-to-date default branch:
   ```bash
   git worktree add -b <BRANCH_NAME> <WORKTREE_PATH> origin/<DEFAULT_BRANCH>
   ```
   Then call `EnterWorktree` with `path: <WORKTREE_PATH>`.

Then confirm to the user which worktree and branch they are now in. Every later step runs inside it.

> **`autopilot` removes this worktree after it merges**, at Step 10d in `~/.claude/skills/autopilot/reclaim.md`. When the run did not merge, the user runs `git worktree remove <WORKTREE_PATH>` once the branch is merged or abandoned. See `WORKTREES.md` in the Demeter repo.

**Install dependencies without asking.** A fresh worktree has none, and lint, tests and type-check all need them. Detect the project's package manager from files present in the worktree and run its install command now, on any run, with autopilot on or off.

- `package-lock.json` → `npm install` · `yarn.lock` → `yarn` · `pnpm-lock.yaml` → `pnpm install` · `bun.lockb` → `bun install`
- `uv.lock` → `uv sync` · `poetry.lock` → `poetry install` · `requirements.txt` → `pip install -r requirements.txt`
- `go.mod` → `go mod download` · `Gemfile` → `bundle install` · `Cargo.toml` → `cargo fetch`

If several match, prefer the one matching the lockfile present. If none match, note that dependencies are not installed and continue. If the install fails on a dead credential, the **re-auth gate** in `~/.claude/skills/fix-freeform/re-auth.md` fires. Note any other failure in one line and continue.

**Trust the worktree's mise config before the install, without asking.** If the worktree root has `mise.toml` or `.mise.toml`, run `mise trust <absolute path>` first. Later, when a command fails with `Config files in <path> are not trusted` and `<path>` is inside the run's worktree, run `mise trust <path>` and rerun it. That is neither the re-auth gate nor a failure to note.

**Never judge an install by a piped command's exit code.** `pnpm install 2>&1 | tail -25` exits with `tail`'s status, so a hard failure reports success. Run the installer bare, or check `${PIPESTATUS[0]}`.

<!-- profile-only: work -->
**In `gridmatic-dev`, `pnpm install` needs a live GAR token and often cannot get one.** `make npm-auth` mints it via `gcloud`, which in a non-interactive session often needs a reauth it cannot prompt for. Both then fail (`ERR_PNPM_FETCH_403`, or `ERR_PNPM_NO_OFFLINE_META` with `--offline`). `pnpm` comes from mise, so invoke it as `mise exec -- pnpm`.

When that happens, **the re-auth gate in `~/.claude/skills/fix-freeform/re-auth.md` fires first**: hand the user `make npm-auth && pnpm install`, ping, and ask. Then, while they re-authenticate, borrow the main checkout's already-installed tree rather than declaring the change unverifiable:

```bash
ln -s <MAIN_REPO>/apps/<app>/node_modules <WORKTREE>/apps/<app>/node_modules
mise exec -- <WORKTREE>/apps/<app>/node_modules/.bin/vitest run <paths>
```

Tests and lint run correctly this way. **Type-checking does not**: the borrowed tree's generated `@gridmatic/*` workspace packages belong to the main checkout's commit, so `tsc -b` emits phantom errors (`Cannot find module '@gridmatic/notify-api'`). Report the count and confirm none are in the changed files. Remove the symlink when done.

**Create the symlink inside the worktree and invoke the binary through the *relative* `./node_modules/.bin/…` path.** The isolation guard refuses the main checkout's binary by absolute path ("too complex to verify that it stays inside the worktree"), and any command combining `cd`, a pipe and an outside path.
<!-- end profile-only -->

**The isolation guard judges a command's shape as well as its paths.** Each entry below is a measured refusal and its remedy. Measure a command rather than predicting a refusal from this list.

**It refuses `cd … && cat > file <<'EOF' … EOF` and any pipe-plus-`$PIPESTATUS` one-liner.** Use the Write and Edit tools on files, and run linters and test binaries bare so their real exit code surfaces.

**A `cd` to an outside path plus a pipe runs when the command names no `git`.** `cd /tmp && ~/.claude/tools/forge-watch/watch.sh <owner> <repo> <n> | grep -E "TERMINAL|REVIEW "` runs from inside a worktree, and `cd <the shared checkout> && git status` is refused.

**The Bash working directory persists between calls.** After `cd apps/portal`, a later `cd apps/portal` fails and a relative `ln -s packages/…` lands in the wrong place. Issue every path absolutely, or re-`cd` to the worktree root as its own command first.

**Work in a second repo with `git -C <abs path>`.** `cd ~/other-repo && git status` is refused ("changes directory to a location computed at runtime before running git"). `git -C /Users/…/other-repo status` and `git -C <repo> worktree add -b <branch> <path> origin/main` are accepted, and so are Read, Edit and Write on absolute paths there. Ask the user early whether to drive the second repo in this session or leave it as a follow-up. **Give that repo Step 1b's freshness check, in `~/.claude/skills/fix-freeform/request.md`, before you read anything in it.**

**A `for` loop and a compound `A; echo ---; B; echo ---; C` are refused**, even when they never touch git. Issue separate plain calls, batched into one message. `terraform -chdir=<abs path>` is accepted.

**No single construct is the trigger: a `git` command is refused on the whole command's static complexity.** **Accepted** from inside a worktree: `git fetch origin main --quiet` and `git merge-base HEAD origin/main` as two lines of one call, or joined by `;`; `git --no-pager diff --name-status origin/main -- . | grep -c .`; a lone `DEFAULT_BRANCH=$(git symbolic-ref … | sed …)` capture; and `A=$(git rev-parse HEAD); echo hello`. **Refused** with *names git in a form too complex to verify*: `A=$(git rev-parse HEAD); echo "$A"`, and three `;`-joined `$(git --no-pager diff …)` captures. So the newline decides nothing: a plain two-line `git` body runs. **Do not read that as "the substitution is the trigger", and do not read it as a sufficient trigger either**: a long heredoc naming no `git` is refused, and so is every `zsh -ic '…'`. Use separate calls, batched into one message when they are independent.

**The guard reads the command's *text*, not only its paths, so a heredoc body that merely mentions `git` is refused.** Piping one into `~/.claude/scripts/gitlab-api.sh` or `~/.claude/hooks/notify.py` fails with *feeds &lt;script&gt; text naming git in a plain command*. **Redirect from a file instead**, written with the Write tool: both scripts read stdin.

**A redirect's path operand must be written out literally.** `S=<dir> && ~/.claude/scripts/gitlab-api.sh help < $S/f1.md` is refused with *names git in a form too complex to verify*, because the script's filename carries the word. With the path spelled out it runs. The assignment is not the trigger and neither is the redirect, and a variable passed as a *positional* argument runs.

**Setting `HOME` is refused in every form.** The `HOME=<scratch> <cmd>` prefix, the `env HOME=<scratch> <cmd>` prefix and an `export HOME=<scratch>` line all answer *this command sets HOME, injecting git configuration whose effect on where git writes can't be verified*. Do not hide the assignment in a wrapper script. Leave the worktree with `ExitWorktree`, by the installer bullet in `~/.claude/skills/fix-freeform/build.md`.

## Next

Open `~/.claude/skills/fix-freeform/plan.md` for Step 3. When a refused command sent you here, go back to the step you were in.
