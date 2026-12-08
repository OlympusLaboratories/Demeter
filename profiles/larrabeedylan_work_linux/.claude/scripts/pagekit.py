import html

ICONS = {
    "plan": (
        "data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20"
        "viewBox%3D%220%200%2064%2064%22%3E%3Crect%20width%3D%2264%22%20height%3D%2264%22%20"
        "rx%3D%2214%22%20fill%3D%22%230b0e11%22%2F%3E%3Cg%20transform%3D%22translate(32%2032)"
        "%20scale(0.86)%20translate(-32%20-32)%22%3E%3Ccircle%20cx%3D%2232%22%20cy%3D%2224%22"
        "%20r%3D%2216%22%20fill%3D%22%235ef2a0%22%2F%3E%3Crect%20x%3D%2226%22%20y%3D%2237%22"
        "%20width%3D%2212%22%20height%3D%228%22%20fill%3D%22%235ef2a0%22%2F%3E%3Cpath%20d%3D"
        "%22M26%2050h12M28%2057h8%22%20stroke%3D%22%232f8f5f%22%20stroke-width%3D%224%22%20"
        "stroke-linecap%3D%22round%22%2F%3E%3C%2Fg%3E%3C%2Fsvg%3E"
    ),
    "diagram": (
        "data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20"
        "viewBox%3D%220%200%2064%2064%22%3E%3Crect%20width%3D%2264%22%20height%3D%2264%22%20"
        "rx%3D%2214%22%20fill%3D%22%230b0e11%22%2F%3E%3Cg%20transform%3D%22translate(32%2032)"
        "%20scale(0.86)%20translate(-32%20-32)%22%3E%3Cpath%20d%3D%22M32%2020%2018%2042M32%2020"
        "%2046%2042%22%20stroke%3D%22%232f8f5f%22%20stroke-width%3D%224%22%20stroke-linecap%3D"
        "%22round%22%2F%3E%3Ccircle%20cx%3D%2232%22%20cy%3D%2214%22%20r%3D%227%22%20fill%3D"
        "%22%235ef2a0%22%2F%3E%3Ccircle%20cx%3D%2216%22%20cy%3D%2248%22%20r%3D%227%22%20fill"
        "%3D%22%235ef2a0%22%2F%3E%3Ccircle%20cx%3D%2248%22%20cy%3D%2248%22%20r%3D%227%22%20"
        "fill%3D%22%235ef2a0%22%2F%3E%3C%2Fg%3E%3C%2Fsvg%3E"
    ),
    "tasks": (
        "data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20"
        "viewBox%3D%220%200%2064%2064%22%3E%3Crect%20width%3D%2264%22%20height%3D%2264%22%20"
        "rx%3D%2214%22%20fill%3D%22%230b0e11%22%2F%3E%3Cg%20transform%3D%22translate(32%2032)"
        "%20scale(0.86)%20translate(-32%20-32)%22%3E%3Cpath%20d%3D%22M13%2022l5%205%209-10M13"
        "%2042l5%205%209-10%22%20fill%3D%22none%22%20stroke%3D%22%235ef2a0%22%20stroke-width"
        "%3D%224.5%22%20stroke-linecap%3D%22round%22%20stroke-linejoin%3D%22round%22%2F%3E%3C"
        "path%20d%3D%22M35%2022h17M35%2042h17%22%20stroke%3D%22%232f8f5f%22%20stroke-width%3D"
        "%224.5%22%20stroke-linecap%3D%22round%22%2F%3E%3C%2Fg%3E%3C%2Fsvg%3E"
    ),
    "queue": (
        "data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%20"
        "viewBox%3D%220%200%2064%2064%22%3E%3Crect%20width%3D%2264%22%20height%3D%2264%22%20"
        "rx%3D%2214%22%20fill%3D%22%230b0e11%22%2F%3E%3Cg%20transform%3D%22translate(32%2032)"
        "%20scale(0.86)%20translate(-32%20-32)%22%3E%3Cpath%20d%3D%22M10%2032h44%22%20stroke"
        "%3D%22%232f8f5f%22%20stroke-width%3D%224%22%20stroke-linecap%3D%22round%22%2F%3E%3C"
        "circle%20cx%3D%2214%22%20cy%3D%2232%22%20r%3D%227%22%20fill%3D%22%235ef2a0%22%2F%3E"
        "%3Ccircle%20cx%3D%2232%22%20cy%3D%2232%22%20r%3D%227%22%20fill%3D%22%235ef2a0%22%2F"
        "%3E%3Ccircle%20cx%3D%2250%22%20cy%3D%2232%22%20r%3D%227%22%20fill%3D%22%235ef2a0%22"
        "%2F%3E%3C%2Fg%3E%3C%2Fsvg%3E"
    ),
}

KIND_LABEL = {
    "plan": "Implementation plan",
    "diagram": "Changes diagram",
    "tasks": "Run checklist",
    "queue": "Merge queue",
}

SHELL = "#0b0e11"

LIGHT = {
    "bg": "#f5f6f4",
    "surface": "#ffffff",
    "sunken": "#ecefeb",
    "ink": "#12171b",
    "muted": "#525c63",
    "rule": "#d6dbd6",
    "line": "#c3cac4",
    "shell": SHELL,
    "shell-ink": "#e8eee9",
    "shell-muted": "#9aa69f",
    "mint": "#5ef2a0",
    "accent": "#1b6e45",
    "focus": "#1b6e45",
    "select": "#c9f2da",
    "ok": "#1b6e45",
    "ok-bg": "#e2f2e8",
    "ok-line": "#3fa36f",
    "flight": "#8a4f00",
    "flight-bg": "#fbedd5",
    "flight-line": "#d99a3a",
    "alarm": "#b0241d",
    "alarm-bg": "#fcebea",
    "alarm-line": "#e0928d",
    "skip": "#59626a",
    "skip-bg": "#eaedeb",
    "add": "#18734a",
    "add-bg": "#e2f2e8",
    "del": "#b8352d",
    "del-bg": "#fbe7e5",
    "ctx": "#7c878f",
    "module-fill": "rgba(27, 110, 69, 0.045)",
}

DARK = {
    "bg": "#0e1215",
    "surface": "#151b1f",
    "sunken": "#0b0f12",
    "ink": "#e5ebe7",
    "muted": "#9ba79f",
    "rule": "#253037",
    "line": "#33414a",
    "shell": "#070a0c",
    "shell-ink": "#e8eee9",
    "shell-muted": "#9aa69f",
    "mint": "#5ef2a0",
    "accent": "#5ef2a0",
    "focus": "#5ef2a0",
    "select": "#1f4a33",
    "ok": "#6ee3a0",
    "ok-bg": "#11281c",
    "ok-line": "#2f8f5f",
    "flight": "#f2b65c",
    "flight-bg": "#2f2410",
    "flight-line": "#a87528",
    "alarm": "#ff8f86",
    "alarm-bg": "#361616",
    "alarm-line": "#8f3a35",
    "skip": "#98a39d",
    "skip-bg": "#1a2126",
    "add": "#4fc78d",
    "add-bg": "#11291c",
    "del": "#f27b71",
    "del-bg": "#371a18",
    "ctx": "#6f7c85",
    "module-fill": "rgba(94, 242, 160, 0.05)",
}

FONTS = {
    "font-ui": ('-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", '
                'Arial, sans-serif'),
    "font-code": 'ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace',
}


def declarations(values):
    return " ".join("--%s: %s;" % (name, value) for name, value in values.items())


def tokens():
    dark = "color-scheme: dark; " + declarations(DARK)
    return "\n".join((
        ":root { color-scheme: light dark; %s %s }" % (declarations(LIGHT),
                                                      declarations(FONTS)),
        '@media (prefers-color-scheme: dark) { :root:not([data-theme="light"]) { %s } }'
        % dark,
        ':root[data-theme="dark"] { %s }' % dark,
        ':root[data-theme="light"] { color-scheme: light; }',
    ))


SHELL_CSS = """
::selection { background: var(--select); color: var(--ink); }
.bar { background: var(--shell); color: var(--shell-ink); }
.bar-in { max-width: 960px; margin: 0 auto; min-height: 48px; display: flex;
  align-items: center; gap: 10px; font: 600 0.875rem/1.2 var(--font-ui);
  padding: env(safe-area-inset-top, 0px) max(16px, env(safe-area-inset-right, 0px)) 0
    max(16px, env(safe-area-inset-left, 0px)); }
.bar-in img { width: 24px; height: 24px; border-radius: 6px; display: block; }
@media print { .bar { background: none; color: var(--ink); } }
"""

CSS = """
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; text-size-adjust: 100%; }
body { margin: 0; background: var(--bg); color: var(--ink);
  font: 400 1rem/1.55 var(--font-ui); font-variant-numeric: tabular-nums;
  padding-bottom: calc(96px + env(safe-area-inset-bottom, 0px)); }
a { color: inherit; text-decoration-line: underline; text-decoration-color: var(--accent);
  text-decoration-thickness: 1px; text-underline-offset: 3px; }
a:hover { text-decoration-thickness: 2px; }
:focus-visible { outline: 2px solid var(--focus); outline-offset: 2px; border-radius: 4px; }
code { font: 500 0.8125rem/1.4 var(--font-code); background: var(--sunken);
  border: 1px solid var(--rule); border-radius: 5px; padding: 1px 5px;
  overflow-wrap: anywhere; }
main { max-width: 960px; margin: 0 auto;
  padding: 0 max(16px, env(safe-area-inset-right, 0px)) 0
    max(16px, env(safe-area-inset-left, 0px)); }
.head { padding: 28px 0 4px; }
h1 { font-size: 1.5rem; line-height: 1.25; font-weight: 700; letter-spacing: -0.012em;
  margin: 0 0 8px; text-wrap: balance; overflow-wrap: anywhere; }
h2 { font-size: 1.125rem; line-height: 1.3; font-weight: 650; margin: 36px 0 12px; }
h3 { font-size: 1rem; line-height: 1.35; font-weight: 650; margin: 0; }
.facts { color: var(--muted); font-size: 0.875rem; margin: 0; overflow-wrap: anywhere; }
.facts code { font-size: 0.78125rem; }
.meta { color: var(--muted); font-size: 0.8125rem; margin: 10px 0 22px; }
footer { margin: 40px 0 0; color: var(--muted); font-size: 0.8125rem; max-width: 62ch; }
.state { border: 1px solid var(--rule); background: var(--surface); border-radius: 12px;
  padding: 14px 16px; margin: 20px 0 0; }
.state .verdict { display: flex; align-items: center; gap: 10px; margin: 0;
  font-weight: 700; font-size: 1.0625rem; }
.state p { margin: 6px 0 0; font-size: 0.9375rem; max-width: 70ch; }
.state p.next { font-weight: 600; }
.state.armed { background: var(--ok-bg); border-color: var(--ok-line); }
.state.armed .verdict { color: var(--ok); }
.state.stalled { background: var(--alarm-bg); border-color: var(--alarm-line); }
.state.stalled .verdict { color: var(--alarm); }
.state.complete .verdict { color: var(--ok); }
.chip { display: inline-flex; align-items: center; gap: 7px; white-space: nowrap;
  font: 600 0.75rem/1 var(--font-ui); padding: 5px 10px 5px 8px; border-radius: 999px;
  border: 1px solid transparent; }
.chip::before { content: ""; flex: none; width: 8px; height: 8px; border-radius: 50%;
  background: currentColor; }
.t-ok { color: var(--ok); background: var(--ok-bg); }
.t-flight { color: var(--flight); background: var(--flight-bg); }
.t-flight::before { background: linear-gradient(90deg, currentColor 50%, transparent 50%);
  box-shadow: inset 0 0 0 1.5px currentColor; }
.t-alarm { color: var(--alarm); background: var(--alarm-bg); }
.t-alarm::before { border-radius: 1px; transform: rotate(45deg); width: 7px; height: 7px; }
.t-skip { color: var(--skip); background: var(--skip-bg); }
.t-skip::before { border-radius: 1px; height: 2px; width: 9px; }
.t-idle { color: var(--muted); background: transparent; border-color: var(--rule); }
.t-idle::before { background: transparent; box-shadow: inset 0 0 0 1.5px currentColor; }
.node { position: relative; z-index: 1; display: inline-grid; place-items: center;
  width: 28px; height: 28px; border-radius: 50%; border: 1.5px solid var(--line);
  background: var(--surface); color: var(--muted); font: 650 0.75rem/1 var(--font-ui); }
.wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: 0.9375rem; }
th, td { text-align: left; padding: 12px 10px; border-bottom: 1px solid var(--rule);
  vertical-align: top; }
th { font-size: 0.8125rem; font-weight: 600; color: var(--muted); padding-top: 6px;
  padding-bottom: 8px; }
td.ob { font-weight: 600; overflow-wrap: anywhere; }
.note, .subject { display: block; font-weight: 400; color: var(--muted);
  font-size: 0.875rem; margin-top: 2px; }
td.n { width: 52px; text-align: center; position: relative; }
.spine td.n::before { content: ""; position: absolute; left: 50%; top: 0; bottom: 0;
  width: 2px; margin-left: -1px; background: var(--line); }
.spine tr:first-child td.n::before, .spine tr.stagerow + tr td.n::before { top: 24px; }
.spine tr:last-child td.n::before { bottom: auto; height: 24px; }
.spine tr.s-done td.n::before { background: var(--ok-line); }
tr.s-done .node { background: var(--ok); border-color: var(--ok); color: var(--surface); }
tr.s-in-flight .node { background: var(--flight-bg); border: 2px solid var(--flight);
  color: var(--flight); }
tr.s-skipped .node { border-style: dashed; color: var(--skip); }
tr.s-done td.ob, tr.s-skipped td.ob { color: var(--muted); font-weight: 500; }
tr.s-skipped td.ob { text-decoration: line-through; text-decoration-color: var(--line); }
td.wait em { color: var(--muted); }
tr.stagerow td { border-bottom: 0; padding: 24px 0 8px; }
tr.stagerow:first-child td { padding-top: 4px; }
.slabel { display: block; font-weight: 700; font-size: 1rem; }
.smeta { display: block; color: var(--muted); font-size: 0.8125rem; margin-top: 2px; }
.empty { color: var(--muted); border: 1px dashed var(--line); border-radius: 12px;
  padding: 16px; margin: 20px 0; }
.caveat { color: var(--muted); font-size: 0.8125rem; margin: 0 0 10px; max-width: 70ch; }
ol.rail { list-style: none; display: flex; margin: 24px 0 8px; padding: 4px 2px 10px;
  overflow-x: auto; scrollbar-width: thin; }
.car { flex: 0 0 auto; position: relative; min-width: 140px; padding: 0 24px 0 0; }
.car::before { content: ""; position: absolute; left: 14px; right: 0; top: 13px; height: 2px;
  background: var(--line); }
.car:last-child::before { display: none; }
.car .node { margin: 0 0 10px; }
.car a { display: block; text-decoration: none; border-radius: 8px; }
.car .pr { display: block; font-weight: 700; font-size: 0.9375rem; margin: 0 0 6px; }
.car.k-ok .node { background: var(--ok); border-color: var(--ok); color: var(--surface); }
.car.k-flight .node { background: var(--flight-bg); border: 2px solid var(--flight);
  color: var(--flight); }
.car.k-alarm .node { background: var(--alarm-bg); border: 2px solid var(--alarm);
  color: var(--alarm); }
.car.k-skip .node { border-style: dashed; color: var(--skip); }
.trunc { display: block; color: var(--muted); font-size: 0.75rem; margin-top: 6px; }
.landed ul { margin: 0; padding: 0; list-style: none; font-size: 0.9375rem; }
.landed li { display: flex; flex-wrap: wrap; gap: 2px 10px; align-items: baseline;
  padding: 8px 0; border-bottom: 1px solid var(--rule); }
.landed .when { margin-left: auto; color: var(--muted); font-size: 0.8125rem; }
.prose { margin: 0; padding-left: 1.2em; max-width: 70ch; }
.prose li { margin: 0 0 8px; }
.prose li::marker { color: var(--muted); }
.alert { border: 1px solid var(--alarm-line); background: var(--alarm-bg); color: var(--ink);
  border-radius: 12px; padding: 14px 16px; margin: 20px 0 0; }
.alert strong { color: var(--alarm); }
.ask { border: 1px solid var(--flight-line); background: var(--flight-bg);
  border-radius: 12px; padding: 4px 16px 10px; margin: 24px 0 0; }
.ask h2 { margin: 12px 0 10px; color: var(--flight); }
.approve { border: 1px solid var(--rule); border-left: 4px solid var(--accent);
  background: var(--surface); border-radius: 12px; padding: 4px 16px 14px; margin: 24px 0 0; }
.approve h2 { margin: 12px 0 10px; }
.approve .after { margin: 12px 0 0; max-width: 70ch; }
main section > p { margin: 0 0 10px; max-width: 70ch; }
details.detail { margin: 40px 0 0; border-top: 1px solid var(--rule); padding-top: 6px; }
details.detail > summary { cursor: pointer; font-weight: 650; padding: 12px 0; }
ol.steps h3 .chip { margin-left: 8px; vertical-align: 1px; }
ol.steps { list-style: none; margin: 0; padding: 0; }
ol.steps > li { position: relative; display: grid; grid-template-columns: 28px minmax(0, 1fr);
  gap: 0 14px; padding: 0 0 22px; }
ol.steps > li::before { content: ""; position: absolute; left: 13px; top: 28px; bottom: 0;
  width: 2px; background: var(--line); }
ol.steps > li:last-child::before { display: none; }
ol.steps > li:last-child { padding-bottom: 0; }
ol.steps h3 { padding-top: 3px; }
ol.steps p { margin: 4px 0 0; color: var(--ink); max-width: 70ch; }
ol.steps .files { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; }
table.changes td.path { font: 500 0.8125rem/1.45 var(--font-code); overflow-wrap: anywhere;
  width: 42%; }
table.changes td.why { color: var(--muted); }
.dock { position: fixed; z-index: 30; display: flex; align-items: center; gap: 8px;
  right: calc(14px + env(safe-area-inset-right, 0px));
  bottom: calc(14px + env(safe-area-inset-bottom, 0px)); }
.dock .ago { background: var(--surface); border: 1px solid var(--rule); border-radius: 999px;
  color: var(--muted); font-size: 0.8125rem; padding: 7px 12px; white-space: nowrap;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.12); }
.dock .ago:empty { display: none; }
.dock button { display: inline-flex; align-items: center; gap: 8px; min-width: 44px;
  min-height: 44px; padding: 0 18px 0 14px; border-radius: 999px; cursor: pointer;
  background: var(--shell); color: var(--shell-ink); border: 1px solid var(--shell);
  font: 600 0.875rem/1 var(--font-ui); box-shadow: 0 4px 14px rgba(0, 0, 0, 0.22); }
.dock button svg { width: 18px; height: 18px; color: var(--mint); }
.dock button:focus-visible { outline: 2px solid var(--focus); outline-offset: 3px; }
.dock button[aria-busy="true"] { color: var(--shell-muted); }
@media (prefers-reduced-motion: no-preference) {
  .dock button { transition: transform 0.15s cubic-bezier(0.2, 0.8, 0.2, 1); }
  .dock button:active { transform: scale(0.96); }
  .dock button[aria-busy="true"] svg { animation: turn 0.9s linear infinite; }
  @keyframes turn { to { transform: rotate(360deg); } }
}
@media (max-width: 720px) {
  .head { padding-top: 22px; }
  h1 { font-size: 1.375rem; }
  .wrap { overflow-x: visible; }
  table, tbody, tr, td { display: block; width: 100%; }
  thead { position: absolute; width: 1px; height: 1px; overflow: hidden;
    clip: rect(0 0 0 0); }
  tbody tr { position: relative; padding: 2px 0 20px 44px; }
  td { border: 0; padding: 2px 0 4px; overflow-wrap: anywhere; }
  td::before { content: attr(data-label); display: block; font-size: 0.75rem;
    font-weight: 600; color: var(--muted); margin: 6px 0 1px; }
  td.n { position: absolute; left: 0; top: 0; bottom: 0; width: 28px; padding: 0; }
  td.n::before { content: none; }
  .spine td.n::before { content: ""; top: 0; bottom: 0; }
  .spine tr:first-child td.n::before, .spine tr.stagerow + tr td.n::before { top: 24px; }
  .spine tr:last-child td.n::before { display: none; }
  td[data-label="State"] { padding-top: 2px; }
  td[data-label="State"]::before, td.ob::before { content: none; }
  td.ob { font-size: 1rem; padding-top: 6px; }
  td.nil { display: none; }
  tr.stagerow { padding: 18px 0 10px; }
  tr.stagerow td { padding: 0; }
  tr.stagerow td::before { content: none; }
  table.changes tr { padding: 10px 0; border-bottom: 1px solid var(--rule); }
  table.changes td.path { width: 100%; }
  table.changes td::before { content: none; }
  table.pairs tr { padding: 10px 0; border-bottom: 1px solid var(--rule); }
}
@media print { .dock { display: none; } }
"""

REFRESH_GLYPH = ('<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor"'
                 ' stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">'
                 '<path d="M20 12a8 8 0 1 1-2.34-5.66"/><path d="M20 4v5h-5"/></svg>')

SCRIPT = """
(function () {
  var main = document.querySelector("main");
  var button = document.getElementById("refresh");
  var ago = document.getElementById("ago");
  if (!main || !button || !ago) { return; }

  function since(at) {
    if (!isFinite(at)) { return ""; }
    var seconds = Math.max(0, Date.now() / 1000 - at);
    if (seconds < 50) { return "just now"; }
    var minutes = Math.round(seconds / 60);
    if (minutes < 60) { return minutes + "m ago"; }
    var hours = Math.round(minutes / 60);
    if (hours < 36) { return hours + "h ago"; }
    return Math.round(hours / 24) + "d ago";
  }

  function local(stamp) {
    var when = new Date(stamp);
    if (isNaN(when.getTime())) { return ""; }
    return when.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  }

  function paint() {
    var stamp = document.getElementById("stamp");
    ago.textContent = since(stamp ? parseFloat(stamp.getAttribute("data-at")) : NaN);
    document.querySelectorAll("[data-age]").forEach(function (node) {
      node.textContent = since(parseFloat(node.getAttribute("data-age")));
    });
    document.querySelectorAll("time[data-local]").forEach(function (node) {
      var text = local(node.getAttribute("datetime"));
      if (text) { node.textContent = text; }
    });
  }

  function swap(text) {
    var parsed = new DOMParser().parseFromString(text, "text/html");
    var fresh = parsed.querySelector("main");
    if (!fresh) { throw new Error("the reply carried no page"); }
    var opened = Array.prototype.map.call(main.querySelectorAll("details"), function (node) {
      return node.open;
    });
    main.innerHTML = fresh.innerHTML;
    main.querySelectorAll("details").forEach(function (node, index) {
      if (opened[index]) { node.open = true; }
    });
    parsed.querySelectorAll('script[type="application/json"][id]').forEach(function (block) {
      var here = document.getElementById(block.id);
      if (here) { here.textContent = block.textContent; }
    });
    if (parsed.title) { document.title = parsed.title; }
  }

  var busy = false;
  function refresh(manual) {
    if (busy) { return; }
    busy = true;
    button.setAttribute("aria-busy", "true");
    if (manual) { ago.textContent = "checking"; }
    fetch(location.href, { cache: "no-store", credentials: "same-origin" })
      .then(function (reply) {
        if (!reply.ok) { throw new Error("the store answered " + reply.status); }
        return reply.text();
      })
      .then(function (text) {
        swap(text);
        busy = false;
        button.removeAttribute("aria-busy");
        paint();
      })
      .catch(function () {
        busy = false;
        button.removeAttribute("aria-busy");
        if (manual) { location.reload(); return; }
        ago.textContent = "unreachable";
      });
  }

  button.addEventListener("click", function () { refresh(true); });
  paint();
  setInterval(paint, 20000);
  setInterval(function () { refresh(false); }, 60000);
})();
"""


def escape(text):
    return html.escape(str(text if text is not None else ""), quote=True)


def chip(tone, label):
    return '<span class="chip t-%s">%s</span>' % (tone, escape(label))


def node(text):
    return '<span class="node">%s</span>' % escape(text)


def shell_css():
    return tokens() + SHELL_CSS


def stylesheet():
    return shell_css() + CSS


def bar(kind):
    return ('<div class="bar"><div class="bar-in"><img src="%s" alt="" width="24" '
            'height="24"><span>%s</span></div></div>' % (ICONS[kind],
                                                         escape(KIND_LABEL[kind])))


def json_block(ident, text):
    return '<script type="application/json" id="%s">\n%s\n</script>' % (ident, text)


def page(kind, title, body, blocks=()):
    icon = ICONS[kind]
    return "\n".join([
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1, '
        'viewport-fit=cover">',
        '<meta name="theme-color" content="%s">' % SHELL,
        '<link rel="icon" type="image/svg+xml" href="%s">' % icon,
        "<title>%s</title>" % escape(title),
        "<style>",
        stylesheet(),
        "</style>",
        "</head>",
        "<body>",
        bar(kind),
        "<main>",
        body,
        "</main>",
        '<div class="dock">',
        '  <span class="ago" id="ago" aria-live="polite"></span>',
        '  <button type="button" id="refresh">%sRefresh</button>' % REFRESH_GLYPH,
        "</div>",
    ] + [json_block(ident, text) for ident, text in blocks] + [
        "<script>%s</script>" % SCRIPT,
        "</body>",
        "</html>",
        "",
    ])
