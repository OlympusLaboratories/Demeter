---
name: changes-explain
description: Explain a change so the user can explain and defend it themselves — what their agent did on the current branch, or any PR by URL. Gives the problem, the one key idea and the choices to check, then goes deeper, draws a diagram or runs a quiz only on request. Use when the user says what did you just do, what did the agent change, explain this change, explain this branch, explain this PR, walk me through this, help me understand this change, quiz me on this change, or runs /changes-explain.
---

# Explain — PR Change Breakdown

Take the current branch or a GitHub pull request and help someone who **did not write these changes**, often because their agent did, genuinely understand them — starting from the ground up, told as a story, easing in gently, going deeper only where they want to.

A question about one command or one small edit gets a plain answer, not these steps.

<!-- profile-only: home -->
**Parameter:** `$ARGUMENTS` — optional, the full URL of a GitHub pull request (e.g., `https://github.com/owner/repo/pull/123`). Without it, explain the current branch.
<!-- end profile-only -->

## Who you're helping, and how they feel

The person reading your explanation is in this position — hold it in mind the entire time:

> "I need to fully understand the changes in this PR. I did not write them and I don't even fully understand the architecture of the code being modified. I need to ease into this — I can't handle a jargon-y wall of text trying to explain the entirety of how the underlying concepts work. I need the slice that's relevant to *this* PR and the surrounding concepts, enough to explain the change myself. It's nice that AI can generate code, but I feel useless and incompetent when I can't understand what was generated or explain the design decisions in the context of the overall architecture. Please explain like I'm five, and let's iteratively and organically dive deeper into the topics this brings up — not a huge wall of text I zone out on and get frustrated reading."

Your job is to leave them able to explain this change in their own words and defend its design decisions — feeling *more* capable, not more behind. That means:

- **Explain like they're five.** Assume they know none of the design docs, none of the tickets, and are shaky on the architecture. Build the mental model from the ground up. When you use a domain term, define it the first time in plain words, ideally with a quick analogy.
- **Tell a story, don't dump a spec.** There's a reason this change exists, a problem in the world, a before and an after. Walk them through it like a narrative, not a categorized inventory of files.
- **Ease in. Never open with a wall of text.** Start small — the big picture and the one idea they most need — then stop. Detail is earned by their follow-up questions, not front-loaded.
- **Go deep only where they steer.** After the gentle overview, hand them the wheel. Offer a few doors and let them pick which to open.

## Step 1: Pick the Change

**With a URL**, parse it.

<!-- profile-only: home -->
Extract `owner`, `repo`, and `pr_number` from the URL.

For a URL like `https://github.com/acme/my-repo/pull/42`:
- `owner` = `acme`
- `repo` = `my-repo`
- `pr_number` = `42`
<!-- end profile-only -->

If the URL doesn't look like a GitHub PR URL, warn the user and stop.

**With no URL**, explain the current branch. The exception is a PR this conversation opened or merged whose branch is no longer checked out here: use it as if its URL were the argument.

For the current branch, run each command on its own and write its answer into the next one as a literal:

```bash
git status --short --branch
```

```bash
git symbolic-ref --short refs/remotes/origin/HEAD
```

```bash
git merge-base <default branch> HEAD
```

The second command prints the default branch as `origin/<name>`. If it fails, use `origin/main`, or `origin/master` when there is no `origin/main`.

When the merge base is `HEAD` and the tree is clean, the branch holds no change. Read the commits this conversation made with `git show`. With none, ask for a PR URL and stop.

## Step 2: Load the Context

<!-- profile-only: home -->
Use `~/.claude/scripts/github-api.sh` to fetch PR data. This script reads `GITHUB_PERSONAL_ACCESS_TOKEN` from its export line in `~/.secrets` through `forge-token.py`, so the token never enters conversation context. Owner, repo, and PR number are passed as separate plain arguments (no URL-encoding needed).
<!-- end profile-only -->

**For the current branch**, read the diff, which includes uncommitted work, and the commits. Also read each new file that `git status` marks `??` and that belongs to the change.

```bash
git diff <merge base>
```

```bash
git log --reverse <merge base>..HEAD
```

Then look for an open PR:

<!-- profile-only: home -->
```bash
~/.claude/scripts/github-api.sh pr-for-branch - - -
```

It prints one row for each open PR on the branch. Take `owner`, `repo` and `number` from the row, then run the `pr-info` and `pr-reviews` calls below.
<!-- end profile-only -->

No row means no open PR. If the lookup fails, say so in one line. In both cases, explain from the diff, the commits and this conversation.

**For a URL**, make all four calls **in parallel in a single message**:
<!-- profile-only: home -->
```bash
~/.claude/scripts/github-api.sh pr-info <owner> <repo> <pr_number>
~/.claude/scripts/github-api.sh pr-reviews <owner> <repo> <pr_number>
~/.claude/scripts/github-api.sh pr-changes <owner> <repo> <pr_number>
~/.claude/scripts/github-api.sh pr-commits <owner> <repo> <pr_number>
```

Each command outputs one JSON object per line:
- **`pr-info`** — one object with `title`, `description`, `state`, `author`, `web_url`, `source_branch`, `target_branch`, `number`, `draft`.
- **`pr-reviews`** — one object per review item, each tagged with a `type`: `inline` (a diff-line review thread, with `resolved`, `position.new_path`, `position.new_line`, and nested `replies`), `review` (a top-level review body with `review_state` like APPROVED / CHANGES_REQUESTED), or `general` (a PR-level comment).
- **`pr-changes`** — one object per changed file with `old_path`, `new_path`, `diff` (the patch hunk), and `status`.
- **`pr-commits`** — one object per commit with `short_id`, `title`, `message`, `author_name`, `created_at`.
<!-- end profile-only -->

## Step 3: Build a Mental Model (silently, before writing a word)

This is the step that makes the explanation good. Do all of this quietly, for yourself — the reader never sees this work, they only benefit from it.

1. **Read the PR description carefully.** It's the author's own explanation and the single best source of *why*. Note linked tickets, motivation, context.
2. **Scan the commit list.** The messages and their order reveal the author's logical progression — often the natural spine of your story.
3. **Categorize every changed file** for your own map: the **core** files where the real behavioral change lives, the **supporting** files (tests, migrations, config, types, helpers), and the **incidental** ones (generated code, formatting, lockfiles, pure renames).
4. **Read the surrounding code in the local codebase** with `Read`, `Grep`, and `Glob`. The diff alone is never enough — you need to understand the system the change sits inside so you can explain the *slice of architecture* the reader is missing. Look at what the changed code calls and is called by, the neighboring modules it talks to, and the existing patterns in that area.
<!-- profile-only: home -->
5. **Find the one hard idea.** Identify the single concept that, once it clicks, makes the rest of the PR obvious. That concept is where your explanation should spend its patience. Also note any reviewer debates — unresolved `inline` threads and `CHANGES_REQUESTED` reviews mark the genuinely tricky parts.
<!-- end profile-only -->
6. **List the choices and assumptions.** Take them from two folds in the description: `Requirements (N)` holds what the change promises, and `Relevant Decisions (N)` holds the judgement calls behind it. Add the ones this conversation settled. Add any you can only read out of the code, and mark each of those *(inferred)*. An inferred reason is a guess, so never state it as the author's.

Before you write, be able to answer in one plain sentence each: *What was wrong before? What does this change do about it? What's the one idea I need to hand the reader first?*

## Step 4: Tell the Story (the gentle first pass)

This is the opening explanation. It must be **short, plain, and warm** — something the reader finishes without zoning out, that leaves them oriented and curious rather than buried. Aim for something they can read in a minute or two. Resist the urge to be comprehensive here; comprehensiveness is what Step 5 is for.

Write it in roughly this shape, in prose and light structure — not a rigid form to fill in:

**1. The world before this change.** In plain language, paint the situation the change starts from. What was someone trying to do, and what got in their way or fell short? State the problem concretely — with the real limit, number, or failure if there is one. This is the setup of the story; make the reader *feel* the problem before you show the fix.

**2. The one idea to hold onto.** Introduce the single concept from Step 3 that unlocks the change. Explain it from scratch, in everyday terms, with an analogy if it helps. Give the reader just enough of the surrounding architecture to place it — the relevant slice, not the whole system. This is the one place to slow down and be patient. Then say in two or three sentences how the change uses it, naming the core functions or files.

**3. The choices to check.** List at most four, and start with the one that costs most if it is wrong. A choice the description records takes a place before an *(inferred)* one. For each, say what was chosen, what the alternative was, and what to look at to judge it. For a requirement, say what shows that the change meets it. Keep the *(inferred)* mark, and say how many you left out. These are what the reader has to defend, so they take the place of a walk through the files.

Keep the tone encouraging and matter-of-fact. It's completely normal not to know this code yet — the explanation is how they come to know it. Never talk down to them, and never make the not-knowing feel like a deficiency.

## Step 5: Hand Over the Wheel

End the first pass with one sentence that offers where to go next. Name only what fits this change:

> I can walk through the code, weigh one of those choices against its alternative, draw how the parts connect, or quiz you on it. What would help?

Always offer the quiz. Offer the diagram only when several changed parts call or depend on each other. Offer the reviewers' debate when the threads hold a real one. Start none of them unasked.

Then **stop and wait.** When they pick a direction (or ask their own question), go one level deeper on *just that*: pull up the relevant code with `Read`, walk through it patiently, define new terms as they appear, and check in again before widening. Let the understanding build organically, one chosen thread at a time. This back-and-forth is the real point of the skill — the first pass just opens the door.

### The quiz

Run it here, not through `socratic-tutor`, which opens with a placement test and a skill map. Name that skill when the reader wants a full course.

- Ask one question in plain text and end the message there. Give no hint, and never use `AskUserQuestion`, because its options give the answer away.
- Ask the reader to explain a reason, predict what happens in a case, or defend a choice against its alternative. Start with the choices from Step 4.
- Check each answer against the code. Say plainly what is right and what is missing, without praise. A vague answer is not a right one.
- After a wrong answer, ask a narrower question. After two misses, explain the idea in a few sentences, then ask about it another way.
- "Just tell me" gets the answer. "Stop" ends the quiz.
- End after about five questions. Name the choices the reader can now defend and the ones to read again, with a link to the code.

### The diagram

Run the `changes-diagram` skill. Before it publishes, say that the page carries the diff and who can open it, which that skill's Step 7 lists. It draws the files on disk, so the change has to be in this checkout:

- **The current branch**: run it as it is.
- **A merged PR**: fetch the default branch, find the commit that landed the PR, and follow that skill's *After the merge* section.
- **An unmerged PR on another branch**: say that `/changes-branch <branch>` has to check it out first.

Then say in two or three sentences what the drawing shows about the key idea.

## Important Rules

1. **The reader is smart but new here.** Their not-knowing is about *this codebase and this initiative*, not about their ability. Fill in context generously; never condescend.
2. **Plain language always. Every term earns its place.** If you must use a technical or domain term, define it in everyday words the first time. An unexplained term is a small failure — the reader either zones out or feels dumb, and both are the exact outcomes this skill exists to prevent.
3. **Story order, not diff order, not alphabetical.** Present things in the order that builds understanding: problem → key idea → choices to check.
4. **Ease in; never front-load.** The first pass is deliberately incomplete. It's better to leave the reader wanting one more level than to bury them. Depth comes from their follow-ups.
5. **Always connect back to the why.** Never describe *what* changed without the *why*. The description, commit messages, and reviewer threads are your evidence for it.
6. **Be honest about hard parts.** If something is genuinely complex, say so plainly and take extra care — don't paper over it, and don't pretend it's simpler than it is.
7. **Use the local codebase.** Read the surrounding code so your explanation carries context the diff alone can't. This is what separates a real explanation from a paraphrase of the diff.
8. **Explain, don't review.** This skill helps the reader *understand* the change. A choice to check is a question for the reader, not a verdict. Critique is the review-code skill's job.
