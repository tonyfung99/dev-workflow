# Claude Code integration

For a full task, use the shared dev-workflow phases as the authority.
The Superpowers skills below are optional aids. Apply each only when it
helps the current phase. Keep one design, one plan, and one configured
review per stage. On the fast path, skip the planning and task dispatch
steps below. Apply the final review and hook rules when delivering a PR.

When Claude Code has no saved profile, use the legacy routing below.
`codex review` defaults to `on` and
`codex dev` to `auto`. Apply the user's switches for this session.

With a saved profile, use the profile for test authoring, implementation,
and review. Follow the
configured dispatch procedure in [routing.md](routing.md). Keep the plan
approval gate. The legacy switches belong to the no-profile workflow. Apply
explicit session routing overrides before saved or legacy defaults and state
them in the plan.

In an Orca session, [Inside Orca](routing.md#inside-orca) replaces `codex-review.sh plan`,
`codex-task.sh run` and `resume`, and Claude subagents, with or without a saved profile.
Without one, a `claude` task that needs this conversation's context stays in the current
session. Other `claude` tasks go to an Orca Claude worker. The controller commits each
task, because workers do not. The Phase 7 final review stays the same.

## Superpowers phases

| Phase | Claude Code integration |
|---|---|
| 1 | `superpowers:brainstorming` |
| 2 | `superpowers:writing-plans` |
| 3 | `superpowers:subagent-driven-development` |
| 4 | `superpowers:verification-before-completion` |
| 5 | Review and handle findings using the shared phases. Use `simplify` only when it replaces the corresponding self-review work. |
| 7 | Final review of the committed HEAD, then `superpowers:finishing-a-development-branch` |

If an optional skill is unavailable, carry out the shared phase directly.
Pass the active worktree path and `git diff <base>...HEAD` to `simplify` if it
runs from another working directory.

## Phase 2 without a saved profile

Use `Executor: claude | codex` in the plan.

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

## Phase 3 without a saved profile

When using `superpowers:subagent-driven-development`, apply the dispatch
below for tasks marked `Executor: codex`. Otherwise write the same brief
from Phase 3 directly, use the Codex command below for configured Codex tasks,
and follow the shared review and fallback rules.

1. Make the brief with SDD's `task-brief` script if using SDD. Otherwise
   include the task, acceptance checks, files, and relevant context.
2. Write `<workspace>/task-N-dispatch.md` for the implementer with the
   brief and the report path. Ask it to write its changes and test results
   there and return DONE, DONE_WITH_CONCERNS, BLOCKED, or NEEDS_CONTEXT.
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
5. Run the task review. Use a Claude reviewer for a Codex task when
   available and authorized. Label a controller review as self-review.
6. Fix rounds 1 to 3: write the findings to a file, then
   `bash <this skill>/scripts/codex-task.sh resume <report-file> <findings-file>`.
   If SDD is in use, follow its escalation for further rounds. Otherwise
   reassess the cause before handing the task back to Claude.
7. **Fallback:** a non-zero exit, no status, a run over 15 minutes, or a
   second BLOCKED / NEEDS_CONTEXT means inspect partial changes and move
   the task back to Claude. Record the reason and actual executor.
8. Completion ledger line names the executor:
   `Task N: complete (codex, commits <a>..<b>, review clean)`.

Tasks still run one at a time in one worktree. Never run a Codex task and a
Claude implementer at the same time.

## Phase 7 final review and PR hook

Without a saved profile, `codex review: on` runs
`bash <skill>/scripts/codex-review.sh branch <base>` in the background. Finish
the docs and commit the intended changes before running it. Run this final
review before opening the PR. Follow the shared fix and re-review rules.

Include `Codex review: N findings — A fixed, R rejected (<reasons>)` when a
Codex review ran, along with the reviewed SHA. If Claude Code settings
register `scripts/pr-needs-codex-review.sh`, push the reviewed branch to the
same repository and run `gh pr create --head <current-branch> --base <target>`.
The hook checks the pushed source commit and the merge base with the current
GitHub target. Fetch the target before the review and pass its remote-tracking
ref or SHA to `scripts/codex-review.sh branch <base>`. The hook matches that
record against the proposed comparison. This local hook covers a direct
`gh pr create` command from the source checkout with the repository and
authentication already set in the environment.

After `gh pr create` or any later push, run
`bash <skill>/scripts/pr-threads.sh <pr> --wait 10` with `run_in_background`.
It sleeps until 10 minutes after the head was pushed. While it waits, do other
work or end the turn; its completion wakes you. Then triage every listed
thread (SKILL.md Phase 7, step 5), and loop until it exits 0. A session that
starts sub-sessions applies the same gate to each sub-session's PR. Before you
report such a PR as ready, run the script yourself rather than trusting the
sub-session's report.

When the user explicitly turns Codex review off for the session, record their
words using `bash <skill>/scripts/codex-review.sh skip "<the user's words>"`.
Run it for the final HEAD. A new commit requires a fresh marker while the
user's instruction still applies. Report a blocked hook if its requirements
cannot be met. Keep the prepared PR handoff and verification evidence.
