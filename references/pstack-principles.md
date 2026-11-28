# pstack principles

These are the 24 principles indexed by [poteto-mode](https://github.com/cursor/plugins/blob/b7b93c36be9bcc36a74db438e0fd385d660bc559/pstack/skills/poteto-mode/SKILL.md). The linked reference files are a snapshot from that revision under the [MIT license](pstack/LICENSE). The benchmark link points back to the upstream companion.

Use the index to select the few principles relevant to the current decision. Read those leaves. The shared workflow, user instructions, and repo rules decide how to apply them. Compare designs in the same conversation if useful. Keep configured delegation and approval requirements. Mention a principle in the handoff only when it changed a decision worth recording.

## Core

- [laziness protocol](pstack/principle-laziness-protocol.md). Prefer the smallest useful change and consider deletion first.
- [foundational thinking](pstack/principle-foundational-thinking.md). Settle core types, data, and shared state before feature logic.
- [redesign from first principles](pstack/principle-redesign-from-first-principles.md). Design around the new requirement rather than layering a workaround.
- [attack the premise](pstack/principle-attack-the-premise.md). When repeated fixes fail the same check, test their shared assumption.
- [subtract before you add](pstack/principle-subtract-before-you-add.md). Remove obsolete pieces before adding replacements.
- [minimize reader load](pstack/principle-minimize-reader-load.md). Reduce hidden state, layers, and the effort needed to trace code.
- [outcome oriented execution](pstack/principle-outcome-oriented-execution.md). Give each rewrite phase an observable end state.
- [experience first](pstack/principle-experience-first.md). Choose the user experience before implementation convenience.
- [exhaust the design space](pstack/principle-exhaust-the-design-space.md). Compare plausible designs sequentially when the decision merits it.
- [build the lever](pstack/principle-build-the-lever.md). Build a reusable command or tool for repeated work or proof.

## Architecture

- [model the domain](pstack/principle-model-the-domain.md). Encode domain rules in the data model.
- [boundary discipline](pstack/principle-boundary-discipline.md). Validate and translate at boundaries.
- [type system discipline](pstack/principle-type-system-discipline.md). Use types to represent valid internal states.
- [make operations idempotent](pstack/principle-make-operations-idempotent.md). Design retries to converge on one outcome.
- [migrate callers then delete legacy apis](pstack/principle-migrate-callers-then-delete-legacy-apis.md). Move internal callers before removing their old API.
- [separate before serializing shared state](pstack/principle-separate-before-serializing-shared-state.md). Remove shared writable state before introducing serialization.

## Verification

- [prove it works](pstack/principle-prove-it-works.md). Drive the real entry point and observe the outcome.
- [fix root causes](pstack/principle-fix-root-causes.md). Trace the symptom to the first wrong state.
- [sequence verifiable units](pstack/principle-sequence-verifiable-units.md). Order changes as units that can each be proved.
- [test behavior not implementation](pstack/principle-test-behavior-not-implementation.md). Assert observable behaviour through stable contracts.
- [explain the number](pstack/principle-explain-the-number.md). Check what a measurement actually measures and what limits it.

## Delegation

- [guard the context window](pstack/principle-guard-the-context-window.md). Read selectively and keep evidence summaries concise.
- [never block on the human](pstack/principle-never-block-on-the-human.md). Proceed on reversible choices within the agreed scope.

## Meta

- [encode lessons in structure](pstack/principle-encode-lessons-in-structure.md). Turn repeatable instructions into structure, tests, lint, or a command.
