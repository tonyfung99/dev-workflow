# Create and maintain verification skills

Adapted from pstack's [create-verification-skill](https://github.com/cursor/plugins/tree/main/pstack/skills/create-verification-skill) and [maintain-verification-skill](https://github.com/cursor/plugins/tree/main/pstack/skills/maintain-verification-skill). See the [MIT notice](pstack/LICENSE).

## Use during development

Read the repo guide's verification entry and reuse its tests and scripts.
Pick the affected journeys from its feature map, if it has one. A task with
sufficient existing coverage needs no new verification skill. If a full-path
task requires runnable proof and the repo lacks it, include the smallest
missing verifier in the approved plan and follow Create. When a feature
change affects the map or harness, follow Maintain for the affected journeys
only. A standalone maintenance run covers the whole map.

## Create verification skill

1. Inspect the app surfaces, documented startup and tests, fixtures,
   authentication, and writable state. Locate reusable drivers. Use a test
   environment and isolate ports, profiles, databases, or data directories
   as applicable. Identify the real entry point, required state, observable
   outcome, and side effects for the first journey.
2. Use the repo's skill convention. If it has none, put the project skill
   at `.agents/skills/verify-<app>/SKILL.md` and link its path from the repo
   guide so any host can read it directly. Keep the commands in the repo's
   existing test or script location where possible. The skill documents:
   - **Launch:** commands and fixtures for a usable test instance. For a
     short-lived CLI, document how to start an isolated invocation.
   - **Doctor:** a read-only command to check readiness, target identity,
     build, or auth when those matter to the result.
   - **Drive:** an executable assertion through the real UI, API, or CLI.
     Return a failing status on a mismatch. Prefer stable selectors and
     test data. Check observable state and important side effects.
   - **Evidence and cleanup:** retain commands, outputs, and relevant
     artifacts outside the ephemeral instance. Tear down only resources
     created by the run. Check that the evidence survives.
3. Add a small `features/README.md` index inside the verification skill's
   directory. For each covered journey, name
   the entry point, preconditions, command, and observable result. Point
   to the test or driver that implements the assertion. Keep one source for
   the command and expand the map as verification is added.
4. Prove one journey end to end. Launch, check readiness, run the assertion,
   inspect the result, and clean up. Confirm the command detects a known
   mismatch when there is a safe fixture for it. When setup or the check is
   unavailable, leave the verifier in draft and state what is blocked.

## Maintain verification skill

1. Locate the repo's verification skill. If there is none, follow Create.
   If several exist, use the affected app to select the target. Clean up
   missing or duplicate map links.
2. Compare each in-scope journey's steps and assertions with current
   source. Combine overlapping journeys and exercise them serially in an
   isolated, healthy test instance. Recheck readiness after a failed run
   and reset the instance when needed. Record unreachable journeys with the
   concrete missing prerequisite.
3. Fix stale descriptions, drivers, and assertions in the verifier or its
   owned tests. Re-run changed checks. Record suspected product regressions
   separately. Preserve the original acceptance criterion unless the product
   requirement changed. A standalone maintenance run edits verifier-owned
   files only. In a development task, the approved scope governs product fixes.
4. Record clean, changed, or blocked with coverage and evidence. On a clean
   run there is nothing to commit. Keep run artifacts through cleanup.
