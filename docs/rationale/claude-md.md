# CLAUDE.md files: history and old wording

Moved verbatim out of the root `CLAUDE.md` and `profiles/<profile>/.claude/CLAUDE.md`. The root Conventions headings were incident titles; each now names its rule. The table maps each new heading to the old one, so a reader can find the bullet's full text and its incident in the `conventions-*.md` files beside this one, which are keyed on the old headings. [conventions-rationale.md](../conventions-rationale.md) says which file holds which rules. Most bullets have since left the root file, with their wording unchanged; its *Where the rules are* table names the file that holds each one now. Where a passage here disagrees with a `CLAUDE.md`, the `CLAUDE.md` is right. Read the section before you change that rule.

## Root CLAUDE.md: Conventions headings

| Heading now | Heading before |
|---|---|
| One script reaches the self-hosted artifact store | One script reaches the self-hosted artifact store, and five keys carry the machine difference |
| The plan gate holds until a plan exists or the user waives it | The size of a change is not a reason to skip its plan, and the gate stopped being armed only by complying with it |
| Merges serialize on git refs, never a forge label | The merge claim was an eventually-consistent forge label, and five High tickets were one wrong primitive |
| Every gating `template` flag has a caller | A `template` flag with no caller is a seeded item nothing can ever seed, and `--iac` was one for the whole of its life |
| The base check skips its agent only on a proven prose-only overlap | The base check's agent was unconditional, so a prose-only overlap and a queue re-entry each paid for one |
| Stage the run's paths by name | Nothing said what to stage, so a subagent's stray write was one blanket `git add` away from the default branch |
| A posted body travels on stdin | A mandated heredoc is a step with no runnable form, because the isolation guard reads a command's *text* |
| Verify an installer change outside the worktree | A step that prescribes a scratch `HOME` from a worktree prescribes nothing, and the escape is to leave the worktree |
| A redirect operand from a worktree is a literal path | A variable in a redirect operand is refused, and the catalogue said nothing because the enumeration had stopped being read as an enumeration |
| One `git` capture per fence in `review-code` | The step that resolves the mode ran before the mode was known, so its refused command was on every path |
| `review-kludge` Step 1 computes no default branch | The sibling block was refused too, and the value it computed was dead — so the answer was a deletion rather than the split the precedent prescribed |
| Every `docs-humanize` agent prompt carries the no-write clause | The last swarm skill had the strongest reason for the clause and the only labels that collide |
| `tests/` discovers profiles and never names one | The third hand-maintained roster was the profile list, inside the files whose job is catching drift |
| `rc_discovery.py` owns the span anchors | The fifth hand-maintained roster was the span anchors, inside the two checkers that locate the same block |
| This file's `tests/` roster matches the suite | The next hand-maintained roster was this file's own, which is the one that decides whether any of the others look like they exist |
| The shellcheck targets are derived | The last hand-written list in `shell-checks.yml` was the shellcheck path roster, and it had been wrong for longer than the two the cleanup above deleted |
| The rc span is driven under every shell | A parse check cannot see a bash-only parameter expansion, and that is the class the pinned rc span is written in |
| `derive --apply` refuses an allowlisted path | `derive --apply` refuses an allowlisted path, because the allowlist is the record of what it would destroy |
| A swarm flag authorises one swarm | A swarm flag authorises one swarm, and the rule spans three files because one was not enough |
| Every slice helper masks fences at both ends | The fence mask guarded the slice terminator and not the start anchor, so a fenced example failed a correct repo — and the repair landed in one of five copies |
| `check-discovery-owner.py` exempts only scratch-tree bases | A classifier that cannot tell a planted tree from the repository was going to refuse a correct fixture, and the obvious fix would have taken the detector with it |
| Append a change-request link only when the body names one | A link is appended because the body named a change request, never because it carried no `http` |
| A review's `commit_sha` is not the commit the verdict was given on | A review's `commit_sha` is not the commit the verdict was given on, and the check conclusion on the head is what answers that |
| A failed poll emits, and a smoke test proves the watcher | A failed poll emits; only its consequences are tolerated, and a smoke test is what proves the watcher can see |
| Arm the Step 5 watcher from outside every repository | A rule that forbids the only state available prescribes nothing, and the route it ruled out works |
| A conflict reaches the run checklist | The conflict reached the stream and not the page, and the item the ticket named for it is pending for exactly the window it occurs in |
| A stale verdict is judged on timestamps, never on commit ids | A carried-forward verdict was reported in a fresh one's words, and the ticket's own fix would have passed its tests while doing nothing |
| The merge sequence covers the zero-count case | The merge sequence was written for the case it exists to handle, and the common case fell through it |
| `review-kludge` Stage 2 returns references | A stage that re-emits its whole input has a ceiling, and crossing it read as a clean codebase |
| Swarm payloads are sized in bytes | The payload was sized in lines and files, and the cost is bytes — so this repository's ordinary change sailed past both triggers |
| `wtclean`'s preview never under-reports the apply | A preview that under-reports what the apply destroys is wrong in the one direction a preview may not be wrong in |
| `freshen` never skips the sweep on a refused pull | A chain is a decision about what happens when a link fails, and `freshen` had made the wrong one |
| Each pinned rc region has byte-identity and a named rule | The block was pinned in two pieces, and a byte-identity check cannot see an identical edit to every copy |
| The pinned rc regions leave no gap | Four regions left a window between them covered by nothing, and the drift inside it had already happened |
| Quota comes from `quota.py` for every provider the run uses, and a window meter's `group` gates the pause | Quota comes from the `claude-usage` cache, never the API; and The pause gate named its meter by id, and the id did not exist on this account, so it had never once fired |
| The editor extensions share one scaffold | The three editor extensions share one scaffold |
| rdev's tokens arrive through a persisted slot | The MCP token file is hand-placed everywhere except rdev |

## Root CLAUDE.md: bullets as they read before this change

The quota rule was stated in three bullets and is now one. Four bullets pointed at a file that does not hold the detail they dropped, and now also point at the rationale doc, or at the file that does. The slice-helper and whole-file exemption bullets were narrower or broader than their checkers.

- **The diagram is drawn before the merge, because the merge destroys what it reads**: `autopilot` attaches the diagram at **Step 8b**, after the apply gate and before Step 9 merges, Step 9a deletes the branch and Step 10d removes the worktree. Step 8b is re-entered, so it redraws against the **recorded update hash** and appends a `**Diagram:**` line only when none exists. A post-merge diagram uses `git worktree add --detach <path> <sha>` with `BASE=<sha>~1`; **`<sha>~1..<sha>` is refused by name**. → `profiles/<p>/.claude/skills/AGENTS.md`

- **The last hand-written list in `shell-checks.yml` was the shellcheck path roster, and it had been wrong for longer than the two the cleanup above deleted**: the shellcheck step derives its targets from `git ls-files` filtered on a tokenised shell shebang (so `zsh` and `fish` are excluded), never a hand-written path or extension list. Zero derived scripts is an error, and the step prints what it linted and every skipped `*.sh`. → `tests/run-all.sh rules`

- **The fence mask guarded the slice terminator and not the start anchor, so a fenced example failed a correct repo — and the repair landed in one of five copies**: every `tests/` checker carrying a `slice_at` copy must apply `fenced_mask` to the start-anchor search as well as the terminator search. A fix to one copy must reach all of them; one shared `slice_at` declared in `HELPERS` is owed its own ticket

- **A classifier that cannot tell a planted tree from the repository was going to refuse a correct fixture, and the obvious fix would have taken the detector with it**: `check-discovery-owner.py` exempts a `profiles` path only when its base identifier is bound in that module from `tempfile.mkdtemp` or `TemporaryDirectory`; every `REPO`-rooted path stays reported. Never exempt whole files or stop resolving unknown bases. → `tests/check-discovery-owner.py rules`

- **Asking costs a stalled run**: ask before anything irreversible or chargeable, otherwise take the most defensible option plus a ledger line. An ask must stand alone. A quota reading is not a judgment call: **the tightest window meter gates a run, derived by `group` and never named by id** (*pause* or *carry on*), `scoped:*` and `spend` are not read as a gate, and no meter is ever a question to put to the user. Never override a flag the user set (Rule 6). The "fold the budget into a gate" exception is a **precondition**. → `profiles/<p>/.claude/hooks/AGENTS.md`

- **The conflict reached the stream and not the page, and the item the ticket named for it is pending for exactly the window it occurs in**: `sync_checklist` forwards `mergeable` and `mergeStateStatus` to `reconcile`, which reports a conflict on `pipeline` (ahead of the whole check-count ladder) and on `merge`; `BEHIND` goes on `merge` only, and `UNKNOWN` takes its own rung so it never falls through to `BLOCKER_NONE`. Never promote `merge`. Write the blocker with `RECONCILE_AUTHOR` so it can clear. Report it, never hold. → `tools/forge-watch/README.md`

- **A carried-forward verdict was reported in a fresh one's words, and the ticket's own fix would have passed its tests while doing nothing**: never compare a review's commit id against the head. `watch.sh` marks a blocking verdict stale on the `REVIEW ` line only when its `submitted_at` from `latestOpinionatedReviews` is earlier than the head's `committedDate`; empty, differing-precision, equal or future-dated stamps are never stale. Never terminal. The comparison lives in shell, not jq, and the line states the fact without prescribing a next step. The run-checklist half is an unowned follow-up. → `tools/forge-watch/README.md`

- **The merge sequence was written for the case it exists to handle, and the common case fell through it**: in `autopilot` Step 9 *Serialize the merge*, a zero count at step 2 means no push and no pipeline wait, but the late verdict read still runs as a plain status call. A refused auto-merge arming falls back to the direct merge, never a retry, and relaxes no gate; `require_human_approval` is unaffected. → `tests/check-serialized-merge-rule.py rules`

- **Quota comes from the `claude-usage` cache, never the API**: taking `usage.lock` or writing there is forbidden, `resetsAt` is epoch **milliseconds**, and **what gates an autopilot pause is the tightest *window* meter, keyed on `group` rather than on an id** — `scoped:*` and `spend` are diagnostic there, and it is the `/unpause` wake that re-reads every meter. → `profiles/<p>/.claude/skills/AGENTS.md`

- **The pause gate named its meter by id, and the id did not exist on this account, so it had never once fired**: an absent meter degrades to *below the floor*, which is indistinguishable from a comfortable budget. The gate now takes the highest `percent` among meters whose `group` is `session` or `weekly`, and **no window meter at all is a named reading rather than a pass**. The id set is not stable — the `session` meter was absent for a day and back four days later — which is why nothing keys on a name. → `profiles/<p>/.claude/skills/AGENTS.md`

## Profile CLAUDE.md: Spawn subagents freely

The reason is that the fan-out is observable here. `tools/agent-watch/` renders every
subagent as a live node under the session that spawned it, with the path from a working
agent back to its session drawn in amber, so a swarm is something to watch rather than
something opaque. Exploring sequentially to avoid spawning buys nothing in exchange.

## Profile CLAUDE.md: Never invoke a directory-scoped copy

The section as it read before it was cut to two paragraphs. Its last reading is out of date:
Claude Code 2.1.358 registers the scoped copies again. On 25 December 2026 a session in a
worktree of this repository was offered 20 of them after it opened one skill file.

The harness registers a directory-scoped variant for every `.claude/skills/` tree it finds
below the project, and this repo ships one per profile — so a session here is offered names
like `profiles/<profile>:changes-description`, with the worktree path in front of them when
the session is inside a worktree. A reminder then arrives on every skill call: *if your
changes span more than one variant's directory, run each matching variant.* **Decline it. The
unscoped skill is always the one to invoke, however many variants are listed.**

Three reasons, and the first is what makes a variant wrong rather than merely redundant:

- **The copies are written for different forges.** `profiles/check-transform.py` exists
  because the work and home families differ in forge vocabulary throughout, so a variant from
  the wrong family is a skill written for a forge this repository is not hosted on — visible
  in the very title the harness displays for it.
- **They are the branch's copies, not the live ones.** `~/.claude/skills/<name>` points into
  the main checkout, so a run editing a skill would be invoking the version it is in the
  middle of changing.
- **The cost is a few thousand tokens a run, and it is build-dependent.** On the build where
  this was first measured, a run editing all three profiles was offered roughly seventy of
  these and a run that had edited nothing was offered twenty-four — instructions that are all
  wrong either way. A later session on **Claude Code 2.1.241** drove both worktree arms, in
  the repo and outside it alike, and **registered none** of them. That retires the cost and
  never the rule: the behaviour belongs to the harness and moved inside twelve hours, so a
  reminder absent today is one that can return, and declining a listing that never appears
  costs nothing.

**For a skill that launches a swarm this is the sharp edge, and `autopilot` Rule 18 cannot see
it.** Rule 18 bounds several *different* swarms running at once; obeying this reminder
launches the *same* swarm once per variant — identical panels over one diff, tens of agents
each. Rule 18's own first clause says it is not permission to skip a swarm, so a reader
holding both has a reminder telling it to triple and a rule telling it not to skip. It
resolves one way every time: **one panel, on the unscoped skill.** Declining the variants is
never permission to skip a swarm the flags named.

Say once per run that the scoped variants are declined, and do not re-argue it per call. This
is not a judgment call to re-make whenever a reminder arrives, and that is exactly what let it
survive: declining by judgment works until the run that does not.
