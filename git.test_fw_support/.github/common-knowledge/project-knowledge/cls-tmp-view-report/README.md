# CLS temporary-view report (revision 12)

Where the pieces of the "TMP View Remediation" work are and what was checked, for Copilot and Claude. The work files are outside this repository, in the session folder below; this note is the pointer and the record of verified facts.

Work folder: not found (2026-12-08). It was `/workspace/test_workdir/chai-session-files/cls-optimisation/filter-views/`, which no longer exists; the paths below are relative to that folder.

## Pieces

| Piece | Path (under the work folder) | State on 2026-11-16 |
|---|---|---|
| Design (specification) | `desing-analysis-script/cls_mapping_tmp_view_report_design.md` | Revision 12; decisions D8 to D16 approved; sign-off pending |
| ConfigMap script | `wf-n-cm/cls_mapping_tmp_view_report.yaml` | Implements revision 12 |
| WorkflowTemplate | `wf-n-cm/everest-cls-mapping-tmp-view-report-wftmpl.yaml` | Implements revision 12; `exit-handler` and argument validation added |
| Page-update guide and tool | `wf-n-cm/confluence-table-update-guide.md`, `wf-n-cm/confluence_table_update_tool.py` | Revision 12; rewritten 2026-11-16 for the three-table "Selection by schema" layout and a page-size check; tested on the real evn report and page |
| Unit test | `/workspace/cgmde.everest-helm-apps/argo-events/tests/test_cls_mapping_tmp_view_report.py` | 1 test, passes locally |
| Local tests | `local-tests/README.md` | 52 checks against a fake catalog |
| Revision 11 copies | `wf-n-cm-V2/` | Before the changes |
| Confluence page | page 2144802353, "TMP View Remediation Proposal" (cloudId `macquarie.atlassian.net`) | Published, version 29; evn filled from run `testset-everest-cls-mapping-tmp-view-report-202611160515423vbm0` (2026-11-16); evt and evp "Pending" |

## Verified facts

- The revision 12 ConfigMap and WorkflowTemplate pass every Python stage and the WorkflowTemplate checks of the real linter. The only error in the user's real run was the pull-request-title guard, expected until the title has a `CGMCHANGE-` or `DLT-` id (`../../linter-check/lint-compatible-style.md`).
  Evidence: skill report (0 findings) and the user's report of the real run, 2026-11-16.
  Applies to: the two files above. Verified: 2026-11-16
- The Redshift catalog queries of the design work at the planned batch size on EVN, read-only through Superset (`auto.py superset query --db redshift`, database 199): 4,035 schemas, 575 ending in `_validated`; 10,676 views in 317 of those schemas, 2,258 named like `vw_<name>_tmp`; a 500-name literal list for V1, A1 or R3 took about 7 s per query; the late-binding column function over those schemas returned 66,914 rows for 1,272 views in about 13.5 s. In a 500-view sample, 275 views were readable by the run user and 87 were late-binding.
  Evidence: query output in the session, 2026-11-16; design section 11.1 (check P9).
  Applies to: Redshift on evn. Verified: 2026-11-16
- `auto.py superset query` returns at most 1,000 rows and accepts a literal list of 500 names (about 43,000 characters of SQL) in one statement.
  Evidence: the P9 queries above. Applies to: Superset on evn. Verified: 2026-11-16
- The script ran once on evn: workflow `testset-everest-cls-mapping-tmp-view-report-202611160515423vbm0`, Argo Phase Succeeded (started 05:15:42Z, finished 05:31:59Z on 2026-11-16). Its report shows 575 schemas ending in `_validated`, 10,676 views found, 814 included in 62 schemas, 68 files; the tool's `check-run` passed every check. The `LIMIT 0` column check stays "Not proven": all 814 included views carry that label.
  Evidence: Argo status of the workflow, `check-run` output and the selection CSV of the run, 2026-11-16. Applies to: evn only; evt and evp have not run. Verified: 2026-11-16

## Open

- Pull request title needs a `CGMCHANGE-` or `DLT-` id; shellcheck and the coverage comparison with the `non` branch were not run.
- evt and evp runs are still to be done by the user, then the page-update guide is run against each report. "Views found by schema" on the page holds 576 evn rows; rows for evt and evp will probably not fit (the page has 4,036 table cells; Confluence accepted 7,822 and refused 8,482, see `../../confluence-editing/README.md`). The user chose on 2026-11-16 to remove the "Views found by schema" table from the page and keep only the "Schema discovery summary" (the per-schema inventory stays in each run's `schema_inventory.csv`). This is **not applied**: the page still has the table, and the page, the guide and the tool were not changed for it. Do not change the page until the user asks.
- The mockup, `tmp_view_remediation_confluence_template.html` and `mockup-build/build_html.py` still carry revision 11 text.
- Do not edit the two workflow files, change the page or submit runs without the user's explicit request.

## Copilot review of pull request 34115

- Copilot reviewed the pull request on 2026-11-20 (6 comments) and again on 2026-11-23 (4 comments, head `447283ea`). The rules that came from them are `../../coding-practices/must-follow-rules.md` R-25 and R-26, and the review pass in `../../linter-check/README.md`.
- On 2026-11-23 the first six comments were fixed in the three local files (the linter reported 0 findings). The four of 2026-11-23 were not yet fixed: the `plat_batch_id` `COALESCE` replacement, the NULL business-control projections, the `JOIN_CONDITION` override of the `R6` check, and the missing `REDSHIFT_ENDPOINT`. Check the files before assuming the state.
- Update 2026-11-23: the `REDSHIFT_ENDPOINT` comment was not applied. The real linter rejects it ("global env name redefined in wftemplate"), and a linter error beats a Copilot suggestion (`../../linter-check/README.md`). The other three were fixed in `script/cls_mapping_tmp_view_report.yaml` (checks `R6`-`R8`).
  Evidence: `gh api repos/macquarie-sdlc/cgmde.everest-helm-apps/pulls/34115/comments`, 2026-11-23. Applies to: the three `wf-n-cm/` files. Verified: 2026-11-23

## Glossary

- **CLS:** column-level security.
- **ConfigMap, WorkflowTemplate:** a Kubernetes object that holds the script; an Argo Workflows object that runs it.
- **Late-binding view:** a Redshift view created `WITH NO SCHEMA BINDING`.
- **evn, evt, evp:** the non-production, pre-production and production environments.
- **Superset:** the query service that the `auto.py superset` command talks to.
