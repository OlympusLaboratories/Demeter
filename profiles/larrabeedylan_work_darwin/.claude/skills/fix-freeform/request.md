## Step 1: Understand What Is Being Asked

### 1a. Get the user's first name

```bash
git config user.name || id -un
```

Extract the **first name** (the first word, lowercased) and store it as `FIRST_NAME`. Outside a repository git can have no name, and the account name stands in for it. **Never build a branch name with an empty first name.**

### 1b. Interrogate the problem statement

Nobody reviewed the statement, so before any planning:

1. **Check that the tree you are about to read is current.** Outside every repository there is no tree: skip this item, and Step 2 sends you back to it after a move. A checkout that is behind produces findings that read well and are about code that no longer exists. Resolve the default branch first, as in Step 2a, then:

   ```bash
   git fetch origin <DEFAULT_BRANCH> --quiet
   git rev-list --count HEAD..origin/<DEFAULT_BRANCH>
   git log -1 --format='%cd' --date=short HEAD
   ```

   **Report the gap before you verify anything** — the commit count and the date of `HEAD` — then apply the threshold:

   - **0 commits behind.** Read the working tree normally.
   - **1 or more.** Test each path you check a claim against, in both directions. No output from `git log --oneline HEAD..origin/<DEFAULT_BRANCH> -- <path>` means the working tree is still authoritative for that path. Output means upstream moved it, so run `git log --oneline origin/<DEFAULT_BRANCH>..HEAD -- <path>`. When that is silent, read the path with `git show origin/<DEFAULT_BRANCH>:<path>`. **When it is not, both sides changed the path and neither version alone is the answer**: read both, with `git show HEAD:<path>` and `git show origin/<DEFAULT_BRANCH>:<path>`, report that they diverged, and treat every claim about that path as unsettled. Where one of the two reads fails with `fatal: path …`, that side removed or renamed the file: say which side, and never read it as proof that the file is gone.
   - **`git show` exits `fatal: path … does not exist in origin/<DEFAULT_BRANCH>`.** That is the answer, not an error: the claim is about a file that no longer exists.
   - **`HEAD` more than 7 days old.** Run the per-path test over every path you touch, not only the ones the statement names: a symbol that moved is never named at its new path.

   **Every repository the run reads gets this.** A second repo reached by `git -C <abs path>` gets the same three commands, **fetch included**, against **its own** default branch.
2. **Restate it in one sentence** and show the user: "You want X." Your reading of the request, not a paraphrase of their words. If your sentence is longer than theirs, you have not understood it yet — ask.
3. **Separate the symptom from the guess.** The symptom is the requirement; a stated cause ("probably the N+1 in the loader") is a thing to test. Implementing the guess and leaving the symptom in place fails while looking finished.
4. **Verify every factual claim in the statement against the code, before planning:**
   - Every path, symbol, function, flag, and config key the statement names: confirm it exists and is spelled that way. Glob or `rg` for it; do not trust the name (`registry.py` for `rule_registry.py`).
   - Every count ("three call sites", "only used by the CLI"): count it yourself.
   - Every behavioural claim ("it retries forever", "the default is 30s"): read the line that sets it.
   - Every claim about something that is not code, such as a setting or a service: test it on that system, with a command that only reads.
   - Every claim about code in a repository that the shell does not stand in: leave it until Step 2 has settled the repository.

   **Where the statement and the code disagree, implement what the code says and say so** — quote the claim, name the file and line that contradicts it, and state what you are doing instead. Never correct it silently: that gap is sometimes the actual bug. **None of that is authoritative until the tree is known current**: if item 1 reported a gap, read the contradicting line through `origin/<DEFAULT_BRANCH>` before you quote the claim back.
5. If the request is still ambiguous in a way that changes the implementation, use `AskUserQuestion` before planning. **Never ask here which checkout to use**: Step 2 settles that, and only when a file must change. **Under `--spec true`, leave it to the question round in Step 3**, and ask here only when the request is too unclear to investigate at all.

State the result in a few lines before moving on: the gap between `HEAD` and `origin/<DEFAULT_BRANCH>` where there is a repository, the one-sentence restatement, anything the code contradicted, and anything you asked about.

### 1c. Compute the branch name

Do this under `--branch default` too, because Step 2b can escalate the run.

Derive a slug from the problem statement: lowercase, hyphen-separated, three to five words, naming **the change rather than the symptom** (`cache-sync-timeout`, not `fix-the-slow-thing`). The branch name is `FIRST_NAME/<slug>` — e.g. `dylan/cache-sync-timeout`. Store it as `BRANCH_NAME` and check it is free. Outside every repository skip both commands:

```bash
git branch --list <BRANCH_NAME>
git branch -r --list origin/<BRANCH_NAME>
```

If it is taken, append a distinguishing word rather than reusing someone else's branch. Outside every repository, append that word when `~/.claude/pause-state/` already holds a file whose name starts with `none--` and this branch, each `/` written as `-`.

**When the name differs from the one on the run checklist, correct the page**, because every saved file name takes the branch from there:

```bash
~/.claude/scripts/run-checklist.py tick <items>.json arm=<its present state> \
  --run branch=<BRANCH_NAME> --publish
```

## Next

Open `~/.claude/skills/fix-freeform/branch.md` for Step 2.
