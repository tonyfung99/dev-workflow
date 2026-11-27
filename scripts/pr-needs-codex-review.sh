#!/usr/bin/env bash
# Claude Code PreToolUse hook (matcher: Bash).
# Blocks `gh pr create` until <git-common-dir>/codex-reviews/ holds a
# review with a body (<sha>.md) or explicit skip (<sha>.skipped) for current HEAD.
# Every other command passes untouched.
set -uo pipefail

input=$(cat)
case "$input" in *gh*pr*create*) ;; *) exit 0 ;; esac

field() {
  if command -v jq >/dev/null 2>&1; then
    printf '%s' "$input" | jq -r "$1 // empty"
  else
    printf '%s' "$input" | python3 -c 'import json,sys
d=json.load(sys.stdin)
for k in sys.argv[1].lstrip(".").split("."):
    d=d.get(k) if isinstance(d,dict) else None
print(d or "")' "$1"
  fi
}

cmd=$(field '.tool_input.command')
# Only a command that runs it: at the start, or after && ; | or a newline.
# A grep or echo that only mentions the phrase passes.
run_re='(^|&&|;|\||'$'\n'')[[:space:]]*gh[[:space:]]+pr[[:space:]]+create'
[[ "$cmd" =~ $run_re ]] || exit 0
dir=$(field '.cwd')

# Follow a leading `cd DIR &&` in the command.
re='^[[:space:]]*cd[[:space:]]+("[^"]+"|'"'"'[^'"'"']+'"'"'|[^[:space:]&;]+)'
if [[ "$cmd" =~ $re ]]; then
  d=${BASH_REMATCH[1]}; d=${d#\"}; d=${d%\"}; d=${d#\'}; d=${d%\'}
  d=${d/#\~/$HOME}
  case "$d" in /*) dir=$d ;; *) dir="$dir/$d" ;; esac
fi

cd "$dir" 2>/dev/null || exit 0
git rev-parse --git-dir >/dev/null 2>&1 || exit 0

common=$(git rev-parse --path-format=absolute --git-common-dir)
reviews="$common/codex-reviews"
if ! head=$(git rev-parse --verify 'HEAD^{commit}' 2>/dev/null); then
  echo "Blocked by dev-workflow: commit the intended changes before requesting a Codex review." >&2
  exit 2
fi

review="$reviews/$head.md"
if [ -f "$review" ] && awk '
  NR == 1 && /^<!-- codex branch review:/ { next }
  /[^[:space:]]/ { found = 1; exit }
  END { exit !found }
' "$review"; then
  exit 0
fi

skip="$reviews/$head.skipped"
if [ -f "$skip" ] && [ -s "$skip" ]; then
  exit 0
fi

base=$(git symbolic-ref -q --short refs/remotes/origin/HEAD 2>/dev/null || true)
if [ -z "$base" ]; then
  for b in origin/main origin/master main master; do
    if git rev-parse -q --verify "$b" >/dev/null; then base=$b; break; fi
  done
fi

skill="$HOME/.claude/skills/dev-workflow/scripts/codex-review.sh"
cat >&2 <<EOF
Blocked by dev-workflow: the current commit (HEAD ${head:0:7}) needs a Codex review.
1. Commit the intended implementation and docs changes.
2. Run: bash $skill branch ${base:-main}
3. Verify the findings against code or tests. If fixes change HEAD, run the affected checks, update affected docs, and review the new commit.
4. Run gh pr create again.
Only if the user turned codex review off in this session:
  bash $skill skip "<the user's words>"
EOF
exit 2
