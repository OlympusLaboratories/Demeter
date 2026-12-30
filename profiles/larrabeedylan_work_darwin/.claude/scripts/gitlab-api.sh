#!/usr/bin/env bash
# GitLab API helper for eng-snippet command.
# Reads its token through forge-token.py so it never passes through Claude's context.
set -euo pipefail

GITLAB_URL="https://gitlab.com/api/v4"

list_commands() {
  grep -oE '^  [a-z][a-z0-9-]*\)$' "$0" | tr -d ' )' | paste -sd'|' -
}

print_usage() {
  echo "Usage: gitlab-api.sh {$(list_commands)}" >&2
  echo "Run 'gitlab-api.sh help' for each subcommand's arguments." >&2
}

print_help() {
  awk '
    function row(label, text, kind) {
      line = sprintf("%-24s %-48s  %s", label, text, kind)
      sub(/[ \t]+$/, "", line)
      print line
    }
    /^  [a-z][a-z0-9-]*\)$/ {
      name = $1
      sub(/\)$/, "", name)
      shape = ""
      count = 0
      delete doc
      while ((getline line) > 0) {
        if (line !~ /^    #/) break
        sub(/^    # ?/, "", line)
        if (line ~ /^Shape: /) {
          sub(/^Shape: */, "", line)
          shape = line
          continue
        }
        sub(/^Args: */, "", line)
        doc[++count] = line
      }
      if (count == 0) {
        row(name, "", shape)
        next
      }
      for (i = 1; i <= count; i++)
        row(i == 1 ? name : "", doc[i], i == 1 ? shape : "")
    }
    END {
      print ""
      print "output shape, declared beside each subcommand and checked by tests/check-api-help-shape.py:"
      print "  json    exactly one JSON object"
      print "  ndjson  one JSON object per line, zero or more - an empty answer is no bytes"
      print "  text    plain lines, not JSON"
      print "  mixed   plain-text section headers interleaved with ndjson"
      print "A handled failure prints a single JSON object with an error key. An"
      print "unhandled one exits non-zero with nothing on stdout, so judge a call"
      print "by its exit status rather than by parsing an empty stream."
    }
  ' "$0"
}

case "${1:-}" in
  help)
    # Args: none; --help and -h do the same
    # Shape: text
    print_help
    exit 0
    ;;
  --help|-h)
    print_help
    exit 0
    ;;
  "")
    print_usage
    exit 1
    ;;
esac

TOKEN=$(python3 "$(dirname "$(realpath "$0")")/forge-token.py" GITLAB_PERSONAL_ACCESS_TOKEN)

case "${1:-}" in
  current-user)
    # Shape: json
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" "$GITLAB_URL/user" | python3 -c "
import sys, json
u = json.load(sys.stdin)
print(json.dumps({'username': u['username'], 'id': u['id'], 'name': u['name']}))
"
    ;;
  merged-mrs)
    # Args: username, updated_after
    # Shape: ndjson
    USERNAME="${2:?Usage: gitlab-api.sh merged-mrs <username> <updated_after>}"
    UPDATED_AFTER="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/merge_requests?author_username=$USERNAME&state=merged&updated_after=$UPDATED_AFTER&scope=all&per_page=50" | python3 -c "
import sys, json
mrs = json.load(sys.stdin)
for mr in mrs:
    proj = mr.get('references', {}).get('full', mr.get('web_url', '')).split('!')[0].rstrip('/-')
    print(json.dumps({
        'title': mr['title'],
        'project': proj,
        'web_url': mr['web_url'],
        'merged_at': mr.get('merged_at', ''),
        'description': (mr.get('description') or '')[:200]
    }))
"
    ;;
  open-mrs)
    # Args: username
    # Shape: ndjson
    USERNAME="${2:?Usage: gitlab-api.sh open-mrs <username>}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/merge_requests?author_username=$USERNAME&state=opened&scope=all&per_page=50" | python3 -c "
import sys, json
mrs = json.load(sys.stdin)
for mr in mrs:
    proj = mr.get('references', {}).get('full', mr.get('web_url', '')).split('!')[0].rstrip('/-')
    print(json.dumps({
        'title': mr['title'],
        'project': proj,
        'web_url': mr['web_url'],
        'draft': mr.get('work_in_progress', False) or mr.get('draft', False),
        'has_conflicts': mr.get('has_conflicts', False),
        'description': (mr.get('description') or '')[:200]
    }))
"
    ;;
  mr-info)
    # Args: project_path (URL-encoded), mr_iid
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh mr-info <project_path_urlencoded> <mr_iid>}"
    MR_IID="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID" | python3 -c "
import sys, json
mr = json.load(sys.stdin)
print(json.dumps({
    'title': mr['title'],
    'description': mr.get('description', ''),
    'state': mr['state'],
    'author': mr.get('author', {}).get('username', ''),
    'web_url': mr['web_url'],
    'source_branch': mr.get('source_branch', ''),
    'target_branch': mr.get('target_branch', ''),
}))
"
    ;;
  mr-discussions)
    # Args: project_path (URL-encoded), mr_iid
    # Shape: ndjson
    PROJECT="${2:?Usage: gitlab-api.sh mr-discussions <project_path_urlencoded> <mr_iid>}"
    MR_IID="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/discussions?per_page=100" | python3 -c "
import sys, json
discussions = json.load(sys.stdin)
for d in discussions:
    notes = d.get('notes', [])
    if not notes:
        continue
    first = notes[0]
    # Skip system notes
    if first.get('system', False):
        continue
    thread = {
        'id': d['id'],
        'resolved': first.get('resolved', None),
        'resolvable': first.get('resolvable', False),
        'author': first.get('author', {}).get('username', ''),
        'body': first.get('body', ''),
        'created_at': first.get('created_at', ''),
        'position': None,
        'replies': [],
    }
    pos = first.get('position')
    if pos:
        thread['position'] = {
            'new_path': pos.get('new_path', ''),
            'old_path': pos.get('old_path', ''),
            'new_line': pos.get('new_line'),
            'old_line': pos.get('old_line'),
        }
    for note in notes[1:]:
        if note.get('system', False):
            continue
        thread['replies'].append({
            'author': note.get('author', {}).get('username', ''),
            'body': note.get('body', ''),
            'created_at': note.get('created_at', ''),
        })
    print(json.dumps(thread))
"
    ;;
  mr-notes)
    # Args: project_path (URL-encoded), mr_iid
    # Raw note stream: system notes and notes posted outside any thread included.
    # Shape: ndjson
    PROJECT="${2:?Usage: gitlab-api.sh mr-notes <project_path_urlencoded> <mr_iid>}"
    MR_IID="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/notes?per_page=100" | python3 -c "
import sys, json
for n in json.load(sys.stdin):
    print(json.dumps({
        'id': n.get('id'),
        'author': n.get('author', {}).get('username', ''),
        'system': n.get('system', False),
        'body': n.get('body', ''),
        'created_at': n.get('created_at', ''),
    }))
"
    ;;
  mr-changes)
    # Args: project_path (URL-encoded), mr_iid
    # Shape: ndjson
    PROJECT="${2:?Usage: gitlab-api.sh mr-changes <project_path_urlencoded> <mr_iid>}"
    MR_IID="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/changes" | python3 -c "
import sys, json
data = json.load(sys.stdin)
changes = data.get('changes', [])
for c in changes:
    print(json.dumps({
        'old_path': c.get('old_path', ''),
        'new_path': c.get('new_path', ''),
        'diff': c.get('diff', ''),
    }))
"
    ;;
  reply-to-thread)
    # Args: project_path (URL-encoded), mr_iid, discussion_id, body
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh reply-to-thread <project_path_urlencoded> <mr_iid> <discussion_id> <body>}"
    MR_IID="${3:?}"
    DISCUSSION_ID="${4:?}"
    BODY="${5:?}"
    curl -sf -X POST -H "PRIVATE-TOKEN: $TOKEN" \
      --data-urlencode "body=$BODY" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/discussions/$DISCUSSION_ID/notes" | python3 -c "
import sys, json
note = json.load(sys.stdin)
print(json.dumps({
    'id': note['id'],
    'author': note.get('author', {}).get('username', ''),
    'body': note.get('body', ''),
    'created_at': note.get('created_at', ''),
}))
"
    ;;
  reply-to-thread-stdin)
    # Args: project_path (URL-encoded), mr_iid, discussion_id; body read from stdin
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh reply-to-thread-stdin <project_path_urlencoded> <mr_iid> <discussion_id>}"
    MR_IID="${3:?}"
    DISCUSSION_ID="${4:?}"
    curl -sf -X POST -H "PRIVATE-TOKEN: $TOKEN" \
      --data-urlencode "body@/dev/stdin" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/discussions/$DISCUSSION_ID/notes" | python3 -c "
import sys, json
note = json.load(sys.stdin)
print(json.dumps({
    'id': note['id'],
    'author': note.get('author', {}).get('username', ''),
    'body': note.get('body', ''),
    'created_at': note.get('created_at', ''),
}))
"
    ;;
  resolve-thread)
    # Args: project_path (URL-encoded), mr_iid, discussion_id, [unresolve]
    # GitLab returns the discussion, not a resolved flag — it is carried per note.
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh resolve-thread <project_path_urlencoded> <mr_iid> <discussion_id> [unresolve]}"
    MR_IID="${3:?}"
    DISCUSSION_ID="${4:?}"
    RESOLVED=true
    [ "${5:-}" = "unresolve" ] && RESOLVED=false
    curl -s -X PUT -H "PRIVATE-TOKEN: $TOKEN" \
      --data-urlencode "resolved=$RESOLVED" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/discussions/$DISCUSSION_ID" | python3 -c "
import sys, json
r = json.load(sys.stdin)
if 'message' in r:
    print(json.dumps({'error': r['message']}))
else:
    notes = [n for n in r.get('notes', []) if n.get('resolvable')]
    print(json.dumps({
        'id': r.get('id'),
        'resolved': bool(notes) and all(n.get('resolved') for n in notes),
    }))
"
    ;;
  update-mr-title)
    # Args: project_path (URL-encoded), mr_iid, title
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh update-mr-title <project_path_urlencoded> <mr_iid> <title>}"
    MR_IID="${3:?}"
    TITLE="${4:?}"
    curl -sf -X PUT -H "PRIVATE-TOKEN: $TOKEN" \
      --data-urlencode "title=$TITLE" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID" | python3 -c "
import sys, json
mr = json.load(sys.stdin)
print(json.dumps({
    'iid': mr.get('iid'),
    'title': mr.get('title', ''),
    'web_url': mr.get('web_url', ''),
}))
"
    ;;
  update-note)
    # Args: project_path (URL-encoded), mr_iid, note_id, body
    # Rewrites an existing MR note in place. Use it to correct a note this
    # run posted; GitLab keeps no public edit history on notes.
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh update-note <project_path_urlencoded> <mr_iid> <note_id> <body>}"
    MR_IID="${3:?}"
    NOTE_ID="${4:?}"
    BODY="${5:?}"
    curl -sf -X PUT -H "PRIVATE-TOKEN: $TOKEN" \
      --data-urlencode "body=$BODY" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/notes/$NOTE_ID" | python3 -c "
import sys, json
note = json.load(sys.stdin)
print(json.dumps({'id': note.get('id'), 'updated_at': note.get('updated_at'), 'body_len': len(sys.argv[1])}))
" "$BODY"
    ;;

  create-note)
    # Args: project_path (URL-encoded), mr_iid, body
    # Posts a plain MR note with the body verbatim (no location prefix), so
    # bot commands like `atlantis plan` parse correctly.
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh create-note <project_path_urlencoded> <mr_iid> <body>}"
    MR_IID="${3:?}"
    BODY="${4:?}"
    curl -sf -X POST -H "PRIVATE-TOKEN: $TOKEN" \
      --data-urlencode "body=$BODY" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/notes" | python3 -c "
import sys, json
note = json.load(sys.stdin)
print(json.dumps({
    'id': note['id'],
    'author': note.get('author', {}).get('username', ''),
    'body': note.get('body', ''),
    'created_at': note.get('created_at', ''),
}))
"
    ;;
  create-comment)
    # Args: project_path (URL-encoded), mr_iid; body read from stdin
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh create-comment <project_path_urlencoded> <mr_iid>}"
    MR_IID="${3:?}"
    BODY="$(cat)"
    if [[ -z "${BODY//[[:space:]]/}" ]]; then
      echo "Error: empty comment body" >&2
      exit 1
    fi
    curl -sf -X POST -H "PRIVATE-TOKEN: $TOKEN" \
      --data-urlencode "body=$BODY" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/notes" | python3 -c "
import sys, json
note = json.load(sys.stdin)
print(json.dumps({
    'id': note['id'],
    'author': note.get('author', {}).get('username', ''),
    'body': note.get('body', ''),
    'created_at': note.get('created_at', ''),
}))
"
    ;;
  mr-commits)
    # Args: project_path (URL-encoded), mr_iid
    # Shape: ndjson
    PROJECT="${2:?Usage: gitlab-api.sh mr-commits <project_path_urlencoded> <mr_iid>}"
    MR_IID="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/commits?per_page=100" | python3 -c "
import sys, json
commits = json.load(sys.stdin)
for c in commits:
    print(json.dumps({
        'id': c.get('id', ''),
        'short_id': c.get('short_id', ''),
        'title': c.get('title', ''),
        'message': c.get('message', ''),
        'author_name': c.get('author_name', ''),
        'created_at': c.get('created_at', ''),
    }))
"
    ;;
  mr-pipelines)
    # Args: project_path (URL-encoded), mr_iid
    # Shape: ndjson
    PROJECT="${2:?Usage: gitlab-api.sh mr-pipelines <project_path_urlencoded> <mr_iid>}"
    MR_IID="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/pipelines?per_page=10" | python3 -c "
import sys, json
pipelines = json.load(sys.stdin)
for p in pipelines:
    print(json.dumps({
        'id': p.get('id'),
        'iid': p.get('iid'),
        'status': p.get('status', ''),
        'ref': p.get('ref', ''),
        'sha': p.get('sha', ''),
        'source': p.get('source', ''),
        'web_url': p.get('web_url', ''),
        'created_at': p.get('created_at', ''),
        'updated_at': p.get('updated_at', ''),
    }))
"
    ;;
  pipeline-jobs)
    # Args: project_path (URL-encoded), pipeline_id
    # Shape: ndjson
    PROJECT="${2:?Usage: gitlab-api.sh pipeline-jobs <project_path_urlencoded> <pipeline_id>}"
    PIPELINE_ID="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/pipelines/$PIPELINE_ID/jobs?per_page=100" | python3 -c "
import sys, json
jobs = json.load(sys.stdin)
for j in jobs:
    print(json.dumps({
        'id': j.get('id'),
        'name': j.get('name', ''),
        'stage': j.get('stage', ''),
        'status': j.get('status', ''),
        'allow_failure': j.get('allow_failure', False),
        'web_url': j.get('web_url', ''),
        'failure_reason': j.get('failure_reason', ''),
    }))
"
    ;;
  pipeline-bridges)
    # Args: project_path (URL-encoded), pipeline_id
    # Lists child-pipeline trigger jobs (bridges) and their downstream pipelines.
    # Shape: ndjson
    PROJECT="${2:?Usage: gitlab-api.sh pipeline-bridges <project_path_urlencoded> <pipeline_id>}"
    PIPELINE_ID="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/pipelines/$PIPELINE_ID/bridges?per_page=100" | python3 -c "
import sys, json
bridges = json.load(sys.stdin)
for b in bridges:
    dp = b.get('downstream_pipeline') or {}
    print(json.dumps({
        'name': b.get('name', ''),
        'stage': b.get('stage', ''),
        'status': b.get('status', ''),
        'downstream_id': dp.get('id'),
        'downstream_status': dp.get('status', ''),
        'downstream_web_url': dp.get('web_url', ''),
    }))
"
    ;;
  job-log)
    # Args: project_path (URL-encoded), job_id, optional line budget — a number (default 400) or "all"
    # Prints the tail, because a failing job's reason is at the end of its trace.
    # Shape: text
    PROJECT="${2:?Usage: gitlab-api.sh job-log <project_path_urlencoded> <job_id> [lines|all]}"
    JOB_ID="${3:?}"
    LINES="${4:-400}"
    case "$LINES" in
      all) ;;
      ''|*[!0-9]*)
        echo "job-log: line budget must be a number or \"all\", got \"$LINES\"" >&2
        exit 1
        ;;
    esac
    TRACE=$(curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/jobs/$JOB_ID/trace")
    if [ -z "$TRACE" ]; then
      TOTAL=0
    else
      TOTAL=$(printf '%s\n' "$TRACE" | wc -l | tr -d ' ')
    fi
    if [ "$LINES" = "all" ]; then
      echo "==> job-log: $TOTAL lines, all shown"
      if [ "$TOTAL" -gt 0 ]; then
        printf '%s\n' "$TRACE"
      fi
    else
      if [ "$TOTAL" -lt "$LINES" ]; then KEPT="$TOTAL"; else KEPT="$LINES"; fi
      echo "==> job-log: $TOTAL lines, showing last $KEPT, $((TOTAL - KEPT)) dropped from the head (pass \"all\" for the whole trace)"
      if [ "$TOTAL" -gt 0 ]; then
        printf '%s\n' "$TRACE" | tail -n "$LINES"
      fi
    fi
    ;;
  retry-job)
    # Args: project_path (URL-encoded), job_id
    # Prints the NEW job the retry creates, which has a different id to the old one.
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh retry-job <project_path_urlencoded> <job_id>}"
    JOB_ID="${3:?}"
    curl -s -X POST -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/jobs/$JOB_ID/retry" | python3 -c "
import sys, json
r = json.load(sys.stdin)
if 'message' in r:
    print(json.dumps({'error': r['message']}))
else:
    print(json.dumps({
        'id': r.get('id'),
        'name': r.get('name', ''),
        'status': r.get('status', ''),
        'web_url': r.get('web_url', ''),
    }))
"
    ;;
  create-mr)
    # Args: project_path (URL-encoded), source_branch, target_branch, title, [description_file]
    # description_file: path to a file with the MR description, or "-" for stdin, or omitted for none.
    # To open as a Draft, prefix the title with "Draft: ".
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh create-mr <project_path_urlencoded> <source_branch> <target_branch> <title> [description_file]}"
    SOURCE_BRANCH="${3:?}"
    TARGET_BRANCH="${4:?}"
    TITLE="${5:?}"
    DESC_FILE="${6:-}"
    DESC_ARGS=()
    if [[ -n "$DESC_FILE" ]]; then
      if [[ "$DESC_FILE" == "-" ]]; then DESC_FILE=/dev/stdin; fi
      DESC_ARGS=(--data-urlencode "description@$DESC_FILE")
    fi
    curl -sf -X POST -H "PRIVATE-TOKEN: $TOKEN" \
      --data-urlencode "source_branch=$SOURCE_BRANCH" \
      --data-urlencode "target_branch=$TARGET_BRANCH" \
      --data-urlencode "title=$TITLE" \
      --data-urlencode "remove_source_branch=true" \
      "${DESC_ARGS[@]}" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests" | python3 -c "
import sys, json
mr = json.load(sys.stdin)
print(json.dumps({
    'iid': mr.get('iid'),
    'web_url': mr.get('web_url', ''),
    'title': mr.get('title', ''),
    'draft': mr.get('work_in_progress', False) or mr.get('draft', False),
    'source_branch': mr.get('source_branch', ''),
    'target_branch': mr.get('target_branch', ''),
}))
"
    ;;
  update-mr-description)
    # Args: project_path (URL-encoded), mr_iid, description_file
    # description_file: path to a file with the new description, or "-" for stdin.
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh update-mr-description <project_path_urlencoded> <mr_iid> <description_file>}"
    MR_IID="${3:?}"
    DESC_FILE="${4:?}"
    if [[ "$DESC_FILE" == "-" ]]; then
      DESC_FILE=$(mktemp)
      trap 'rm -f "$DESC_FILE"' EXIT
      cat > "$DESC_FILE"
    fi
    curl -sf -X PUT -H "PRIVATE-TOKEN: $TOKEN" \
      --data-urlencode "description@$DESC_FILE" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID" | python3 -c "
import sys, json
mr = json.load(sys.stdin)
sent = open(sys.argv[1], encoding='utf-8', errors='replace').read()
print(json.dumps({
    'iid': mr.get('iid'),
    'web_url': mr.get('web_url', ''),
    'title': mr.get('title', ''),
    'description_len': len(sent),
}))
" "$DESC_FILE"
    ;;
  mr-for-branch)
    # Args: project_path (URL-encoded, or "-" to derive it from the origin remote), branch ("-" for the current branch)
    # Shape: ndjson
    PROJECT="${2:?Usage: gitlab-api.sh mr-for-branch <project_path_urlencoded|-> <branch|->}"
    BRANCH="${3:--}"
    GL_TOKEN="$TOKEN" GL_API="$GITLAB_URL" GL_PROJECT="$PROJECT" GL_BRANCH="$BRANCH" python3 -c "$(cat <<'PYEOF'
import json, os, subprocess, sys, urllib.error, urllib.parse, urllib.request

TOKEN = os.environ['GL_TOKEN']
API = os.environ['GL_API']


def git(*args):
    return subprocess.run(['git', *args], capture_output=True, text=True).stdout.strip()


def project_from_remote():
    url = git('remote', 'get-url', 'origin')
    if not url:
        sys.exit('Error: no origin remote to derive the project path from')
    path = url
    for scheme in ('https://', 'http://', 'ssh://'):
        if path.startswith(scheme):
            path = path[len(scheme):]
            path = path.split('/', 1)[1] if '/' in path else path
            break
    else:
        path = path.split(':', 1)[1] if ':' in path else path
    if path.endswith('.git'):
        path = path[:-4]
    return path.strip('/')


project = os.environ['GL_PROJECT']
if project == '-':
    project = urllib.parse.quote(project_from_remote(), safe='')
branch = os.environ['GL_BRANCH']
if branch == '-':
    branch = git('rev-parse', '--abbrev-ref', 'HEAD')
if not branch or branch == 'HEAD':
    sys.exit('Error: could not determine the current branch')

url = f'{API}/projects/{project}/merge_requests?source_branch={urllib.parse.quote(branch, safe="")}&state=opened&per_page=20'
req = urllib.request.Request(url, headers={'PRIVATE-TOKEN': TOKEN})
try:
    with urllib.request.urlopen(req) as resp:
        mrs = json.loads(resp.read())
except urllib.error.HTTPError as err:
    sys.exit(f'Error: GitLab returned {err.code} looking up merge requests for {branch}')
for mr in mrs:
    print(json.dumps({
        'iid': mr.get('iid'),
        'title': mr.get('title', ''),
        'web_url': mr.get('web_url', ''),
        'project_path': mr.get('references', {}).get('full', '').split('!')[0],
        'source_branch': mr.get('source_branch', ''),
        'target_branch': mr.get('target_branch', ''),
        'draft': mr.get('work_in_progress', False) or mr.get('draft', False),
    }))
PYEOF
)"
    ;;
  create-diff-comment)
    # Args: project_path (URL-encoded), mr_iid, file_path, line ("-" for a file-level note), body_file ("-" for stdin)
    # Opens a NEW discussion anchored to the diff. Falls back to an unanchored
    # note (prefixed with the location) when the line is not in the MR diff.
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh create-diff-comment <project_path_urlencoded> <mr_iid> <file_path> <line|-> <body_file|->}"
    MR_IID="${3:?}"
    FILE_PATH="${4:?}"
    LINE="${5:--}"
    BODY_FILE="${6:--}"
    if [[ "$BODY_FILE" == "-" ]]; then BODY_FILE=/dev/stdin; fi
    GL_TOKEN="$TOKEN" GL_API="$GITLAB_URL" GL_PROJECT="$PROJECT" GL_MR="$MR_IID" GL_PATH="$FILE_PATH" GL_LINE="$LINE" python3 -c "$(cat <<'PYEOF'
import json, os, sys, urllib.error, urllib.parse, urllib.request

TOKEN = os.environ['GL_TOKEN']
API = os.environ['GL_API']
project = os.environ['GL_PROJECT']
iid = os.environ['GL_MR']
target_path = os.environ['GL_PATH']
raw_line = os.environ.get('GL_LINE', '-')

body = sys.stdin.read().strip()
if not body:
    sys.exit('Error: empty comment body')


def api(path, data=None, raise_http=False):
    payload = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(API + path, data=payload, headers={'PRIVATE-TOKEN': TOKEN})
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as err:
        if raise_http:
            raise
        sys.exit(f'Error: GitLab returned {err.code} for {path}')


def line_map(diff):
    mapping = {}
    old = new = 0
    for raw in diff.split('\n'):
        if raw.startswith('@@'):
            head = raw.split('@@')[1].strip().split(' ')
            old = int(head[0][1:].split(',')[0])
            new = int(head[1][1:].split(',')[0])
        elif raw.startswith(('+++', '---', '\\')):
            continue
        elif raw.startswith('+'):
            mapping[new] = None
            new += 1
        elif raw.startswith('-'):
            old += 1
        else:
            mapping[new] = old
            old += 1
            new += 1
    return mapping


line = None
if raw_line not in ('', '-'):
    try:
        line = int(raw_line)
    except ValueError:
        line = None

mr = api(f'/projects/{project}/merge_requests/{iid}')
refs = mr.get('diff_refs') or {}
mr_url = mr.get('web_url', '')

note = None
anchored = False
reason = 'no line given' if line is None else ''

if line is not None and refs.get('head_sha'):
    changes = api(f'/projects/{project}/merge_requests/{iid}/changes').get('changes', [])
    entry = next((c for c in changes
                  if c.get('new_path') == target_path or c.get('old_path') == target_path), None)
    if entry is None:
        reason = f'{target_path} is not part of this MR diff'
    else:
        mapping = line_map(entry.get('diff', ''))
        if line not in mapping:
            reason = f'line {line} falls outside the MR diff hunks for {target_path}'
        else:
            position = {
                'position[position_type]': 'text',
                'position[base_sha]': refs.get('base_sha', ''),
                'position[start_sha]': refs.get('start_sha', ''),
                'position[head_sha]': refs.get('head_sha', ''),
                'position[new_path]': entry.get('new_path') or target_path,
                'position[old_path]': entry.get('old_path') or target_path,
                'position[new_line]': line,
            }
            if mapping[line] is not None:
                position['position[old_line]'] = mapping[line]
            try:
                note = api(f'/projects/{project}/merge_requests/{iid}/discussions',
                           dict(position, body=body), raise_http=True)
                anchored = True
            except urllib.error.HTTPError as err:
                reason = f'GitLab rejected the diff position ({err.code}): {err.read().decode()[:200]}'
elif line is not None:
    reason = 'the MR has no diff_refs to anchor against'

if note is None:
    where = f'`{target_path}`' if line is None else f'`{target_path}:{line}`'
    note = api(f'/projects/{project}/merge_requests/{iid}/discussions',
               {'body': f'**{where}**\n\n{body}'})

notes = note.get('notes', [])
note_id = notes[0].get('id') if notes else None
print(json.dumps({
    'discussion_id': note.get('id'),
    'note_id': note_id,
    'anchored': anchored,
    'path': target_path,
    'line': line,
    'url': f'{mr_url}#note_{note_id}' if mr_url and note_id else mr_url,
    'fallback_reason': '' if anchored else reason,
}))
PYEOF
)" < "$BODY_FILE"
    ;;
  project-info)
    # Args: project_path (URL-encoded, e.g. gridmatic%2Ffoundation%2Fftl-platform)
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh project-info <project_path_urlencoded>}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" "$GITLAB_URL/projects/$PROJECT" | python3 -c "
import sys, json
p = json.load(sys.stdin)
print(json.dumps({
    'id': p['id'],
    'path_with_namespace': p['path_with_namespace'],
    'default_branch': p.get('default_branch', ''),
    'web_url': p.get('web_url', ''),
}))
"
    ;;
  project-runners)
    # Args: project_path (URL-encoded), optional scope (specific|shared|group|project_type|...)
    # Shape: ndjson
    PROJECT="${2:?Usage: gitlab-api.sh project-runners <project_path_urlencoded> [scope]}"
    SCOPE="${3:-}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/runners?per_page=100${SCOPE:+&scope=$SCOPE}" | python3 -c "
import sys, json
for r in json.load(sys.stdin):
    print(json.dumps({
        'id': r['id'],
        'description': r.get('description', ''),
        'runner_type': r.get('runner_type', ''),
        'online': r.get('online'),
        'status': r.get('status', ''),
        'paused': r.get('paused'),
        'tag_list': r.get('tag_list', []),
    }))
"
    ;;
  runner-info)
    # Args: runner_id (from project-runners)
    # Shape: json
    RUNNER_ID="${2:?Usage: gitlab-api.sh runner-info <runner_id>}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" "$GITLAB_URL/runners/$RUNNER_ID" | python3 -c "
import sys, json
r = json.load(sys.stdin)
print(json.dumps({
    'id': r['id'],
    'description': r.get('description', ''),
    'runner_type': r.get('runner_type', ''),
    'online': r.get('online'),
    'status': r.get('status', ''),
    'paused': r.get('paused'),
    'run_untagged': r.get('run_untagged'),
    'tag_list': r.get('tag_list', []),
    'locked': r.get('locked'),
    'projects': [p.get('path_with_namespace') for p in r.get('projects', [])],
}))
"
    ;;
  ci-variable-keys)
    # Args: scope ("projects"|"groups"), id (URL-encoded path or numeric id).
    # Prints KEY NAMES and flags only — never values, so secrets stay out of logs.
    # Shape: ndjson
    SCOPE="${2:?Usage: gitlab-api.sh ci-variable-keys <projects|groups> <id_urlencoded>}"
    OWNER="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" "$GITLAB_URL/$SCOPE/$OWNER/variables?per_page=100" | python3 -c "
import sys, json
for v in json.load(sys.stdin):
    print(json.dumps({
        'key': v.get('key'),
        'protected': v.get('protected'),
        'masked': v.get('masked'),
        'environment_scope': v.get('environment_scope', '*'),
    }))
"
    ;;
  protected-refs)
    # Args: project_path (URL-encoded). Lists protected branches and protected tags.
    # Shape: mixed
    PROJECT="${2:?Usage: gitlab-api.sh protected-refs <project_path_urlencoded>}"
    for KIND in protected_branches protected_tags; do
      echo "# $KIND"
      curl -sf -H "PRIVATE-TOKEN: $TOKEN" "$GITLAB_URL/projects/$PROJECT/$KIND?per_page=100" | python3 -c "
import sys, json
for r in json.load(sys.stdin):
    print(json.dumps({
        'name': r.get('name'),
        'create_access_levels': [a.get('access_level_description') for a in r.get('create_access_levels', [])],
        'push_access_levels': [a.get('access_level_description') for a in r.get('push_access_levels', [])],
        'merge_access_levels': [a.get('access_level_description') for a in r.get('merge_access_levels', [])],
    }))
" || echo "  (not readable)"
    done
    ;;
  group-members)
    # Args: group_path (URL-encoded), optional "direct" to exclude inherited
    # Shape: ndjson
    GROUP="${2:?Usage: gitlab-api.sh group-members <group_path_urlencoded> [direct]}"
    GPATH="members/all"
    [ "${3:-}" = "direct" ] && GPATH="members"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" "$GITLAB_URL/groups/$GROUP/$GPATH?per_page=100" | python3 -c "
import sys, json
LEVELS = {10: 'Guest', 20: 'Reporter', 30: 'Developer', 40: 'Maintainer', 50: 'Owner'}
for m in json.load(sys.stdin):
    lvl = m.get('access_level')
    print(json.dumps({
        'username': m.get('username'),
        'access_level': LEVELS.get(lvl, lvl),
        'state': m.get('state'),
    }))
"
    ;;
  merge-mr)
    # Args: project_path (URL-encoded), mr_iid, head_sha, [now]
    # Default sets auto-merge (merge_when_pipeline_succeeds), which is what adds
    # the MR to the merge train where merge_train_enforcement is on — a direct
    # merge is rejected there. Pass "now" to attempt an immediate merge instead.
    # Shape: json
    MERGE_USAGE="Usage: gitlab-api.sh merge-mr <project_path_urlencoded> <mr_iid> <head_sha> [now]"
    PROJECT="${2:?$MERGE_USAGE}"
    MR_IID="${3:?$MERGE_USAGE}"
    HEAD_SHA="${4:?$MERGE_USAGE}"
    if ! [[ "$HEAD_SHA" =~ ^[0-9a-f]{40}$ ]]; then
      echo "Error: head_sha must be the full 40-character SHA of the commit you checked, got '$HEAD_SHA'" >&2
      exit 1
    fi
    MERGE_ARGS=(--data-urlencode "sha=$HEAD_SHA")
    [ "${5:-}" = "now" ] || MERGE_ARGS+=(--data-urlencode "merge_when_pipeline_succeeds=true")
    curl -s -X PUT -H "PRIVATE-TOKEN: $TOKEN" \
      "${MERGE_ARGS[@]}" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/merge" | python3 -c "
import sys, json
r = json.load(sys.stdin)
if 'iid' not in r:
    print(json.dumps({'error': r.get('message') or r.get('error') or r}))
    sys.exit(1)
print(json.dumps({
    'iid': r.get('iid'),
    'state': r.get('state'),
    'merge_status': r.get('detailed_merge_status') or r.get('merge_status'),
    'auto_merge_set': r.get('merge_when_pipeline_succeeds'),
    'sha': r.get('sha'),
    'web_url': r.get('web_url', ''),
}))
"
    ;;
  cancel-auto-merge)
    # Args: project_path (URL-encoded), mr_iid
    # Disarms merge_when_pipeline_succeeds without touching the MR otherwise.
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh cancel-auto-merge <project_path_urlencoded> <mr_iid>}"
    MR_IID="${3:?}"
    curl -s -X POST -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/cancel_merge_when_pipeline_succeeds" | python3 -c "
import sys, json
r = json.load(sys.stdin)
if r.get('status') != 'success':
    print(json.dumps({'error': r.get('message') or r.get('error') or r}))
    sys.exit(1)
print(json.dumps({
    'iid': r.get('iid'),
    'state': r.get('state'),
    'merge_when_pipeline_succeeds': r.get('merge_when_pipeline_succeeds'),
}))
"
    ;;
  rebase-mr)
    # Args: project_path (URL-encoded), mr_iid — rebase is async, poll merge-status.
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh rebase-mr <project_path_urlencoded> <mr_iid>}"
    MR_IID="${3:?}"
    curl -s -X PUT -H "PRIVATE-TOKEN: $TOKEN" \
      "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/rebase" | python3 -c "
import sys, json
r = json.load(sys.stdin)
if 'rebase_in_progress' not in r:
    print(json.dumps({'error': r.get('message') or r.get('error') or r}))
    sys.exit(1)
print(json.dumps({'rebase_in_progress': r.get('rebase_in_progress')}))
"
    ;;
  mr-approvals)
    # Args: project_path (URL-encoded), mr_iid
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh mr-approvals <project_path_urlencoded> <mr_iid>}"
    MR_IID="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID/approvals" | python3 -c "
import sys, json
r = json.load(sys.stdin)
print(json.dumps({
    'approvals_required': r.get('approvals_required'),
    'approvals_left': r.get('approvals_left'),
    'approved_by': [a.get('user', {}).get('username') for a in r.get('approved_by', [])],
    'user_can_approve': (r.get('user') or {}).get('can_approve'),
    'user_has_approved': (r.get('user') or {}).get('has_approved'),
}))
"
    ;;
  merge-status)
    # Args: project_path (URL-encoded), mr_iid
    # Shows what actually gates the merge: pipeline, approvals, auto-merge state.
    # Shape: json
    PROJECT="${2:?Usage: gitlab-api.sh merge-status <project_path_urlencoded> <mr_iid>}"
    MR_IID="${3:?}"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" "$GITLAB_URL/projects/$PROJECT/merge_requests/$MR_IID" | python3 -c "
import sys, json
r = json.load(sys.stdin)
print(json.dumps({
    'iid': r.get('iid'),
    'state': r.get('state'),
    'detailed_merge_status': r.get('detailed_merge_status'),
    'merge_when_pipeline_succeeds': r.get('merge_when_pipeline_succeeds'),
    'has_conflicts': r.get('has_conflicts'),
    'blocking_discussions_resolved': r.get('blocking_discussions_resolved'),
    'head_pipeline_status': (r.get('head_pipeline') or {}).get('status'),
    'sha': r.get('sha'),
    'labels': r.get('labels', []),
}))
"
    ;;
  project-members)
    # Args: project_path (URL-encoded), optional "direct" to exclude inherited members
    # Shape: ndjson
    PROJECT="${2:?Usage: gitlab-api.sh project-members <project_path_urlencoded> [direct]}"
    MPATH="members/all"
    [ "${3:-}" = "direct" ] && MPATH="members"
    curl -sf -H "PRIVATE-TOKEN: $TOKEN" "$GITLAB_URL/projects/$PROJECT/$MPATH?per_page=100" | python3 -c "
import sys, json
LEVELS = {10: 'Guest', 20: 'Reporter', 30: 'Developer', 40: 'Maintainer', 50: 'Owner'}
for m in json.load(sys.stdin):
    lvl = m.get('access_level')
    print(json.dumps({
        'username': m.get('username'),
        'access_level': LEVELS.get(lvl, lvl),
        'state': m.get('state'),
    }))
"
    ;;
  *)
    print_usage
    exit 1
    ;;
esac
