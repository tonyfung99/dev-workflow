#!/usr/bin/env bash
# List a PR's unresolved review threads and its CI state on the current head.
#   bash pr-threads.sh <pr-number> [--wait <minutes>] [--repo owner/name]
# --wait: first sleep until <minutes> have passed since the head commit was pushed,
#         so review bots (Codex connector, Cursor Bugbot) have time to post. Default 0.
# Exit 0: no unresolved threads, and CI finished green (or the repo runs no checks). Exit 1: threads open or CI not green.
# Exit 2: usage or GitHub error.
set -uo pipefail

pr="${1:-}"; shift || true
wait_min=0; repo=""
while [ $# -gt 0 ]; do
  case "$1" in
    --wait) wait_min="${2:?}"; shift 2 ;;
    --repo) repo="${2:?}"; shift 2 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done
[[ "$pr" =~ ^[0-9]+$ ]] || { echo "usage: pr-threads.sh <pr-number> [--wait <minutes>] [--repo owner/name]" >&2; exit 2; }
if [ -z "$repo" ]; then
  repo=$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null) || { echo "run inside the repo or pass --repo" >&2; exit 2; }
fi
owner=${repo%/*}; name=${repo#*/}

query='query($o:String!,$n:String!,$p:Int!){repository(owner:$o,name:$n){pullRequest(number:$p){
  headRefOid
  commits(last:1){nodes{commit{committedDate pushedDate statusCheckRollup{state}}}}
  reviewThreads(first:100){nodes{isResolved isOutdated
    comments(first:1){totalCount nodes{author{login} path line url body}}}}}}}'

fetch() { gh api graphql -f query="$query" -F o="$owner" -F n="$name" -F p="$pr"; }

if [ "$wait_min" -gt 0 ]; then
  data=$(fetch) || exit 2
  pushed=$(printf '%s' "$data" | python3 -c 'import json,sys
c=json.load(sys.stdin)["data"]["repository"]["pullRequest"]["commits"]["nodes"][0]["commit"]
print(c.get("pushedDate") or c["committedDate"])')
  remain=$(python3 -c 'import sys,datetime as d
t=d.datetime.fromisoformat(sys.argv[1].replace("Z","+00:00"))
left=t+d.timedelta(minutes=int(sys.argv[2]))-d.datetime.now(d.timezone.utc)
print(max(0,int(left.total_seconds())))' "$pushed" "$wait_min")
  [ "$remain" -gt 0 ] && { echo "waiting ${remain}s for review bots on PR $pr…"; sleep "$remain"; }
fi

data=$(fetch) || exit 2
printf '%s' "$data" | python3 -c '
import json, sys, re
pr = json.load(sys.stdin)["data"]["repository"]["pullRequest"]
ci = (pr["commits"]["nodes"][0]["commit"].get("statusCheckRollup") or {}).get("state") or "NONE"
open_ = [t for t in pr["reviewThreads"]["nodes"] if not t["isResolved"]]
head = pr["headRefOid"][:7]
print(f"PR head {head} · CI {ci} · unresolved threads {len(open_)}")
for t in open_:
    c = t["comments"]["nodes"][0]
    body = re.sub(r"<[^>]+>|!\[[^\]]*\]\([^)]*\)", "", c["body"]).replace("\n", " ").strip()
    tag = "outdated" if t["isOutdated"] else "current"
    replies = t["comments"]["totalCount"] - 1
    who, path, line, url = c["author"]["login"], c["path"], c["line"], c["url"]
    print(f"- [{tag}] {who} {path}:{line} replies={replies} :: {body[:160]}")
    print(f"  {url}")
# NONE: the repo runs no checks on this head, which counts as passing.
sys.exit(0 if not open_ and ci in ("SUCCESS", "NONE") else 1)
'
