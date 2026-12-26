### Explore and design — items 1 and 2 of Step 3

The implementer does this part before it writes the plan. The main session does it only when it plans inline.

From the problem statement and Step 1b's findings:

1. **Explore the codebase**: the relevant files, existing patterns and architecture. The statement names what the user noticed; the plan has to cover what the change actually touches.

   **Grepping for a constructor misses call sites that go through a test helper**: `rg 'Owner\('` misses `owner(fetch=..., transform=...)`, a factory in `tests/conftest.py`. When deleting a field or parameter, also grep for the *lowercase helper* and any `**kwargs` forwarder, or treat the first typecheck run as part of discovery.

   **Never pass `-r` to `rg`**: it is `--replace`, and `rg -rn 'foo-bar' .` rewrites every match to `n`.
2. **Design an implementation approach**: which files change, how, and in what order, by each field's `hint` in the schema. The user decides without having seen the code, so write every field but `steps` and `files` in plain words. State which branch the work lands on, and whether an escalation fired. Tag each step `mechanical` or `judgement` in its `kind` field. One quoted edit repeated across files, a symbol rename listed by path and a block quoted verbatim are mechanical; an edit whose shape differs between sites is judgement. The plan's `Done when:` line is its `verification` list: each exact command, and the result it must give.

## Next

The implementer returns the plan to the main session, or its draft questions first under `--spec true`. A session that plans inline goes back to `~/.claude/skills/fix-freeform/plan.md`.
