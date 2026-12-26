## Step 2: Commit

Register the run's paths first, as the next paragraph says, because `commit-msg` reads the index. Then commit with the message the fix skill produced at its commit-message step. Invoke `commit-msg` with the `Skill` tool only when no message was handed over, which is the mid-run amendment on work that was never a fix-skill run. This step is the only commit of the implementation; later review and CI fixes add follow-up commits.

**Register by name, then refresh immediately before the commit.** `git add -A` and `git add .` are forbidden, and so are `git add -u`, `git commit -a`, their long forms, and `git add -- .` — a blanket pathspec after the separator is the same sweep wearing the explicit form's clothes. Register the paths this run changed, and nothing else, as soon as the implementer reports them — before `commit-msg`, which reads the index:

```bash
git add -- <every path this run changed>
```

**The index is the run's record of its paths, and the content it holds goes stale.** Register a path changed after that right after the edit, never before it — a fact-check finding fixed in the file rather than cut from the text, or a fix made before the commit. Measured, `git add` on a path still equal to `HEAD` records nothing, so the refresh skipped the edit that followed. Take the paths from the implementer's report and your own edits, never from `git status`: that read names an agent's stray file too, and a list built from it stages the stray by name. The index survives a compacted context where your memory of the edits does not. Then refresh every registered path immediately before the commit:

```bash
git update-index --remove --again
```

It re-stages each path whose index entry differs from `HEAD` with that path's current content, drops a registered file deleted since, and touches nothing else. **The flag order is load-bearing**: measured, `--again --remove` refreshed nothing and exited `0`. So did the right order run from a subdirectory, because it refreshes only the paths under the working directory: run it from the repository root. The refresh needs an index equal to `HEAD` when the run starts editing, which the clean tree read before the first edit guarantees, and every commit consumes it. An empty index here means nothing registered the run's paths, so register them now from the same two sources.

**The forbidden shapes fail in opposite directions, which is why all four are named.** A run refused one reaches for the other. Measured in a planted repository whose tree held a modified tracked file, a new file the run had created, and an agent's stray `CLAUDE.md.entries`: `git add -A` staged **all three**, so whatever is sitting in the tree gets committed — and a subagent's working file is sitting in the tree, which an emphatic read-only prompt has twice out of twice failed to prevent. `git add .` is that same sweep scoped to the working directory, which from the repository root is the same thing. `git add -u` staged the modified file alone and **silently dropped the new file the run had created**, so the change ships incomplete and nothing says so; `git commit -a` applies that same rule at commit time. The explicit path list was the only one of the three forms measured that staged exactly the run's own paths, and it is the policy because it removes the mechanism rather than detecting it. **It bounds paths and not content**, which is the one thing it cannot do and the reason that wording is exact: an agent line appended to a file this run also changed is staged along with the run's own edit to it, and the read below reports nothing, so neither half of this control sees a stray write that lands inside a path already on the list. **Immediately before** carries as much of this as the paths do: an index staged earlier does not hold an edit made since. A fact-check correction was once left unstaged that way, and it surfaced only because a later base merge refused the dirty tree.

**Then read the tree after the commit, against the paths the commit touched.**

```bash
git status --porcelain --untracked-files=all
```

```bash
git show --name-only --format= HEAD
```

**A path in both lists, with any status but `??`, stops the run before the push.** The commit carries that path and left part of its content behind, which is the exact shape of an edit made after staging. Read `git diff -- <path>` first. When the change is this run's own, register it, then ask whether the commit is already on a remote:

```bash
git add -- <path>
```

```bash
git branch -r --contains HEAD
```

No output means the commit is on no remote, so amend it:

```bash
git commit --amend --no-edit
```

Any output means the commit is pushed, and a pushed commit is never amended. Make a follow-up commit instead, with a message from `commit-msg`:

```bash
git commit -m "<follow-up message>"
```

The signing rule below applies to both. Then read the tree again. When you cannot attribute the change to this run, leave it out of the commit and ask: `AskUserQuestion` naming the path and its diff, with a `question` ping. Folding in a stray and dropping a correction both ship something wrong, so the choice is the user's.

**Every other path it names is reported, and none is a thing to stage.** Report a tracked path outside this commit on a line of its own. The user's own uncommitted work stays exactly where it is — on this repository a symlinked editor settings file is dirty on an ordinary run, and it was never this run's to commit. Anything else is a path this run did not create: report it, with its contents when it is small, and never fold it into a commit. **This read is the half that works when an agent ignores its prompt**, which is the measured case rather than the hypothetical one, and `--untracked-files=all` is what makes it a report rather than a bare signal — it names each file inside a stray directory where the default collapses them to the directory's own name. Its three blind spots are written down so nobody has to rediscover them. A path an ignore rule hides is invisible to this read, and invisible to every staging command too, so it cannot reach a commit either. A stray write appended to a path this run changed is invisible in the other direction — the refresh stages it with that path and this read prints nothing — so read the diff of what you staged when an agent has touched the tree, because no tree read afterwards can recover it. And a forgotten registration reads exactly like a stray: the run's own path is reported rather than committed, which is louder than a silent omission and still not mechanical.

**Commit under the repository's own configuration, and never disable signing.** `git -c commit.gpgsign=false commit …` is forbidden, and so is `--no-gpg-sign`, overriding `gpg.format`, writing the repository's own config, and every other route to the same place. A run invented that flag at runtime with nothing asking for it, used it twice, recorded neither use, and gained nothing by it because signing was working on that machine. This is the *written down versus invented at runtime* line arriving on a security setting: a run that believes signing has to come off says so and asks, and never decides it alone.

**A signing failure is a credential problem, so it goes to The re-auth gate and never to a switch.** Name the key that failed and the command that renews it, record the blocker on the checklist, ping at `permission`, and ask. Committing unsigned instead is the exact move that gate exists against — switching a check off, and then reporting the work as done.

**`error: cannot run gpg: No such file or directory` is a red herring, and it is the one that caused this.** Measured rather than reasoned, four ways. Under `gpg.format=ssh` a commit is signed by `ssh-keygen` and `gpg` is never asked to make a signature. A good signature verifies with no error at all. A genuinely *unsigned* commit prints no error either — just `N`. What produces that message is git trying to **verify** a commit carrying a **PGP** signature with no `gpg` installed, which is every commit on a default branch whose merges the forge authored and signed with its own key. So `%G?` reading `N` beside the error means *could not verify* rather than *unsigned*, and neither of them says anything about whether this machine's signing works. The run that invented the flag read that error twice and concluded first that signing was broken and then that `gpg` needed installing; both were wrong. Settle it the one way that answers the question — make a commit and read `git log -1 --format='%G? %GS'`, where `G` and a signer identity mean signing works.

## Next

Open `~/.claude/skills/autopilot/open.md` for Steps 3 and 4.
