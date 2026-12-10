# Writing code that passes the everest-helm-apps linter

Rules learned while making a 3,300-line ConfigMap script pass every Python stage of the real linter. Read this before writing or changing Python in a ConfigMap, and run `README.md` (skill `linter-check`) after each task. Shared by Copilot and Claude.

Priority: a regular linter error is a blocker; a Copilot review comment is a recommendation and loses any conflict with the linter (`coding-practices/must-follow-rules.md` R-27).

Every entry has `Evidence:`, `Applies to:` and `Verified:`. Evidence is the skill's report on `wf-n-cm/cls_mapping_tmp_view_report.yaml` on 2026-11-16: 1 Ruff, 14 Pylint, 19 mypy and 45 WPS findings before the changes, 0 after, and the user's run of the real linter on the finished files reported only the pull-request-title guard.

## Wemake style guide (WPS) rules

- **WPS407, mutable module constant.** Do not assign a list, dict or set literal to a module-level name. Use a tuple, `frozenset(...)`, or `types.MappingProxyType({...})`. A dict comprehension inside the `MappingProxyType(...)` call was accepted, and so were lists nested inside a tuple. Code that edits such a constant later must build the final value in one expression.
  Evidence: 16 findings on `ENV_INFO`, `CODE_NAME`, `TABLE_NOTES`, `NOT_OVERRIDABLE` and similar; none after the change.
  Applies to: ConfigMap Python, wemake-python-styleguide 0.19.2.
  Verified: 2026-11-16
- **WPS361, inconsistently structured comprehension.** A comprehension that spans lines must put the element, every `for` and every `if` each on its own line. A comprehension on one line is also accepted. A `for` and an `if` on the same line as the element failed.
  Evidence: 15 findings; all gone after splitting the clauses, or moving a long condition into a small helper function.
  Applies to: as above.
  Verified: 2026-11-16
- **WPS527, not a tuple used as an argument.** Write `frozenset(("A", "B"))`, not `frozenset({"A", "B"})`.
  Evidence: 6 findings on keyword sets; none after the change.
  Applies to: as above.
  Verified: 2026-11-16
- **WPS352, multiline loop.** A `for` or `while` header that spans lines fails. Build the iterable first (`pairs = list(zip(...))`), or move a long `while` condition into a helper such as `_is_wrapped(tokens)`.
  Evidence: 2 findings; none after the change.
  Applies to: as above.
  Verified: 2026-11-16
- **WPS121, a name that starts with an underscore is used.** These were flagged: `_count, rows = f()` assigned twice in one function, and `{i for i, _name, _line in marks}`. Return only what the caller needs (`rows = f()`), and index tuples (`mark[0]`) instead of unpacking unused parts. The exact trigger was not tested further.
  Evidence: 5 findings; none after the change.
  Applies to: as above.
  Verified: 2026-11-16
- **WPS327, useless `continue`.** A `continue` at the end of a loop body fails. Replace `try: ... except X: continue` with `with contextlib.suppress(X):`.
  Evidence: 1 finding; none after the change.
  Applies to: as above.
  Verified: 2026-11-16

## Ruff, Pylint and mypy rules

- **Ruff PLW2901.** Do not assign to the loop variable inside its loop. Use a second name (`argument = f(raw_argument)`).
  Evidence: 1 finding. Applies to: Ruff 0.1.3. Verified: 2026-11-16
- **Ruff ARG001 (unused function argument).** It prints an error but does not fail the run (`lint_bitbucket.sh:1967-1970`). Remove the parameter and its callers' argument anyway.
  Evidence: 2 findings. Applies to: Ruff 0.1.3. Verified: 2026-11-16
- **Pylint E1136, value is unsubscriptable.** It appeared where a dict key could hold `None` by a default in a dict literal. After the `None` check, copy the value: `source = dict(info["source"])`, and use `{}` instead of `None` for an optional dict. Test with `if joined:`.
  Evidence: 14 findings; none after the change. Applies to: Pylint 3.0.2. Verified: 2026-11-16
- **mypy, `Sequence[str]` has no attribute `append`.** It appeared when a list was appended to through a dict value whose type mypy took from a mixed dict literal. Create the list in a local variable first (`codes = []`), put it into the dict, and append to the variable.
  Evidence: 19 findings; none after the change. Applies to: mypy, version not pinned. Verified: 2026-11-16

## Unit test file

- A new Python file in a ConfigMap fails with "unit tests ... must be added" when its coverage is `0.0000` (`lint_bitbucket.sh:2476`, `:2478`). One test that imports the module and runs one function is enough: the module had 20% coverage and the linter did not complain.
  The test file must start with `from <module> import ...` or `import <module>`, where `<module>` is the ConfigMap key without `.py`, because only tests that import a changed module are copied for the run (`get_unit_tests`, `lint_bitbucket.sh:2269-2281`).
  Evidence: `argo-events/tests/test_cls_mapping_tmp_view_report.py` (1 test) passes locally; the real linter run then reported no unit-test error.
  Applies to: `cgmde.everest-helm-apps`. Verified: 2026-11-16
- The linter image has `pandas`, `click` and SQLAlchemy 1.4.49 (`cgmde.everest-dockerfiles/lint/Dockerfile:47`), so a test may import a script that uses them. The skill's own environment does not, so the skill reports the `unit-tests` stage as `UNAVAILABLE`. The skill's `unit-tests` stage runs the test in `venv_linter` (SQLAlchemy 1.4.49 as in the image) with `PYTHONPATH` removed; if it says `UNAVAILABLE`, run the test there by hand (command, location and rebuild steps are in `README.md`, "Unit tests: use `venv_linter`") and say so. System Python has SQLAlchemy 2.x and is not a substitute.
  Evidence: skill report and Dockerfile line, 2026-11-16. Applies to: the skill and the lint image. Verified: 2026-11-16

## WorkflowTemplate rules

- `onExit: exit-handler` is required on every WorkflowTemplate that is not on the exclusion list (`lint_bitbucket.sh:4792`). Copy a handler such as `render-branch-env-diffs.yml:249-265` (`templateRef` to `sendmail-template`, `when: workflow.status != Succeeded`).
- A WorkflowTemplate with input parameters needs a non-comment line that matches `=~ [...exit 2` (regex at `lint_bitbucket.sh:5679`, checked 2026-11-23). That needs a shell, so run the container with `bash -c`, validate each parameter, and start the program with `exec`.
  **Never put `{{inputs.parameters.*}}` inside the shell text.** Argo substitutes the value before bash parses the script, so a single quote in a value closes the quoted operand and `$(...)` runs while the check is evaluated, with the Redshift password and the AWS token in the environment. Copilot flagged the old form on PR 34115 (comment 4640314760); the linter passed it.
  Pass each parameter through `env:` instead, validate the variable, and give it to the program quoted:
  ```yaml
  env:
    - name: P_INCLUDE_VIEWS
      value: "{{`{{inputs.parameters.include_views}}`}}"   # Helm-escaped; Argo fills it, bash never sees the text
  command:
    - bash
    - -c
    - |
      for value in "$P_INCLUDE_VIEWS" "$P_BUS_CTRL_STATS"; do
        if [[ "$value" =~ [\''&|;><`!\"'] ]]; then exit 2; fi
      done
      exec python3 /script.py --include_views "$P_INCLUDE_VIEWS" --bus_ctrl_stats "$P_BUS_CTRL_STATS"
  ```
  Leave `$` out of the refused characters when names may contain it (a quoted `"$VAR"` is not re-parsed). An empty value passes. `exec` lets the program receive Argo's stop signal and return its own exit code.
  Evidence: the linter's WorkflowTemplate checks passed on this form for both WorkflowTemplates of the CLS report (skill run, 2026-11-23); a local shell test with the value `x'$(touch f)'` was refused with exit 2 and created no file; `src_*_validated.vw_*` passed. The old form (`'{{inputs.parameters.p}}'` inside the shell text) also passed the linter, so a passing check does not show it is safe.
  Applies to: `argo-events/templates/wftemplate/`. Verified: 2026-11-23

## The pull-request-title guard

- A change under the `evn` branch tree is flagged `[PRD]` and `[PREPRD]` "Unguarding requires CGMCHANGE or Rebase your diff files" (`lint_bitbucket.sh:959`, `:1105`). Put a `CGMCHANGE-` or `DLT-` id in the pull request title, or rebase onto `origin/non` when the diff shows lines that are not yours. The skill cannot run this check (`NOT_RUN`).
  Evidence: the user's real linter run on 2026-11-16 printed both errors and nothing else; the user said they are expected without a ticket id.
  Applies to: pull requests to `cgmde.everest-helm-apps`. Verified: 2026-11-16

## Glossary

- **WPS:** the wemake-python-styleguide plugin for flake8; its rule ids start with WPS.
- **Ruff, Pylint, mypy:** Python linters and a type checker run by the linter workflow.
- **ConfigMap:** a Kubernetes object; here its `.data` holds the Python script the linter extracts.
- **WorkflowTemplate:** an Argo Workflows object that defines a workflow; here also checked by text rules.
- **`exec`:** a shell command that replaces the shell with the program, so signals and exit codes reach the program.
