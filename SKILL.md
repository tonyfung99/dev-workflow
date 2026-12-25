---
name: dev-workflow
description: Route development tasks by scope and risk, then implement, verify, review, and document them in Codex, Claude Code, Antigravity (agy), or another coding agent. Use for features, refactors, bug fixes, explicit dev-workflow commands, and configuring delegation or host switches.
---

# Dev Workflow

Use the phases below for development. The controller is the agent in the
current conversation. It owns the plan, worktree, verification, and final
report, even when another agent writes code or reviews it.

- **Claude Code:** read [Claude Code integration](references/claude-code.md).
- **Antigravity (`agy`):** read [Antigravity integration](references/agy.md).
- **Codex or another coding agent:** run the phases with the host's planning,
  editing, shell, and Git tools. Use optional skills where available. Follow
  the repo's workflow requirements on every host.
- **Delegation:** read [routing](references/routing.md) to load the current
  session overrides and host profile. Session choices take precedence.
  Without either, Codex, `agy`, and other hosts work locally and label their own
  review as self-review. Claude Code has its own defaults. In an Orca session
  (`ORCA_AGENT_SESSION_ID` or `ORCA_TERMINAL_HANDLE` is set), Orca starts the agents for every stage except
  the final branch review. Follow [Inside Orca](references/routing.md#inside-orca).

Handle `dev-workflow setup` (including `--session codex-only`,
`--session agy-only`, and `--repo`) and
`dev-workflow status` before the starting checks. Follow the matching routing
procedure and finish the command without starting a development task.

For `dev-workflow create-verification-skill` or
`dev-workflow maintain-verification-skill`, follow the named procedure in
[verification skills](references/verification-skills.md). For
`dev-workflow refresh-explainer`, follow [explainer refresh](references/explainer.md).
These commands can run on their own. Apply repo review and delivery rules.

## Starting

Before Phase 0, check two things, in this order:

1. **Is this folder a git repo?** If not, say so in one line. Ask for the
   repo path, or offer to run `git init` here for a new project.
2. **Is there a task?** If the user gave none, ask one open question in
   plain words: "What do you want to build, and why?" Give no menu of task
   types.

If both are missing, ask both in one short message.

## Choose the path

Read the repo guide and inspect the likely entry point and checks before
classifying the task. State the path and its reason in one line.

- **Fast:** the outcome and approach are clear, the change is local and easy
  to reverse, and a targeted check can prove it. State the expected outcome
  and check in one or two lines, then edit directly in the current session.
  Add a focused regression test for a behavior change when existing tests do
  not catch it. Skip Phase 0's setup offer, Phases 1–3 (spec, plan, delegation,
  per-task review), and extra reference files (`routing.md`,
  `pstack-principles.md`, `explainer.md`, and host guides) unless a specific
  principle, affected doc, or PR review/hook gate applies. Run Phases 4–5 and
  follow repo finish rules. Use Phase 6 only for docs affected by the change
  and Phase 7 for authorized delivery. Keep required PR review and any
  registered gate.
- **Full:** use Phases 0–7 when scope or behavior is unclear, design choices
  matter, changes cross contracts or subsystems, or the repo flags the surface
  as risky. Changes to access, data integrity, migrations, or concurrency can
  qualify even if the diff is one line. Track one item per applicable phase.
  Show effective agent routes and host switches at the top of the plan.

If new information invalidates the fast criteria, stop further edits, retain
the diff for inspection, and switch to the full path before continuing.
Follow any stronger repo requirements on either path. For multi-step work,
consult the [pstack principles index](references/pstack-principles.md). On a
fast task, load it only if a principle would inform a concrete decision.

## Phase 0: Context and setup

Read the repo's `AGENTS.md` (or `CLAUDE.md`): commands, capability map, docs
map, risky paths. If there is no capability map, scan the repo's shared
modules (`lib/`, `utils/`, `components/`, `packages/`, styles, design tokens)
for two minutes and keep the list in mind.

**Setup check.** The later phases need three things in the repo:

| Missing | Used by |
|---|---|
| A repo guide in `AGENTS.md` (commands, capability map, docs map including `docs/explainer/index.html`, risky paths) | Phases 1–2: reuse search; Phase 6: docs triggers |
| `docs/decisions/` | Phase 6: decision records |
| `docs/explainer/index.html` (and `.agents/skills/refresh-explainer/SKILL.md` if repo-local) | Phase 6: the explainer refresh |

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

Establish the goal, constraints, and likely approach before planning. Apply
the drill from `grill-me` when unresolved decisions could change the design:
read the code, tests, and prior decisions first. Ask about the highest-impact
unresolved branch, give a recommendation and its trade-off, then use the
answer to resolve dependent questions. Stop when remaining choices can be
made within the agreed scope. Capture the decisions and acceptance criteria
in this design and reuse them in Phase 2. If the design is already settled,
move straight to the plan.

Write or update the repo's spec for the change. Reuse an existing spec if it
already captures the approved behavior. Keep the goal, scope, constraints,
and decisions there. Include these three sections:

```markdown
## Reuses
- `path/to/module` — what this change uses or extends it for
(or) None found. Searched: <capability map, grep terms, folders>

## Acceptance scenarios
1. <user does X> → <user sees Y>      (test level: unit | integration | e2e)

## How this breaks
- Second actor: <two users / two tabs / two jobs at once> → <expected>
- Twice: <repeat, retry, second lap, a second turn in the same session> → <expected>
- Negative: <what must NOT happen> → <expected>
- Real environment: <browser, shipped bundle, deployed config, real model, production-size data> → <expected>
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

A test calls the entry point production calls. If a test needs a helper to
build the input or reset state, production must call the same helper. A
test-only helper hides the bug where production skips that step.

## Phase 2: Plan

Write an ordered plan with file paths, acceptance checks, and executors. Add
these three lines below each task's `**Files:**` block:

```markdown
**Reuses:** `path` — what for   (or: none — searched <what>)
**Tests:** <scenario / how-this-breaks lines this task pins, each with its level>
**Executor:** <current | native | claude | codex | agy | acpx:NAME> — <one-line reason>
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

Collect fresh evidence for both the task's acceptance criteria and the repo's
standing checks. Use the repo guide and feature map to select exact commands.
Run the relevant existing tests, new regression tests, and required checks.
Read their output. Leave the rest of the suite to CI unless the repo requires
it locally or the change needs it.

For behavior that needs a running app, first look for the repo's executable
verification skill or test harness. A direct, repeatable check is enough when
it can prove the expected outcome. If no targeted check can prove a fast-path
change, move to the full path. Drive the affected UI, API, or CLI entry points
and assert the resulting behavior and relevant side effects. Capture
the action and its result. A screenshot can supplement these assertions.
See [verification skills](references/verification-skills.md) for creating
missing coverage and maintaining a verifier when a feature changes.

**Features that call a model.** A test with a scripted or fake model proves
the plumbing, not the behaviour. When a change touches a prompt, a tool the
model calls, an output check, model settings, or the agent loop, run the real
model through the production entry point. Use the repo's live check if it has
one; if not, add the smallest one to the plan. Cover:
- a conversation of several turns, where later turns depend on earlier ones;
- production-size data, so tool results reach their real size;
- each language the users write in.

Record the pass rate and the tokens and cost per call. A pass rate under the
repo's bar, or a cost over its ceiling, fails the check. Run it before Phase 5:
a fix that a demo finds after the final review is an unreviewed fix.

Keep one verification record for review and delivery. Record the checked
revision (or diff), scenario, exact command, observed result, and evidence
location if any. Report each check as passed, failed, or blocked and give
the reason for blocked checks. A failed or blocked required check prevents
reporting the change as verified and ready. Follow the repo's draft rules.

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
   affected Phase 4 checks and update the shared verification record.

## Phase 6: Docs

- **Decision record:** one file per decision a later reader would question
  (a library choice, a data shape, a trade-off). Use
  `templates/decision-record.md` in `docs/decisions/`. Never edit an old one.
  Supersede it with a new one that links back.
- **Capability map:** one line per new reusable module, component, or style.
- **Explainer:** when `docs/explainer/index.html` exists (or the user accepted
  setup in Phase 0), check whether the branch adds or changes an architecture
  component, route/entry point, module, key flow, external provider, or
  load-bearing decision. If yes, follow [explainer refresh](references/explainer.md).
  If no, record a one-line skip reason (e.g., `Explainer: skipped — local bugfix,
  no architecture/flow/decision change`) so the refresh is never silently omitted.
- No other docs. Do not update old specs or plans. They are history.

## Phase 7: Finish

Follow the repo's finish and merge rules. Resume this phase whenever you
change an open PR's branch, including follow-up requests in a later turn
and docs-only commits. For a status-only request, compare the actual pushed
PR HEAD and comparison base with the review record. Report whether the
review is complete and still applies.

1. Complete applicable Phase 6 work and commit the intended implementation,
   tests, and docs. Rerun affected Phase 4 checks if a change invalidated
   their evidence.
2. Check for a completed final review covering the committed HEAD and
   comparison base. Reuse it only if required findings are resolved. If the
   review is missing, stale, or incomplete, run or resume the configured
   review when available. Record a permitted off or skip decision. For a
   review, supply the base, HEAD SHA, diff, spec, and
   verification evidence. Verify substantive findings before fixing them
   and record why you reject other findings.
3. If a fix changes the branch again, rerun affected checks, update affected
   docs, commit, and repeat the review check.
4. Before updating an already-ready PR branch, confirm that required final
   review covers the commit and comparison base you intend to push. If it
   is pending or unavailable, hold the update and report the blocker. A
   draft PR can hold work in progress where the repo allows it. Before
   opening a ready PR, marking a draft ready, or reporting a PR ready,
   verify that review covers the actual pushed HEAD and comparison base, or
   record an off or skip decision that meets the repo's rules.
5. **The PR's own review threads gate the finish.** After every push to an
   open PR (the first push included), wait for the review bots, then run
   `bash <skill>/scripts/pr-threads.sh <pr> --wait 10`. It lists every
   unresolved review thread and the CI state on the head. For each thread:
   - verify it against the code;
   - fix the real ones, with a test for a data, guard or permission bug;
   - reply with the fix commit or the reason it is not a bug;
   - resolve the thread.

   Push, then run the script again. Repeat until it exits 0: no unresolved
   threads, and CI green on the head. Stop the task here, not earlier. Do
   not report the PR as ready, hand it back, or end the task while any
   thread is unresolved or CI is red. Threads from a human reviewer get a
   reply; resolve them only when the fix is in or the reviewer agrees. If
   you cannot settle a thread (it needs a product decision, or the bot is
   wrong and the reason is not clear-cut), report that thread to the user
   and leave it open.

The PR body includes:
- scenario → test mapping, with each test's level and the affected repo
  invariants it covers,
- the verification record from Phase 4, including any failed or blocked checks,
- any screenshots captured (or their paths),
- the actual reviewer, reviewed commit SHA, comparison base, findings disposition, and any
  independent review still needed. Report skipped or unavailable review
  explicitly. Follow the repo's review rules when preparing a draft or ready
  PR.

## Red flags

| Thought | Reality |
|---|---|
| "We can add the tests at the end" | Task 1 pins the behaviour before implementation. |
| "A browser test is always stronger" | Use the cheapest level that catches the bug. |
| "The scripted-model tests pass, so the AI feature works" | They prove the plumbing. Run the live check on the real model before the final review. |
| "The test helper sets up the turn, so the turn works" | Production must call that helper too. Test through the production entry point. |
| "A delegated report means the task passed" | The controller checks the actual diff and test output. |
| "The current agent reviewed its own work, so review was independent" | Record self-review explicitly. |
| "Nothing reusable exists" | Document the search and the relevant modules. |
| "The explainer citation check passed, so the explainer is current" | Citation checks only catch deleted symbols, not new modules, flows, or decisions. Check the Phase 6 triggers. |
| "The PR is open, so the task is done" | Review bots post minutes later. Run `pr-threads.sh --wait 10`; the task ends at zero unresolved threads and green CI. |
| "That bot comment is minor, I'll leave it" | Every thread gets a fix or a reasoned reply, then gets resolved. |
| "I should run the full 7-phase ceremony for a small local fix" | If it meets Fast criteria, stay on Fast: state outcome and check, edit, verify, and skip Phases 1–3 and extra references. |

## Files

- `scripts/agents.py` stores profiles and runs explicitly configured external agents.
- `scripts/codex-task.sh`: run or resume Codex for one SDD task.
- `scripts/codex-review.sh`: plan review, branch review, or skip marker.
- `scripts/pr-needs-codex-review.sh`: PreToolUse hook on `gh pr create` for Claude Code (`Bash`), Codex CLI (`Bash`), and Antigravity (`run_command`).
- `scripts/pr-threads.sh`: list a PR's unresolved review threads and its CI state; it exits 0 only when there are none and CI is green.
- `templates/agy-hooks.json`: starter Antigravity `hooks.json` entry for the PR review gate.
- `templates/codex-hooks.json`: starter Codex CLI `.codex/hooks.json` entry for the PR review gate (trust via `/hooks`).
- `templates/repo-AGENTS.md`: per-repo guide (commands, capability map, docs map, risky paths).
- `templates/decision-record.md`: decision record shape.
