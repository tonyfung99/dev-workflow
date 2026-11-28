---
name: dev-workflow
description: Use for design, test-first implementation, verification, review, and documentation in Codex, Claude Code, or another coding agent. Use when starting a feature, refactor, or bug fix that needs a design choice, configuring dev-workflow delegation, or setting the Claude Code "codex review" or "codex dev" switches.
---

# Dev Workflow

Use the phases below for development. The controller is the agent in the
current conversation. It owns the plan, worktree, verification, and final
report, even when another agent writes code or reviews it.

- **Claude Code:** read [Claude Code integration](references/claude-code.md).
- **Codex or another coding agent:** run the phases with the host's planning,
  editing, shell, and Git tools. Use optional skills where available. Follow
  the repo's workflow requirements on every host.
- **Delegation:** read [routing](references/routing.md) to load the current
  session overrides and host profile. Session choices take precedence.
  Without either, Codex and other hosts work locally and label their own
  review as self-review. Claude Code has its own defaults.

Handle `dev-workflow setup` (including `--session codex-only` and `--repo`) and
`dev-workflow status` before the starting checks. Follow the matching routing
procedure and finish the command without starting a development task.

Track one checklist item per phase. Use the host's task tracker when available.

## Starting

Before Phase 0, check two things, in this order:

1. **Is this folder a git repo?** If not, say so in one line. Ask for the
   repo path, or offer to run `git init` here for a new project.
2. **Is there a task?** If the user gave none, ask one open question in
   plain words: "What do you want to build, and why?" Give no menu of task
   types.

If both are missing, ask both in one short message. Show the active routing
and any host switches at the top of the plan in Phase 2.

## Phase 0: Context and setup

Read the repo's `AGENTS.md` (or `CLAUDE.md`): commands, capability map, docs
map, risky paths. If there is no capability map, scan the repo's shared
modules (`lib/`, `utils/`, `components/`, `packages/`, styles, design tokens)
for two minutes and keep the list in mind.

**Setup check.** The later phases need three things in the repo:

| Missing | Used by |
|---|---|
| A repo guide in `AGENTS.md` (commands, capability map, docs map, risky paths) | Phases 1–2: the reuse search |
| `docs/decisions/` | Phase 6: decision records |
| `docs/explainer/index.html` | Phase 6: the explainer refresh |

If any are missing, name them in one line and offer once to set them up as
part of this task. If the user says yes:
- Write the repo guide now from `templates/repo-AGENTS.md`, filled in from
  your scan. Commit it on its own before the task's first commit.
- `docs/decisions/` is created with the first decision record in Phase 6.
- Build the first explainer in Phase 6 with `refresh-explainer`.

If the user says no, carry on. Phase 6 skips what is missing. Do not offer
again in this session. Where the repo's own `AGENTS.md` sets other doc rules,
follow those as well.

## Phase 1: Brainstorm

Establish the goal, constraints, and likely approach before planning. The
short or full design must include these three sections:

```markdown
## Reuses
- `path/to/module` — what this change uses or extends it for
(or) None found. Searched: <capability map, grep terms, folders>

## Acceptance scenarios
1. <user does X> → <user sees Y>      (test level: unit | integration | e2e)

## How this breaks
- Second actor: <two users / two tabs / two jobs at once> → <expected>
- Twice: <repeat, retry, second lap> → <expected>
- Negative: <what must NOT happen> → <expected>
- Real environment: <browser, shipped bundle, deployed config> → <expected>
(Write "n/a — <why>" for a line that cannot happen, e.g. pure logic has no real environment.)
```

Use the risky paths in the repo guide to identify any existing behaviour this
change must preserve. Put each affected invariant in Acceptance scenarios and
name the existing test that covers it, or specify the regression test to add.
For a repo that defines where to verify an invariant, use that entry point.

Each scenario and how-this-breaks line gets one test, at the cheapest level
that would catch the bug. Choose e2e only when the behaviour exists only in a
real browser: a flow across the page and storage or the server, a browser
API, layout, or a second tab. Logic that a unit or integration test can reach
does not get an e2e test.

## Phase 2: Plan

Write an ordered plan with file paths, acceptance checks, and executors. Add
these three lines below each task's `**Files:**` block:

```markdown
**Reuses:** `path` — what for   (or: none — searched <what>)
**Tests:** <scenario / how-this-breaks lines this task pins, each with its level>
**Executor:** <current | native | claude | codex> — <one-line reason>
```

- **Task 1 is always the test task.** Pin the design's scenarios and
  how-this-breaks list at the chosen test levels before implementation. Add
  failing tests for new or unfixed behaviour. Reuse relevant tests for
  behaviour that already works and must be preserved. Run those tests as a
  baseline and again in Phase 4. Later tasks make the new tests pass.
- Run the configured plan review before showing the plan. Resolve findings
  or give a reason for rejecting them. Report who reviewed it and whether
  review was independent, self-review, unavailable, or off. Get the user's
  approval before implementation. An already approved, still-current plan is
  enough.

## Phase 3: Implement

Work on one approved task at a time in the active worktree. For a delegated
task, provide only the task, acceptance checks, files, and relevant context.
Review the returned diff against the plan and run the checks yourself. Use
the configured task reviewer before moving to the next task.

Confirm Task 1's new tests fail for the expected behaviour and record the
baseline for existing tests. Run browser checks on the host that can access
the app. Record each task's actual executor, result, and any fallback.

## Phase 4: Verify

Verify the change with fresh evidence:
- Run the tests that cover the branch's changes: the tests the tasks name,
  plus the existing tests of the modules the branch changed. Do not run the
  whole suite; CI does that. Read the output.
- Write one line: `Ran: <what>. Not run: <what>, because <why>.`
- User-visible change: drive the real app through its main scenario once
  with a browser or Playwright if the host can access the app. Save the
  screenshot to `<workspace>/evidence/`. If blocked, record why.

## Phase 5: Review

For changes that touch a risky path in the repo guide or affect a guarantee
enforced across modules, use the existing review to check that guarantee:

- Give the reviewer the approved requirement and its constraints. Have them
  describe the expected state and side effects after success, rejection, or
  partial failure, where relevant. If a fresh reviewer can receive a follow-up,
  capture their expectations before sharing the implementation or diff. For a
  one-brief review, include the controller's expectations alongside the diff
  and label who wrote them.
- Trace the normal entry point through the affected code to those outcomes.
  Read the test assertions and use the run results to identify which outcomes
  were exercised.
- Record any mismatch or missing evidence with code and test references. Fix
  it within the approved scope or hand it off through the repo's issue tracker.

1. Review the whole branch for correctness, reuse, and unnecessary duplication.
2. Verify substantive findings against the code and relevant tests before
   fixing them. Record why you reject other findings.
3. After a review fix changes behaviour, tests, or runtime configuration, rerun
   affected Phase 4 checks. Update the `Ran / Not run` line and refresh any
   affected browser evidence.

## Phase 6: Docs

- **Decision record:** one file per decision a later reader would question
  (a library choice, a data shape, a trade-off). Use
  `templates/decision-record.md` in `docs/decisions/`. Never edit an old one.
  Supersede it with a new one that links back.
- **Capability map:** one line per new reusable module, component, or style.
- **Explainer:** if the repo has `docs/explainer/`, or the user accepted
  setup in Phase 0, use the repo's `refresh-explainer` skill where available.
  If the host cannot invoke it, read and follow its repository instructions.
  If no explainer instructions exist, follow the repo's docs rules and report
  any refresh left pending. For affected guarantees, check the current code
  path and the verification evidence.
- No other docs. Do not update old specs or plans. They are history.

## Phase 7: Finish

Follow the repo's finish and merge rules:

1. Complete Phase 6 and commit the intended implementation, tests, and docs.
   Rerun any affected Phase 4 checks if a later change invalidated the evidence.
2. Run the configured final branch review for the committed HEAD. Supply the
   base, HEAD SHA, diff, spec, and verification evidence. Verify substantive
   findings against the code and relevant tests before fixing them. Record why
   you reject other findings.
3. If a review fix changes the branch, rerun affected Phase 4 checks, update
   affected Phase 6 docs, commit the changes, and review the new HEAD. Repeat
   until the review covers the commit going into the PR, subject to the repo's
   review rules.
4. Use the Git or GitHub tools the host provides when authorized. Confirm the
   review evidence matches the pushed PR head and the selected comparison
   base before opening the PR.

The PR body includes:
- scenario → test mapping, with each test's level and the affected repo
  invariants it covers,
- the `Ran / Not run` line from Phase 4,
- the evidence screenshots (or their paths),
- the actual reviewer, reviewed commit SHA, findings disposition, and any
  independent review still needed. Report skipped or unavailable review
  explicitly. Follow the repo's review rules when preparing a draft or ready
  PR.

## Red flags

| Thought | Reality |
|---|---|
| "We can add the tests at the end" | Task 1 pins the behaviour before implementation. |
| "A browser test is always stronger" | Use the cheapest level that catches the bug. |
| "A delegated report means the task passed" | The controller checks the actual diff and test output. |
| "The current agent reviewed its own work, so review was independent" | Record self-review explicitly. |
| "Nothing reusable exists" | Document the search and the relevant modules. |

## Files

- `scripts/agents.py` stores profiles and runs explicitly configured external agents.
- `scripts/codex-task.sh`: run or resume Codex for one SDD task.
- `scripts/codex-review.sh`: plan review, branch review, or skip marker.
- `scripts/pr-needs-codex-review.sh`: the PreToolUse hook on `gh pr create`.
- `templates/repo-AGENTS.md`: per-repo guide (commands, capability map, docs map, risky paths).
- `templates/decision-record.md`: decision record shape.
