# `vscode/` rules

Each bullet is an invariant, then the doc that explains why, as a path from the repository root.
Read that doc before you change what the bullet covers.

- **`comm` needs one case and one collation**: `vscode/sync-extensions.sh` lowercases both sides and pins `LC_ALL=C` on every `sort` and `comm`, because `comm` does not validate its input. → `vscode/AGENTS.md`
- **Theme ids**: every theme-scoped key takes a theme's **settingsId**, often not its display name, and a wrong id fails silently. → `vscode/AGENTS.md`
- **Editor settings**: one shared `settings.json`; color fixes go in its theme-scoped `workbench.colorCustomizations`, never a per-repo file, and anything Peacock writes goes in `peacock.excludedSettings`. → `vscode/AGENTS.md`
- **Peacock favorites**: the list replaces Peacock's rather than extending it, and every value must clear 4.5:1 against the foreground Peacock picks. → `vscode/AGENTS.md`
- **`workbench.experimental.modernUI` is off on purpose**: it reroutes tab and command-center colors away from the theme, hiding the active tab label under most light themes. → `vscode/AGENTS.md`
