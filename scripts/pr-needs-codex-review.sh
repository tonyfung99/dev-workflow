#!/usr/bin/env bash
# Claude Code PreToolUse hook (matcher: Bash).
# Blocks `gh pr create` until Codex has reviewed the branch, i.e. until
# <git-common-dir>/codex-reviews/ holds <sha>.md (or <sha>.skipped) for a
# commit on this branch: an ancestor of HEAD that is not on the base branch.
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
head=$(git rev-parse HEAD)

base=$(git symbolic-ref -q --short refs/remotes/origin/HEAD 2>/dev/null || true)
if [ -z "$base" ]; then
  for b in origin/main origin/master main master; do
    if git rev-parse -q --verify "$b" >/dev/null; then base=$b; break; fi
  done
fi

for f in "$reviews"/*.md "$reviews"/*.skipped; do
  [ -e "$f" ] || continue
  sha=$(basename "$f"); sha=${sha%.*}
  [[ "$sha" =~ ^[0-9a-f]{40}$ ]] || continue
  git merge-base --is-ancestor "$sha" "$head" 2>/dev/null || continue
  if [ -n "$base" ] && git merge-base --is-ancestor "$sha" "$base" 2>/dev/null; then
    continue
  fi
  exit 0
done

skill="$HOME/.claude/skills/dev-workflow/scripts/codex-review.sh"
cat >&2 <<EOF
Blocked by dev-workflow: Codex has not reviewed this branch (HEAD ${head:0:7}).
1. Run: bash $skill branch ${base:-main}
2. Triage the findings (superpowers:receiving-code-review), fix what holds up.
3. Run gh pr create again.
Only if the user turned codex review off in this session:
  bash $skill skip "<the user's words>"
EOF
exit 2
