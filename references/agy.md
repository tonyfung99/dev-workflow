# Antigravity (`agy`) integration

For a full task in Antigravity (`agy` CLI, Antigravity 2.0 desktop app, or
Antigravity IDE), use the shared dev-workflow phases in `SKILL.md` as the
authority and map each phase onto Antigravity's native tools instead of
duplicating them. On the fast path, skip this file except when delivering a PR
that uses the review gate or final review route.

## Routing and presets

`agy` works in all three roles:

- **Controller (master):** use `--host agy` with
  `python3 <skill>/scripts/agents.py` for saved per-repository profiles.
  Without a saved profile or session override, `agy` works locally (`current`)
  and labels its own review as `self-review`.
- **External worker (`test-author`, `implementation`):** any controller
  (`codex`, `claude`, `agy`, or `other`) can route write stages to `agy`. The
  dispatcher runs `agy` headless in `--mode accept-edits --sandbox` with
  `proceed-in-sandbox`, non-workspace access off, slash commands disabled, and
  MCP/network actions denied.
- **External reviewer (`plan-review`, `task-review`, `branch-review`):** any
  controller can route review stages to `agy`. The dispatcher runs `agy`
  headless with slash commands disabled and session-only `--settings` denying
  `write_file(*)`, `command(*)`, `mcp(*)`, and URL actions. Include the diff in
  the review brief because the `agy` review worker has no shell.

Examples:

```bash
# agy as controller, Codex as independent reviewer
python3 <skill>/scripts/agents.py setup --host agy --plan-review codex --branch-review codex

# Claude Code or Codex as controller, agy as worker and/or reviewer
python3 <skill>/scripts/agents.py setup --host claude --implementation agy --branch-review agy
```

- For native same-host separation in the current `agy` session, use
  `dev-workflow setup --session agy-only`. It overrides all five stages to
  `native` using fresh `invoke_subagent` sessions without falling through to
  external CLIs.

In an Orca session, [Inside Orca](routing.md#inside-orca) says how to start
delegated stages. It replaces `invoke_subagent` for every stage except the final branch
review.

## Phase mapping

| Phase | Antigravity native aid |
|---|---|
| 1. Brainstorm | Use `research` (read-only subagent) for broad codebase scans, `ask_question` for high-impact design branches, or recommend `/grill-me` when requirements are open. |
| 2. Plan | Write the plan to a Markdown artifact or repo spec path, track phases with `update_steps`, or recommend `/plan`. In `agy` CLI there is no desktop Proceed button: ask the user to reply or inspect with `/artifact`. |
| 3. Implement | Run one write task at a time in the active worktree. For `native` write stages, call `invoke_subagent` with `TypeName: "self"` and `Workspace: "inherit"`. Use `Workspace: "share"` or `"branch"` only for isolated parallel work, and integrate edits before killing the subagent. |
| 4. Verify | Run checks with `run_command`; long commands finish asynchronously and wake the agent automatically (never poll in a loop). Use the repo's verification harness or `/browser` for browser-only acceptance scenarios. |
| 5. Review | For `native` reviews, launch a fresh read-only `research` subagent (`TypeName: "research"`) so the reviewer sees only the brief, diff, and files without editing anything, and label it as separate-context review. Use `codex` or `claude` via `agents.py` for cross-model review, or `self-review` when the controller reviews its own work. |
| 7. Finish | When the PR review hook is enabled, run `python3 <skill>/scripts/agents.py run --host agy --base <remote-base> branch-review <brief.md>` or `bash <skill>/scripts/codex-review.sh branch <remote-base>` (or `skip`) before `gh pr create`. Because `agy`'s `run_command` resets to the workspace root on each call, when opening a PR from a linked git worktree prefix the command with `cd <worktree> && gh pr create --head <branch> --base <target> --title ... --body-file <file>` (single-line or multiline with `\` continuations; avoid `$(...)` command substitutions inside `gh pr create`). For the mandatory PR thread gate (`SKILL.md` Phase 7 step 5), wait 10 minutes after each push with a one-shot `schedule` timer and run `bash <skill>/scripts/pr-threads.sh <pr>` (or run `bash <skill>/scripts/pr-threads.sh <pr> --wait 10` as an async `run_command`); repeat until it exits `0`. |

## PR review gate (`hooks.json`)

`scripts/pr-needs-codex-review.sh` detects Antigravity `PreToolUse` JSON on
stdin (`hookEventName: "PreToolUse"` / `toolCall.name == "run_command"`) and
returns `{"decision":"allow"}` or `{"decision":"deny","reason":"..."}` on
stdout. Unrelated commands and non-`run_command` tools return `"allow"`, which
delegates to Antigravity's normal permission policy.

To enforce the review gate before `gh pr create` in a project or globally,
merge [templates/agy-hooks.json](../templates/agy-hooks.json) into
`.agents/hooks.json` (project) or `~/.gemini/config/hooks.json` (global),
adjusting the path to `scripts/pr-needs-codex-review.sh` if the skill is
installed elsewhere.
