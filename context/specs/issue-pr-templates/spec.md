# Issue and pull request templates

Story: #114

Status: done

## Spec

Every issue and pull request has the same parts, so that the person who picks one up or reviews it does not have to ask what is meant.

- Issue templates for a task or feature and for a bug: goal, acceptance criteria, out of scope.
- A pull request template: what changed, how it was verified, the issue it closes.
- A definition of done that applies to every task.
- Out of scope: automatic checks of the templates, labels and issue types.

Success criteria:

- [x] A new issue offers the task and bug forms.
- [x] A new pull request body starts from the template.
- [x] The definition of done is in the docs site and linked from the workflow.

## Tasks

1. [x] Add the templates in `.github/`.
   Check: the YAML parses.
2. [x] Add `docs/project/DefinitionOfDone.md`, list it in `meta.json` and link it from the workflow.
   Check: the page is in the docs site build.

## Done

- [x] Every task and its check passes.
- [x] Every success criterion is met.
