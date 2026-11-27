#!/usr/bin/env bash
# Ask Codex for a read-only review. Run from inside the repo or worktree.
#
#   bash codex-review.sh plan   <plan-file> [spec-file]
#   bash codex-review.sh branch <base-branch>
#   bash codex-review.sh skip   "<the user's words turning codex review off>"
#
# Reviews are saved under <git-common-dir>/codex-reviews/ (never committed,
# shared by all worktrees). A branch review is named <HEAD sha>.md. The
# PR hook (pr-needs-codex-review.sh) requires it for the current commit.
set -euo pipefail

usage() {
  echo 'usage: codex-review.sh plan <plan-file> [spec-file] | branch <base> | skip "<reason>"' >&2
  exit 64
}

require_clean_tracked() {
  local status
  status=$(git -C "$root" status --porcelain=v1 --untracked-files=no)
  if [ -n "$status" ]; then
    echo "Codex branch review requires a clean tracked worktree. Commit the intended changes and retry." >&2
    exit 1
  fi
}

root=$(git rev-parse --show-toplevel)
common=$(git rev-parse --path-format=absolute --git-common-dir)
dir="$common/codex-reviews"
mkdir -p "$dir"
head=$(git rev-parse HEAD)
now=$(date '+%Y-%m-%d %H:%M')
review_cli=(codex -a never exec -s read-only -c 'mcp_servers={}' -c 'notify=[]'
  --disable apps --disable plugins --disable hooks --ignore-rules)

cmd=${1:-}
[ -n "$cmd" ] || usage
shift

case "$cmd" in
  plan)
    [ $# -ge 1 ] || usage
    plan=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
    spec_line="No spec file was given."
    if [ $# -ge 2 ]; then
      spec=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
      spec_line="Spec (the authority the plan argues from): $spec"
    fi
    out="$dir/plan-$(basename "${plan%.md}")-$(date '+%Y%m%d-%H%M%S').md"
    prompt="You are reviewing an implementation plan before any code is written. You are read-only: do not edit files, do not use brainstorming, planning, or subagent skills, do not spawn agents.

Plan: $plan
$spec_line

Read the plan and the spec, and search the repository as needed. Report only material problems, most important first. Check, in this order:
1. Reuse: code, components, styles, or helpers that already exist in this repo and that the plan re-implements. Name the existing path.
2. Test value: acceptance scenarios or 'how this breaks' cases with no test; tests that would still pass if the behaviour broke (mock-only, mocking this repo's own modules, asserting a mock was called); an e2e test where a unit or integration test would catch the same bug.
3. Correctness: wrong or missing steps, task order, interface mismatches between tasks, contradictions with the spec.
4. Risk: data loss, security, migrations, external side effects.

For each finding give: severity (P0 to P3), the plan task it concerns, the problem in one or two sentences, and a concrete fix. If there is nothing material, say exactly: No material findings."
    (cd "$root" && "${review_cli[@]}" -o "$out" "$prompt" </dev/null >/dev/null 2>"$out.err") || {
      echo "codex plan review failed:" >&2; grep -v 'rmcp::transport' "$out.err" | tail -n 15 >&2; exit 1; }
    ;;
  branch)
    [ $# -eq 1 ] || usage
    require_clean_tracked
    base=$1
    base_commit=$(git rev-parse --verify --end-of-options "$base^{commit}")
    merge_base=$(git merge-base "$head" "$base_commit")
    out="$dir/$head.md"
    tmp_dir=$(mktemp -d "$dir/.branch-review.XXXXXX")
    trap 'rm -rf -- "$tmp_dir"' EXIT
    if ! (cd "$root" && "${review_cli[@]}" review --base "$base_commit" -o "$tmp_dir/result" </dev/null >/dev/null 2>"$tmp_dir/stderr"); then
      echo "Codex branch review failed:" >&2
      grep -v 'rmcp::transport' "$tmp_dir/stderr" | tail -n 15 >&2 || true
      exit 1
    fi
    if [ ! -s "$tmp_dir/result" ] || ! grep -q '[^[:space:]]' "$tmp_dir/result"; then
      echo "Codex branch review returned no findings report. Retry the review." >&2
      exit 1
    fi
    {
      printf '<!-- codex branch review: base=%s head=%s merge_base=%s date=%s -->\n' \
        "$base" "$head" "$merge_base" "$now"
      cat "$tmp_dir/result"
    } >"$tmp_dir/review.md"
    require_clean_tracked
    if [ "$(git -C "$root" rev-parse HEAD)" != "$head" ]; then
      echo "HEAD changed during the Codex branch review. Review the current commit." >&2
      exit 1
    fi
    mv "$tmp_dir/review.md" "$out"
    ;;
  skip)
    [ $# -eq 1 ] && [ -n "$1" ] || usage
    out="$dir/$head.skipped"
    printf 'codex review skipped at %s for HEAD %s\nuser said: %s\n' "$now" "$head" "$1" >"$out"
    ;;
  *) usage ;;
esac

rm -f "$out.err"
echo "review file: $out"
echo "---"
cat "$out"
