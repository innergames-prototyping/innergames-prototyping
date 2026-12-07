# Definition of Done

A task is done when every item below is true. This applies to every task, also when the code is written with an AI coding agent. The route is in the [Development Workflow](DevelopmentWorkflow.md).

## Before you open the pull request

These come from [section 6 of the workflow](DevelopmentWorkflow.md#6-run-the-checks), except two that come from the reviewer list in [section 8](DevelopmentWorkflow.md#8-review) (new behaviour has a test, a new decision has its own ADR) and one from [section 5](DevelopmentWorkflow.md#5-build-task-by-task) (the spec matches the code).

- [ ] Every task in the spec is ticked and its check passes.
- [ ] Every success criterion in the spec is met.
- [ ] The formatter, linter, type checker and full test suite pass.
- [ ] New behaviour and fixed bugs have a test.
- [ ] A new decision has its own ADR in `context/decisions/` and `docs/decisions/`.
- [ ] The spec matches the code.

## In the pull request

These come from [section 7 of the workflow](DevelopmentWorkflow.md#7-pull-request).

- [ ] The pull request goes into `staging`.
- [ ] The title is a Conventional Commit line.
- [ ] The body says what changed, how you verified it and which issue it closes.
- [ ] The diff contains only this change.

## Before you merge

These come from [sections 8 and 9 of the workflow](DevelopmentWorkflow.md#8-review).

- [ ] At least one other team member approved the pull request.
- [ ] Every review comment has an answer, with a change or a reason.
- [ ] Every check passes.
- [ ] The spec has `Status: done`.
