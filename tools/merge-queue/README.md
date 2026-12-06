# `merge-queue`

One page per repository showing which pull requests are queued to merge, in order, with
each one's status and a link to itself. It is the visible half of `merge-claim.sh`: the
claim refs already carry the order, and before this nothing could read them but the run
that held the mutex.

```bash
~/.claude/tools/merge-queue/queue.py publish <owner>/<repo>
```

`queue.py rules` prints what it owns, the status ladder and the measured traps. This file
is the why.

| Subcommand | What it does |
| --- | --- |
| `render <slug>` | Write the page's HTML to a file and print the path. No network write. |
| `publish <slug>` | Render, then publish over the page the repository's README names. |
| `register <slug>…` | Create a page per slug and print `<slug> -> <url>`. |

Exit `3` means either that this machine's `merge_claim_label` is empty, so its forge
serializes merges itself, or that the repository has no page yet. Both are ordinary
answers. Exit `1` is a queue or forge that could not be read.

## Why a page and not a chat message

A merge queue has three properties that a message in a session cannot carry. It is
**shared** — several runs are in it at once, and each one only ever sees its own place. It
**changes without the run doing anything** — the run ahead merges and everything behind it
moves up. And it **outlives the session** that joined it. A status the run prints is a
status that was true when that turn ended, and the reader has no way to tell how long ago
that was.

The page is the inverse of all three: one object per repository, written by whichever run
or watcher most recently looked, re-fetching itself every 60 seconds so a reader with it
open does not have to come back to the terminal at all.

## The page's identity lives in each repository's own README

A page url is not derivable. The store assigns the hash, and the host it is served from
differs per machine, so nothing can reconstruct a repository's url from its name.

That url is therefore recorded in the repository's own README, as one line:

```
**Merge queue:** <the url register printed>
```

The README rather than a file in this repository, because every repository but one is
private while every queue page is public. A registry tracked here would publish sixteen
private repository names beside sixteen live capability urls, in a repository anyone can
read. The README is the only place that every machine can read, that travels with the
repository, and that the world cannot see.

`register` is the only path that creates a page. `publish` reads the README and exits `3`
when it finds no line, rather than minting one — a transient `gh` failure must never be
able to produce a second page for a repository that already has one, because the store has
no delete and nothing would ever reconcile the two.

For the same reason a README carrying **more than one** `**Merge queue:**` line is refused
rather than resolved by taking the first.

## Every write is a whole snapshot, because the store has no compare-and-swap

`publish` never reads the previous page back. The store offers `--update <hash>` and
nothing else: no conditional write, no version. Concurrent writers are therefore
last-writer-wins, which is safe only because each write is the complete current state
rather than a delta.

**The residual:** a render that started earlier can land after a newer one, so the page can
go backwards until the next write. With a writer per poll that window is at most 60
seconds, and the page's own stamp shows which snapshot the reader is looking at. Nothing
here attempts to fix it; a lock around a page the point of which is to be written often
would cost more than the staleness it removes.

## Unchanged snapshots are not published

Every write is a round trip to the store, and `--queue` makes the watcher attempt one per
poll. So `publish` digests the snapshot it is about to send, compares it with the last one
this machine published to that page, and prints `unchanged: <url>` without touching the
network when they match.

The cache lives in `~/.claude/merge-queue/` and is keyed by page. It is written **only
after a successful publish**, so a failed write is retried next poll rather than being
remembered as done. It is also per machine and holds no authority: a cache miss costs one
redundant publish, never a wrong page.

## Statuses come from the forge, and `merged` comes from its merge history

The queue refs say who is in line. They say nothing about whether a change request passed
its checks, picked up a blocking review, or conflicts with its base — so each entry's
status is read from the forge in one batched GraphQL call, one alias per queued number.

`merged` is the exception and matters most, because a merged change request has already
left the queue: its ref is gone, so there is nothing to ask about. The page therefore
carries a separately labelled **recently landed** section built from the repository's own
merge history, which needs no state of this tool's own. Five entries, newest first.

The ladder's order is in `queue.py rules`, with the two measured surprises behind it: a
merged request reads `mergeable: "UNKNOWN"`, and one alias naming a deleted request makes
`gh` exit `1` with every other alias resolved.

## What to paste into a repository's README

Run `register` once per repository and paste its line in. There is no bulk path and no
automated README write: the page is public and the README is the repository's own
front door, so putting the link there is a person's decision.

```bash
~/.claude/tools/merge-queue/queue.py register <owner>/<repo>
```

The page carries **no expiry**. A queue page that expired would take a repository's link
with it and leave a README pointing at nothing.

## Why it is GitHub-only, and why that is not a gap

`queue.py` speaks `gh`. It has no GitLab arm, and it refuses to run at all where
`merge_claim_label` is empty.

That is not an omission to fill in later. The whole mechanism exists because this account's
GitHub repositories are on a plan with no merge queue of its own. A forge with merge trains
already serializes the merge, so a second queue there is two mechanisms for one property —
and a page drawn from claim refs that no run ever takes would be permanently empty. The
work profiles carry none of this prose; `tests/check-serialized-merge-rule.py` asserts that
they stay that way.

`forge-watch/watch.sh` set the precedent for a GitHub-only shell tool living here.

## Where it runs from

Nowhere in particular. `queue.py` names no local path and reads no checkout: the slug and
the forge are all it needs, which is what lets the Step 5 watcher — armed from outside every
repository — write the page on every poll.
