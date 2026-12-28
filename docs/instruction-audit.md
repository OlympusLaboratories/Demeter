# Instruction-file audit: status

The first audit read every skill, `CLAUDE.md` and `AGENTS.md` file as #127 left them
(3 December 2026). Its line numbers and sizes no longer match any file, so this page
replaces it. Read the original, with its six appendices, in git:

```bash
audit="$(git log -1 --format=%H --grep='(#128)$' origin/main)"
git show "$audit:docs/instruction-audit.md"
git show "$audit" --stat -- docs/instruction-audit
```

## What is closed

| Item | Closed by |
|---|---|
| Wrong and contradictory instructions in the skills and `AGENTS.md` files | #145 |
| `AGENTS.md` files cut to rules plus an index, history moved to [rationale/](rationale/), size check added | #145 |
| Inline scripts of `review-kludge` and `docs-humanize` moved to `workflow.js` | #145 |
| Rare paths moved beside their skill: `fallback.md`, `multi-ticket.md`, `amend.md` | #145 |
| Editor sessions that skipped the root `CLAUDE.md` | Not reproduced: the 25 most recent editor sessions, from 13 December on, all loaded it. The cause was never found |
| Root `CLAUDE.md` split by folder, one 40,000-character budget for every rules file | #191 |
| A `description` for every skill, and a size check for every `SKILL.md` | #191 |
| The global section on directory-scoped skill copies, cut to two paragraphs | #191 |
| `autopilot` split into one file for each step. Its `SKILL.md` went from 220,601 to 12,978 characters, about 4,500 tokens | #192 |
| History and repetition cut from `fix-freeform`: 94,485 to 67,160 characters, its planning section 22,346 to 13,999. The reasons and incidents cut are in [rationale/fix-skills.md](rationale/fix-skills.md) | #193 |
| History and repetition cut from `fix-linear`: 113,260 to 82,682 characters, its planning section 25,972 to 16,714 | #193 |
| `fix-linear` and `fix-freeform` split into one file for each step. In the home copies the `SKILL.md` files went from 82,682 and 66,295 characters to 10,954 and 10,789, about 3,800 tokens each | #195 |
| `reflect-peer` had no drafting step | OLY-484 |

## What is open

| Item | State on 25 December 2026 |
|---|---|
| Measure whether a trim changes behaviour | Never done. The counts to compare are below |

[`tests/check-skill-size.py`](../tests/check-skill-size.py) holds the `SKILL.md` of `autopilot`,
`fix-linear` and `fix-freeform` under 14,000 characters each, and every file beside a `SKILL.md`
under 30,000. The trim in #145 took `autopilot` from 226,305 to 202,119 bytes. Twenty days later
it was back at 221,429, because nothing measured it.

## How to trim without losing a rule

Sort each passage first.

| Passage | Action |
|---|---|
| Rule, command, exact error string, worked example | Keep |
| One clause of reason that stops an agent arguing past a rule | Keep |
| Incident story or measurement | Move to [rationale/](rationale/) and link it |
| Restated rule | Keep the copy at the step that uses it |
| Path that few runs reach | Move to its own file and name the exact trigger |

Keep these in the skill: the plan gate, the re-auth gate, the staging and signing bans, the
Terraform escalation, the base check and every merge hold.

1. Run `tests/run-all.sh` before the edit, and keep its output.
2. List every sentence with never, always, must, do not or refuse, before and after. Account
   for each one that disappeared.
3. Read the `rules` output of each checker that pins the file. Never weaken a pin to make a cut
   fit.
4. Edit `work_darwin`, copy it to `work_linux`, and derive the home copy. Edit the allowlisted
   files by hand.
5. Compare the suite's output with step 1. A checker that reads fewer passages than before still
   prints `ok`.

To measure behaviour, count these in the transcripts of the same number of runs before and after
the change. Treat any rise as a regression.

- A fix run with no approved plan before its first edit.
- `git add -A`, `git add .`, `commit -a` or a signing override.
- A turn that ended with the run checklist stale.
- A directory-scoped skill copy invoked.
- A run in which the user had to repeat or correct an instruction.
