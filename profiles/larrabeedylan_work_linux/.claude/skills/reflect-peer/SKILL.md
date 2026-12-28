---
name: reflect-peer
description: Draft answers to the peer prompts of a performance review from the saved profiles of one colleague. Use when the user asks for help with a peer review, or runs /reflect-peer with a name.
---

# Performance Review Peer Assessment Generator

Synthesize weekly engineering reports into peer assessment responses for performance review prompts.

## Step 1: Read Review Prompts

Start by reading `prompts.md` in this skill directory. It contains the specific peer review questions/prompts that need to be answered. If it is missing or holds no question, ask the user for the questions.

The review period is the one the prompts name (e.g. "Q1 and Q2"). If they name none, ask the user.

## Step 2: Read Peer Collaboration Profiles

The peer name is the argument: `$ARGUMENTS`. Its folder is the first name in lowercase. If the argument is empty, or `context/` in this skill directory has no folder for it, list the names in `context/` and stop.

Read every weekly profile in `context/{peer_name}/{START_DATE}_to_{END_DATE}.md` whose dates overlap the review period. These are written by the `reflect-week` skill and contain Slack interactions, MR reviews, shared Linear tickets, and collaboration summaries specific to that peer.

## Step 3: Pull Peer's MRs for Context

Fetch the peer's merged MRs for the review period. This helps understand their code contributions and relate them to the collaboration evidence in the profiles.

```bash
~/.claude/scripts/gitlab-api.sh merged-mrs <username> <period start, YYYY-MM-DD>
```

- **Username:** take one of the peer's own MRs from the profiles and run `~/.claude/scripts/gitlab-api.sh mr-info <project path> <MR number>`, with every slash in the project path written as `%2F`. The `author` it prints is the username. If that is the user's own username, which `current-user` prints, take another MR. If the profiles name no MR by the peer, ask the user.
- **Dates:** drop each MR whose `merged_at` is outside the review period. The command filters on the last update, not on the merge.
- **Limit:** the command prints at most 50 MRs and does not say when there are more. If it prints 50, say beside the drafts that the list may be incomplete.

## Step 4: Draft the Answers

Write one draft answer for each prompt, and print the drafts in the chat as markdown. Write no file.

Read `~/.claude/skills/reflect-self/SKILL.md` and follow its evidence rules (Step 4), its voice rules (Step 5) and its "Output format" section. For a peer, these rules come on top:

- **Combine the weeks before you write.** Group the evidence from all the profiles by project or behavior, not by week. Lead with what recurs. Something seen once is an example, not a pattern.
- **Say who did what.** "I" is the user, and the peer goes by name. Never credit one with the work of the other.
- **Use only what the user saw first-hand.** An MR that no profile mentions shows what the peer shipped. It does not show how they worked with the user.
- **Keep thin evidence thin.** A bare approval says little about a working relationship. A review that somebody asked for is not a review that happened.
- **Never fill a gap.** Where the profiles do not answer a prompt, say so in place of the draft and ask the user for an example. This holds most for a prompt about weaknesses or growth: never invent one.
