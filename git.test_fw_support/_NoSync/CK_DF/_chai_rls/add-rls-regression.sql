-- ============================================================================
-- Aurora insert: register RLS test cases in meta.test_runner_mapping so the
-- regression-stats report (testset_reg_stats.py) can compute per-sub-group
-- TC counts for the RLS deliverable.
--
-- Why this exists:
--   - RLS does NOT use meta.test_runner_mapping for runtime TC selection
--     (RLS reads from meta.rs_rls_policy_details_automation in the framework
--     under testset/templates/script/automation-testset/testset_reg_rls.yaml).
--   - The regression-stats report's `_logical_tc_list_sql` and
--     `_l2_tc_list_sql` query meta.test_runner_mapping directly via
--     `test_profile LIKE '%regression_rls: true%'` to count monitored TCs.
--   - Without these rows, the RLS row in the report's coverage tables
--     (Test Case Count by Sub-Group / Test Case Coverage) would be 0.
--   - The existing INNER JOIN in `_l2_wf_stat_sql`
--     (regression INNER JOIN names ON test_case_id) also requires these rows;
--     otherwise the RLS sub-group's failure breakdown returns nothing.
--
-- Idempotent via ON CONFLICT — safe to re-run.
-- The conflict target matches the compound UNIQUE constraint
-- (test_case_id, test_function, test_set).
--
-- Profile semantics:
--   * 14 active TCs (rs_rls_policy_details_automation.is_active = TRUE)
--     get `regression_rls: true` so they show as "Daily Monitored".
--   * 2 inactive TCs (CGMDE33070 deactivated, CGMDE33413 redundant per
--     RLS triage memory) get `regression_rls: false` so the report shows
--     them under "TCs Not Monitored" — accurate coverage picture.
--
-- Generated 2026-06-11.
-- ============================================================================

BEGIN;

-- Active RLS TCs (regression_rls: true) -- 14 rows
INSERT INTO meta.test_runner_mapping
    (test_case_id, test_function, test_sleep_time, is_active, test_set, test_set_type, ingestion_type, test_profile)
VALUES
    ('CGMDE32524', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33066', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33067', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33069', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33166', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33177', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33304', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33305', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33412', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33659', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33676', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33691', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33703', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]'),
    ('CGMDE33704', 'RLS', 0, TRUE, 'RLS-Regression', NULL, NULL, '[{regression_rls: true}]')
ON CONFLICT (test_case_id, test_function, test_set) DO NOTHING;

-- Inactive RLS TCs (regression_rls: false) -- 2 rows
-- CGMDE33070: deactivated in rs_rls_policy_details_automation
-- CGMDE33413: redundant, deactivated 2026-01-22 per RLS triage ISSUE-008
INSERT INTO meta.test_runner_mapping
    (test_case_id, test_function, test_sleep_time, is_active, test_set, test_set_type, ingestion_type, test_profile)
VALUES
    ('CGMDE33070', 'RLS', 0, FALSE, 'RLS-Regression', NULL, NULL, '[{regression_rls: false}]'),
    ('CGMDE33413', 'RLS', 0, FALSE, 'RLS-Regression', NULL, NULL, '[{regression_rls: false}]')
ON CONFLICT (test_case_id, test_function, test_set) DO NOTHING;

-- Verify
SELECT test_case_id, test_function, is_active, test_set, test_profile
FROM meta.test_runner_mapping
WHERE test_function = 'RLS'
ORDER BY test_case_id;

COMMIT;

-- Rollback (if ever needed — uncomment the block below and run separately):
-- DELETE FROM meta.test_runner_mapping
--  WHERE test_function = 'RLS'
--    AND test_set = 'RLS-Regression';