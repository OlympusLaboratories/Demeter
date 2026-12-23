# Codex Usage

Puts your Codex limits in the VS Code status bar, next to the Claude ones.

```
▤ 💬   Codex 5h ■■□□□□ 33% 1h20m   Codex 7d ■■■□□□ 53% 5d20h   ⟳ now
```

It has the same bars, settings and buttons as **Claude Usage**. Each meter is a label,
a bar, the percentage used and the time until that window resets. Hover a meter for
every limit with its reset time. Click it to refresh.

Three more meters show themselves when they matter, without being added to
`codexUsage.show`:

- **A limit that applies to one model** appears while Codex is set to that model, or once
  it is half used. The model comes from your Codex configuration. When none is set there,
  it is the default model of your plan.
- **Credits** appear while a plan limit is at 100%. They show what is left, for example
  `Codex credit 1,250 credits left`. Codex does not say how many you bought, so there is no
  bar.
- **A spending cap** appears at the same time, as a bar of the amount used.

The chip on the end is the age of the reading. It turns yellow when a reading is overdue,
and shows the time of the next try after an error.

## Signing in

The extension uses your Codex login. It has no login of its own.

- **Codex Usage: Sign In to Codex** opens a terminal and runs `codex login`. In a remote
  window it runs `codex login --device-auth`, because the browser cannot reach that machine.
  The bars appear a few seconds after the login is complete.
- **Codex Usage: Log Out of Codex** asks first, then runs `codex logout` and checks that no
  login remains. The **Log out** link in the tooltip does the same.
- A login with an API key has no plan limits, and the status bar says so.

## Where the numbers come from

The extension starts `codex app-server --disable plugins`, asks it three questions and ends
it, in about half a second:

| Question | Used for |
| --- | --- |
| `account/rateLimits/read` | The limits, credits and spending cap. |
| `config/read` | The model Codex is set to. |
| `model/list` | The default model, and the names of the models. |

`codex` must be installed. The extension looks on `PATH`, then in the folder where mise
puts its tools.

## How often it asks

Every `codexUsage.pollSeconds` (120) while the numbers move. After two equal readings the
interval doubles each time, up to `codexUsage.idlePollSeconds` (600). A window without
focus does not ask. The next reading is never later than the next reset.

**All windows share one reading.** It is in one small file for each computer:
`~/Library/Caches/codex-usage/usage.json` on macOS, `$XDG_CACHE_HOME/codex-usage/` on
Linux, `%LOCALAPPDATA%\codex-usage\` on Windows. Set `CODEX_USAGE_CACHE_DIR` to move it.
When a reading is due, one window takes a lock and asks, and the others show its answer.
Ten windows make one reading for a cold start, a reset, an error or a missing login. The
file holds percentages, reset times and credit amounts. It never holds a token or an account
id.

One reading makes four or five requests to OpenAI. An error makes every window wait 1
minute, then twice as long each time, up to 15 minutes. Codex does not pass on the wait time
that OpenAI asks for, so the same rule applies when OpenAI limits the requests. A new login
ends the wait at once.

## Settings

| Setting | Default | What it does |
| --- | --- | --- |
| `codexUsage.enabled` | `true` | Show the meters at all. |
| `codexUsage.pollSeconds` | `120` | Refresh interval while readings keep changing, minimum 15. |
| `codexUsage.idlePollSeconds` | `600` | Slowest interval, used once readings are steady. |
| `codexUsage.steadyAfter` | `2` | Equal readings in a row before the interval grows. |
| `codexUsage.show` | `["session","weekly"]` | Any of `session`, `weekly`, `scoped`, `spend`, shown at all times. |
| `codexUsage.newChatButton` | `true` | Show the new-chat button. |
| `codexUsage.newChatIcon` | `comment-discussion` | Codicon on that button. |
| `codexUsage.historyButton` | `true` | Show the session-history button. |
| `codexUsage.historyIcon` | `archive` | Codicon on that button. |
| `codexUsage.labelStyle` | `long` | `long` gives `Codex 5h`, `short` gives `Cx 5h`. |
| `codexUsage.age` | `always` | `always`, `whenStale`, or `never` for the age chip. |
| `codexUsage.barWidth` | `6` | Cells per bar; `0` drops the bar and keeps the percentage. |
| `codexUsage.barStyle` | `dots` | `dots`, `squares`, `bars`, `blocks`, `shaded`, `line` or `ascii`. |
| `codexUsage.showReset` | `true` | Append the time until the window resets. |
| `codexUsage.warnAtPercent` | `75` | Turn the meter yellow at or above this. |
| `codexUsage.criticalAtPercent` | `90` | Turn it red at or above this. |
| `codexUsage.alignment` | `right` | Which side of the status bar. |
| `codexUsage.priority` | `40` | Higher sits further left. 40 is to the right of the Claude meters. |

## Commands

- **Codex Usage: Refresh Now**
- **Codex Usage: New Codex Chat** — a new Codex tab when OpenAI's Codex extension is
  installed, otherwise `codex` in a terminal.
- **Codex Usage: Open Codex Session History** — the Codex sidebar when that extension is
  installed, otherwise `codex resume` in a terminal.
- **Codex Usage: Choose Bar Style** — previews each style in the status bar.
- **Codex Usage: Sign In to Codex**
- **Codex Usage: Log Out of Codex**
- **Codex Usage: Show Details** — the output channel.

## Development

```sh
make check      # typecheck + tests + build
make install    # package and install into VS Code
make link       # symlink into ~/.vscode/extensions for live iteration
```

---

## Constraints an edit here must respect

- **Never open `auth.json`.** Codex renews that login itself, and a second program that uses
  or writes it can log the user out. The extension asks Codex, and reads only the time the
  file was last changed, to notice a new login.
- **Codex can renew its login during a reading.** It then rewrites its own `auth.json`, as it
  does in any other use.
- **`src/reading.ts`, `src/cache.ts`, `src/pacing.ts` and `src/format.ts` are identical to the
  copies in `tools/claude-usage`.** Change both. They name no provider, and
  `tests/check-usage-shared.py` fails when they differ.
- **The tests never start Codex.** `src/testing/fakeCodex.ts` stands in for it, because
  `make install` runs the tests and a real reading would use the network and the login.
- **The app-server interface is marked experimental.** An error from it is shown as Codex
  words it, through `appendText`, because the tooltip is trusted and can run commands.
- **`chatgpt.newCodexPanel` and `chatgpt.openSidebar` belong to another extension.** They are
  looked up before each use, with a terminal as the other way in.
