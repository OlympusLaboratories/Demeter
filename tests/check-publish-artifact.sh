#!/usr/bin/env bash
set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
discover_profiles() {
  python3 "$REPO/tests/profile_discovery.py" discover scripts
}

discover_shells() {
  python3 "$REPO/tests/rc_discovery.py" shells
}

PROFILES=()
while IFS= read -r line; do
  PROFILES+=("$line")
done < <(discover_profiles)

SHELLS=()
while IFS= read -r line; do
  SHELLS+=("$line")
done < <(discover_shells)

if [[ "${1:-}" == "rules" ]]; then
  cat <<'RULES'
publish-artifact.sh, checked over every profile copy:

  --help                                      exits 0
  artifact_store=claude                       exits 3 (capability absent)
  artifact_store=auto, mnemosyne_host empty   exits 3 (capability absent)
  ARTIFACT_STORE=claude over auto             exits 3: the page is in the other store
  ARTIFACT_STORE=auto over claude             publishes: the page is in this store
  publish-artifact on PATH                    runs it locally, forwards every argument
  a missing source file                       exits 1, never 3
  no arguments                                exits 1
  no publish-artifact on PATH                 scp the file, then run it over ssh
  mnemosyne_user set                          the remote command is sudo -n -u <user>
  mnemosyne_user empty                        no sudo in the remote command
  an argument containing spaces               arrives at the remote argv intact
  after publishing                            the remote temp file is removed
  --purpose plan, plan_folder set             --folder <value> reaches the remote argv
  --purpose plan, plan_folder empty           no --folder at all
  --purpose diagram                           uses diagram_folder, not plan_folder
  --purpose tasks                             uses tasks_folder, not plan_folder
  --purpose tasks, tasks_folder empty         no --folder, --public still sent
  --purpose queue                             uses queue_folder, not plan_folder
  --purpose queue, queue_folder empty         no --folder, --public still sent
  --purpose nonsense                          exits 1
  --purpose under zsh and under bash          identical remote argv. a shell that is not on
                                              PATH is a failure naming the shell, never a
                                              skip, and the shells it did run under go in
                                              the ok line
  --purpose on the local path                 --folder reaches the local argv too
  --purpose anything                          --public reaches the argv as well
  --purpose plan, plan_folder empty           --public still reaches the argv
  no --purpose                                no --public anywhere
  --purpose plan, publish succeeded           notify.py --gate-pending <url> is called,
                                              with the publisher's LAST line and only when
                                              that whole line is a url - never a url
                                              grepped out of surrounding chatter
  --purpose plan on the local path            the same, with the local url
  --purpose plan --update HASH                the gate is recorded again, so a revised
                                              plan earns its own question
  --purpose diagram                           no gate call
  --purpose tasks                             no gate call
  --purpose queue                             no gate call
  no --purpose                                no gate call
  --purpose plan, publish failed              no gate call
  --purpose plan, no notify.py present        still exits 0
  every call site in this file                stubs NOTIFY_HOOK, so none reaches the
                                              real hook and no session state is written

  --purpose, page declares no icon            that kind's glyph is injected into a COPY,
                                              the copy is what reaches the publisher, and
                                              the caller's own file is left byte-identical
  --purpose, page declares an icon            no copy at all, and the page's own icon
                                              survives - the injection never overrides one
  --purpose plan / diagram / tasks / queue    four different glyphs
  --purpose, page has a doctype               the icon goes after <head>, never above the
                                              doctype, which would mean quirks mode
  --purpose, page is a bare fragment          the icon still lands, at the top
  no --purpose                                no copy and no icon, which is what keeps the
                                              verbatim argument-forwarding check honest

exit 3 is the "no self-hosted store here" answer and must never be confused with a
failure: the callers fall through to the Artifact tool on 3, and report on anything else.

The gate call is what stops a published plan stranding the run. A plan is published so it
can be approved, so the hook records the url and notifies even on an unarmed session when
the turn ends without the approval question being asked. Marking must never be able to fail
a publish, and must never fire for a page nobody is waiting on.

That last clause is why the tasks purpose is pinned to no gate call. A run checklist is
published before the run's first step and rewritten at every boundary afterwards, so a
gate marker set by it would refuse the first turn end of every single run, and then one
more per update. The queue purpose is pinned to no gate call for a stronger version of the
same reason: that page is rewritten by a watcher on a 60-second timer, with no turn in
between, so a marker set there would be stale before the run could clear it.

That is also why this file runs against a scratch HOME with a tripwire where mark_gate
looks for the real hook. A call site that forgets to stub NOTIFY_HOOK marks the gate on the
developer's own session, and the next turn end then claims a plan is waiting for approval —
so the omission has to fail the suite rather than be made harmless.

The shell roster comes from `rc_discovery.py shells` rather than from a copy written down here.
The shells are resolved once, before the profile loop, and one missing from PATH is a failure
rather than a skip. That arm pins the remote argv identical under both shells, and it is
not incidental: the `${FOLDER:+--folder "$FOLDER"}` form this seam replaced yields two arguments
under bash and one under zsh, which shipped --folder as a single fused argument and made every
publish fail on the shell these commands actually run in. The script resolves the folder itself
now, with `set -- "$@" --folder "$FOLDER"`, and the zsh arm is what holds it to that, so a silent
skip removes the half of this assertion that found the bug it was written for while still exiting
0 under a RULES line claiming both shells. The shells it did run
under go in the ok line, so the claim is checkable from the output rather than from the source --
on a green run that necessarily names both, any absence being a failure before the ok line is
reached, which is the point: it is the record, not a varying report. Resolving once rather than
per profile is what keeps a missing shell one failure instead of one per discovered profile.

Neither shell present then stops before the loop rather than expanding an empty array, which
bash 3.2 -- still /bin/bash on macOS -- turns into an `unbound variable` abort under `set -u`.
That is an exit for the wrong reason stacked on top of the two failures already named, and the
reason this guard is not the redundant restatement of them that it looks like.

An EMPTY LIST FROM THE HELPER is a different failure and carries its own message, because the one
above would be false for it. It means the roster is unreachable -- rc_discovery.py missing, renamed
or raising on import -- so this checker cannot say which shells it owes an assertion under, rather
than knowing and being unable to reach them. Reporting both through one message would name a cause
that is not the cause. Same precedent as the zero-profiles check, for the same reason.

Its cause is stated that narrowly because the obvious one is the wrong one, measured rather than
assumed. A python3 that cannot run empties BOTH lists, and the zero-profiles guard above fires
first, so this guard never sees that case at all. And a helper printing something OTHER than the
roster -- one comma-joined line, or the usage text a bare invocation prints -- is not an empty list:
it fills the array with names no shell answers to, and reports as those names not being on PATH.
That case is left to check-rc-discovery.py, which pins this subcommand's output and names the real
cause in the same suite run. Validating shell names here would be this file deciding what a shell
is called, which is the roster it just stopped keeping.

The profile list is derived, not written down: every real directory under profiles/ that
ships its own .claude/scripts, which is where the script under test lives. A hardcoded
roster keeps passing when a fourth profile arrives and silently stops covering it. Zero
discovered profiles is an error, and the discovered count and names go in the ok line.

This checker is shell and cannot import the Python helpers, so it SHELLS OUT to them —
`profile_discovery.py discover scripts` for the profiles and `rc_discovery.py shells` for the
shell roster — rather than carrying its own copy of either. It did carry a profile copy, and it
drifted the first time a link guard was added to the helper and not here: the two then disagreed
about which profiles were real, which is the whole defect discovery was meant to remove,
reintroduced one layer down. Two copies held together by a comment is one copy and a comment, so
there is one copy. A python3 that cannot run leaves either list empty, which the zero-profiles and
zero-shells checks below turn into loud failures.

The shell roster took that route second, and the route was already here when it did. It was
written down in this file as well as in rc_discovery.py, with the same missing-shell-is-not-a-skip
rule down to a shared closing clause, and nothing compared the two -- so adding a shell, dropping
one, or changing how an absent one is reported moved in both places with the suite green either
way. Only the LIST is shared: every failure message here is this checker's own, because what a
missing shell costs is the fused --folder argument this arm exists to catch, which is a fact about
this file rather than about the roster.
RULES
  exit 0
fi

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

export HOME="$WORK/home"
UNSTUBBED_GATE_CALLS="$WORK/unstubbed-gate-calls.txt"
export UNSTUBBED_GATE_CALLS
mkdir -p "$HOME/.claude/hooks"
cat >"$HOME/.claude/hooks/notify.py" <<'TRIPWIRE_HOOK'
import os
import sys

with open(os.environ["UNSTUBBED_GATE_CALLS"], "a", encoding="utf-8") as handle:
    handle.write(" ".join(sys.argv[1:]) + "\n")
TRIPWIRE_HOOK

fake_env() {
  local dir="$1" store="$2" host="$3"
  mkdir -p "$dir"
  cat >"$dir/skill-env.sh" <<ENVSCRIPT
#!/usr/bin/env bash
[[ "\$1" == "get" ]] || exit 1
case "\$2" in
  artifact_store) echo '$store' ;;
  mnemosyne_host) echo '$host' ;;
  mnemosyne_user) echo 'someuser' ;;
  *) echo '' ;;
esac
ENVSCRIPT
  chmod +x "$dir/skill-env.sh"
}

failures=0
checked=0

if [ "${#PROFILES[@]}" -eq 0 ]; then
  printf '  fail — no profile under profiles/ ships its own .claude/scripts, so every check would pass vacuously\n' >&2
  exit 1
fi

if [ "${#SHELLS[@]}" -eq 0 ]; then
  printf '  fail — rc_discovery.py shells printed no shell list, so this checker cannot say\n' >&2
  printf '         which shells it owes an assertion under. that is not the same as neither\n' >&2
  printf '         being on PATH, reported below: the roster itself is unreachable - the\n' >&2
  printf '         helper missing, renamed, or raising on import\n' >&2
  exit 1
fi

SHELLS_PRESENT=()
for shell in "${SHELLS[@]}"; do
  if command -v "$shell" >/dev/null 2>&1; then
    SHELLS_PRESENT+=("$shell")
  else
    printf '  fail — %s is not on PATH, so the --purpose argv assertion never ran under it.\n' "$shell"
    printf '         that arm pins the remote argv identical under both shells, the defect\n'
    printf '         being a --folder fused into one argument under zsh, so a shell this\n'
    printf '         checker cannot reach is coverage it cannot claim - and a skip that\n'
    printf '         still exits 0 reads as a pass\n'
    failures=$((failures + 1))
  fi
done

if [ "${#SHELLS_PRESENT[@]}" -eq 0 ]; then
  printf '  fail — neither shell is on PATH, so the --purpose argv assertion cannot run at all\n' >&2
  exit 1
fi

check() {
  local label="$1" want="$2" got="$3"
  checked=$((checked + 1))
  if [[ "$want" != "$got" ]]; then
    printf '  fail — %s\n      want exit %s, got %s\n' "$label" "$want" "$got"
    failures=$((failures + 1))
  fi
}

for profile in "${PROFILES[@]}"; do
  script="$REPO/profiles/$profile/.claude/scripts/publish-artifact.sh"
  if [[ ! -x "$script" ]]; then
    printf '  fail — %s has no executable publish-artifact.sh\n' "$profile"
    failures=$((failures + 1))
    continue
  fi

  page="$WORK/page.html"
  echo '<title>t</title>' >"$page"

  "$script" --help >/dev/null 2>&1
  check "$profile: --help" 0 $?

  fake_env "$WORK/claude" claude ""
  SKILL_ENV="$WORK/claude/skill-env.sh" "$script" "$page" >/dev/null 2>&1
  check "$profile: artifact_store=claude" 3 $?

  fake_env "$WORK/nohost" auto ""
  SKILL_ENV="$WORK/nohost/skill-env.sh" "$script" "$page" >/dev/null 2>&1
  check "$profile: no mnemosyne_host" 3 $?

  fake_env "$WORK/reachable" auto somehost
  SKILL_ENV="$WORK/reachable/skill-env.sh" "$script" "$WORK/absent.html" >/dev/null 2>&1
  check "$profile: missing source file" 1 $?

  "$script" >/dev/null 2>&1
  check "$profile: no arguments" 1 $?

  mkdir -p "$WORK/bin"
  cat >"$WORK/bin/publish-artifact" <<'LOCAL'
#!/usr/bin/env bash
printf '%s\n' "$@" >"$LOCAL_ARGS"
exit 0
LOCAL
  chmod +x "$WORK/bin/publish-artifact"
  LOCAL_ARGS="$WORK/args.txt" PATH="$WORK/bin:$PATH" \
    SKILL_ENV="$WORK/reachable/skill-env.sh" "$script" "$page" --folder 'A/B' --expires 7d >/dev/null 2>&1
  check "$profile: local publish-artifact is used" 0 $?
  LOCAL_ARGS="$WORK/other.txt" PATH="$WORK/bin:$PATH" ARTIFACT_STORE=auto \
    SKILL_ENV="$WORK/claude/skill-env.sh" "$script" "$page" >/dev/null 2>&1
  check "$profile: ARTIFACT_STORE=auto over artifact_store=claude" 0 $?
  LOCAL_ARGS="$WORK/other.txt" PATH="$WORK/bin:$PATH" ARTIFACT_STORE=claude \
    SKILL_ENV="$WORK/reachable/skill-env.sh" "$script" "$page" >/dev/null 2>&1
  check "$profile: ARTIFACT_STORE=claude over artifact_store=auto" 3 $?
  if [[ "$(tr '\n' ' ' <"$WORK/args.txt" 2>/dev/null)" != "$page --folder A/B --expires 7d " ]]; then
    printf '  fail — %s: arguments not forwarded verbatim\n      got: %s\n' \
      "$profile" "$(tr '\n' ' ' <"$WORK/args.txt" 2>/dev/null)"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
  rm -f "$WORK/args.txt"

  mkdir -p "$WORK/fake"
  cat >"$WORK/fake/scp" <<'FAKESCP'
#!/usr/bin/env bash
target=""
for a in "$@"; do target="$a"; done
printf '%s\n' "$target" >>"$SCP_LOG"
printf '%s\n' "$@" | tail -2 | head -1 >"$SCP_SOURCE"
exit 0
FAKESCP
  cat >"$WORK/fake/ssh" <<'FAKESSH'
#!/usr/bin/env bash
command=""
for a in "$@"; do command="$a"; done
printf '%s\n' "$command" >>"$SSH_LOG"
case "$command" in
  rm\ -f*) exit 0 ;;
esac
remote=${command#sudo -n -u * }
if [[ "$command" == "$remote" ]]; then remote="$command"; fi
PATH="$FAKE_REMOTE_BIN:$PATH" bash -c "$remote"
FAKESSH
  chmod +x "$WORK/fake/scp" "$WORK/fake/ssh"

  mkdir -p "$WORK/remotebin"
  cat >"$WORK/remotebin/publish-artifact" <<'REMOTE'
#!/usr/bin/env bash
printf '%s\n' "$@" >"$REMOTE_ARGS"
echo "https://example.invalid/abc"
REMOTE
  chmod +x "$WORK/remotebin/publish-artifact"

  rm -f "$WORK/ssh.log" "$WORK/scp.log" "$WORK/remote-args.txt"
  out=$(
    SCP_LOG="$WORK/scp.log" SCP_SOURCE="$WORK/scp-source.txt" \
    SSH_LOG="$WORK/ssh.log" REMOTE_ARGS="$WORK/remote-args.txt" \
    FAKE_REMOTE_BIN="$WORK/remotebin" \
    PATH="$WORK/fake:/usr/bin:/bin" \
    SKILL_ENV="$WORK/reachable/skill-env.sh" \
    "$script" "$page" --folder 'A/B' --title 'My Plan' --description "it's fine" 2>/dev/null
  )
  check "$profile: remote publish exits 0" 0 $?

  if [[ "$out" != "https://example.invalid/abc" ]]; then
    printf '  fail — %s: remote URL not printed (got %s)\n' "$profile" "${out:-<empty>}"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  if ! grep -q 'sudo -n -u someuser publish-artifact' "$WORK/ssh.log"; then
    printf '  fail — %s: remote command is not run as mnemosyne_user\n      %s\n' \
      "$profile" "$(head -1 "$WORK/ssh.log" 2>/dev/null)"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  want_argv="--folder
A/B
--title
My Plan
--description
it's fine"
  got_argv=$(tail -n +2 "$WORK/remote-args.txt" 2>/dev/null)
  if [[ "$got_argv" != "$want_argv" ]]; then
    printf '  fail — %s: remote argv mangled\n      want: %s\n      got:  %s\n' \
      "$profile" "$(printf '%s' "$want_argv" | tr '\n' '|')" "$(printf '%s' "$got_argv" | tr '\n' '|')"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  if ! head -1 "$WORK/remote-args.txt" 2>/dev/null | grep -q '^/tmp/demeter-'; then
    printf '  fail — %s: remote path is not the copied temp file\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  if ! grep -q '^rm -f ' "$WORK/ssh.log"; then
    printf '  fail — %s: remote temp file is never removed\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  purpose_env() {
    local dir="$1" plan="$2" diagram="$3" tasks="$4" queue="${5:-}"
    mkdir -p "$dir"
    cat >"$dir/skill-env.sh" <<ENVSCRIPT
#!/usr/bin/env bash
[[ "\$1" == "get" ]] || exit 1
case "\$2" in
  artifact_store) echo 'auto' ;;
  mnemosyne_host) echo 'somehost' ;;
  mnemosyne_user) echo 'someuser' ;;
  plan_folder) echo '$plan' ;;
  diagram_folder) echo '$diagram' ;;
  tasks_folder) echo '$tasks' ;;
  queue_folder) echo '$queue' ;;
  *) echo '' ;;
esac
ENVSCRIPT
    chmod +x "$dir/skill-env.sh"
  }

  run_remote() {
    local env_file="$1"
    shift
    rm -f "$WORK/remote-args.txt"
    SCP_LOG="$WORK/scp.log" SCP_SOURCE="$WORK/scp-source.txt" \
    SSH_LOG="$WORK/ssh.log" REMOTE_ARGS="$WORK/remote-args.txt" \
    FAKE_REMOTE_BIN="${REMOTE_BIN:-$WORK/remotebin}" \
    GATE_CALLS="$WORK/gate-calls.txt" NOTIFY_HOOK="$WORK/fake-notify.py" \
    PATH="$WORK/fake:/usr/bin:/bin" \
    SKILL_ENV="$env_file" \
    "$script" "$@" >/dev/null 2>&1
  }

  cat >"$WORK/fake-notify.py" <<'NOTIFY'
import os
import sys
with open(os.environ["GATE_CALLS"], "a", encoding="utf-8") as handle:
    handle.write(" ".join(sys.argv[1:]) + "\n")
NOTIFY

  mkdir -p "$WORK/binurl"
  cat >"$WORK/binurl/publish-artifact" <<'LOCALURL'
#!/usr/bin/env bash
printf '%s\n' "$@" >"$LOCAL_ARGS"
echo "https://example.invalid/local"
LOCALURL
  chmod +x "$WORK/binurl/publish-artifact"

  mkdir -p "$WORK/binchatty"
  cat >"$WORK/binchatty/publish-artifact" <<'CHATTY'
#!/usr/bin/env bash
printf '%s\n' "$@" >"$LOCAL_ARGS"
echo "uploading page.html"
echo "see https://artifacts.example.dev/sneaky for the index"
CHATTY
  chmod +x "$WORK/binchatty/publish-artifact"

  mkdir -p "$WORK/binnoisy"
  cat >"$WORK/binnoisy/publish-artifact" <<'NOISY'
#!/usr/bin/env bash
printf '%s\n' "$@" >"$LOCAL_ARGS"
echo "uploading page.html"
echo "stored 4.1 KiB"
echo "  https://artifacts.example.dev/real  "
NOISY
  chmod +x "$WORK/binnoisy/publish-artifact"

  mkdir -p "$WORK/remotefail"
  cat >"$WORK/remotefail/publish-artifact" <<'REMOTEFAIL'
#!/usr/bin/env bash
echo "the store refused it" >&2
exit 1
REMOTEFAIL
  chmod +x "$WORK/remotefail/publish-artifact"

  gate_calls() {
    cat "$WORK/gate-calls.txt" 2>/dev/null | tr '\n' '|'
  }

  no_gate_call() {
    local label="$1"
    checked=$((checked + 1))
    if [[ -s "$WORK/gate-calls.txt" ]]; then
      printf '  fail — %s: %s\n      got: %s\n' "$profile" "$label" "$(gate_calls)"
      failures=$((failures + 1))
    fi
  }


  purpose_env "$WORK/purpose" 'P/Plans' 'P/Diagrams' 'P/Tasks' 'P/Queues'
  purpose_env "$WORK/nofolders" '' '' '' ''

  rm -f "$WORK/args.txt"
  LOCAL_ARGS="$WORK/args.txt" PATH="$WORK/bin:$PATH" \
    SKILL_ENV="$WORK/purpose/skill-env.sh" "$script" "$page" --purpose plan >/dev/null 2>&1
  check "$profile: --purpose plan on the local path" 0 $?
  if ! grep -qx -- '--folder' "$WORK/args.txt" 2>/dev/null \
    || ! grep -qx 'P/Plans' "$WORK/args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose plan did not reach the local argv\n      got: %s\n' \
      "$profile" "$(tr '\n' '|' <"$WORK/args.txt" 2>/dev/null)"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
  if ! grep -qx -- '--public' "$WORK/args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose plan did not send --public to the local argv\n      got: %s\n' \
      "$profile" "$(tr '\n' '|' <"$WORK/args.txt" 2>/dev/null)"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
  rm -f "$WORK/args.txt"

  run_remote "$WORK/purpose/skill-env.sh" "$page" --purpose plan --expires 7d
  check "$profile: --purpose plan publishes" 0 $?
  if ! grep -qx -- '--folder' "$WORK/remote-args.txt" 2>/dev/null \
    || ! grep -qx 'P/Plans' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose plan did not send --folder P/Plans\n      got: %s\n' \
      "$profile" "$(tr '\n' '|' <"$WORK/remote-args.txt" 2>/dev/null)"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
  if ! grep -qx -- '--public' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose plan did not send --public\n      got: %s\n' \
      "$profile" "$(tr '\n' '|' <"$WORK/remote-args.txt" 2>/dev/null)"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  run_remote "$WORK/purpose/skill-env.sh" "$page" --purpose diagram
  if ! grep -qx 'P/Diagrams' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose diagram did not use diagram_folder\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  run_remote "$WORK/purpose/skill-env.sh" "$page" --purpose tasks
  check "$profile: --purpose tasks publishes" 0 $?
  if ! grep -qx 'P/Tasks' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose tasks did not use tasks_folder\n      got: %s\n' \
      "$profile" "$(tr '\n' '|' <"$WORK/remote-args.txt" 2>/dev/null)"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
  if grep -qx 'P/Plans' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose tasks sent plan_folder\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
  if ! grep -qx -- '--public' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose tasks did not send --public\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  run_remote "$WORK/purpose/skill-env.sh" "$page" --purpose queue
  check "$profile: --purpose queue publishes" 0 $?
  if ! grep -qx 'P/Queues' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose queue did not use queue_folder\n      got: %s\n' \
      "$profile" "$(tr '\n' '|' <"$WORK/remote-args.txt" 2>/dev/null)"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
  if grep -qx 'P/Plans' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose queue sent plan_folder\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
  if ! grep -qx -- '--public' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose queue did not send --public\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  run_remote "$WORK/nofolders/skill-env.sh" "$page" --purpose queue
  if grep -qx -- '--folder' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: an empty queue_folder still sent --folder\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
  if ! grep -qx -- '--public' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: an empty queue_folder suppressed --public\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  run_remote "$WORK/nofolders/skill-env.sh" "$page" --purpose tasks
  if grep -qx -- '--folder' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: an empty tasks_folder still sent --folder\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
  if ! grep -qx -- '--public' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: an empty tasks_folder suppressed --public\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  run_remote "$WORK/nofolders/skill-env.sh" "$page" --purpose plan
  if grep -qx -- '--folder' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: an empty plan_folder still sent --folder\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
  if ! grep -qx -- '--public' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: an empty plan_folder suppressed --public\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  run_remote "$WORK/purpose/skill-env.sh" "$page" --expires 7d
  if grep -qx -- '--public' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: a publish with no --purpose sent --public\n      got: %s\n' \
      "$profile" "$(tr '\n' '|' <"$WORK/remote-args.txt" 2>/dev/null)"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))

  rm -f "$WORK/gate-calls.txt"
  run_remote "$WORK/purpose/skill-env.sh" "$page" --purpose plan
  checked=$((checked + 1))
  if [[ "$(gate_calls)" != "--gate-pending https://example.invalid/abc|" ]]; then
    printf '  fail — %s: --purpose plan did not record the gate\n      got: %s\n' \
      "$profile" "$(gate_calls)"
    failures=$((failures + 1))
  fi

  rm -f "$WORK/gate-calls.txt"
  run_remote "$WORK/purpose/skill-env.sh" "$page" --purpose plan --update abc
  checked=$((checked + 1))
  if [[ "$(gate_calls)" != "--gate-pending https://example.invalid/abc|" ]] \
    || ! grep -qx -- '--update' "$WORK/remote-args.txt" 2>/dev/null; then
    printf '  fail — %s: --purpose plan --update did not re-record the gate\n      got: %s\n' \
      "$profile" "$(gate_calls)"
    failures=$((failures + 1))
  fi

  rm -f "$WORK/gate-calls.txt"
  run_remote "$WORK/purpose/skill-env.sh" "$page" --purpose diagram
  no_gate_call "--purpose diagram recorded a gate"

  rm -f "$WORK/gate-calls.txt"
  run_remote "$WORK/purpose/skill-env.sh" "$page" --purpose tasks
  no_gate_call "--purpose tasks recorded a gate"

  run_remote "$WORK/purpose/skill-env.sh" "$page" --purpose queue
  no_gate_call "--purpose queue recorded a gate"

  rm -f "$WORK/gate-calls.txt"
  run_remote "$WORK/purpose/skill-env.sh" "$page" --expires 7d
  no_gate_call "a publish with no --purpose recorded a gate"

  rm -f "$WORK/gate-calls.txt"
  REMOTE_BIN="$WORK/remotefail" run_remote "$WORK/purpose/skill-env.sh" "$page" --purpose plan
  no_gate_call "a failed publish recorded a gate"

  rm -f "$WORK/gate-calls.txt" "$WORK/args.txt"
  LOCAL_ARGS="$WORK/args.txt" PATH="$WORK/binurl:$PATH" \
    GATE_CALLS="$WORK/gate-calls.txt" NOTIFY_HOOK="$WORK/fake-notify.py" \
    SKILL_ENV="$WORK/purpose/skill-env.sh" "$script" "$page" --purpose plan >/dev/null 2>&1
  check "$profile: --purpose plan on the local path still exits 0" 0 $?
  checked=$((checked + 1))
  if [[ "$(gate_calls)" != "--gate-pending https://example.invalid/local|" ]]; then
    printf '  fail — %s: the local path did not record the gate\n      got: %s\n' \
      "$profile" "$(gate_calls)"
    failures=$((failures + 1))
  fi

  rm -f "$WORK/gate-calls.txt" "$WORK/args.txt"
  LOCAL_ARGS="$WORK/args.txt" PATH="$WORK/binchatty:$PATH" \
    GATE_CALLS="$WORK/gate-calls.txt" NOTIFY_HOOK="$WORK/fake-notify.py" \
    SKILL_ENV="$WORK/purpose/skill-env.sh" "$script" "$page" --purpose plan >/dev/null 2>&1
  no_gate_call "a url buried in the publisher's last line was recorded as the page"

  rm -f "$WORK/gate-calls.txt" "$WORK/args.txt"
  LOCAL_ARGS="$WORK/args.txt" PATH="$WORK/binnoisy:$PATH" \
    GATE_CALLS="$WORK/gate-calls.txt" NOTIFY_HOOK="$WORK/fake-notify.py" \
    SKILL_ENV="$WORK/purpose/skill-env.sh" "$script" "$page" --purpose plan >/dev/null 2>&1
  checked=$((checked + 1))
  if [[ "$(gate_calls)" != "--gate-pending https://artifacts.example.dev/real|" ]]; then
    printf '  fail — %s: a url printed last among progress lines was not recorded\n      got: %s\n' \
      "$profile" "$(gate_calls)"
    failures=$((failures + 1))
  fi

  rm -f "$WORK/gate-calls.txt"
  GATE_CALLS="$WORK/gate-calls.txt" NOTIFY_HOOK="$WORK/absent-notify.py" \
    PATH="$WORK/binurl:$PATH" LOCAL_ARGS="$WORK/args.txt" \
    SKILL_ENV="$WORK/purpose/skill-env.sh" "$script" "$page" --purpose plan >/dev/null 2>&1
  check "$profile: a missing notify.py never fails the publish" 0 $?
  rm -f "$WORK/gate-calls.txt"

  run_remote "$WORK/purpose/skill-env.sh" "$page" --purpose nonsense
  check "$profile: --purpose nonsense" 1 $?

  mkdir -p "$WORK/binicon"
  cat >"$WORK/binicon/publish-artifact" <<'ICONPUB'
#!/usr/bin/env bash
printf '%s\n' "$1" >"$ICON_PATH"
cp "$1" "$ICON_COPY"
echo "https://example.invalid/icon"
ICONPUB
  chmod +x "$WORK/binicon/publish-artifact"

  publish_icon() {
    ICON_PATH="$WORK/icon-path.txt" ICON_COPY="$WORK/icon-copy.html" \
    GATE_CALLS="$WORK/gate-calls.txt" NOTIFY_HOOK="$WORK/fake-notify.py" \
    PATH="$WORK/binicon:$PATH" SKILL_ENV="$WORK/purpose/skill-env.sh" \
      "$script" "$@" >/dev/null 2>&1
  }

  want_icon() {
    local label="$1" pattern="$2"
    checked=$((checked + 1))
    if ! grep -q "$pattern" "$WORK/icon-copy.html" 2>/dev/null; then
      printf '  fail — %s: %s\n' "$profile" "$label"
      failures=$((failures + 1))
    fi
  }

  printf '%s\n' '<!doctype html>' '<html lang="en">' '<head>' '<title>t</title>' \
    '</head>' '<body>hi</body>' '</html>' >"$WORK/iconfull.html"
  cp "$WORK/iconfull.html" "$WORK/iconfull.pristine"
  publish_icon "$WORK/iconfull.html" --purpose plan
  check "$profile: a plan page with no icon still publishes" 0 $?

  checked=$((checked + 1))
  if ! cmp -s "$WORK/iconfull.html" "$WORK/iconfull.pristine"; then
    printf '  fail — %s: the icon was written into the caller own file\n' "$profile"
    failures=$((failures + 1))
  fi

  checked=$((checked + 1))
  if [[ "$(cat "$WORK/icon-path.txt" 2>/dev/null)" == "$WORK/iconfull.html" ]]; then
    printf '  fail — %s: an icon-less plan page was published without a copy\n' "$profile"
    failures=$((failures + 1))
  fi

  want_icon "the published copy carries no icon" 'rel="icon"'
  want_icon "the published copy carries the plan glyph" 'M26%2050h12'

  checked=$((checked + 1))
  if [[ "$(grep -c 'rel="icon"' "$WORK/icon-copy.html" 2>/dev/null)" != "1" ]]; then
    printf '  fail — %s: the copy does not carry exactly one icon\n' "$profile"
    failures=$((failures + 1))
  fi

  checked=$((checked + 1))
  if [[ "$(head -1 "$WORK/icon-copy.html" 2>/dev/null)" != '<!doctype html>' ]]; then
    printf '  fail — %s: the icon displaced the doctype\n      got: %s\n' \
      "$profile" "$(head -1 "$WORK/icon-copy.html" 2>/dev/null)"
    failures=$((failures + 1))
  fi

  printf '%s\n' '<title>t</title>' >"$WORK/iconfrag.html"
  publish_icon "$WORK/iconfrag.html" --purpose diagram
  check "$profile: a fragment with no head still publishes" 0 $?
  want_icon "a fragment got no icon" 'rel="icon"'
  want_icon "a diagram page got the diagram glyph" 'M32%2020%2018%2042'

  publish_icon "$WORK/iconfull.html" --purpose tasks
  want_icon "a tasks page got the tasks glyph" 'M13%2022l5%205'

  publish_icon "$WORK/iconfull.html" --purpose queue
  want_icon "a queue page got the queue glyph" 'M10%2032h44'

  printf '%s\n' '<head>' \
    '<link rel="icon" href="data:image/svg+xml,%3Csvg%2F%3E">' '</head>' \
    >"$WORK/iconown.html"
  publish_icon "$WORK/iconown.html" --purpose plan
  check "$profile: a page that declares an icon still publishes" 0 $?

  checked=$((checked + 1))
  if [[ "$(cat "$WORK/icon-path.txt" 2>/dev/null)" != "$WORK/iconown.html" ]]; then
    printf '  fail — %s: a page with its own icon was needlessly copied\n' "$profile"
    failures=$((failures + 1))
  fi

  checked=$((checked + 1))
  if [[ "$(grep -c 'rel="icon"' "$WORK/icon-copy.html" 2>/dev/null)" != "1" ]]; then
    printf '  fail — %s: an icon the page declared was overridden\n' "$profile"
    failures=$((failures + 1))
  fi

  publish_icon "$WORK/iconfull.html"
  checked=$((checked + 1))
  if [[ "$(cat "$WORK/icon-path.txt" 2>/dev/null)" != "$WORK/iconfull.html" ]]; then
    printf '  fail — %s: a publish with no --purpose was copied\n' "$profile"
    failures=$((failures + 1))
  fi

  checked=$((checked + 1))
  if grep -q 'rel="icon"' "$WORK/icon-copy.html" 2>/dev/null; then
    printf '  fail — %s: a publish with no --purpose gained an icon\n' "$profile"
    failures=$((failures + 1))
  fi

  rm -f "$WORK/gate-calls.txt"

  for shell in "${SHELLS_PRESENT[@]}"; do
    rm -f "$WORK/remote-args.txt"
    "$shell" -c "
      SCP_LOG='$WORK/scp.log' SCP_SOURCE='$WORK/scp-source.txt'
      SSH_LOG='$WORK/ssh.log' REMOTE_ARGS='$WORK/remote-args.txt'
      FAKE_REMOTE_BIN='$WORK/remotebin'
      GATE_CALLS='$WORK/gate-calls.txt' NOTIFY_HOOK='$WORK/fake-notify.py'
      export SCP_LOG SCP_SOURCE SSH_LOG REMOTE_ARGS FAKE_REMOTE_BIN
      export GATE_CALLS NOTIFY_HOOK
      PATH='$WORK/fake:/usr/bin:/bin' SKILL_ENV='$WORK/purpose/skill-env.sh' \
        '$script' '$page' --purpose plan --expires 7d >/dev/null 2>&1
    "
    if ! grep -qx -- '--folder' "$WORK/remote-args.txt" 2>/dev/null \
      || ! grep -qx 'P/Plans' "$WORK/remote-args.txt" 2>/dev/null \
      || ! grep -qx -- '--public' "$WORK/remote-args.txt" 2>/dev/null; then
      printf '  fail — %s: --purpose plan is wrong under %s\n      got: %s\n' \
        "$profile" "$shell" "$(tr '\n' '|' <"$WORK/remote-args.txt" 2>/dev/null)"
      failures=$((failures + 1))
    fi
    checked=$((checked + 1))
  done

  fake_env "$WORK/nouser" auto somehost
  sed -i.bak "s/echo 'someuser'/echo ''/" "$WORK/nouser/skill-env.sh" && rm -f "$WORK/nouser/skill-env.sh.bak"
  rm -f "$WORK/ssh.log"
  SCP_LOG="$WORK/scp.log" SCP_SOURCE="$WORK/scp-source.txt" \
  SSH_LOG="$WORK/ssh.log" REMOTE_ARGS="$WORK/remote-args.txt" \
  FAKE_REMOTE_BIN="$WORK/remotebin" \
  PATH="$WORK/fake:/usr/bin:/bin" \
  SKILL_ENV="$WORK/nouser/skill-env.sh" \
  "$script" "$page" >/dev/null 2>&1
  check "$profile: empty mnemosyne_user still publishes" 0 $?
  if grep -q 'sudo' "$WORK/ssh.log"; then
    printf '  fail — %s: sudo used even though mnemosyne_user is empty\n' "$profile"
    failures=$((failures + 1))
  fi
  checked=$((checked + 1))
done

checked=$((checked + 1))
if [[ -s "$UNSTUBBED_GATE_CALLS" ]]; then
  printf '  fail — a call site reached the real notify.py instead of a stub,\n'
  printf '         so on a developer machine it would write gate_pending into\n'
  printf '         the live session state and the next Stop hook would claim a\n'
  printf '         plan is waiting. Set NOTIFY_HOOK and GATE_CALLS on it.\n'
  printf '         calls: %s\n' "$(tr '\n' '|' <"$UNSTUBBED_GATE_CALLS")"
  failures=$((failures + 1))
fi

echo "publish-artifact.sh"
echo
if ((failures)); then
  echo "failed ($failures of $checked checks)"
  exit 1
fi
joined="$(printf '%s, ' "${PROFILES[@]}")"
shells_joined="$(printf '%s and ' "${SHELLS_PRESENT[@]}")"
printf '  ok   — %d checks over %d discovered profile(s): %s\n' \
  "$checked" "${#PROFILES[@]}" "${joined%, }"
printf '         --purpose remote argv asserted under %s\n\n' "${shells_joined% and }"
echo "passed"
