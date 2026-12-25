# Configure agent routing

Run `python3 <skill>/scripts/agents.py` from the target Git worktree. A
repository has separate profiles for Codex, Claude Code, Antigravity (`agy`),
and other hosts.
Profiles live in `dev-workflow-agents.json` in the Git common directory, so
they are shared by the repository's worktrees. Set up a profile in each clone
where you want external delegation.

## Session setup

Invoke `/dev-workflow setup` in Claude Code or type `$dev-workflow setup` in
Codex. On another host, load `SKILL.md` and ask for `dev-workflow setup`.

Setup applies to the current conversation by default. Use `setup --session`
to make that scope explicit. Map the user's choices to the stages below and
keep only the chosen overrides in conversation state. Carry them into
session summaries when needed. A new conversation starts with the saved
profile or host defaults. Session setup does not run the profile-writing CLI
or create any files.

In Codex, `$dev-workflow setup --session codex-only` overrides all five stages
to `native`. The current Codex session is the controller. Use fresh native
Codex subagents, when permitted, for test authoring, implementation, and each
review. Run write tasks one at a time. If native subagents are unavailable,
use the current Codex agent and label its own review as self-review. Do not
fall through to an external CLI from the saved profile. This preset requires
a Codex controller.

In Antigravity (`agy`), `dev-workflow setup --session agy-only` overrides all
five stages to `native`. The current `agy` session is the controller. Use fresh
`invoke_subagent` sessions (`self` for write tasks one at a time, read-only
`research` for reviews). If native subagents are unavailable, use the current
`agy` agent and label its own review as self-review. Do not fall through to an
external CLI from the saved profile. This preset requires an `agy` controller.

Use `setup --session clear` to drop the current overrides. For
`dev-workflow status`, show the effective routes and their sources. Use the
CLI status output for the saved profile and external CLI availability, and
combine it with session state in the conversation.

## Saved profiles

Use `dev-workflow setup --repo` when the user wants to persist the choices.

1. Identify the controller as `codex`, `claude`, `agy`, or `other`. Read its
   profile with `python3 <skill>/scripts/agents.py status --host <host>`. Use
   another host's profile only when the user specifically asks to edit it.
2. Map the user's preferences to the five stages below. If the user gave no
   routing choices, ask whether to keep work local or which agent to use for
   implementation and review. Preserve existing choices they do not mention.
3. Call `setup --host <host>` with only the chosen stage flags. Finish by
   showing the profile and whether the selected external CLIs are installed.
   Installed CLIs may still require a sign-in or have no available quota.

| Stage | Saved profile flag | Default for a new profile |
|---|---|---|
| Plan review | `--plan-review` | `current` |
| Test author (Task 1) | `--test-author` | `current` |
| Implementation | `--implementation` | `current` |
| Review of each task | `--task-review` | `current` |
| Final branch review | `--branch-review` | `current` |

Use `current` for the controller, `native` for a fresh subagent on the current
host when authorized and available, or `codex` / `claude` / `agy` for an
external CLI session. Use `acpx:NAME` for an ACP worker registered with acpx.
`off` is valid for review stages. It turns off that optional review step and
does not replace a requirement in the target repo.

For example, a Codex profile can delegate reviews to Claude or `agy`, a Claude
profile can delegate implementation and reviews to Codex or `agy`, and an `agy`
profile can delegate plan and branch reviews to Codex:

```bash
python3 <skill>/scripts/agents.py setup --host codex --plan-review claude --branch-review agy
python3 <skill>/scripts/agents.py setup --host claude --test-author codex --implementation agy --branch-review codex
python3 <skill>/scripts/agents.py setup --host agy --plan-review codex --branch-review codex
```

`agy` runs on its own default model unless the repo names one. This applies to every host and stage:

```bash
python3 <skill>/scripts/agents.py setup --host claude --agy-model gemini-4-neon-medium
```

## ACP workers

Install [acpx](https://acpx.sh/install.html) and sign in to the selected
agent on the machine running the workflow. Use acpx's built-in names or
add aliases to your user config at `~/.acpx/config.json`. The dispatcher
uses the user config for aliases and refuses a worktree with an
`.acpxrc.json` because that file can override executable commands.

```bash
python3 <skill>/scripts/agents.py setup --host codex --implementation acpx:gemini
python3 <skill>/scripts/agents.py setup --host codex --branch-review acpx:deepseek-harness
```

The development route runs a fresh acpx session with tool approvals for
the approved task. Use it with a trusted adapter and worktree. The
controller verifies the result and owns commits and delivery.

For any ACP review stage, set `DEV_WORKFLOW_ACPX_REVIEW_SANDBOX` to an
absolute path to a trusted executable launcher. It receives the acpx
executable and arguments, inherits the worktree as its working directory,
and must preserve stdin, stdout, and the exit code. It must make the
checkout and Git metadata read-only for acpx, the agent, and its
subprocesses. An OS sandbox or a container with read-only mounts can
provide this. Allow the sandbox access to the agent credentials, any
required runtime state, and provider connection. Test the launcher by
checking that it rejects a write to a disposable checkout before using it
for reviews.

The dispatcher also approves only ACP reads and disables the ACP terminal
for reviews. These controls cover requests made through the protocol.
The launcher enforces the boundary for agent-native tools. When a launcher
is missing, the ACP review fails without starting the agent. Keep the
existing Codex or Claude review route until the launcher is configured.
Status reports whether acpx and a launcher are present. Sign-in and
working sandbox permissions require a live check.

## During development

Task size determines which stages run. Agent routing selects the executor
for stages that run. On the fast path the current session edits and checks
the work. Apply the final review route when Phase 7 calls for it.

Resolve each full-path stage before planning. Use the session override first, then the
saved profile for the current host, then the defaults in `SKILL.md` and the
Claude integration. State the effective routes at the top of the plan.

In an Orca session, follow [Inside Orca](#inside-orca) for every stage except
`branch-review`. Otherwise, run an external stage with its brief from the active
worktree:

```bash
python3 <skill>/scripts/agents.py run --host <host> <stage> <brief.md>
```

For `branch-review` in a repository with the PR review hook enabled (Claude
Code, Codex CLI via `templates/codex-hooks.json` + `/hooks`, or Antigravity via
`templates/agy-hooks.json`), pass `--base <remote-base>` on a clean committed
worktree:

```bash
python3 <skill>/scripts/agents.py run --host <host> --base <remote-base> branch-review <brief.md>
```

When `--base` is given, `agents.py` verifies the tracked worktree is clean and
`HEAD` does not move during the review, checks for non-empty output, and writes
the review marker under `<git-common-dir>/codex-reviews/<HEAD>.md` so
`scripts/pr-needs-codex-review.sh` accepts branch reviews from any configured
external reviewer (`codex`, `claude`, `agy`, or `acpx:*`).

For an external stage chosen only for the session, pass `--agent codex`,
`--agent claude`, `--agent agy`, or `--agent acpx:NAME` on that run. This
selects the worker without changing the saved profile. Handle `current`,
`native`, and `off` in the controller.

Use hyphens for stage names as in the setup flags. Capture the result in the
task record. Write review briefs with the relevant spec or diff and evidence.
Headless Claude and `agy` review workers can read files. Include the diff in their brief
because neither has a shell. For a Claude Code branch protected by
the existing Codex PR hook, follow the Claude integration.

Keep review read-only. External Codex reviews run with a read-only shell
sandbox and disable MCP servers, apps, plugins, hooks, and legacy notifications.
They skip user and project command rules for the review subprocess. Managed
requirements still apply. External `agy` reviews run headless with slash
commands disabled and session-only `--settings` rules denying `write_file(*)`,
`command(*)`, `mcp(*)`, and URL actions (while `agy` write stages run in
`accept-edits` mode with `--sandbox` and `proceed-in-sandbox`). Report who
authored the change and who reviewed it.
A fresh session of the same agent is a separate-context review, while a
different agent may provide a different model. Use `self-review` when the
controller reviews its own work.

If a configured worker cannot start, times out, or reports a blocker, record
the reason and check the worktree for partial edits before resuming. For
implementation, the controller can continue the approved task when it can
verify the existing edits. For review, mark the configured review unavailable
and label any controller fallback as self-review. Preserve any repository
rule that requires independent review. Avoid recursive delegation: workers
receive a single task, and the controller owns commits, PRs, and verification.

## Inside Orca

This section applies when `ORCA_AGENT_SESSION_ID` (an Orca chat) or
`ORCA_TERMINAL_HANDLE` (an Orca terminal) is set. Orca then starts the agents.
Routes, phases, approval gates, checks, and hooks stay the same.

| Stage | How to start it |
|---|---|
| Plan review, test author, implementation, task review | For a `native`, `claude`, `codex`, or `agy` route, an Orca worker, as below. Do not use `agents.py run`, `codex-task.sh`, `codex-review.sh plan`, or the host's own subagents. |
| Final branch review | The same as outside Orca, for every route. An external route uses `agents.py run --base` or `codex-review.sh branch`. Only these write the marker that the PR hook reads, and they keep the reviewer read-only. |

`claude` and `codex` keep their names as Orca agents. `agy` is `antigravity`. `native` is
the same agent as the controller: a fresh Orca worker for the stages in the first row, a
fresh subagent for the final branch review and outside Orca.
`current`, `off`, and `acpx:NAME` keep their meaning. Below, `ORCA` is the value of
`ORCA_CLI_COMMAND`, or `orca` if that is not set.

1. Run `ORCA skills get orchestration` once per session. It is the authority on Orca
   commands and recovery.
2. Write the brief to a file outside the worktree. Start it with these lines:

   ```text
   Handle only this dev-workflow stage: <stage>. Do not invoke dev-workflow, delegate,
   commit, push, or open a PR. Report any blocker to the coordinator.
   ```

   For a write stage, add: `Edit only files the brief allows. Report changes and checks.`
   For a review, add: `Review only. Change no file and no Git state. Put every finding,
   with its evidence, in the worker_done body.`
3. Before a review, record this fingerprint from the worktree root. Orca workers have
   full access, so nothing else shows that a reviewer edited something.

   ```bash
   { git rev-parse HEAD; git symbolic-ref -q HEAD; git status --porcelain; git diff HEAD
     git ls-files --others --exclude-standard -z | xargs -0 shasum; } | shasum
   ```
4. Start the worker in the active worktree:

   ```bash
   ORCA orchestration worker-start --environment local --spec-file <brief> \
     --task-title "<stage>: <task>" --worktree "path:$(git rev-parse --show-toplevel)" \
     --agent <claude|codex|antigravity>
   ```

   For `antigravity`, pass the profile's `agy` model if it names one. Split off a final
   `-low`, `-medium`, `-high`, or `-xhigh`: `gemini-4-neon-medium` becomes
   `--model gemini-4-neon --effort medium`. Pass any other name whole. For other agents,
   pass a model only if the user named one.
5. End your turn. Orca wakes you when the worker reports. Never run a writer at the same
   time as any other stage in that worktree. Reviews can run together.
6. When you wake, check the work as for any delegated task: read the diff and run the
   checks yourself. After a review, repeat step 3. If anything changed, discard that
   review, inspect the edits, and start a new one.
7. Send fix rounds to the same worker with
   `ORCA orchestration send --to dispatch:<dispatch_id>`. Start a new worker for each
   independent review.
8. If a start or a worker fails, do what Orca's output says. Do not start a second worker
   while the first may still be alive. Then use the fallback rules above.
