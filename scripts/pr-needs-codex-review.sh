#!/usr/bin/env bash
# Claude Code PreToolUse hook (matcher: Bash).
# Checks a pushed, same-repository PR before `gh pr create`.
# A review must cover its exact head and merge base. An explicit skip covers its head.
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
run_re='(^|&&|;|\||'$'\n'')[[:space:]]*gh[[:space:]]+pr[[:space:]]+create([[:space:]]|$)'
[[ "$cmd" =~ $run_re ]] || exit 0
arguments=${cmd#*"${BASH_REMATCH[0]}"}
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

block() {
  echo "Blocked by dev-workflow: $*" >&2
  exit 2
}

selection=$(python3 - "$arguments" <<'PY'
import shlex
import sys

lexer = shlex.shlex(sys.argv[1], posix=True, punctuation_chars=True)
lexer.whitespace_split = True
short = {
    "a": "assignee", "B": "base", "b": "body", "F": "body-file", "H": "head",
    "l": "label", "m": "milestone", "p": "project", "r": "reviewer",
    "T": "template", "t": "title", "R": "repo",
}
values = set(short.values()) | {"attach"}
selected = {}

for token in lexer:
    if token == "--":
        break
    if token and all(c in "();<>|&" for c in token):
        sys.exit("Run PR creation as a separate command.")
    if token.startswith("--"):
        name, separator, value = token[2:].partition("=")
        if name in values:
            selected[name] = value if separator else next(lexer, "")
    elif token.startswith("-"):
        for index, letter in enumerate(token[1:], 2):
            if letter in short:
                value = token[index:]
                selected[short[letter]] = (
                    value.removeprefix("=") if value else next(lexer, "")
                )
                break

if "repo" in selected:
    sys.exit("Use the target repository checkout with the local review hook.")
print("head=" + selected.get("head", ""))
print("base=" + selected.get("base", ""))
PY
) || block "Could not verify the PR source and target flags."
source_branch=${selection%%$'\n'*}
source_branch=${source_branch#head=}
base=${selection##*$'\n'}
base=${base#base=}
branch=$(git symbolic-ref -q --short HEAD) || block "Check out the PR source branch."
[ "$source_branch" = "$branch" ] || block "Push the current branch, then use gh pr create --head $branch."

common=$(git rev-parse --path-format=absolute --git-common-dir)
reviews="$common/codex-reviews"
if ! head=$(git rev-parse --verify 'HEAD^{commit}' 2>/dev/null); then
  block "Commit the intended changes before requesting a Codex review."
fi

repo_info=$(gh repo view --json nameWithOwner,defaultBranchRef \
  --jq '[.nameWithOwner, .defaultBranchRef.name] | .[]') || block "Could not read the GitHub repository and default branch."
repository=${repo_info%%$'\n'*}
default_base=${repo_info##*$'\n'}
if [ -z "$base" ]; then
  base=$(git config --get "branch.$branch.gh-merge-base" || true)
  base=${base:-$default_base}
fi
git check-ref-format "refs/heads/$base" || block "Specify a valid target branch."

remote_branch_sha() {
  local path
  path=$(python3 -c 'from urllib.parse import quote; import sys; print(quote(sys.argv[1]))' "$1")
  gh api --jq '.object.sha' "repos/$repository/git/ref/heads/$path"
}

remote_head=$(remote_branch_sha "$source_branch") || block "Could not read the pushed source branch."
[ "$remote_head" = "$head" ] || block "Push the reviewed commit before opening the PR."
remote_base=$(remote_branch_sha "$base") || block "Could not read target branch $base."

skip="$reviews/$head.skipped"
if [ -f "$skip" ] && [ -s "$skip" ]; then
  exit 0
fi

merge_base=$(git merge-base "$head" "$remote_base" 2>/dev/null) ||
  block "Fetch the current target branch $base before requesting a review."
review="$reviews/$head.md"
if [ -f "$review" ] && awk -v expected="$merge_base" '
  NR == 1 && /^<!-- codex branch review:/ {
    for (i = 1; i <= NF; i++) if ($i == "merge_base=" expected) matched = 1
    next
  }
  /[^[:space:]]/ { body = 1; exit }
  END { exit !(matched && body) }
' "$review"; then
  exit 0
fi

skill="$HOME/.claude/skills/dev-workflow/scripts/codex-review.sh"
cat >&2 <<EOF
Blocked by dev-workflow: commit ${head:0:7} needs a Codex review against $base.
1. Run bash $skill branch $remote_base
2. Verify findings against code or tests. After fixes, rerun affected checks, update affected docs, and review the new commit.
3. Push the reviewed commit, then run gh pr create --head $branch --base $base.
Only if the user turned codex review off in this session:
  bash $skill skip "<the user's words>"
EOF
exit 2
