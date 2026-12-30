---
paths:
  - "*/.{zshrc,bashrc}"
  - "*/.zshrc.local"
---

# Rules for the shell rc files

Each bullet is an invariant, then the doc that explains why, as a path from the repository root.
Read that doc before you change what the bullet covers.

- **The rc span is driven under every shell**: `bash -n`/`zsh -n` miss expansions like `${v^^}` inside function bodies, so `check-wtclean-counts.py` drives every copy's helper span under each shell in `SHELLS` (in `rc_discovery.py`), with planted state per shell, and fails on any sweep stderr. Its `ok` line names the shells actually swept; a missing shell is reported, never skipped. → `shell/AGENTS.md`
- **A cleanup command is only as complete as the thing it iterates**: `wtclean` sweeps branches, not just worktrees, and merges in memory because **ancestry cannot see a squash merge**. → `shell/AGENTS.md`
- **`wtclean`'s preview never under-reports the apply**: `wtclean` settles each branch's fate once with `_wt_absorbed`, ahead of the preview/apply fork, so the preview never under-reports what `-y` deletes and the summary counts match the actions. `tests/check-wtclean-counts.py` drives both paths and asserts the two numbers and `refs/heads`, never the prose. The one line it reads is the skip of a worktree in use, for its first word, the branch, the process name and the pid. → `shell/AGENTS.md`
- **`wtclean` keeps a worktree that a running process works in**: `_wt_occupant` compares the working directory of every process, from `/proc` or `lsof`, with the worktree's real path, for each candidate, after the merge check and ahead of the preview/apply fork. An empty list, a failed `lsof`, or a path with a backslash or control character keeps the worktree. Never replace it with a list of Claude sessions, which holds no Codex session. → `shell/AGENTS.md`
- **`freshen` never skips the sweep on a refused pull**: `freshen` runs `wtclean` and `git status` after `;`, so a refused pull never skips the sweep, while `update && git rebase` stays chained. Its one `||` fallback, `git merge --ff-only "origin/$DEFAULT_BRANCH"`, is gated on HEAD being the default branch. Never use `--autostash`. All **four** rc copies must match; `tests/check-worktree-rcs.py` pins them. → `shell/AGENTS.md`
- **Each pinned rc region has byte-identity and a named rule**: `check-worktree-rcs.py` declares `(label, open anchor, close anchor, rule)` regions, each held by byte-identity plus a named rule, since identity misses an identical edit to every copy. Anchors are raw prefixes so values stay editable. **A value is not a property**: rules guard properties. The bash/zsh non-portable list is measured, never recalled. → `shell/AGENTS.md`
- **The pinned rc regions leave no gap**: inside the window from `### GIT WORKTREES` to the end of `go()`, unpinned text is an omission. Regions use code anchors only, never comment anchors, and adjacent regions share a boundary line so no gap exists. Rules match tokens, not sentences; `documents_every_outcome` derives the required outcomes from `go()`'s body. → `shell/AGENTS.md`
