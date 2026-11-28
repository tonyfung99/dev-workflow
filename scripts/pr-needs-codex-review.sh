#!/usr/bin/env bash
# Claude Code PreToolUse hook (matcher: Bash).
# Checks a pushed, same-repository PR before `gh pr create`.
# A review must cover its exact head and merge base. An explicit skip covers its head.
# Every other command passes untouched.
set -uo pipefail

block() {
  echo "Blocked by dev-workflow: $*" >&2
  exit 2
}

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
segment='(^|&&|;|\||'$'\n'')[[:space:]]*'
create='pr[[:space:]]+create([[:space:]]|$)'
assignment='[[:alpha:]_][[:alnum:]_]*=("[^"]*"|'"'"'[^'"'"']*'"'"'|[^[:space:]]*)[[:space:]]+'
inline_env_re="${segment}(env[[:space:]]+)?(${assignment})+gh[[:space:]]+${create}"
global_repo_re="${segment}gh[[:space:]]+(-R[[:space:]]*|--repo(=|[[:space:]]+))[^[:space:]]+[[:space:]]+${create}"
if [[ "$cmd" =~ $inline_env_re || "$cmd" =~ $global_repo_re ]]; then
  block "Use direct gh pr create from the checkout with its GitHub environment already set."
fi
run_re="${segment}gh[[:space:]]+${create}"
[[ "$cmd" =~ $run_re ]] || exit 0
match=${BASH_REMATCH[0]}
prefix=${cmd%%"$match"*}
arguments=${cmd#*"$match"}
dir=$(field '.cwd')

# Follow a leading `cd DIR &&` in the command.
re='^[[:space:]]*cd[[:space:]]+("[^"]+"|'"'"'[^'"'"']+'"'"'|[^[:space:]&;]+)[[:space:]]*$'
if [[ -n "${prefix//[[:space:]]/}" ]]; then
  [[ "$match" == '&&'* && "$prefix" =~ $re ]] ||
    block "Run PR creation as a separate command."
  d=${BASH_REMATCH[1]}
  case "$d" in
    \"*\") d=${d#\"}; d=${d%\"} ;;
    \'*\') d=${d#\'}; d=${d%\'} ;;
    \~|\~/*) d=${d/#\~/$HOME} ;;
  esac
  case "$d" in
    *'$'*|*'`'*|*'\'*|*'*'*|*'?'*|*'['*) block "Run PR creation directly from the checkout." ;;
  esac
  case "$d" in /*) dir=$d ;; *) dir="$dir/$d" ;; esac
fi

cd "$dir" 2>/dev/null || block "Run PR creation directly from the source checkout."
git rev-parse --git-dir >/dev/null 2>&1 || block "Run PR creation from a Git worktree."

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
[ -n "$base" ] || block "Specify the target explicitly with gh pr create --head $branch --base <target>."
git check-ref-format "refs/heads/$base" || block "Specify a valid target branch."

common=$(git rev-parse --path-format=absolute --git-common-dir)
reviews="$common/codex-reviews"
if ! head=$(git rev-parse --verify 'HEAD^{commit}' 2>/dev/null); then
  block "Commit the intended changes before requesting a Codex review."
fi

repo_args=(repo view --json nameWithOwner,url --jq '[.nameWithOwner, .url] | .[]')
if [ -n "${GH_REPO:-}" ]; then
  repo_args+=(-- "$GH_REPO")
fi
repo_info=$(gh "${repo_args[@]}") || block "Could not read the GitHub repository."
repository=${repo_info%%$'\n'*}
repo_url=${repo_info##*$'\n'}
hostname=$(python3 -c 'from urllib.parse import urlsplit; import sys; print(urlsplit(sys.argv[1]).hostname or "")' "$repo_url")
[ -n "$hostname" ] || block "Could not verify the GitHub hostname."

remote_branch_sha() {
  local path
  path=$(python3 -c 'from urllib.parse import quote; import sys; print(quote(sys.argv[1]))' "$1")
  gh api --hostname "$hostname" --jq '.object.sha' "repos/$repository/git/ref/heads/$path"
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
