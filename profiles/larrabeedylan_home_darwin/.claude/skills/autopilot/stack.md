## Step 10: Several Pull Requests, In Order

When the work splits across more than one PR:

**Name them so the relationship is obvious at a glance.** Share a prefix and lead with an ordinal:

```
dylan/PLAT-3535/01-add-registry-loader
dylan/PLAT-3535/02-migrate-call-sites
dylan/PLAT-3535/03-delete-legacy-path
```

A reader scanning the branch list must be able to tell these three belong together, and in what order, without opening any of them. Cross-link them in each description: what it depends on, and what depends on it.

**Arm them in order, and as early as possible.** The run checklist is the record of the order: seed it with `--stack` — a stage per member carrying its branch, its pull request and which member it follows, with `reconcile --stage <id>` and the watcher's `--stage` writing each member's own items — and `tick` refuses `merge@N` while `merge@N-1` is open. Mirror the order and each PR's dependencies into `~/.claude/autopilot/<run>/stack.json` too, because `pause` reads it as a fallback, but **the page wins wherever the two disagree**. **That path is outside the repository on purpose:** the machine-wide ignore file does not cover it, so an in-repo `.claude/autopilot/` file shows up as untracked in `git status` and a run that stages broadly can commit it. It also sits beside the pause state, so a resumed run finds both kinds of run state in one place. Then:

- Only the head of the stack is eligible to merge. Take it through Steps 6–9 normally.
<!-- profile-only: home -->
- **A member joins the merge queue in its own turn, and never before its predecessor has merged.** One entry and one mutex per member, taken and released around that member's own merge, so the stack holds it for as long as it is landing something and no longer. A member waiting on its predecessor is **not** in the queue, for the same reason a change request under review is not: its place would block every ready change request behind it. Each member also answers to its own `basecheck`, because each lands on a different base — the one its predecessor just made.
<!-- end profile-only -->
- For each successor, arm a watcher on its predecessor's merge state. When that fires: rebase the successor onto the updated target, let its pipeline re-run, and only then take it through the merge gate.
- **Never arm auto-merge on a PR whose predecessor has not merged.** Auto-merge fires on the forge's conditions, which do not know about your ordering, so arming early merges things in the wrong order.

**A member in another repository is a stage with its own `slug` and `path`, and three things above change for it.**

- **It is cut from its own repository's default branch and is never rebased onto its predecessor.** There is no shared base to rebase onto. Its order is the `after` the page records — `merge@N-1` by default, or `--run merge@N:after=verify@N-1` when it needs the predecessor deployed rather than merged.
- **Its claim, its base check and its commit reads are its own repository's.** `claim@N` and `basecheck@N` are already one per stage. Run `merge-claim.sh` from that stage's `path`, against that repository's remote, and count `basecheck@N` against that repository's default branch. Run the rest of the Step 9 base check there too: the test suite from that `path`, and the base-tip `git rev-parse` and both `--diff-filter=A` diffs as `git -C <path>`. Read the commit that its merge call names, and the last push that Step 8 reads, with `git -C <path>` too. Run the Step 2 and Step 4 tree reads after the commit (`git status --porcelain --untracked-files=all`, `git show --name-only`) as `git -C <path>` as well. Without `-C`, every one of them reads the session's own repository. Where that repository's forge serializes merges itself, tick `claim@N=skipped:<reason>`.
- **Its watcher takes its own forge slug and path.** Pass that stage's `owner/name` and number, `--stage N`, and `--repo` set to its `path`. `reconcile --stage N` falls back to the stage's `path` when `--repo` is absent.

The principle: a step is armed the instant its precondition is genuinely satisfied, and not one moment before. Waiting longer wastes the user's time; arming earlier breaks the ordering.

**`--merge false` applies to the whole stack, not just its head.** Take every PR to green and reviewed, cross-linked and in order, then leave all of them open and unarmed. **No member applies**, either: Step 8 is held for the whole stack on the same reasoning it is held for a single change, so the hand-over names every unapplied plan rather than only the head's. A stack is exactly where this is easiest to get wrong: merging the head "to unblock the rest" is still a merge the user asked you not to make, and it is the one that cannot be undone.

## Next

Open the file of the step that the current member has reached. When the last member has landed, open `~/.claude/skills/autopilot/reclaim.md` for Step 10d. When the stack stops or is held, open `~/.claude/skills/autopilot/close.md` for Step 11.
