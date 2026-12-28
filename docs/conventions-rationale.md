# Conventions rationale

The full text of each Conventions bullet, with the incident, measurement or review finding behind
it, is in [rationale/](rationale/). All of it was once in the root [CLAUDE.md](../CLAUDE.md), and
then in this file, until one Read call could no longer open it. The rules files keep only the
invariants, because Claude Code loads them by itself and each has a size budget. Read the matching
bullet before you change or remove a rule.

| The rule is in | Its full text is in |
|---|---|
| [CLAUDE.md](../CLAUDE.md), [lib/CLAUDE.md](../lib/CLAUDE.md), [shell/CLAUDE.md](../shell/CLAUDE.md) or [vscode/CLAUDE.md](../vscode/CLAUDE.md) | [conventions-root.md](rationale/conventions-root.md) |
| [tests/CLAUDE.md](../tests/CLAUDE.md) | [conventions-tests.md](rationale/conventions-tests.md) |
| [tools/CLAUDE.md](../tools/CLAUDE.md) | [conventions-tools.md](rationale/conventions-tools.md) |
| [skills.md](../profiles/.claude/rules/skills.md) | [conventions-skills.md](rationale/conventions-skills.md) |
| [runs.md](../profiles/.claude/rules/runs.md): the diagram, published pages, the plan gate, the merge claim, the base check, stacks, credentials, signing and staging | [conventions-runs-1.md](rationale/conventions-runs-1.md) |
| [runs.md](../profiles/.claude/rules/runs.md): review verdicts, the watcher, the merge, flags, tickets, the phone, pause and resume | [conventions-runs-2.md](rationale/conventions-runs-2.md) |
| [reviews.md](../profiles/.claude/rules/reviews.md) | [conventions-reviews.md](rationale/conventions-reviews.md) |
| [hooks.md](../profiles/.claude/rules/hooks.md) | [conventions-hooks.md](rationale/conventions-hooks.md) |
| [shell-rcs.md](../profiles/.claude/rules/shell-rcs.md) | [conventions-shell-rcs.md](rationale/conventions-shell-rcs.md) |
| The annotated tree the root `CLAUDE.md` once held | [conventions-repo-structure.md](rationale/conventions-repo-structure.md) |

A bullet keeps its old heading. [claude-md.md](rationale/claude-md.md) maps each renamed heading to
its old one. Search `docs/rationale/` for the old heading when the table does not settle which file
holds it.

Add history to the file in the table, never here. `tests/check-agents-md-size.py` fails one of
these files above 70,000 bytes, which is about what one Read call returns. Split it at a bullet
then, and add a row.
