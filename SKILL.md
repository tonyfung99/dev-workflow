---
name: dev-workflow
description: Use when starting development work in a repository (a feature, a behaviour change, a refactor, or a bug fix that needs a design choice), before brainstorming or planning, and when the user sets the "codex review" or "codex dev" switches.
---

# Dev Workflow

One workflow for all development. Superpowers skills run each phase. This
skill adds four things at fixed points: reuse of existing code, tests that
catch real bugs, Codex as a second model, and docs that match the code.

**Codex is part of the default flow.** `codex review` is `on` and `codex dev`
is `auto` unless the user turned them off in this session. Silence about
Codex means the defaults apply. Never wait for the user to mention Codex.

Create one todo per phase below, and keep them through the session.

## Starting

Before Phase 0, check two things, in this order:

1. **Is this folder a git repo?** If not, say so in one line. Ask for the
   repo path, or offer to run `git init` here for a new project.
2. **Is there a task?** If the user gave none, ask one open question in
   plain words: "What do you want to build, and why?" Give no menu of task
   types.

If both are missing, ask both in one short message. Do not show the switch
status here. The switches appear once, at the top of the plan (Phase 2).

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

Use `superpowers:brainstorming`. The design doc, short or full, MUST contain
these three sections in addition to what brainstorming asks for:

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

Use `superpowers:writing-plans`. Add these three lines to EVERY task, under
its `**Files:**` block:

```markdown
**Reuses:** `path` — what for   (or: none — searched <what>)
**Tests:** <scenario / how-this-breaks lines this task pins, each with its level>
**Executor:** claude | codex — <one-line reason>
```

- **Task 1 is always the test task.** Pin the design's scenarios and
  how-this-breaks list at the chosen test levels before implementation. Add
  failing tests for new or unfixed behaviour. Reuse relevant tests for
  behaviour that already works and must be preserved. Run those tests as a
  baseline and again in Phase 4. Later tasks make the new tests pass.
- **Executor rules** (`codex dev: auto`):
  - Task 1 (acceptance tests) → `codex`. A different author than the code.
  - A brief with exact interfaces, about 1 to 3 files, no design judgment →
    `codex`.
  - Crosses many modules, needs this conversation's context, debugging, or
    UI that needs design judgment → `claude`.
  - Its done-check is a browser or e2e test the implementer must iterate
    against → `claude`. Codex's sandbox cannot launch a browser (macOS
    denies Chromium a Mach port) or reliably open a local port. Task 1 is
    the exception: writing the tests needs no browser, and the controller
    confirms they fail.
  - `codex dev: off` → every task `claude`.
- **Codex plan review** (`codex review: on`). After the plan is written and
  before the user sees it:
  1. Run `bash <this skill>/scripts/codex-review.sh plan <plan-file> <spec-file>`
     with Bash `run_in_background` (about 1 to 3 minutes).
  2. For each finding: fix the plan, or reject it with a one-line reason.
  3. Show the user the plan with these two lines at the top:
     `Switches: codex review <on|off>, codex dev <auto|off>`
     `Codex plan review: N findings — A fixed, R rejected (<reasons>)`.

  Plan approval stays the user's gate.

## Phase 3: Implement

Use `superpowers:subagent-driven-development` as written. Only the dispatch
step changes, and only for tasks marked `Executor: codex`:

1. Make the brief with SDD's `task-brief` script, as usual.
2. Write the dispatch file `<workspace>/task-N-dispatch.md`: the body of
   SDD's `implementer-prompt.md`, filled in exactly as for a Claude subagent
   (brief path, context, report path).
3. Run it with Bash `run_in_background`:
   `bash <this skill>/scripts/codex-task.sh run <worktree> <dispatch-file> <report-file>`
   It prints Codex's status (DONE / DONE_WITH_CONCERNS / BLOCKED /
   NEEDS_CONTEXT) and the commit the script made for it. Codex never runs
   git; its sandbox can refuse git writes. Handle the status as SDD says.
4. **Controller runs the browser tests, if any.** Codex cannot run e2e
   tests. If a Codex task wrote or changed e2e tests, run only those files
   yourself and append the command and result to its report file. A task
   with no e2e change needs no browser run. For Task 1, confirm that each new
   test for a feature or fix fails for the intended behaviour, and record the
   baseline result of existing tests for unchanged behaviour. A wrong failure
   reason is a review finding for the fix loop.
5. Run the normal task review (review package + task reviewer). A Codex task
   is reviewed by a Claude subagent, so it gets the other model's eyes.
6. Fix rounds 1 to 3: write the findings to a file, then
   `bash <this skill>/scripts/codex-task.sh resume <report-file> <findings-file>`.
   Rounds 4 and 5 go to a Claude subagent, as SDD's escalation rule says.
7. **Fallback:** a non-zero exit, no status, a run over 15 minutes, or a
   second BLOCKED / NEEDS_CONTEXT → re-dispatch the task to a Claude
   subagent. Ledger: `Ruling: Task N moved codex→claude — <why>`.
8. Completion ledger line names the executor:
   `Task N: complete (codex, commits <a>..<b>, review clean)`.

Tasks still run one at a time in one worktree. Never run a Codex task and a
Claude implementer at the same time.

## Phase 4: Verify

Use `superpowers:verification-before-completion`, then:
- Run the tests that cover the branch's changes: the tests the tasks name,
  plus the existing tests of the modules the branch changed. Do not run the
  whole suite; CI does that. Read the output.
- Write one line: `Ran: <what>. Not run: <what>, because <why>.`
- User-visible change: drive the real app through its main scenario once
  (browser tool or Playwright MCP). Save the screenshot to
  `<workspace>/evidence/`.

## Phase 5: Review

1. SDD's whole-branch final review, as written.
2. Run the `simplify` skill on the branch diff (reuse and duplication). It
   reads the session's working directory, so when the work is in another
   worktree, pass it the path and `git diff <base>...HEAD` from there.
3. `codex review: on` → `bash <this skill>/scripts/codex-review.sh branch <base>`
   with Bash `run_in_background`.
4. Triage Codex's findings with `superpowers:receiving-code-review`. Fix what
   holds up. Note each rejected finding with a one-line reason.
5. Fixes after the Codex review do not need a second Codex run. If a review
   fix changes behaviour, test coverage, or runtime configuration, rerun the
   affected Phase 4 checks. Update the `Ran / Not run` line and refresh any
   affected browser evidence.

## Phase 6: Docs

- **Decision record:** one file per decision a later reader would question
  (a library choice, a data shape, a trade-off). Use
  `templates/decision-record.md` in `docs/decisions/`. Never edit an old one.
  Supersede it with a new one that links back.
- **Capability map:** one line per new reusable module, component, or style.
- **Explainer:** if the repo has `docs/explainer/`, or the user accepted
  setup in Phase 0, run the `refresh-explainer` skill. For affected guarantees,
  check the current code path and use the verification evidence when deciding
  what the explainer can claim.
- No other docs. Do not update old specs or plans. They are history.

## Phase 7: Finish

Use `superpowers:finishing-a-development-branch`. If any later change
invalidates earlier verification, rerun the affected Phase 4 checks and update
its evidence before opening the PR.

The PR body includes:
- scenario → test mapping, with each test's level and the affected repo
  invariants it covers,
- the `Ran / Not run` line from Phase 4,
- the evidence screenshots (or their paths),
- the line `Codex review: N findings — A fixed, R rejected (<reasons>)`.

A hook blocks `gh pr create` until Codex has reviewed the branch. If the user
turned `codex review` off in this session, record it first:
`bash <this skill>/scripts/codex-review.sh skip "<the user's words>"`.

## Red flags

| Thought | Reality |
|---|---|
| "The user never mentioned Codex, so I won't use it" | The defaults are on. Only the user's words turn them off. |
| "The plan is small, a Codex review is overkill" | `codex review: on` means every plan. It takes 1 to 3 minutes. |
| "SDD's final review passed, Codex adds nothing" | Codex is a different model. A second view is the point. |
| "Time is short, I'll put the tests in a last task" | Task 1 is the tests. Tests at the end check the code you wrote, not the behaviour you need. |
| "Codex is slow, I'll implement its task myself" | Use the fallback rule and write a ruling. The controller never implements. |
| "It touches the UI, so every scenario gets an e2e test" | Use the cheapest level that catches the bug. E2E only for what only a browser shows. |
| "I'll run the full suite to be safe" | Run what covers the change. CI runs the rest. Say what you did not run. |
| "Nothing reusable exists" (without a search) | `Reuses:` needs the search you did. |
| "I'll write the skip marker to get past the hook" | Only when the user turned review off. Quote their words. |

## Files

- `scripts/codex-task.sh`: run or resume Codex for one SDD task.
- `scripts/codex-review.sh`: plan review, branch review, or skip marker.
- `scripts/pr-needs-codex-review.sh`: the PreToolUse hook on `gh pr create`.
- `templates/repo-AGENTS.md`: per-repo guide (commands, capability map, docs map, risky paths).
- `templates/decision-record.md`: decision record shape.
