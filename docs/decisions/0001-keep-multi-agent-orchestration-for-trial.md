# 0001: Keep multi-agent CLI orchestration in the skill for a live trial

Date: 2026-12-03 · Status: accepted

## Context

`dev-workflow` currently combines two distinct responsibilities: (1) an
agent-agnostic engineering workflow (task sizing, reuse search, failure-mode
specs, test-first Task 1, verification evidence, and honest review attribution),
and (2) multi-CLI orchestration across Codex, Claude Code, Antigravity (`agy`),
and `acpx`, plus `PreToolUse` PR hooks for three hosts. Each CLI has different
headless flags, sandbox/shell capabilities (e.g., Codex reviewers get a
read-only shell while Claude and `agy` reviewers read files without a shell),
and hook schemas, which makes maintaining adapters inside a skill relatively
heavy and brittle.

## Decision

Keep the current multi-host orchestration and universal PR review hook across
Codex, Claude Code, and `agy` (`scripts/agents.py`,
`scripts/pr-needs-codex-review.sh`, `templates/agy-hooks.json`,
`templates/codex-hooks.json`) for a real-world trial before simplifying. Use
`--base` on `agents.py run ... branch-review` so any configured reviewer can
satisfy the PR hook uniformly across all three controller hosts.

## Alternatives rejected

- **Replace direct CLI adapters with `acpx` only now**: `acpx` unifies
  invocation, but ACP permission flags only gate protocol-routed tools and still
  require an external OS/container read-only wrapper
  (`DEV_WORKFLOW_ACPX_REVIEW_SANDBOX`) for safe reviews.
- **Strip out external delegation and keep only native subagents now**: loses
  cross-model review before we test how useful multi-agent routing feels in
  daily work.

## Consequences

- Easy: test any combination of Codex, Claude Code, and `agy` as controller,
  worker, or reviewer with a consistent PR review gate.
- Hard: flag or hook-schema changes in any of the three CLIs require updating
  and re-testing `scripts/agents.py` or `scripts/pr-needs-codex-review.sh`, and
  review briefs must include the diff so shell-less reviewers (`claude`, `agy`)
  behave identically to Codex.
- Revisit when: CLI drift causes repeated breakage, or trial usage shows that
  native subagents (`codex-only` / `agy-only` / Claude subagents) plus a single
  thin cross-model branch reviewer covers real work with far less surface area.
