### Explore and design — items 1 and 2 of Step 4

The implementer does this part before it writes the plan. The main session does it only when it plans inline.

**Confirm the tree you are about to read is current.** Step 2's fetch does not settle it, so fetch again. Outside every repository, and in a checkout that the work reads nothing from, there is no tree to check, so skip the three commands there:

```bash
git fetch origin <DEFAULT_BRANCH> --quiet
git rev-list --count HEAD..origin/<DEFAULT_BRANCH>
git log -1 --format='%cd' --date=short HEAD
```

**Report the gap** — the commit count and the date of `HEAD` — then apply the threshold:

- **0 commits behind.** Read the working tree normally.
- **1 or more.** Test each path you check a claim against, in both directions. No output from `git log --oneline HEAD..origin/<DEFAULT_BRANCH> -- <path>` means the working tree is still authoritative for that path. Output means upstream moved it, so run `git log --oneline origin/<DEFAULT_BRANCH>..HEAD -- <path>`. When that is silent, read the path with `git show origin/<DEFAULT_BRANCH>:<path>`. **When it is not, both sides changed the path and neither version alone is the answer**: read both, with `git show HEAD:<path>` and `git show origin/<DEFAULT_BRANCH>:<path>`, say in the plan that they diverged, and treat every claim about that path as unsettled. Where one of the two reads fails with `fatal: path …`, that side removed or renamed the file: say which side, and never read it as proof that the file is gone.
- **`git show` exits `fatal: path … does not exist in origin/<DEFAULT_BRANCH>`.** That is the answer, not an error: the claim is about a file that no longer exists.
- **`HEAD` more than 7 days old.** Run the per-path test over every path you touch, not only the ones the ticket names: a symbol that moved is never named at its new path.

**Every additional repository that you read with `git -C <its checkout>` gets the same three commands, fetch included, against its own default branch.**

Then, from the ticket, its comments and the Step 3f, 3g and 3h context:

1. **Explore the codebase**: the relevant files, existing patterns and architecture. **Re-verify the ticket's own factual claims against the source, every path it names included, and do not trust its call-site count.** Where ticket and code disagree, implement what the code says and say so explicitly, but if the count above was not `0`, read the contradicting line through `origin/<DEFAULT_BRANCH>` first. Run the ticket's own "done when" greps *before* planning, not just after.

   **Grepping for a constructor misses call sites that go through a test helper**: `rg 'Owner\('` misses `owner(fetch=..., transform=...)`, a factory in `tests/conftest.py`. When deleting a field or parameter, also grep for the *lowercase helper* and any `**kwargs` forwarder, or treat the first typecheck run as part of discovery.

   **Never pass `-r` to `rg`**: it is `--replace`, and `rg -rn 'foo-bar' .` rewrites every match to `n`.
2. **Design an implementation approach**: which files change, how, and in what order, by each field's `hint` in the schema. The user decides without having seen the code, so write every field but `steps` and `files` in plain words. State which branch the work lands on, and whether an escalation fired. Tag each step `mechanical` or `judgement` in its `kind` field. One quoted edit repeated across files, a symbol rename listed by path and a block quoted verbatim are mechanical; an edit whose shape differs between sites is judgement. The plan's `Done when:` line is its `verification` list: each exact command, and the result it must give.

## Next

The implementer returns the plan to the main session, or its draft questions first under `--spec true`. A session that plans inline goes back to `~/.claude/skills/fix-linear/plan.md`.
