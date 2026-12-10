# CGMDATAP-6133 - CLS tmp view remediation (remove the _tts LEFT JOIN)

Work folder: `/workspace/test_workdir/chai-session-files/CLS-TMP_View_Optimisation/cls-optimisation/` (`WF` below). Written 2026-12-04 from the work of 2026-11-24 to 2026-12-04. "Verified" is the date a fact was last re-checked.

## 1. Goal and status

- Goal: remove the `LEFT JOIN` to the `<source>_tts` table from the `vw_<table>_tmp` views in `_validated` schemas, through Liquibase, in evn, evt and evp. The view keeps the same columns.
  Evidence: Confluence page 2144802353 "TMP View Remediation Proposal" (v42, 2026-11-25), sections "Why temporary views are remediated" and "What the generated files change".
  Verified: 2026-12-04
- Status: the page owner said on 2026-11-30 that the remediation was completed till evt (user statement in the session, no file). The PVT files show the views no longer read `_tts`: evp `reads_tts` is `true` for 573 of 573 views in the before file of 2026-11-26 and `false` for 573 of 573 in the after file of 2026-11-30; evt is `true` for 666 of 666 before and `false` for 666 of 666 after. A read of `pg_views` on evp on 2026-12-02 gave "no tts read" and late-binding for four sampled tmp views (`src_mtsrefdata_validated.vw_context_tmp`, `src_mro_validated.vw_mr_breaches_tmp`, `src_spotfire_login_validated.vw_spotfire_login_tmp`, `src_dory_validated.vw_hybrid_tmp`). No file records who executed the evp change or when.
  Evidence: `_PVT/outcome/pvt_evp_before_20261126T053538Z.csv`, `pvt_evp_after_20261130T054907Z.csv`, `pvt_evt_before_20261126T053504Z.csv`, `pvt_evt_after_20261126T235756Z.csv` (`definition` rows, key `reads_tts`); query output of 2026-12-02.
  Verified: 2026-12-04

## 2. Design: the report workflow and the rewrite

- The workflow `everest-cls-mapping-tmp-view-report` only reads Redshift and writes files (a run report, two CSV files, Current and Proposed SQL files). It never changes a database. Moving the files into `liquibase-bondi`, numbering them and raising the pull request are manual.
  Evidence: Confluence 2144802353, intro, "Files" and "Option 1: what is being built".
  Verified: 2026-12-04
- What the proposed view changes, at the same position: `COALESCE(tts.plat_batch_id, src.plat_batch_id) AS plat_batch_id` becomes `src.plat_batch_id AS plat_batch_id`; `tts.plat_bus_ctrl_validation_status` and `tts.plat_bus_ctrl_timestamp_utc` become `CAST(NULL AS <current type>)` with the same names; the join is removed; `WITH NO SCHEMA BINDING` is kept; every other column is unchanged. A view that already reads `src.plat_batch_id` keeps it: the evp proposed files hold 546 lines `src.plat_batch_id AS plat_batch_id` and 25 plain `src.plat_batch_id,`.
  Evidence: Confluence 2144802353, "What the generated files change" and "Example DDLs" (`vw_cashflow_tmp`); `WF/filter-views/RUN2/evp-testset-everest-cls-mapping-tmp-view-report-20261124043031gd9cl/proposed-ddl/000605_src_mts_deals_validated_3.sql`; line counts over `proposed-ddl/*.sql` (2026-12-04).
  Verified: 2026-12-04
- A view is rewritten only when no exclusion remains. Cannot be overridden: "Not found or no access"; excluded by an `exclude_views` entry (the blanket `*.*` can be overridden by `include_views`); "No join, nothing to remediate"; "Custom logic" (body not a plain SELECT, sub-query, UNION, WHERE and so on); "Cannot be rewritten safely" (definition cannot be read, source does not exist, joined table used for other columns, a column without table alias, current column type unreadable); "Column check failed". An explicit `include_views` entry can override: excluded by a schema entry or built-in rule, outside the validated layer, source is not a plain table, differs from the standard pattern.
  Evidence: Confluence 2144802353, "Why a view is excluded" and "What blocks a safe rewrite"; the code table in `WF/filter-views/wf-n-cm/wf-n-cm-local/rendered_cls_mapping_tmp_view_report.yaml:171-205` (older than the run: it has neither `BATCH_VALUE_DIFFERS` nor `TTS_JOIN_NOT_UNIQUE`, which appear in the run CSVs).
  Verified: 2026-12-04
- Batch rule: when the joined tts table has values, the report runs a check for rows where the old batch expression differs from `src.plat_batch_id`; a view where it differs is excluded (`BATCH_VALUE_DIFFERS`): in evp this is `src_futures_odin_validated.vw_margin_tmp`. A repeated `plat_id` in tts (`TTS_JOIN_NOT_UNIQUE`) also excludes a view: 5 views in evp, 6 in evt and 6 in evn.
  Evidence: `/workspace/test_workdir/chai-session-files/data-sharing/remediation-impact-on-data-share.md` lines 47-51; `redshift_selection.csv` of the three run folders (reason counts recomputed 2026-12-04).
  Verified: 2026-12-04

## 3. Results of the runs of 2026-11-24

| Environment | Views found | Included | Excluded | Files (Proposed / Current) | Liquibase folder |
|---|---|---|---|---|---|
| evn | 10,718 | 730 | 9,988 | 62 / 62 | `liquibase-bondi/redshift/non` |
| evt | 5,222 | 666 | 4,556 | 45 / 45 | `liquibase-bondi/redshift/preprod` |
| evp | 1,925 | 573 | 1,352 | 43 / 43 | `liquibase-bondi/redshift/prod` |

  Evidence: rows with `table = 'view'` in `redshift-selection-csv/redshift_selection.csv`, and the file counts in `proposed-ddl` and `current-ddl`, of the run folders `WF/filter-views/RUN2/<env>-testset-everest-cls-mapping-tmp-view-report-*`; the `Environment ::` header of the evp files; same figures in Confluence 2144802353 "Summary".
  Verified: 2026-12-04
- Business control values: the report checked every included view for a value in `plat_bus_ctrl_validation_status` or `plat_bus_ctrl_timestamp_utc`. Result: 0 views with a value (evn 724 of 730 checked, evt 660 of 666, evp 573 of 573). The 6 unchecked views in evn and evt are `column missing` views in `src_4sf_validated`.
  Evidence: `bus-ctrl-stats/summary.txt` and `failed_views.csv` in each run folder.
  Verified: 2026-12-04
- The data is a snapshot of the run date (2026-11-24); new tts values after that date are not covered.
  Evidence: run folder names (`...20261124...`); Confluence 2144802353 "Run details"; `remediation-impact-on-data-share.md:52`.
  Verified: 2026-12-04

## 4. Verification tooling (PVT) and results

- Tools in `WF/_PVT/py-scripts/`: `pvt_collect.py` takes a snapshot of every listed view (business control counts, columns, access, owner, definition); `pvt_compare.py` compares a before and an after snapshot; `pvt_datashare.py` checks the consumer views of the data share and, on evp, the producer views (`view_ids`). View lists: `pvt_evn_views.csv` (704 views in 53 schemas: 59 files, the 62 generated minus 3 already executed, 26 views), `pvt_evt_views.csv` (666 views), `pvt_evp_views.csv` (573 views in 37 schemas); evt and evp lists equal the views of each run's `proposed-ddl`.
  Evidence: `pvt_simple_explanation.md`, `pvt_views_file_howto.md:46-48, 104-106`; row counts of the lists.
  Verified: 2026-12-04
- Compare rules: the definition is judged on the after file only (exists, late-binding, no `_tts` read); business control counts, columns (position, name, type), grants and owner must be equal; row counts are not compared. Verdicts: PASS, FAIL (exit 1), INCOMPLETE (exit 2, nothing differs but some checks did not finish). A view whose column facts exist on only one side is NOT TESTED, not FAIL.
  Evidence: `pvt_simple_explanation.md`; `pvt_compare.py:4-25` and `compare()` at `:111-122`.
  Verified: 2026-12-04
- Why the evp compare of 2026-11-30 gave 246 false column FAILs: in the before run the 6 views of `src_futures_fow_validated` returned `permission denied for schema src_futures_fow_tts` (the tts schema they joined), so no column facts were collected for them; the after run read them (246 column facts). After the fix, the compares `...055944Z` and `...060548Z` have 0 FAIL, 6 `columns` and 552 `data` NOT TESTED; the first compare `...055530Z` had 246 `columns` FAIL.
  Evidence: `pvt_evp_before_20261126T053538Z.csv` (fow `data` rows, error text), `pvt_evp_after_20261130T054907Z.csv`; `pvt_compare_evp_20261130T055530Z.csv`, `...055944Z.csv`, `...060548Z.csv` in `WF/_PVT/outcome/`.
  Verified: 2026-12-04
- evt result: the compare of 2026-11-27 01:07Z has 0 FAIL and 5 data NOT TESTED (4 before-run timeouts of 30 s, 1 `permission denied for schema src_saf_olm_validated`). The earlier compare of 00:33Z had 54 data FAIL "only in BEFORE" and 6 NOT TESTED; the FAILs are not in the later run. Columns are 35,555 ok in both evt snapshots.
  Evidence: `pvt_compare_evt_20261127T010740Z.csv`, `...003332Z.csv`; `pvt_evt_before_...` and `pvt_evt_after_...` (`columns` rows).
  Verified: 2026-12-04
- evp result: INCOMPLETE. Data checks, in views: before run 551 no access, 21 ok, 1 timeout; after run 545 no access, 28 ok (an ok view has two rows, so 42 and 56 rows). The 552 data NOT TESTED in the compare are 545 no access on both sides, 6 fow views (no access before, ok after) and 1 before timeout; mostly `src_saf_olfm_validated` (185), `src_loaniq_validated` (169) and `src_fenergo_validated` (40). Columns: 2,284 ok before and 2,530 after (the 246 extra are the fow views).
  Evidence: `pvt_evp_before_20261126T053538Z.csv`, `pvt_evp_after_20261130T054907Z.csv`, `pvt_compare_evp_20261130T060548Z.csv`.
  Verified: 2026-12-04
- Login `ckuma2` could use 29 of 40 `src*validated` schemas on evp and not 11 (for example `src_4sf_validated`); the group `acg_cgm_eve_developers` is in the ACL of all 29. A non-superuser cannot see when a grant changed (`stl_ddltext` returned no grant rows; `pg_group` and `nspacl` have no timestamps).
  Evidence: read-only queries on evp through `local-superset.py`, 2026-11-30 (session output; not stored in a file).
  Verified: 2026-11-30

## 5. How the CLS process reacts (redshift_apply_cls.yaml)

- The CLS process builds the final view in `<source>_tts` from the tmp view columns and a row of `meta.rs_cls_mapping`. The service checks for new rows every 600 seconds. An initialization row is found by `acg_group_list = '["*"]'` exactly; the table rejects capital letters in names; a missing target schema is only logged ("Skipping").
  Evidence: `cgmde.everest-helm-apps/argo-events/templates/script/redshift_apply_cls.yaml:499-503`, `:829-831`; `argo-events/templates/script/redshift_rls_cls_service.yaml:536` (`time.sleep(600)`); `liquibase/aurora/prod/000024_column_level_security_deployment.sql:165-168`; CLS guide 744779404 §4.1, §4.8.
  Verified: 2026-12-04
- A later change to the tmp view's columns is not followed: the final view gets status `STALE` ("owner action required") in `meta.rs_cls_target_view_log`, and CLS never drops a view (`drop_view()` exists but is not called). A masking change is also not applied while the view is `STALE`. To take new columns, the final view is dropped (ticket "Everest - Access Request", CLS guide FAQ c) after the tmp view change is deployed; CLS then creates it again.
  Evidence: `redshift_apply_cls.yaml:928-938` (`describe_column_change`), `:992-1022` (`decide_existing_view`), `:732` (log table), `:687-689`; CLS guide 744779404 FAQ c.
  Verified: 2026-12-04
- The remediation keeps the tmp view columns identical (names, order, types), so no column change is expected for the final views. Whether CLS marked any final view `STALE` after the change was not checked: `meta.rs_cls_target_view_log` was not read.
  Evidence: the column check of the report (Confluence 2144802353 "How the column check works"); PVT `columns` rows equal before and after in evt (35,555); evp 0 column FAIL in `pvt_compare_evp_20261130T060548Z.csv`.
  Verified: 2026-12-04

## 6. Data share

- `ds_evp` holds 39 schemas; 27 of the 37 evp remediation schemas are in it (560 of the 573 views). The preprod steel thread consumer reads shared base tables for almost every schema; it reads prod `_tmp` views only for fenergo: 40 views in `src_fenergo_validated`, through `src_fenergo_steel_thread_tts.vw_*` (preprod).
  Evidence: `remediation-impact-on-data-share.md` (2026-11-27); `ALTER DATASHARE ds_evp ADD SCHEMA` files in `liquibase-freshwater/redshift/prod` and `liquibase/redshift/prod` (recomputed 2026-12-04); `liquibase/redshift/preprod/000326_create_fenergo_steel_thread_tts.sql` (40 `_tmp` views, line 3 "point to Prod using DataShare").
  Verified: 2026-12-04
- The consumer view still works structurally: the two business control columns are NULL, the positions and types are unchanged (checked on `vw_dbo_address_tmp`, current against proposed); all 40 fenergo views have 0 business control values.
  Evidence: `remediation-impact-on-data-share.md:23-36`; evp `bus-ctrl-stats/view_stats.csv`.
  Verified: 2026-12-04
- Not proven: that a shared view stays in the share after `CREATE OR REPLACE VIEW`; who consumes `ds_evp` outside this repo. The repo shows no schema overlap between the evp remediation list and the shares `ds_evp_maccap` and `ds_everest_to_quasar_lumina`. `pvt_datashare.py` before run: evt 80 `consumer_links`, 1,252 `consumer_columns` and 80 `data` checks, all ok; evp 573 producer `view_ids` ok. No after run exists.
  Evidence: `WF/_PVT/outcome/pvtds_evt_before_20261127T055857Z.csv`, `pvtds_evp_before_20261127T053557Z.csv`; `data-sharing-learnings.md:57`; data-sharing document "Risks".
  Verified: 2026-12-04

## 7. Delivery

- Flow: a pull request with new numbered `.sql` changesets under `liquibase-bondi/{aurora,redshift}/<env>/`; the linter dry-runs each file (`BEGIN ... ROLLBACK`); on merge the Argo CD PostSync job runs Liquibase `update` in `non`; verify, then promote to preprod and prod. Liquibase is forward-only: a rollback is a new, higher-numbered changeset (the Current files hold the previous definitions).
  Evidence: `WF/_Delta/flow-explanation.md`, `WF/_Delta/rollback-implementation-plan.md`; Confluence 2144802353 "Implementation and Rollback Plan".
  Verified: 2026-12-04
- Delta: the earlier change record DLT-3860 deployed the workflow as a one-time tool (analyses views, raises a Liquibase pull request, does not change Redshift; the workflow is removed after execution). A new Delta for evp was drafted with the title "TMP view remediation in EVP (prod) and remove the workflow after successful execution". The Delta page is login-gated, so the text is from the user.
  Evidence: user's paste of the DLT-3860 text and the title instruction, session 2026-11-30 (no file).
  Verified: 2026-11-30
- Review verdict for evp, given in the session: GO WITH CONDITIONS - superuser check of the share objects and grants, re-count of business control values before execution, a canary on a small schema such as `src_floc_validated`, confirm the Liquibase login, Lumina and maccap sign-off.
  Evidence: session review, 2026-11-27 to 2026-11-30 (no file).
  Verified: 2026-11-30
- Confluence pages: 2144802353 "TMP View Remediation Proposal" (results and rules); 948830657 "[Archived] TTS Objects Creation - True to Source(tts) Schema, Tables and Views" (the old tmp view method, v10); 2185449580 "TMP View (TTS Objects Creation) - Quick Steps" (how to create a tmp view in the new style and the CLS initialization row, v1 published 2026-12-02; the earlier page id 2184613428 now returns 404).
  Evidence: `getConfluenceContent` results, 2026-12-02 and 2026-12-04.
  Verified: 2026-12-04

## 8. Open items

- The evp proposed files start with `000605_`; `pvt_views_file_howto.md` says `000610` for evp (lines 39 and 116). `pvt_evp_views.csv` equals the views of the `000605` files (573 of 573), so the list is right and only the howto text is wrong.
  Evidence: `proposed-ddl` file names and `pvt_evp_views.csv`, compared 2026-12-04.
- evp PVT is INCOMPLETE: 552 data checks are NOT TESTED because the before run had no access. A clean before baseline for these views no longer exists, because the change is applied.
  Evidence: section 4.
- Whether the evp Delta was raised and whether the workflow was removed after the run is not known from any file. The working tree has no workflow template for the report (only `argo-events/tests/test_cls_mapping_tmp_view_report.py` and a line in `plat-api/templates/cm.yaml:633`); git could not be read there.
  Evidence: `grep`/`ls` of `cgmde.everest-helm-apps`, 2026-12-04.
- The data-share items marked "not proven" in section 6; the conditions of the evp review verdict in section 7.

## 9. Learnings

- Run the PVT before and after with the same login and the same access. A compare of runs with different access gives false FAILs: treat facts present on one side only as NOT TESTED.
  Evidence: the 246 false column FAILs of `pvt_compare_evp_20261130T055530Z.csv`.
- A tmp view that joins a tts schema is unreadable for a login that cannot read that tts schema: the six fow views failed with `permission denied for schema src_futures_fow_tts`, and became readable after the join was removed.
  Evidence: `pvt_evp_before_20261126T053538Z.csv` (fow `data` rows) and `pvt_evp_after_20261130T054907Z.csv`.
- State the unit of every count: a PVT `ok` data check has two rows per view, `no access` and `timeout` one, so mixing rows and views gave wrong numbers.
  Evidence: evp before file: 42 `ok` rows are 21 views.
- For CLS, change the tmp view first and drop the final view second; if the final view is dropped first, CLS creates it again from the old columns.
  Evidence: `redshift_apply_cls.yaml:1083-1088` (create when the view is missing), section 5.
