## Step 5: Implement the Changes

**Keep a task list, whatever the size of the change**, with `TodoWrite`. **Where that tool is not available in the session, say so in one line and keep the list on the run checklist instead**; never read its absence as permission to keep no list.

The implementer executes the approved plan by these rules:
- The implementer keeps every `judgement` step. It may hand the `mechanical` steps to one executor: the `Agent` tool with `subagent_type: "general-purpose"` and `model: "sonnet"`, briefed with those steps' literal text. The brief names every path the executor may touch and forbids touching any other. It forbids every git write, restates the no-comments rule below, the `Advisor said:` rule, and the implementer's rules on `mise trust` and on stopping a process, and tells the executor to stop and report a step that does not apply as written. When the executor returns, the implementer reads `git diff` against the plan and its `Done when:` line, then sends one correction with `SendMessage` or makes the fix itself, and never starts a second round. Its own report lists every path the executor changed, so each one is staged. Where the `Agent` tool is unavailable, it makes the mechanical edits itself.
- The implementer runs every `Done when:` command, the plan's `verification` entries, and reports each command with its exit status. This session does not tick `implement` done without that report.
- When the plan carries `requirements`, that report also gives pass or fail for each acceptance criterion, with the command or the reading that shows it. A criterion nobody could check is reported as not checked, never as passed. A failed one is work left to do.
- **Work that depends on an open `Before start` human step waits.** The implementer finishes the rest and reports what is left, and this session asks by Step 1e.
- Write clean, minimal code that matches the existing codebase's patterns, style, naming and architecture.
- **Add no comments to the code you write or change**, by the global rule in `~/.claude/CLAUDE.md`: no explanatory comment, banner, new docstring, `TODO` or commented-out code, and never a reference to the Linear ticket, task or initiative (`# ENG-123`, `// per PLAT-1180`). Machine-read directives stay allowed, and explanation goes in the commit message and PR description. Leave existing comments alone unless your change makes one untrue; then correct or delete it. **A comment-dense file is no exception**: the new code carries none, and the summary says so.
- Run any relevant tests or linters if the project has them configured.
- **When the real verification command needs credentials you cannot get, fire the re-auth gate, in `~/.claude/skills/fix-linear/re-auth.md`, and only then build an offline harness rather than shipping unverified logic.** In a Terraform repo the honest ceiling is usually `terraform validate`, since `terraform plan` needs a gcloud ADC reauth (`invalid_grant` / `invalid_rapt`). `validate` never *evaluates* a `precondition`, so copy the new locals into a provider-free config in the scratchpad and drive it with `terraform -chdir=<abs> apply -auto-approve -var mode=…`, outputting the guard lists. That tests the counterfactuals — the mis-ordered rule, the deleted rule, the bad value — with no credentials. **HCL's `||` does not short-circuit**, so `length(xs) == 0 || i < xs[0]` throws `Invalid index` on an empty list; use a sentinel — `try([…][0], length(…))` — not a guarded index. `concat` of rule objects with differing attributes yields a *tuple*, so a `var.mode ? concatA : concatB` ternary fails on inconsistent types; and a `for` result expression like `rule.id` is only evaluated for elements passing the `if`.

  **Get the terraform version from the module's own `.mise.toml`**, the pin Atlantis uses, never from a `TFENV_TERRAFORM_VERSION=…` note. `mise exec terraform@<pinned> -- terraform fmt -check` / `validate` is the check that counts.
- **Terraform renders long strings across lines, so parse what actually ships.** `yamlencode` folds a >80-column value onto continuation lines. `python3` here has no `yaml` module — `ruby -ryaml` does, and `jq` is available.
- **Clean up what `terraform init` leaves behind**: a gitignored ~430 MB `.terraform/` in the module directory. `rm -rf` it when done.
- **Running the repo's own installer or bootstrap as a verification is often safe, and the safe way is a scratch `HOME`.** Where the change *is* an installer, executing it is the only honest check, and pointing `HOME` at a `mktemp -d` keeps its links and settings out of the real home folder. It does not contain a step that writes elsewhere, such as a package manager or a search of the real `PATH`, so read the installer for one before the first run. Unset `XDG_CONFIG_HOME` and pin `GIT_CONFIG_GLOBAL` as well, or an XDG-derived path escapes back to the real config directory. Run it **twice**: the second run should report only "already linked". Never run it against the real `HOME` **from a worktree**: every link would point into a directory that gets deleted at cleanup. It may initialise submodules, after which `git worktree remove` fails and cleanup needs `rm -rf` plus `git worktree prune` (Step 10d in `~/.claude/skills/autopilot/reclaim.md`).

  **From inside the worktree every form of the `HOME=` assignment is refused, so leave the worktree.** A wrapper script holding the assignment is accepted and is still wrong. Call `ExitWorktree` with `action: "keep"`, run the worktree's own copy **by absolute path**, then return with `EnterWorktree` and `path:` set to the worktree.

  ```bash
  H="$(mktemp -d)"
  HOME="$H" XDG_CONFIG_HOME= GIT_CONFIG_GLOBAL="$H/.gitconfig" \
    <WORKTREE>/<installer> <args>
  ```

  An installer that resolves its own root from `BASH_SOURCE` then verifies **this branch's** copy. One that trusts the working directory needs the root handed to it some other way, so read how it finds itself first.

- **A change that adds a flag to anything under `tools/` cannot be exercised through `~/.claude/tools/`, because that path symlinks into the main checkout**, which lacks the flag until the change merges. Invoke the **worktree's** copy by absolute path.
- Mark each todo as completed as you finish it.

After implementation is complete, give the user a summary of what was changed.

## Next

When the implementer reports the work done, the main session opens `~/.claude/skills/fix-linear/deliver.md` for Step 6.
