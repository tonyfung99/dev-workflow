# dev-workflow

A development skill for Codex, Claude Code, and Antigravity (`agy`). It keeps
small fixes quick and uses a reviewed spec, test-first plan, and configured
reviews for larger or riskier changes.

## 1. Choose a path and review the plan

```mermaid
flowchart TD
    A["Read the repo guide and inspect the change"]
    B{"Clear, local, reversible, and easy to check?"}
    C["State the expected outcome and edit in this session"]
    D["Resolve design questions and write the spec"]
    E["Write the test-first plan"]
    F["Run the configured plan review"]
    G["Get user approval"]
    H["Implement approved tasks"]
    I["Run shared verification and branch review"]
    A --> B
    B -->|Yes and low risk| C
    B -->|No or a risky path is affected| D
    C -->|Scope or risk grows| D
    C -->|Local change| I
    D -->|Acceptance criteria agreed| E
    E --> F
    F -->|Findings require a plan revision| E
    F -->|Plan review addressed| G
    G -->|Changes requested| E
    G -->|Approved| H
```

A CLI help typo can take the fast path. A reservation retry that could
debit inventory twice takes the full path. For full tasks, read the code
and existing decisions before asking about unresolved design choices.
The spec records acceptance criteria. The plan adds tests, file scope, and
task owners. Account for the plan review before asking for approval. A
still-current approved plan can be reused.

## 2. Implement and review each full-path task

```mermaid
flowchart TD
    A["Task 1: run the baseline and confirm the new test fails as expected"]
    B["Implement the current task"]
    C["Controller checks the diff and runs its checks"]
    D["Run the configured task review"]
    E{"More approved tasks?"}
    F["Run shared verification and branch review"]
    A -->|Baseline and intended failure confirmed| C
    C -->|Task evidence| D
    D -->|Test task needs changes| A
    D -->|Implementation task needs changes| B
    D -->|Task complete| E
    E -->|Yes| B
    E -->|No| F
    B --> C
```

Read each task's acceptance checks before editing. The controller checks
delegated work and records who performed it. Plan, task, and final branch
reviews follow the [agent routing settings](references/routing.md). Record
self-review, unavailable review, and disabled review as such. Required
repository reviews still apply.

## 3. Verify, review the branch, and finish

```mermaid
flowchart TD
    A["Run relevant tests and required repo checks"]
    B{"Required checks pass?"}
    C["Fix failures or report the blocker"]
    D["Review the whole diff against the evidence"]
    E["Update affected docs and commit"]
    F["Run final review on the committed revision"]
    G["Fix findings and refresh affected evidence"]
    H["Confirm reviewed revision and base match the PR"]
    A --> B
    B -->|Fail or blocked| C
    C -->|Fix or prerequisite available| A
    B -->|Pass| D
    D -->|Fix changes behavior, tests, or runtime config| A
    D -->|Findings resolved| E
    E -->|When delivering a PR| F
    F -->|Changes needed| G
    G -->|Rerun affected checks and commit again| A
    F -->|Review applies to the proposed PR| H
```

Both paths run the shared checks and review the diff. For a risky change,
derive expected outcomes from the requirement and trace them through the
code and test assertions. A final review applies to a specific committed
revision. If a fix changes it, review the new revision before delivery
under the repo's rules.

## What to record

- **Verify the outcome.** Reuse the repo's tests or drive the real UI, API, or
  CLI with an executable check. For a reservation retry, assert both the
  response and that inventory moves once.
- **Keep one record.** Record the revision, scenario, command, result, and
  evidence. Reuse that record in review and the PR. A required check that
  fails or cannot run prevents the agent from reporting the change as ready.
- **Update the explainer.** Follow the repo's refresh instructions. Trace
  changed claims to current code and tests, then use
  `explaining-clearly` for the writing pass.

The [verification guide](references/verification-skills.md) explains how to
create and maintain runnable checks. The [principles index](references/pstack-principles.md)
holds the 24 pstack principles. The agent reads the ones relevant to the
decision at hand.

## Start a task or run a command

From your target repo, invoke `$dev-workflow` in Codex, `/dev-workflow` in
Claude Code, or ask for `dev-workflow` in Antigravity (`agy`). Follow it with
your request or one of these commands.

| Command after the skill name | Use it to |
| --- | --- |
| `status` | See which agent handles each development and review stage. |
| `setup --session codex-only` | Route eligible stages to Codex native agents for this Codex conversation. |
| `setup --session agy-only` | Route eligible stages to Antigravity native subagents for this `agy` conversation. |
| `setup --repo` | Save agent choices for this clone. |
| `create-verification-skill` | Add a repo-local verifier when an app journey lacks a runnable check. |
| `maintain-verification-skill` | Run the feature map and fix stale verifier docs or checks. |
| `refresh-explainer` | Refresh an explainer using the repo's instructions. |

See [SKILL.md](SKILL.md) for the workflow rules,
[agent routing](references/routing.md) for delegation settings and
[templates/codex-hooks.json](templates/codex-hooks.json) (trust in Codex CLI
via `/hooks`),
[Claude Code integration](references/claude-code.md) for optional Superpowers
steps and the Claude Code PR hook, and
[Antigravity integration](references/agy.md) for `agy` phase mapping and
[templates/agy-hooks.json](templates/agy-hooks.json).

Inside [Orca](https://orca.dev), Orca starts the delegated agents, so you can watch and
message them there. The final branch review still runs through the scripts. See
[Inside Orca](references/routing.md#inside-orca).

Use an [ACP worker](references/routing.md#acp-workers) to delegate through
acpx. Gemini CLI and DeepSeek Harness use the same route format.
