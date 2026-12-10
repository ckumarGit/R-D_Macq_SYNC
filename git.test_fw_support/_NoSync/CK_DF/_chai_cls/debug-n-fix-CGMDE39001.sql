--Past Pass CGMDE39596 CGMDE39001
select testset_run_id, pass_ratio, list_of_executed_tc, list_of_fail_tc, testset_run_wf  from meta.testset_regression_result trr 
where testset_run_wf like 'testset-runner-regression-cls%' 
and pass_ratio like '%/20'
and list_of_executed_tc like '%CGMDE39001%'
and list_of_fail_tc not like '%CGMDE39001%'
order by testset_run_id desc


SELECT  *  FROM meta.test_results where 
--testset_run_id = '20260727075214' or 
test_case_id = 'CGMDE39001' 
OR (schema_table like '%src_saf_sapphire_sit_rls_validated%')
order by testset_run_id desc

AND assertion_rule like '')
AND regression_result = 'FAIL' -- with just schema and table name combine


SELECT *
FROM meta.test_results
WHERE schema_table LIKE '%src_saf_sapphire_sit_rls_validated%'
  AND LOWER(REGEXP_SUBSTR(test_case_id, 'CGMDE[0-9]+')) IN (
      'cgmde38965','cgmde40735','cgmde39513','cgmde39590','cgmde39500',
      'cgmde38970','cgmde39001','cgmde38981','cgmde39520','cgmde39003',
      'cgmde39587','cgmde40582','cgmde40054','cgmde38979','cgmde38966',
      'cgmde39521','cgmde39512','cgmde39872','cgmde52766','CGMDE39001'
  )
ORDER BY testset_run_id DESC;

  --UPDATE meta.test_runner_rs_cls_mapping
    SET
        assertion_rule = 'AR_Verify_TC_Worker_Log_Error',
        expected_log_message = 'Error - (psycopg2.errors.RaiseException) Invalid insert: masked_column_list is ["*"] but table_list has more than one value
    CONTEXT:  PL/pgSQL function check_invalid_insert_initialization_in_table_jsonb() line 10 at RAISE',
        query_snippet = 'insert into meta.rs_cls_mapping('
  WHERE test_case_id = 'CGMDE39001' AND mapping_id = 496;


  SELECT * from meta.test_runner_rs_cls_mapping
  --UPDATE meta.test_runner_rs_cls_mapping
  --SET sleep = 7200
  WHERE test_case_id = 'CGMDE39001' AND mapping_id = 496;

  --UPDATE meta.test_runner_rs_cls_mapping
  SET expected_log_message = 'ACG group ''acg_testing_group4_read'' does not exist. Skipping..',
      target_view_name = 'acg_testing_group4_read'
  WHERE test_case_id = 'CGMDE39001'
    AND mapping_id = 431;
  
  --UPDATE meta.test_runner_rs_cls_mapping
  SET expected_log_message = 'schema/table/column does not exist. Please check this rule.',
      target_view_name = 'account_type_c_abc'
  WHERE test_case_id = 'CGMDE39001'
    AND mapping_id = 432;

SELECT * FROM meta.test_runner_rs_cls_mapping where test_case_id = 'CGMDE39001' order by mapping_id

select current_user, session_user;

insert into meta.rs_cls_mapping(mapping_id,schema_name,table_list,masked_column_list,acg_group_list,cls_status)
                    values (3676734,'src_saf_sapphire_sit_rls_validated','["cls_test_account_CGMDE39001_20260727075214","asset__history_CGMDE39001_20260727075214"]','["*"]','["*"]','enable')
                    
SELECT max(mapping_id) from meta.rs_cls_mapping 

SELECT * from meta.rs_cls_mapping  where mapping_id > 3676237 or schema_name = 'src_saf_sapphire_sit_rls_validated'


INSERT INTO meta.rs_cls_mapping (mapping_id, schema_name, table_list, masked_column_list, acg_group_list, cls_status)
  VALUES (
      (SELECT max(mapping_id) FROM meta.rs_cls_mapping) + 1,
      'src_saf_sapphire_sit_rls_validated',
      '["cls_test_account_CGMDE39001_test","asset__history_CGMDE39001_test"]',
      '["*"]',
      '["*"]',
      'enable'
  );
  
  