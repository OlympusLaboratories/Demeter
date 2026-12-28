# `lib/` rules

Each bullet is an invariant, then the doc that explains why, as a path from the repository root.
Read that doc before you change what the bullet covers.

- **rdev's tokens arrive through a persisted slot**: `~/.secrets` carries the forge tokens and is never in the repo. On rdev it is restored from GCP into the allowlisted slot `~/.config/nvim/.secrets` and the installer merges it into `~/.secrets` by variable name, the staged line winning. The merge is **unconditional**: never gate it on `! -e`, or a rotated token stops propagating. On `linux`, the rdev box, the installer then logs `gh` in to github.com with `GITHUB_PERSONAL_ACCESS_TOKEN` on stdin, again only when gh's stored token differs; `SKIP_LIST` skips that step on `mac` and `pi` by default. → `README.md`, `lib/AGENTS.md`
- **Git's credential helper finds `gh` when it runs**: `seed-gh-auth.py --git` sets it on `mac` and `linux`, only when `gh` is logged in. Never go back to `gh auth setup-git`, which writes a versioned mise path that goes stale at the next `gh` upgrade. → `lib/AGENTS.md`
- **One owner per path family**: `lib/paths.sh` and `vscode/lib.sh` own the resolvers, and a new `link_file` destination must fall under a root declared in `demeter_link_roots` or CI fails. → `lib/AGENTS.md`
- **Fable consent is recorded only when Claude Code asks for it**: `lib/seed-fable-consent.py` adds `fableOverageConsentV2` keys to `~/.claude.json` only when the cached `tengu_saffron_lattice` requires consent. It never creates the file, never changes a present key, and writes at mode 600 under Claude Code's `~/.claude.json.lock` directory lock. Exit 1 or 2 is a `fail_step`. It runs on every machine; `"fable-consent:<machine>"` in `SKIP_LIST` opts out. Test it only on planted files. → `lib/AGENTS.md`
