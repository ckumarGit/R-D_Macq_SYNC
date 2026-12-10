# Data Foundation (DF) Index

Key point: load the files below only when the task is a DF task. They are not loaded at session start. Nothing was moved here; this index only links the existing DF files.

## When a task is a DF task

A DF task is work on a data-foundation project: the projects under `/workspace/cgmalpha.test_tools/df/` (`cls`, `rls`, `hlba`, `snapshot`, `offline`), their regression workflows, or DF code in `/workspace/cgmde.everest-helm-apps/testset/`. If it is unclear, ask the user.

Not DF: `linter-check/`, `infra/`, and the CLS temporary-view report under `project-knowledge/` (user decision, 2026-12-08). Do not use "DF" as a label for this workspace's environments (`../train-agent/README.md` "Placement").

## DF files

| File | What it holds |
|---|---|
| [`../coding-practices/df-coding-practices.md`](../coding-practices/df-coding-practices.md) | DF coding rules for DF code files, beyond the shared coding rules |
| [`../debugging/wf-failure-debug-process.md`](../debugging/wf-failure-debug-process.md) | Debugging a failing DF regression workflow (CLS, RLS, HLBA, SNAPSHOT prefixes) |
| [`../jira/defect-template.md`](../jira/defect-template.md) | DF defect defaults (lines 3-8): project `CGMDATAT`, parent `CGMDATAT-88` |
| [`../jira/story-template.md`](../jira/story-template.md) | DF story and task defaults (lines 3-8): project `CGMDATAT`, Team `Everest SQ4` |
| [`../repo-layout/README.md`](../repo-layout/README.md) | Layout of the `testset/` automation framework in everest-helm-apps (also general) |
