#!/usr/bin/env bash
# Run or resume Codex as the implementer for ONE subagent-driven-development task.
#
#   bash codex-task.sh run    <worktree> <dispatch-file> <report-file>
#   bash codex-task.sh resume <report-file> <findings-file>
#
# The dispatch file is the filled-in SDD implementer prompt (brief path,
# context, report path). Codex edits files, runs tests, and writes the full
# report to <report-file>. Codex never touches git: its sandbox may refuse
# writes to git metadata. It writes a commit message to
# <report-file minus .md>.commit-msg, and this script makes the commit.
# Codex's short final status goes to <stem>.status.md and is printed.
set -euo pipefail

usage() {
  echo "usage: codex-task.sh run <worktree> <dispatch-file> <report-file>" >&2
  echo "       codex-task.sh resume <report-file> <findings-file>" >&2
  exit 64
}

preamble() { # $1 = commit message file
  cat <<EOF
You are a delegated implementer for ONE task. A controller (Claude Code) runs you non-interactively and reviews your diff afterwards.
- Do only this task. Do not use brainstorming, writing-plans, subagent-driven-development, or any planning or review skill. Do not spawn agents.
- You cannot ask questions. If something blocks you, stop and report status NEEDS_CONTEXT or BLOCKED with the specifics.
- Do not run any git command that writes (add, commit, stash, checkout, reset, push). The controller commits for you. This overrides any instruction below to commit.
- You cannot run browser or e2e tests here (the sandbox stops Chromium and local servers). Do not try. Run only the tests that cover your change, not the whole suite. Under "Tests" list the e2e tests you wrote or changed as "not run: controller runs e2e".
- When your change is ready, write the commit message to $1: a conventional subject line, then an optional short body.
- Your final message is the short status report the prompt below asks for. Under "Commits", write "controller commits".
EOF
}

commit_if_changed() { # $1 = worktree, $2 = message file
  if [ -z "$(git -C "$1" status --porcelain)" ]; then
    echo "commit: none (no changes in worktree)"
    return 0
  fi
  [ -s "$2" ] || printf 'codex: task change (see report)\n' >"$2"
  git -C "$1" add -A
  git -C "$1" commit -q -F "$2"
  : >"$2"
  echo "commit: $(git -C "$1" log -1 --format='%h %s')"
}

cmd=${1:-}
[ -n "$cmd" ] || usage
shift

case "$cmd" in
  run)
    [ $# -eq 3 ] || usage
    wt=$(cd "$1" && pwd); dispatch=$2; report=$3
    [ -f "$dispatch" ] || { echo "dispatch file not found: $dispatch" >&2; exit 66; }
    mkdir -p "$(dirname "$report")"
    report=$(cd "$(dirname "$report")" && pwd)/$(basename "$report")
    stem=${report%.md}
    set +e
    codex exec -C "$wt" -s workspace-write --add-dir "$(dirname "$report")" \
      -o "$stem.status.md" --json \
      "$(preamble "$stem.commit-msg")

$(cat "$dispatch")" </dev/null >"$stem.codex.jsonl" 2>"$stem.codex.err"
    rc=$?
    set -e
    sid=$(head -n 5 "$stem.codex.jsonl" | sed -n 's/.*"thread_id":"\([^"]*\)".*/\1/p' | head -n 1)
    printf '%s\t%s\n' "$sid" "$wt" >"$stem.codex-session"
    ;;
  resume)
    [ $# -eq 2 ] || usage
    report=$1; findings=$2
    [ -f "$findings" ] || { echo "findings file not found: $findings" >&2; exit 66; }
    report=$(cd "$(dirname "$report")" && pwd)/$(basename "$report")
    findings=$(cd "$(dirname "$findings")" && pwd)/$(basename "$findings")
    stem=${report%.md}
    [ -f "$stem.codex-session" ] || { echo "no Codex session recorded for $report" >&2; exit 66; }
    IFS=$'\t' read -r sid wt <"$stem.codex-session"
    [ -n "$sid" ] || { echo "empty Codex session id in $stem.codex-session" >&2; exit 66; }
    rm -f "$stem.status.md"   # never report the previous run's status as this one's
    set +e
    (cd "$wt" && codex exec resume "$sid" -o "$stem.status.md" --json \
      -c sandbox_mode='"workspace-write"' \
      -c "sandbox_workspace_write.writable_roots=[\"$wt\",\"$(dirname "$report")\"]" \
      "Task review findings follow. Fix them and re-run the covering tests. Do not run git commands that write; write the commit message to $stem.commit-msg. Append a fix report to $report, then reply with the same short status contract as before.

$(cat "$findings")" </dev/null >>"$stem.codex.jsonl" 2>>"$stem.codex.err")
    rc=$?
    set -e
    ;;
  *) usage ;;
esac

echo "codex exit: $rc"
echo "codex session: $(cut -f1 "$stem.codex-session")"
commit_if_changed "$wt" "$stem.commit-msg"
echo "status file: $stem.status.md"
echo "report file: $report"
echo "---"
if [ -s "$stem.status.md" ]; then
  cat "$stem.status.md"
else
  echo "NO STATUS FROM CODEX. Last errors:"
  grep -v 'rmcp::transport' "$stem.codex.err" | tail -n 15
fi
exit "$rc"
