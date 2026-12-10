set session authorization magraw1;
select count(*) from src_saf_sapphire_sit_rls_validated.position_copy_cgmde_38981_20250613055144;
 
As per RLS: 215 records should come in count(*) for ACG Group user:
select count(*) from src_saf_sapphire_sit_rls_validated.position_copy_cgmde_38981_20250614 where broker_group_code = 'JPMSHGH';
 
-------------------------------------------------
 
RLS and CLS queries:
insert into meta.rs_rls_policy_master(row_level_policy_id,policy_name,rule_description)
                    values (2099,'clsplusrls_test_possition_view_2_cgmde_38981_20250614_manish','[{"column_name": "broker_group_code", "column_values": ["JPMSHGH"], "datatype": "varchar(30)", "operator": "IN"}]')
 
select * from meta.rs_rls_policy_master  where policy_name = 'clsplusrls_test_possition_view_2_cgmde_38981_20250614_manish'
 
insert into meta.rs_rls_policy_mapping(mapping_id,policy_name,schema_name,table_list,acg_group_list)
                    values (1985,'clsplusrls_test_possition_view_2_cgmde_38981_20250614_manish','src_saf_sapphire_sit_rls_validated','["position_copy_cgmde_38981_20250613055144"]','["ACG-CGM-EVE-SIT-TESTING-GROUP4-READ","ACG-CGM-EVE-SIT-TESTING-GROUP5-READ"]')
 
---------- CLS:
insert into meta.rs_cls_mapping(mapping_id,schema_name,table_list,masked_column_list,acg_group_list)
                    values (2756250,'src_saf_sapphire_sit_rls_validated','["position_copy_cgmde_38981_20250613055144"]','["*"]','["*"]')
                    insert into meta.rs_cls_mapping(mapping_id,schema_name,table_list,masked_column_list,acg_group_list)
                    values (2762635,'src_saf_sapphire_sit_rls_validated','["position_copy_cgmde_38981_20250613055144"]','["broker_group_code"]','["ACG-CGM-EVE-SIT-TESTING-GROUP4-READ","ACG-CGM-EVE-SIT-TESTING-GROUP5-READ"]')
                    select * from meta.rs_cls_mapping where mapping_id in (2756250, 2762635)



--Code Review--

select * from meta.rs_cls_mapping
where mapping_id = 36
or schema_name = 'src_saf_sapphire_sit_rls_validated'

select * from meta.rs_cls_mapping

select * from meta.rs_rls_policy_master where policy_name like '%cgmde%' and row_level_policy_id > 1191

--DELETE FROM meta.rs_rls_policy_master
WHERE policy_name LIKE '%cgmde%'
  AND row_level_policy_id > 1191;
  
select * FROM meta.rs_rls_policy_mapping
WHERE policy_name LIKE '%cgmde%' and mapping_id > 1221;

--DELETE FROM meta.rs_rls_policy_mapping
WHERE policy_name LIKE '%cgmde%' and mapping_id > 1221;

--------------------------------------------------
--Debug with Agent
  SELECT *
  FROM meta.snapshots_config
  WHERE config_id IN (
      26829, 26831, 27178, 27182, 27183,
      27361, 27362, 27363, 27369, 27382,
      27383, 27384, 27385, 27390, 27391,
      27392, 27393, 27589, 32920, 32931
  )
  ORDER BY config_id;
    
  --UPDATE meta.snapshots_config
  SET scheduling_timeout = 60
  WHERE config_id = 26829 AND config_version = 1;

  SELECT test_case_id, event, assertion_rule, sleep
  FROM meta.test_runner_rs_cls_mapping
  WHERE assertion_rule = 'AR_Verify_Access_Masked_Col'
  ORDER BY test_case_id;
  

  --UPDATE meta.test_runner_rs_cls_mapping
  SET sleep = 5400
  WHERE assertion_rule = 'AR_Verify_Access_Masked_Col';
  
  DELETE FROM meta.rs_cls_mapping WHERE mapping_id IN (3823179, 3823515);
  DROP TABLE IF EXISTS src_saf_sapphire_sit_rls_validated.cls_test_account_cgmde39587_20260702101647;
  
  
  
  -- Check via pg_catalog (user-agnostic, always shows physical objects):
  SELECT nspname as schema_name, relname as table_name, relkind,
         pg_get_userbyid(relowner) as owner
  FROM pg_catalog.pg_class c
  JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace
  WHERE nspname = 'src_saf_sapphire_sit_rls_validated'
    AND relname LIKE 'cls_test_account_cgmde39587%'
  ORDER BY relname;

  -- For historic table existence, Redshift has no native audit trail for DDL
  -- but SVL_STATEMENTTEXT captures DDL if retention is available:
  SELECT userid, starttime, type, text
  FROM svl_statementtext
  WHERE text ILIKE '%cls_test_account_cgmde39587_%'
    AND starttime >= '2026-07-02 02:00:00'
  ORDER BY starttime;
  
  
  
--Manual Veification ---------------------
select * from src_saf_sapphire_sit_rls_validated.cls_test_account_cgmde39587_test;
select * from src_saf_sapphire_sit_rls_validated.vw_cls_test_account_cgmde39587_test;


--2a. Find the current max mapping_id
SELECT max(mapping_id) AS current_max FROM meta.rs_cls_mapping;

--2b. Insert the Init mapping
--This tells the platform the table exists (wildcard * means no masking — just register the table).

INSERT INTO meta.rs_cls_mapping
    (mapping_id, schema_name, table_list, masked_column_list, acg_group_list, cls_status)
VALUES (
    3824296,
    'src_saf_sapphire_sit_rls_validated',
    '["cls_test_account_cgmde39587_ck_20260703_1600"]',
    '["*"]',
    '["*"]',
    'enable'
);

--2c. Insert the Cls mapping
--This is the actual CLS rule — masks numberofemployees for the ACG group.

INSERT INTO meta.rs_cls_mapping
    (mapping_id, schema_name, table_list, masked_column_list, acg_group_list, cls_status)
VALUES (
    3824307,
    'src_saf_sapphire_sit_rls_validated',
    '["cls_test_account_cgmde39587_ck_20260703_1600"]',
    '["numberofemployees"]',
    '["ACG-CGM-EVE-SIT-TESTING-GROUP4-READ"]',
    'enable'
);

--2d. Verify both rows are there
SELECT mapping_id, table_list, masked_column_list, acg_group_list, cls_status
FROM meta.rs_cls_mapping
WHERE mapping_id IN (3824196, 3824296, 3824197);

--3a. Check recent batch timestamps (Redshift)
SELECT DISTINCT sql_rcv_time, COUNT(*) AS rows_in_batch
SELECT *
FROM meta.user_access_on_table_columns
--GROUP BY sql_rcv_time
ORDER BY sql_rcv_time DESC
LIMIT 5;
--Re-run this every 10 minutes. A new sql_rcv_time entry should appear within ~40 minutes of your INSERT TIME. That means the platform ran a cycle.

--3b. Wide search — did platform touch your table at all?
SELECT *
FROM meta.user_access_on_table_columns
--WHERE table_name = 'cls_test_account_cgmde39587_ck_20260703_1600'
ORDER BY sql_rcv_time DESC
LIMIT 5;

--3c. Exact query — did platform write the masking rule?
--This is the same query the test automation polls.

SELECT DISTINCT username, rs_group, schema_name, table_name, column_name, sql_rcv_time
FROM meta.user_access_on_table_columns
WHERE table_name  like '%_test_account_cgmde%' --ck_20260703_1600'
  AND username    = 'cgmev_security_qa4'
  AND rs_group    = 'acg_cgm_eve_sit_testing_group4_read'
  --AND column_name = 'numberofemployees'
ORDER BY sql_rcv_time DESC
LIMIT 5;
  
  
  
--Cleanup
--DELETE FROM meta.rs_cls_mapping
WHERE mapping_id IN (3824197);

SELECT * FROM meta.rs_cls_mapping WHERE mapping_id IN (3824196, 3824197);

  ---
  CLS Test Object Cleanup Queries

  Scope: CLS test cases only (20 TCs)
  TC IDs (both with and without hyphen are matched):
    CGMDE38965, CGMDE40735, CGMDE39513, CGMDE39590, CGMDE39500,
    CGMDE38970, CGMDE39001, CGMDE38981, CGMDE39520, CGMDE39003,
    CGMDE39587, CGMDE40582, CGMDE40054, CGMDE38979, CGMDE38966,
    CGMDE39521, CGMDE39512, CGMDE39872, CGMDE52766, CGMDE39596

  Two naming variants exist (both are test-created):
  - Variant A — TC ID without hyphen: cgmde38965 → e.g. asset__history_cgmde38965_20260622100254
  - Variant B — TC ID with hyphen: CGMDE-38965 normalized to cgmde_38965 → e.g. asset__history_cgmde_38965_20250413132804

  CLS TC filter regex (Variant A):
    cgmde(38965|40735|39513|39590|39500|38970|39001|38981|39520|39003|39587|40582|40054|38979|38966|39521|39512|39872|52766|39596)

  CLS TC filter regex (Variant B):
    cgmde_(38965|40735|39513|39590|39500|38970|39001|38981|39520|39003|39587|40582|40054|38979|38966|39521|39512|39872|52766|39596)

  ---
  STEP 1 — INSPECT (safe, no deletes)

  Run these first. Review the output before proceeding to Step 2.

  Views — Variant A (CLS TCs, no hyphen)
  SELECT schemaname, viewname,
         REGEXP_SUBSTR(viewname, 'cgmde[0-9]+') AS test_case_id,
         REGEXP_SUBSTR(viewname, '[0-9]{14}$') AS testset_run_id
  FROM pg_views
  WHERE schemaname = 'src_saf_sapphire_sit_rls_validated'
    AND viewname ~ '^vw_.+_cgmde[0-9]+_[0-9]{14}$'
    AND REGEXP_SUBSTR(viewname, 'cgmde[0-9]+') IN (
          'cgmde38965','cgmde40735','cgmde39513','cgmde39590','cgmde39500',
          'cgmde38970','cgmde39001','cgmde38981','cgmde39520','cgmde39003',
          'cgmde39587','cgmde40582','cgmde40054','cgmde38979','cgmde38966',
          'cgmde39521','cgmde39512','cgmde39872','cgmde52766','cgmde39596'
        )
  ORDER BY viewname;

  Views — Variant B (CLS TCs, with hyphen)
  SELECT schemaname, viewname,
         REGEXP_SUBSTR(viewname, 'cgmde_[0-9]+') AS test_case_id,
         REGEXP_SUBSTR(viewname, '[0-9]{14}$') AS testset_run_id
  FROM pg_views
  WHERE schemaname = 'src_saf_sapphire_sit_rls_validated'
    AND regexp_instr(viewname, 'cgmde_[0-9]+_[0-9]{14}') > 0
    AND regexp_instr(viewname, 'cgmde[0-9]+_[0-9]{14}') = 0
    AND REGEXP_SUBSTR(viewname, 'cgmde_[0-9]+') IN (
          'cgmde_38965','cgmde_40735','cgmde_39513','cgmde_39590','cgmde_39500',
          'cgmde_38970','cgmde_39001','cgmde_38981','cgmde_39520','cgmde_39003',
          'cgmde_39587','cgmde_40582','cgmde_40054','cgmde_38979','cgmde_38966',
          'cgmde_39521','cgmde_39512','cgmde_39872','cgmde_52766','cgmde_39596'
        )
  ORDER BY viewname;

  Tables — Variant A (CLS TCs, no hyphen)
  SELECT schemaname, tablename,
         REGEXP_SUBSTR(tablename, 'cgmde[0-9]+') AS test_case_id,
         REGEXP_SUBSTR(tablename, '[0-9]{14}$') AS testset_run_id
  FROM pg_tables
  WHERE schemaname = 'src_saf_sapphire_sit_rls_validated'
    AND tablename ~ '^.+_cgmde[0-9]+_[0-9]{14}$'
    AND REGEXP_SUBSTR(tablename, 'cgmde[0-9]+') IN (
          'cgmde38965','cgmde40735','cgmde39513','cgmde39590','cgmde39500',
          'cgmde38970','cgmde39001','cgmde38981','cgmde39520','cgmde39003',
          'cgmde39587','cgmde40582','cgmde40054','cgmde38979','cgmde38966',
          'cgmde39521','cgmde39512','cgmde39872','cgmde52766','cgmde39596'
        )
  ORDER BY tablename;

  Tables — Variant B (CLS TCs, with hyphen)
  SELECT schemaname, tablename,
         REGEXP_SUBSTR(tablename, 'cgmde_[0-9]+') AS test_case_id,
         REGEXP_SUBSTR(tablename, '[0-9]{14}$') AS testset_run_id
  FROM pg_tables
  WHERE schemaname = 'src_saf_sapphire_sit_rls_validated'
    AND regexp_instr(tablename, 'cgmde_[0-9]+_[0-9]{14}') > 0
    AND regexp_instr(tablename, 'cgmde[0-9]+_[0-9]{14}') = 0
    AND REGEXP_SUBSTR(tablename, 'cgmde_[0-9]+') IN (
          'cgmde_38965','cgmde_40735','cgmde_39513','cgmde_39590','cgmde_39500',
          'cgmde_38970','cgmde_39001','cgmde_38981','cgmde_39520','cgmde_39003',
          'cgmde_39587','cgmde_40582','cgmde_40054','cgmde_38979','cgmde_38966',
          'cgmde_39521','cgmde_39512','cgmde_39872','cgmde_52766','cgmde_39596'
        )
  ORDER BY tablename;

  RLS Policies (CLS TCs only)
  SELECT polname, COUNT(*) AS policy_count
  FROM pg_catalog.svv_rls_policy
  WHERE polname ~ 'cgmde(38965|40735|39513|39590|39500|38970|39001|38981|39520|39003|39587|40582|40054|38979|38966|39521|39512|39872|52766|39596)'
     OR polname ~ 'cgmde_(38965|40735|39513|39590|39500|38970|39001|38981|39520|39003|39587|40582|40054|38979|38966|39521|39512|39872|52766|39596)'
  GROUP BY polname;

  Run IDs represented (cross-reference historical runs — CLS TCs only)
  SELECT REGEXP_SUBSTR(tablename, '[0-9]{14}$') AS testset_run_id,
         COUNT(*) AS table_count
  FROM pg_tables
  WHERE schemaname = 'src_saf_sapphire_sit_rls_validated'
    AND (
          (regexp_instr(tablename, 'cgmde[0-9]+_[0-9]{14}') > 0
           AND REGEXP_SUBSTR(tablename, 'cgmde[0-9]+') IN (
                 'cgmde38965','cgmde40735','cgmde39513','cgmde39590','cgmde39500',
                 'cgmde38970','cgmde39001','cgmde38981','cgmde39520','cgmde39003',
                 'cgmde39587','cgmde40582','cgmde40054','cgmde38979','cgmde38966',
                 'cgmde39521','cgmde39512','cgmde39872','cgmde52766','cgmde39596'
               ))
       OR (regexp_instr(tablename, 'cgmde_[0-9]+_[0-9]{14}') > 0
           AND regexp_instr(tablename, 'cgmde[0-9]+_[0-9]{14}') = 0
           AND REGEXP_SUBSTR(tablename, 'cgmde_[0-9]+') IN (
                 'cgmde_38965','cgmde_40735','cgmde_39513','cgmde_39590','cgmde_39500',
                 'cgmde_38970','cgmde_39001','cgmde_38981','cgmde_39520','cgmde_39003',
                 'cgmde_39587','cgmde_40582','cgmde_40054','cgmde_38979','cgmde_38966',
                 'cgmde_39521','cgmde_39512','cgmde_39872','cgmde_52766','cgmde_39596'
               ))
        )
  GROUP BY 1 ORDER BY 1;

  ---
  STEP 2 — GENERATE DROP STATEMENTS

  Each query produces DDL strings. Review the output, then execute the generated statements. Requires Redshift superuser connection (cgmev_security_qa4).

  Order: DROP VIEWS first, then DROP TABLES.

  -- Views Variant A (CLS TCs)
  SELECT 'DROP VIEW IF EXISTS ' || schemaname || '.' || viewname || ';' AS drop_stmt
  FROM pg_views
  WHERE schemaname = 'src_saf_sapphire_sit_rls_validated'
    AND viewname ~ '^vw_.+_cgmde[0-9]+_[0-9]{14}$'
    AND REGEXP_SUBSTR(viewname, 'cgmde[0-9]+') IN (
          'cgmde38965','cgmde40735','cgmde39513','cgmde39590','cgmde39500',
          'cgmde38970','cgmde39001','cgmde38981','cgmde39520','cgmde39003',
          'cgmde39587','cgmde40582','cgmde40054','cgmde38979','cgmde38966',
          'cgmde39521','cgmde39512','cgmde39872','cgmde52766','cgmde39596'
        )
  ORDER BY viewname;

  -- Views Variant B (CLS TCs)
  SELECT 'DROP VIEW IF EXISTS ' || schemaname || '.' || viewname || ';' AS drop_stmt
  FROM pg_views
  WHERE schemaname = 'src_saf_sapphire_sit_rls_validated'
    AND regexp_instr(viewname, 'cgmde_[0-9]+_[0-9]{14}') > 0
    AND regexp_instr(viewname, 'cgmde[0-9]+_[0-9]{14}') = 0
    AND REGEXP_SUBSTR(viewname, 'cgmde_[0-9]+') IN (
          'cgmde_38965','cgmde_40735','cgmde_39513','cgmde_39590','cgmde_39500',
          'cgmde_38970','cgmde_39001','cgmde_38981','cgmde_39520','cgmde_39003',
          'cgmde_39587','cgmde_40582','cgmde_40054','cgmde_38979','cgmde_38966',
          'cgmde_39521','cgmde_39512','cgmde_39872','cgmde_52766','cgmde_39596'
        )
  ORDER BY viewname;

  -- Tables Variant A (CLS TCs)
  SELECT 'DROP TABLE IF EXISTS ' || schemaname || '.' || tablename || ';' AS drop_stmt
  FROM pg_tables
  WHERE schemaname = 'src_saf_sapphire_sit_rls_validated'
    AND tablename ~ '^.+_cgmde[0-9]+_[0-9]{14}$'
    AND REGEXP_SUBSTR(tablename, 'cgmde[0-9]+') IN (
          'cgmde38965','cgmde40735','cgmde39513','cgmde39590','cgmde39500',
          'cgmde38970','cgmde39001','cgmde38981','cgmde39520','cgmde39003',
          'cgmde39587','cgmde40582','cgmde40054','cgmde38979','cgmde38966',
          'cgmde39521','cgmde39512','cgmde39872','cgmde52766','cgmde39596'
        )
  ORDER BY tablename;

  -- Tables Variant B (CLS TCs)
  SELECT 'DROP TABLE IF EXISTS ' || schemaname || '.' || tablename || ';' AS drop_stmt
  FROM pg_tables
  WHERE schemaname = 'src_saf_sapphire_sit_rls_validated'
    AND regexp_instr(tablename, 'cgmde_[0-9]+_[0-9]{14}') > 0
    AND regexp_instr(tablename, 'cgmde[0-9]+_[0-9]{14}') = 0
    AND REGEXP_SUBSTR(tablename, 'cgmde_[0-9]+') IN (
          'cgmde_38965','cgmde_40735','cgmde_39513','cgmde_39590','cgmde_39500',
          'cgmde_38970','cgmde_39001','cgmde_38981','cgmde_39520','cgmde_39003',
          'cgmde_39587','cgmde_40582','cgmde_40054','cgmde_38979','cgmde_38966',
          'cgmde_39521','cgmde_39512','cgmde_39872','cgmde_52766','cgmde_39596'
        )
  ORDER BY tablename;

  ---
  STEP 3 — VERIFY (run after executing drops)

  SELECT
    (SELECT COUNT(*) FROM pg_views
     WHERE schemaname = 'src_saf_sapphire_sit_rls_validated'
       AND (
             (regexp_instr(viewname, 'cgmde[0-9]+_[0-9]{14}') > 0
              AND REGEXP_SUBSTR(viewname, 'cgmde[0-9]+') IN (
                    'cgmde38965','cgmde40735','cgmde39513','cgmde39590','cgmde39500',
                    'cgmde38970','cgmde39001','cgmde38981','cgmde39520','cgmde39003',
                    'cgmde39587','cgmde40582','cgmde40054','cgmde38979','cgmde38966',
                    'cgmde39521','cgmde39512','cgmde39872','cgmde52766','cgmde39596'
                  ))
          OR (regexp_instr(viewname, 'cgmde_[0-9]+_[0-9]{14}') > 0
              AND regexp_instr(viewname, 'cgmde[0-9]+_[0-9]{14}') = 0
              AND REGEXP_SUBSTR(viewname, 'cgmde_[0-9]+') IN (
                    'cgmde_38965','cgmde_40735','cgmde_39513','cgmde_39590','cgmde_39500',
                    'cgmde_38970','cgmde_39001','cgmde_38981','cgmde_39520','cgmde_39003',
                    'cgmde_39587','cgmde_40582','cgmde_40054','cgmde_38979','cgmde_38966',
                    'cgmde_39521','cgmde_39512','cgmde_39872','cgmde_52766','cgmde_39596'
                  ))
           )) AS views_remaining,
    (SELECT COUNT(*) FROM pg_tables
     WHERE schemaname = 'src_saf_sapphire_sit_rls_validated'
       AND (
             (regexp_instr(tablename, 'cgmde[0-9]+_[0-9]{14}') > 0
              AND REGEXP_SUBSTR(tablename, 'cgmde[0-9]+') IN (
                    'cgmde38965','cgmde40735','cgmde39513','cgmde39590','cgmde39500',
                    'cgmde38970','cgmde39001','cgmde38981','cgmde39520','cgmde39003',
                    'cgmde39587','cgmde40582','cgmde40054','cgmde38979','cgmde38966',
                    'cgmde39521','cgmde39512','cgmde39872','cgmde52766','cgmde39596'
                  ))
          OR (regexp_instr(tablename, 'cgmde_[0-9]+_[0-9]{14}') > 0
              AND regexp_instr(tablename, 'cgmde[0-9]+_[0-9]{14}') = 0
              AND REGEXP_SUBSTR(tablename, 'cgmde_[0-9]+') IN (
                    'cgmde_38965','cgmde_40735','cgmde_39513','cgmde_39590','cgmde_39500',
                    'cgmde_38970','cgmde_39001','cgmde_38981','cgmde_39520','cgmde_39003',
                    'cgmde_39587','cgmde_40582','cgmde_40054','cgmde_38979','cgmde_38966',
                    'cgmde_39521','cgmde_39512','cgmde_39872','cgmde_52766','cgmde_39596'
                  ))
           )) AS tables_remaining;
  -- Both should return 0

  
  
