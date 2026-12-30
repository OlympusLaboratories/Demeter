# Repo structure: full annotations

Moved verbatim out of [conventions-rationale.md](../conventions-rationale.md). This is the annotated tree the root [CLAUDE.md](../../CLAUDE.md) once held. Where it disagrees with the tree there, or with [tests/CLAUDE.md](../../tests/CLAUDE.md), those files are right.

```
Demeter/
  install.sh              # Interactive symlink installer (idempotent)
  uninstall.sh            # sweeps every declared link root; -y answers prompts
  .github/
    workflows/
      ai-review.yml       # Hephaestus AI review on every PR
      check-transform.yml # profile drift check, on any PR touching profiles/
      shell-checks.yml    # shellcheck + tests/run-all.sh + make check in tools/, on every PR
  _starter/               # Template for new contributors — copy to get started
    .bash_profile
  _vendor/                # Vendor packages (skills + tools) — linked/installed by installer
  lib/                    # Shell libraries sourced by the installer and its siblings
    paths.sh              # git_excludes_path + demeter_link_roots
  tests/                  # Mechanical checks over the installer and its siblings
    run-all.sh            # the suite's only entry point: runs every tests/*.py and *.sh except the
                          # declared helpers, continues past a failure, names the ones that failed;
                          # `rules` prints the discovery rule, `list` prints what it found
    check-link-roots.sh   # every link_file dest is under a declared root; `rules` prints what it checks
    check_link_roots.py   # the static half of the above
    profile_discovery.py  # the one owner of "which profiles are real": discover(*capabilities) over
                          # skills|hooks|scripts returns every real dir under profiles/ shipping its
                          # own .claude/<capability> for ALL of them, link-checking every segment;
                          # names() returns every profile dir, the set no checker may write down. a
                          # declared HELPER, so run-all.sh never runs it as a checker; a bare
                          # invocation exits 1 naming itself one. `rules` prints it
    check-profile-discovery.py # drives discover() and names() against planted trees — every link
                               # guard, the multi-capability filter, the refusals; `rules` prints it
    rc_discovery.py       # the one owner of "which files are rc copies" and "where in one is a
                          # region": rc_copies() returns a record per file directly under a
                          # profiles/<profile>/ dir defining `alias freshen=` — profiles from
                          # names(), the .claude/symlink/non-file/undecodable guards, and the
                          # first marker line's number and text — while span(lines, opener,
                          # closer) is the raw-prefix anchor scan, closer=None meaning a one-line
                          # region, with ONE wording per anchor failure so a moved anchor reads the
                          # same from every caller. HELPER_SPAN is the one anchor pair both
                          # checkers need and SHELLS the shell list for the suite, with
                          # resolve_shells() returning the present ones and reporting each absent
                          # one — a missing shell is never a skip — splicing in the caller's own
                          # consequence clause; `shells` prints the list one per line for
                          # check-publish-artifact.sh, which is shell and cannot import this, so
                          # the roster has one owner and only the LIST is shared — every caller
                          # still writes its own consequence;
                          # fewer than two copies is the caller's error to raise.
                          # a declared HELPER; a bare invocation exits 1 naming itself one.
                          # `rules` prints it, `list` prints what it found, `shells` the roster
    check-rc-discovery.py # drives rc_copies(), span() and resolve_shells() against planted trees
                          # and a stubbed PATH — every guard, the
                          # first-marker rule, the missing-directory report, span's four
                          # outcomes plus the column-0 closer, and all four present/absent shell
                          # combinations including the both-missing state where a caller drives
                          # nothing and could still exit 0. also the roster's two seams that live
                          # outside this module: `shells` prints exactly SHELLS one per line with
                          # a clean stderr and exit 0, driven as a subprocess since stdout is what
                          # the consumer parses, and check-publish-artifact.sh still invokes it
                          # and assigns no roster of its own — scoped to that one named consumer,
                          # a general pattern firing on four correct sites; `rules` also records
                          # the two mutations that are behaviour-preserving and why, and why the
                          # general form was refused; `rules` prints it
    check-profile-literals.py # no file under tests/ writes down the name of a profile that exists
                              # under profiles/, the names derived rather than hardcoded, except the
                              # two declared exempt with their reason — and an exemption whose file
                              # stopped naming a profile or stopped existing is itself reported;
                              # `rules` prints it
    check-discovery-owner.py # the sibling of the above over discovery rather than names: no file
                             # under tests/ decides WHICH profiles are real, the signal being a path
                             # resolving to profiles/ itself (or profiles/<wildcard>) handed to an
                             # enumerator. python is PARSED rather than grepped, so the two-statement
                             # shape the owner itself uses is caught and prose can never fire; shell
                             # gets a regex. owners are declared with a reason, and one that stops
                             # firing or stops existing is reported — the vacuity count being per
                             # mechanism, since one summed total let a blinded parser pass on the
                             # shell half's match. a base the module itself sources from
                             # tempfile.mkdtemp or TemporaryDirectory is that module's own planted
                             # tree rather than this repository's profiles/, declassified by
                             # provenance rather than by a roster of files, so a REPO-rooted walk in
                             # the same file is still reported — and because nothing in the real tree
                             # is both scratch-rooted and enumerated, a planted SOURCE STRING is
                             # driven in main() asserting both halves, the scratch base dropped and
                             # the unresolved one kept; `rules` prints it
    uninstall-roundtrip.sh # plant a link under every root, sweep, assert none survive
    check-change-request.py # the ping's link resolution order, over every profile copy; `rules` prints it
    check-publish-artifact.sh # the artifact publish seam's exit codes, visibility and arg forwarding, the argv
                              # assertion run under every shell `rc_discovery.py shells` reports — the roster
                              # read from that helper rather than written down here, the way the profile list
                              # already was — with a shell missing from PATH named as a failure rather than
                              # skipped, and an empty roster its own failure naming its own cause;
                              # `rules` prints it
    check-run-checklist.py  # the run checklist's schema, flag gating, nothing-armed rendering and page round-trip,
                            # plus autopilot Step 4b's two link fields: that `items` refuses an items file with the
                            # message the prose quotes, that no SKILL.md prescribes `items` against such a file, and
                            # that the prohibition's own pattern is pinned in both directions. Also the multi-ticket
                            # linking rule over three bounded slices: Step 4b's paragraph carries the measurement and
                            # its date, the bare multi-identifier title it now prescribes, the contributing word the
                            # title cannot express and the bold label measured to attach nothing, its fenced
                            # example carries a closing word and no bare `**Tickets:**` label, Step 11's first item
                            # reads every covered ticket and records that an attachment carries no provenance, and
                            # fix-linear Step 1c hands the rest to Step 4b and Step 11. And the flag-caller rule,
                            # derived rather than listed: `template`'s flags come off its own usage block, each is
                            # classified value-taking or boolean by driving it alone, the booleans that gate a seeded
                            # item are found by driving the full set minus the flag and the flag alone, and one named
                            # by no SKILL.md mentioning the script is a failure — as is zero gating flags, the one
                            # vacuous state. Plus autopilot's checklist-adoption section carrying the `template`
                            # command the amendment route is told to run; `rules` prints it
    check-plan-gate.py      # the plan gate's Stop-hook interlock, its TTL and its url validation; `rules` prints it
    check-checklist-gate.py # the run checklist's Stop-hook interlock — what holds a turn end, what
                            # never does, that the escape hatch refuses while items are open and
                            # `arm` gets back from it, and that the writer leaves the hook's own
                            # keys alone. Also reconcile's blocker authorship: that a hand-written
                            # blocker survives clear forge gates while a derived one still
                            # refreshes it, and the conflict ladder on top of it — a conflict
                            # reported on `pipeline` ahead of the whole check-count ladder and on
                            # an in-flight `merge`, both marked as reconcile's so they clear,
                            # `BEHIND` on `merge` alone, `UNKNOWN` holding its own rung above the
                            # no-op, an absent field changing nothing, and a skipped item never
                            # revived; `rules` prints it
    check-notify-body.py    # when a notification body earns a change-request link, and that no url survives a summary mangled; `rules` prints it
    check-verdict-commands.sh # the forge helpers' verdict-clearing subcommands
    check-merge-claim.py    # the merge queue, driven rather than read: every discovered profile's
                            # merge-claim.sh is run against planted bare repositories, so the
                            # property asserted is what one run's push lets another run do. help
                            # runs with no credentials, an entry is created once per change
                            # request (the two enqueues deliberately more than a second apart,
                            # since within one second a duplicating implementation recomputes an
                            # identical ref name and git answers "everything up-to-date" without
                            # consulting the lease), the queue is FIFO on epoch then number,
                            # acquire refuses a latecomer and names what is ahead, release is
                            # scoped to the holder and idempotent, and prune respects the ttl and
                            # clears a holder matching no live entry. the sharp one is that the
                            # LEASE IS LOAD-BEARING: with the mutex held and the holder's own
                            # entry gone, a contender whose sha DESCENDS from the holder's must
                            # still be refused, because a plain push takes an existing ref by
                            # fast-forward - so a lease-less version passes every other assertion
                            # and is not a mutex; `rules` prints it
    check-api-help-shape.py # the output-shape column every forge adapter prints in `help`, against a
                            # hand-written oracle table: every implemented subcommand is classified,
                            # each has exactly one help row whose last field is the shape, the shape
                            # derived from the adapter's own source agrees, and `help` runs with no
                            # credentials on both adapters; `rules` prints it
    check-body-len.py       # every length a forge adapter emits is a fact about the text it sent,
                            # driven rather than read: the Python adapter imported with its
                            # api_post stubbed, the bash one run with a stub curl recording what
                            # the request carried, each of the four write sites over three
                            # response shapes — the field echoed, omitted, and returned holding
                            # something else, that last being the one no response-sourced count
                            # can pass. `rules` prints it
    check-worktree-rcs.py   # the worktree regions in every profile rc, copies and regions located
                            # through rc_discovery.py: `alias update=`, the worktree preamble
                            # (`alias f=` to the WT_ROOT default), the WT_ROOT/WT_STALE_DAYS
                            # defaults, the `_wt_in_repo`-to-`alias wtc=` span (whose anchors
                            # are that helper's HELPER_SPAN) and `go()` with its four-case
                            # contract, byte-identical
                            # across all four copies, each also keeping one named property an
                            # identical all-four edit would otherwise hide — update fetches
                            # before it pulls, the WT values stay env-overridable defaults, the
                            # span and `go()` stay bash/zsh portable, the preamble keeps the
                            # statement of that portability rule, and `go()`'s contract names
                            # every outcome its body performs — plus the `freshen` alias
                            # byte-identical with its sweep and status separated from its pull
                            # by `;` rather than `&&`, and its catch-up a gated
                            # `merge --ff-only` on the `||` branch; `rules` prints it
    check-wtclean-counts.py # wtclean driven rather than read: every rc copy rc_discovery.py finds
                            # has its helper span asked for by name, sourced under bash AND zsh —
                            # a fresh set of repos per shell, since the apply destroys them — and
                            # swept over nine planted repos — a branch gone
                            # from the remote, one squash-merged and stale, one stale and unmerged,
                            # --keep-branches, a process at the root of the worktree, one in a
                            # subdirectory of it, a scan that failed, a process that arrives during
                            # the merge check, and a backslash in the worktree's name — asserting that
                            # a worktree in use is kept, that the dry run mutates nothing, that
                            # both runs report the same two counts on one state, that whether
                            # the branch survived is read from refs/heads rather than the prose,
                            # and that neither run printed to stderr, which is the half the two
                            # counts cannot see.
                            # its vacuous guard counts COPIES rather than extracted spans, so a
                            # moved anchor is an anchor failure here as well; `rules` prints it
    check-forge-watch.sh    # the watcher's terminal-state classification: what ends the watch,
                            # what is only reported, that a new head re-reports it, and that a
                            # conflict is reported without ending it. Also that both mergeability
                            # values reach the `reconcile` call rather than only the watch
                            # stream, driven at every call site that forwards them — zero-check,
                            # pending, settled-and-green, merged and closed, each identified by a
                            # count so a case cannot drift back onto one branch — while an absent
                            # field sends no flag at all. And the ageing of a carried-forward
                            # blocking verdict, driven rather than asserted: the fixtures carry two
                            # measured timestamps and the watcher does the comparison, so an
                            # inverted or non-strict one fails — a verdict predating the head is
                            # reported stale, named by its consequence and pointing at the finding
                            # rather than prescribing a wait, one postdating it is not, an absent,
                            # differently-precise or FUTURE-dated stamp claims nothing, an
                            # approval is never called stale, the watch still reaches its poll
                            # budget, and the new fields displace neither the mergeability flags
                            # nor the base64 body. The QUERY line and the JQ program are also read
                            # from the script's own source — both selections present, both stamps
                            # ahead of the body in `read`'s order — and where jq is installed the
                            # program is extracted and driven, pinning the eleven-field layout and
                            # that `max` takes the newest blocking review; `rules` prints it,
                            # including the one check it reports skipped rather than failed
    check-diagram-template.py # the diagram page's viewport, its view maths under node, and
                              # that the three profile copies stay byte-identical; `rules` prints it
    check-py-root.py        # changes-diagram's py_root derivation, driven directly and then end to end
                            # over a throwaway repo: a touched monorepo package resolves to its own
                            # root rather than to the first found on disk, the package holding most of
                            # the changed files wins, a tie breaks by path so the answer does not
                            # depend on diff order, a diff with no Python falls back to the layout
                            # scan, the walk up never escapes the repo root, and --py-root and
                            # --package still win; the three profile copies stay byte-identical, since
                            # check-transform.py pins the work pair and the transform and nothing
                            # pinned this file on its own; `rules` prints it
    check-transform-derive.py # the derive guard: the refusal over both home-facing allowlists, that it
                              # writes nothing, that the bare form still prints, --force's report, and
                              # that every declared entry is still diverging; `rules` prints it
    check-stdin-body-rule.py  # the stdin seam for the skills that post prose through a
                              # helper: both forms documented per posting path, the
                              # argument form absent, the reason attached; `rules` prints it
    check-worktree-home-rule.py # the scratch-HOME seam in both fix skills, per section: the
                              # catalogue names the HOME= refusal in all three forms, quotes the
                              # one message and points at the escape, and the installer bullet
                              # keeps the technique, both legs of the exit, the absolute-path
                              # rule and the wrapper script's rejection; `rules` prints it
    check-swarm-opt-in-rule.py # the swarm-budget seam across three files: the global section says
                              # the Workflow tool must be offered and that a flag authorises one
                              # run, names both clauses it overrides and carves budget out of the
                              # judgment grant, while autopilot Step 5b and review-code Step 6
                              # license an offer rather than a launch and 5b carries the old grant
                              # sentence nowhere; profiles are discovered, not listed; `rules`
                              # prints it
    check-serialized-merge-rule.py # autopilot Step 9's two halves: in every profile, the base-check
                              # section gives its trigger in a fenced recipe, tabulates the two
                              # outcomes merge-tree reports CLEAN, bounds the reader to one agent
                              # and routes a finding through the review path, and sits ahead of
                              # the --merge false exit so a held run reads it; the claim section
                              # reads merge_claim_label, treats empty as the forge serializing
                              # merges itself, names the two refs and their separate jobs, says a
                              # plain push is not a mutex AND names the fast-forward in that
                              # order, keeps the measured index lag and the measured starvation as
                              # figures, says a run joins the queue only once it is ready to merge
                              # and that leaving the gate releases both and re-joins at the back
                              # against head-of-line blocking, names the zero case with the
                              # verdict read owed on every path through it, says a green pipeline
                              # is not consent and names no destination for a blocking verdict,
                              # keeps the ttl with its never-on-age-alone and merged-or-closed
                              # rules and the liveness residual, and names no forge-label
                              # subcommand, that being a regression to the design this replaced.
                              # the merge section, in every profile, distinguishes a refused
                              # auto-merge arming from a refused merge with the direct merge as
                              # the fallback rather than a retry and no gate relaxed by it. it
                              # also names the commit in every merge call, read from the local
                              # branch and never from the forge, and sends another head back to
                              # Step 5 with a review of the adopted commits and a new apply. the
                              # claim section releases the queue on every route back to
                              # review only while no apply has run and on no route after one
                              # until the change merges or is closed, and merge.md, apply.md,
                              # budget.md, pause and unpause each owe their part of that. the
                              # hold is identified by the epoch of its queue entry.
                              # the base-check section also gates its agent on a prose allowlist
                              # with every other path code, a green suite on the merged tree and
                              # an empty intersection never sufficient alone, records the base
                              # tip covered as `through <base tip sha>`, and names no repository
                              # path; the claim section's step 2 pays the agent only for commits
                              # no earlier round covered and refuses the old re-do sentence;
                              # profiles are discovered, not listed; `rules` prints it
    check-profile-transform.sh # runs profiles/check-transform.py check, so the drift check is
                              # inside the suite autopilot's base check runs on the merged tree;
                              # check-transform.yml still runs it separately; `rules` prints it
    check-workflow-scripts.py # the prose/script seam for the Workflow skills: the extracted
                              # workflow.js exists, opens with its meta literal and parses under
                              # node, no ````js fence drifts back into SKILL.md, the invocation path
                              # stays named, and no identifier living in the script is described as
                              # being in a step of SKILL.md; `rules` prints it
    check-kludge-synthesis.py # review-kludge's Stage 2, executed under node with agent/parallel/log
                              # stubbed rather than parsed: a healthy synthesis merges, passes through
                              # and backfills the raw ids it never referenced, a merge inherits its
                              # unstated fields from its first reference and unions locations, and
                              # synthesisFailed fires on the empty consolidated list. the sibling
                              # above proves the script parses, and every behavioural mutation of
                              # this logic parses clean, so a parse check cannot tell the fixed code
                              # from the thin-result failure it replaced; `rules` prints it
    check-review-mutation-rule.py # the write prohibition in every swarm skill's agent prompts,
                              # driven rather than grepped: each carrier runs under node with the
                              # agent stubs and a sentinel repo root — the skill's workflow.js
                              # — so the assertion is over the delivered prompt with the
                              # root interpolated. the prohibition is the half asserted, and the
                              # unit is the agent LABEL rather than the workflow phase, two pairs
                              # of changes-description prompts sharing a phase. a stage that
                              # spawned no agent and a delivered prompt no stage claims are both
                              # failures; the three skills whose repoRoot is optional are driven
                              # again with none passed, since a clause anchored on the path alone
                              # vanishes on exactly the run that omits it; docs-humanize declares
                              # `editor:r1` rather than `editor:r`, that prefix colliding with its
                              # own `editor:repair`, and its fixture drives one round so the label
                              # it declares is the label delivered; and profiles are
                              # discovered, not listed; `rules` prints it
    check-swarm-payload-rule.py # the swarm skills' diff-payload sizing, per profile: the
                              # payload-size trigger sits on the SAME non-fence line as the
                              # changed-line count, exactly one such line, since a byte figure
                              # left in the paragraph below satisfies a slice-wide grep with the
                              # trigger itself gone; the duplicate-copy collapse is prescribed
                              # with check-transform.py named as the guarantee that makes it
                              # lossless, with the metadata strip pinned as its whole
                              # prescriptive clause — a token search for the ---/+++ lines is
                              # satisfied by the sentence above that names them to explain the
                              # problem — with only the work pair claimed identical, and with
                              # `files` never collapsed, each skill owing that last rule for its
                              # own reason; review-code owes the scale table as anti-scope and
                              # changes-description its eight prompt sites; and the
                              # no-path-indirection paragraph is pinned surviving in both,
                              # matched file-wide as a presence claim, that being the reversion
                              # with the best disguise; profiles are discovered, not listed;
                              # `rules` prints it
    check-slack-mention.py    # notify-send.sh's Slack mention, driven rather than read: every
                              # discovered copy is imported with its config and HTTP post stubbed
                              # and the real send called, so the assertion is over the payload —
                              # the mention appended to `text` and to the rendered block rather
                              # than prepended, still present in the blocks (text alone never
                              # notifies), only a thread's root carrying it, and one with_mention
                              # helper owning the position; `rules` prints it
    check-feedback-superset-rule.py # the superset rule across fix-feedback's four single-source
                              # sites and autopilot's branch 1: Mode A sweeps the conversation and
                              # merges into one queue, Step 4 stops only when every source is
                              # empty, 3b.2 names the double-post risk the merge introduces, and
                              # the branch names the no-URL invocation form — five reversions
                              # pinned absent, since fix-feedback is TRANSFORM_EXEMPT and nothing
                              # else compares its home copy to anything; `rules` prints it
    check-review-code-git-shape.py # the $(git ...) shape in review-code's bash fences, per
                              # slice: Step 0 and Step 1 carry none — Step 0 resolving the
                              # mode runs on every path, so its two were unconditional —
                              # while Step 1b keeps its two only while the note saying why
                              # survives, that mode being unrunnable from a worktree for an
                              # unrelated reason. the unit is the fence body, since the prose
                              # quotes the refused shape; the positive commands are pinned
                              # beside the prohibition, the fetch as a fence of its own;
                              # profiles are discovered, not listed; `rules` prints it
    check-review-kludge-git-shape.py # review-kludge Step 1 resolves no default branch, per
                              # profile: its fences name DEFAULT_BRANCH nowhere and capture no
                              # git output, the slice still reads history with `git log` so the
                              # prohibitions cannot pass on an empty slice, and the measurement
                              # note survives — the refusal message, the word refused, and that
                              # nothing read the value, which is why the block was deleted
                              # rather than split. the unit is the fence body, since the note
                              # names the removed variable and quotes both probes as inline
                              # code; profiles are discovered, not listed; `rules` prints it
    check-watcher-cwd-rule.py # autopilot Step 5's watcher-cwd rule, per profile: the
                              # prohibition survives, the watch.sh fence body opens with a
                              # `cd` to a path outside the worktree — the unit is the fence
                              # body, since the prose quotes the shapes it discusses — the
                              # reason is attached (accepted because it names no `git`, with
                              # the refused counterfactual beside it and the warning against
                              # generalising), the shared checkout is not the prescribed
                              # target, and the ordering fallback survives; profiles are
                              # discovered, not listed; `rules` prints it
    check-scoped-variant-rule.py # the scoped-variant rule across three files per profile, the
                              # agreement between them being the property: the user-level CLAUDE.md
                              # carries the mechanism, autopilot Rule 18 the swarm budget and
                              # review-code Step 2 the sizing, each read at a different moment. Rule
                              # 18 must still carry its own anti-skip clause inside the same slice,
                              # that being the reversion with the best disguise, and the build and
                              # the zero reading are both asserted; profiles are discovered, not
                              # listed; `rules` prints it
    check-verdict-provenance-rule.py # that a review's commit_sha is recorded as not being the commit
                              # its verdict was given on, in every profile: the trap is named, the
                              # observable beside it is pr-checks on the head, and `a push revokes
                              # approval` is refused anywhere in Step 6's two-facts block — false
                              # wherever the default branch carries no stale-review rule, which this
                              # one does not — while the half that is true survives; `rules` prints it
    check-claude-md-roster.py # this file's own tests/ roster, both directions: every checker
                              # run-all.sh discovers has a roster line, every roster line names a
                              # file that exists under tests/, and none appears twice. the slice is
                              # the repo-structure fence's tests/ entry to the next entry at indent
                              # 2, both ends bounded on content the checker requires and an
                              # unterminated slice an error; an entry is matched at its own column,
                              # since a description inside the slice may name any file; `rules`
                              # prints it
    check-commit-signing-rule.py # the commit-signing prohibition in the commit step of
                              # autopilot, fix-linear and fix-freeform, per profile: the slice
                              # names `-c commit.gpgsign=false` and `--no-gpg-sign`, says to
                              # commit under the repository's own configuration, routes a
                              # signing failure to the re-auth gate, and names the
                              # `cannot run gpg` error as the red herring it is under
                              # `gpg.format=ssh` — with `N` meaning *could not verify* rather
                              # than *unsigned*, pinned in that order — plus the command that
                              # settles it. and the half that matters: neither spelling may
                              # appear in any fence body (the unit is the fence body, since
                              # the prose must quote what it forbids) and every occurrence
                              # must fall inside the commit slice. the fence mask is computed
                              # before BOTH anchor searches; an unterminated slice is an
                              # error; profiles are discovered, not listed; `rules` prints it
    check-staging-rule.py   # the staging policy in the same three commit steps, plus the
                              # stray-write read at autopilot's base check, per profile: the
                              # commit slice names all four forbidden spellings — `git add -A`,
                              # `git add .`, `git add -u` and `git commit -a`, each entry covering
                              # its long form too, plus a blanket pathspec after `--` as a fifth
                              # shape, since a reader refused one reaches for the other — gives
                              # the `git add -- <paths>` form beside them IN THE FENCE,
                              # carries the timing as well as the paths, reads the tree after the
                              # commit with `--untracked-files=all`, says a left-over path is
                              # reported rather than staged, says the form stages the run's own
                              # PATHS and not its content, and states both blind spots — the two
                              # prose claims pinned directionally, since each was satisfied by its
                              # own mirror image. the base-check slice gives the agent a
                              # `mktemp -d`, requires its fenced read to be a read, and
                              # names the prompt the WEAKER half, the read the stronger, and the
                              # 0-of-2 reading that makes that an observation. no fence body may
                              # carry a spelling (the prose must quote what it forbids) and every
                              # occurrence must fall inside the slice; both slice counts must be
                              # non-zero; profiles are discovered, not listed; `rules` prints it
  tools/                  # First-party projects shared by every profile
    claude-usage/         # VS Code extension, linked into ~/.claude/tools/
    worktree-sync/        # VS Code extension, linked into ~/.claude/tools/
    forge-watch/          # watch.sh — the change-request watcher autopilot Step 5 arms;
                          # one `gh api graphql` call per poll, no external jq
  git/                    # Git config shared by every profile
    ignore                # machine-wide gitignore, linked to core.excludesFile
  shell/                  # Terminal experience shared by every profile
    terminal.zsh          # gap-filling zsh fragment, sourced last from each rc
    starship.toml         # prompt config (copy of rdev's)
    tmux.conf             # ~/.tmux.conf, or ~/.tmux.conf.local on rdev
    install-tools.sh      # installs the tools + zsh plugins terminal.zsh uses
  mise/                   # System CLIs managed by mise, shared by every profile
    global.toml           # linked to ~/.config/mise/conf.d/demeter.toml; installed and upgraded on every run
  vscode/                 # Editor settings shared by every profile
    lib.sh                # editor CLI + path resolution, shared with install.sh
    settings.json         # symlinked over VS Code's user settings.json
    extensions.txt        # extension ids the installer keeps present
    extensions-keep-updated.txt  # extension ids the installer also updates to latest on every run
    sync-extensions.sh    # rewrites extensions.txt from the current machine
  profiles/               # One directory per machine profile
    check-transform.py    # enforces the work<->home transform and the work pair; `rules` prints what it checks.
                          # `derive --apply` refuses an allowlisted path (--force overrides and says what it replaced)
    larrabeedylan_home_pi/  # Raspberry Pi app host; skills/hooks/scripts are
                            # symlinks to the home_darwin profile's — see its AGENTS.md
    <profile>/            # e.g. larrabeedylan_work_linux
      .zshrc
      .bash_profile
      .claude/
        CLAUDE.md         # global agent instructions, synced to ~/.claude/CLAUDE.md
        settings.json     # permissions + hook registrations
        notify.json.example       # notification transport template; seeded to ~/.claude/notify.json
        environment.json.example  # forge/reviewer/artifact-store overrides; seeded to ~/.claude/environment.json
        skills/           # Claude Code skills, synced to ~/.claude/skills/
          <skill-name>/
            SKILL.md
            workflow.js   # review-code and changes-description only: the swarm script, passed to
                          # the Workflow tool by path so it is never re-sent or snapshotted
        hooks/            # Hook scripts, synced to ~/.claude/hooks/
        scripts/          # Helper scripts used by skills
          skill-env.sh    # the per-machine seam; `check` prints what a skill will see
          publish-artifact.sh # publishes HTML to the self-hosted store, public when a --purpose is named, or exits 3 if absent;
                              # injects that purpose's icon into a copy when the page declares none
          run-checklist.py    # renders and publishes a fix/autopilot run's checklist; the page carries its own items as JSON;
                              # --stack gives a run several ordered change requests on one page; `rules` prints the guarantees
```
