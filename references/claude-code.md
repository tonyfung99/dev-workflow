# Claude Code integration

When Claude Code has no saved profile, use the legacy workflow below as the
default. Superpowers runs each phase. `codex review` defaults to `on` and
`codex dev` to `auto`. Apply the user's switches for this session.

With a saved profile, use the same Superpowers skills for the phases and use
the profile for test authoring, implementation, and review. Follow the
configured dispatch procedure in [routing.md](routing.md). Keep the plan
approval gate. The legacy switches belong to the no-profile workflow. Apply
explicit session routing overrides before saved or legacy defaults and state
them in the plan.

## Superpowers phases

| Phase | Claude Code integration |
|---|---|
| 1 | `superpowers:brainstorming` |
| 2 | `superpowers:writing-plans` |
| 3 | `superpowers:subagent-driven-development` |
| 4 | `superpowers:verification-before-completion` |
| 5 | SDD final review, `simplify`, then `superpowers:receiving-code-review` |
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

## Phase 7 final review and PR hook

Without a saved profile, `codex review: on` runs
`bash <skill>/scripts/codex-review.sh branch <base>` in the background. Finish
the docs and commit the intended changes before running it. Run this final
review before `superpowers:finishing-a-development-branch` opens the PR.
Use `superpowers:receiving-code-review` to verify findings against the code or
tests. After a fix, rerun affected checks, update affected docs, commit, and
review the new HEAD.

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

When the user explicitly turns Codex review off for the session, record their
words using `bash <skill>/scripts/codex-review.sh skip "<the user's words>"`.
Run it for the final HEAD. A new commit requires a fresh marker while the
user's instruction still applies. Report a blocked hook if its requirements
cannot be met. Keep the prepared PR handoff and verification evidence.
