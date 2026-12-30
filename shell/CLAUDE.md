# `shell/` rules

Each bullet is an invariant, then the doc that explains why, as a path from the repository root.
Read that doc before you change what the bullet covers.

The worktree helpers in the profile rc files have their own rules, in
[shell-rcs.md](../profiles/.claude/rules/shell-rcs.md).

- **rdev boxes**: rdev regenerates `~/.zshrc` and `~/.tmux.conf` and lists them in `~/.rdev-managed.json`; customize through `~/.zshrc.local`, `~/.zshrc.pre` and `~/.tmux.conf.local`, never a managed file. → `shell/AGENTS.md`
- **Shared terminal**: `shell/` is one terminal experience for every machine, sourced **last** from each rc, and it **fills gaps only** — per-feature guards, never one `is_rdev` switch. → `shell/AGENTS.md`
- **No package manager under another `HOME`**: `install-tools.sh` calls `brew` and `apt-get` only after `packages_allowed`, which is false when `HOME` is not the account's home folder. That skip is printed and never fails the run. → `shell/AGENTS.md`
- **VS Code shell integration is manual**: `shell/terminal.zsh` sources the script itself, because automatic injection breaks revived terminals. → `shell/AGENTS.md`
