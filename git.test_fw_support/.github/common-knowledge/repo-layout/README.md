# Repo Layout

Shared repository layout facts that apply across chai projects.

## Verified shared layout

- `/workspace/cgmde.everest-helm-apps/` is the helm-apps repository
- `/workspace/cgmde.everest-helm-apps/testset/` is the automation framework area
- framework unit tests live under `/workspace/cgmde.everest-helm-apps/testset/tests/`
- CronWorkflows live under `/workspace/cgmde.everest-helm-apps/testset/templates/cronwf/`
- WorkflowTemplates live under `/workspace/cgmde.everest-helm-apps/testset/templates/wftemplate/`
- ConfigMap script code lives under `/workspace/cgmde.everest-helm-apps/testset/templates/script/automation-testset/`
- code outside `/workspace/cgmde.everest-helm-apps/testset/` is generally platform code under test rather than the test framework itself

## Important reminder

Use live files as authoritative when a project-local `CLAUDE.md` or older note disagrees with current deployment layout.