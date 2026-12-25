# 0003: Inside Orca, Orca starts the delegated agents

Date: 2026-12-25 · Status: accepted

## Context

`scripts/agents.py` starts other agents as headless processes. Inside Orca, those runs
do not appear in the app, and the user cannot message or resume them. Orca can start and
supervise agents itself, but it starts them with full access, and it does not write the
review marker that `scripts/pr-needs-codex-review.sh` reads. A probe on Orca 1.4.322
showed that the PR hook does fire in Orca chats for Claude and Antigravity.

## Decision

In an Orca session, the controller starts plan review, test author, implementation, and
task review as Orca workers (`references/routing.md`, "Inside Orca"). The final branch
review stays on `agents.py run --base` or `codex-review.sh branch`. Routes, phases, and
hooks do not change. This is an instruction, not code.

## Alternatives rejected

- **An `orca:` route in `agents.py`, plus a `finish` command that writes the marker**: it
  puts the final review in Orca too and enforces the rules in code. It needs new state,
  locking, and a dependency on Orca's record format, and the final reviewer loses its
  read-only sandbox. Not worth it before the small version has had real use.
- **Orca for everything, with the PR hook removed**: loses the only enforced review gate.

## Consequences

Delegated work is visible and resumable in Orca, and the final gate is as strong as before.
The final review does not show as an Orca chat. One writer at a time, and reviewers that
do not edit, depend on the controller following the rule. Revisit if a controller breaks
those rules in real use, or if Orca adds read-only workers.
