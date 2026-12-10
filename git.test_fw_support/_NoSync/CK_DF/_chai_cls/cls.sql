select testset_run_id, pass_ratio, list_of_executed_tc, list_of_fail_tc, testset_run_wf  from meta.testset_regression_result trr where testset_run_wf like 'testset-runner-regression-debug-cls%' order by testset_run_id desc limit 14;

SELECT * from meta.rs_cls_mapping where mapping_id = '3512191' and schema_name = 'src_saf_sapphire_sit_rls_validated' and table_list like '%position_copy_%'

SELECT * from src_saf_sapphire_sit_rls_validated.asset__history_cgmde_52766_20250705010935

SELECT * FROM meta.rs_rls_policy_master where policy_name like 'clsplusrls_test_possition_view' and rule_description = '[{"column_name": "broker_group_code", "column_values": ["JPMSHGH"], "datatype": "varchar(30)", "operator": "IN"}]'

SELECT * from meta.test_runner_rs_cls_mapping where test_case_id = 'CGMDE-39521'

--update meta.test_runner_rs_cls_mapping set sleep = 1800 where test_case_id in ('CGMDE-39500')

SELECT * from src_saf_sapphire_sit_rls_validated.vw_cls_test_account_cgmde_39500_20250529022155

SELECT  *  FROM meta.test_results where testset_run_id = '20250717025545' AND regression_result = 'FAIL' -- with just schema and table name combine

SELECT  *  FROM meta.test_results where testset_run_id = '20250717050247' AND regression_result = 'FAIL' -- added test description patch

SELECT  *  FROM meta.cls_test_results where testset_run_id = '20250705010935' AND regression_result = 'FAIL'

SELECT  *  FROM meta.test_results where testset_run_id = '20250707122705' AND regression_result = 'FAIL' -- Shobit deubg WF SELECTed TCs

SELECT * from meta.cls_test_results where test_case_id = 'CGMDE-39521' and regression_result = 'FAIL'

SELECT DISTINCT test_case_id from meta.cls_test_results where testset_run_id = '20250704073245' AND regression_result = 'FAIL'

SELECT  *  FROM meta.test_results where testset_run_id = '20250704062053' AND regression_result = 'FAIL'
AND testset_run_wf = 'testset-runner-regression-cls-1751564100' 
AND regression_result = 'FAIL' and test_case_id = 'CGMDE-38965'
UNION ALL
SELECT  test_case_id, Schema_table, regression_result, testset_run_wf FROM meta.test_results where testset_run_id = '20250630023614' 
--AND regression_result = 'PASS' 
and test_case_id = 'CGMDE-39596'

SELECT  *  FROM meta.test_results where testset_run_id = '20260704021321' AND regression_result <> 'PASS'

SELECT *  FROM meta.cls_test_results where testset_run_id = '20250705065326' --Rules are not updated by platform service so marking assertions to fail
SELECT *  FROM meta.cls_test_results where testset_run_id = '20250705053920' --index 0 is out of bounds for axis 0 with size 0
SELECT *  FROM meta.cls_test_results where testset_run_id = '20250705080702' --index 0 is out of bounds for axis 0 with size 0
SELECT *  FROM meta.cls_test_results where testset_run_id = '20260704021321' --index 0 is out of bounds for axis 0 with size 0 
          /*
          row is 'tag_group'.
          But in your dtypes_df, there is no row where column_name == 'tag_group'.
          So, dtypes_df.loc[dtypes_df['column_name'] == row, 'data_type'] returns an empty Series.
          Trying to access .values[0] on an empty array raises the exception.
          */

SELECT *  FROM meta.cls_test_results where testset_run_id = '20250706002732' --All with logging
          /*
          
          Initialization Failed
          
          
          2025-07-06 01:28:54 ERROR    Error running query - select * from src_saf_sapphire_sit_rls_validated.vw_position_copy_cgmde_40582_20250706002732. 
          Error - (psycopg2.errors.UndefinedTable) relation "src_saf_sapphire_sit_rls_validated.vw_position_copy_cgmde_40582_20250706002732" does not exist
          
          [SQL: select * from src_saf_sapphire_sit_rls_validated.vw_position_copy_cgmde_40582_20250706002732]
          (Background on this error at: https://sqlalche.me/e/14/f405)
          2025-07-06 01:28:54 INFO     Failed to assert AR_Verify_View_Exists rule ERROR: query could not run
          */


SELECT *  FROM meta.cls_test_results where testset_run_id = '20250706023521' AND regression_result = 'FAIL'--All with write table logging RUN1 - 2TC Failed

SELECT *  FROM meta.cls_test_results where testset_run_id = '20250706052433' AND regression_result = 'FAIL'--All with write table logging RUN2 - 4TC Failed

SELECT *  FROM meta.cls_test_results where testset_run_id = '20250706080526' AND regression_result = 'FAIL'--All with updated logging RUN1 

SELECT *  FROM meta.cls_test_results where testset_run_id = '20250706133103' AND regression_result = 'FAIL'--All with updated logging RUN2

SELECT *  FROM meta.cls_test_results where testset_run_id = '20250706200622' AND regression_result = 'FAIL'--All with updated logging RUN3
/*
-- ERROR: query could not run
--Rules are not updated by platform service so marking assertions to fail
--NULL
*/

SELECT *  FROM meta.test_results where testset_run_id = '20250706095307' AND regression_result = 'FAIL'--local test of PR RUN1 6 Fail
          /*
          -- Policy is not updated by platform service so marking assertions to fail
          -- Rules are not updated by platform service so marking assertions to fail
          -- ERROR: query could not run
          -- NULL
          -- 'NoneType' object has no attribute 'to_csv'
          */

SELECT *  FROM meta.test_results where testset_run_id in ('20250703173504', '20250704173503', '20250706175503') AND regression_result = 'FAIL' --dashboard 20250706175503 = 5 Fail


select * from meta.config_monitor where tc_id like 'CGMDE27016';

select * from meta.test_results 

SELECT * from meta.test_runner_mapping where test_profile like '%regression_cls:%'

SELECT * from meta.test_runner_mapping where test_case_id like 'CGMDE-%'

SELECT * from meta.test_runner_mapping where test_profile like '%{regression_cls: true%'

--Query to disable the 7 FAILs (make only 13 execute)

--UPDATE meta.test_runner_mapping
  SET test_profile = REPLACE(test_profile, 'regression_cls: true', 'regression_cls: false')
  WHERE test_case_id IN (
      'CGMDE38970',
      'CGMDE39001',
      'CGMDE39513',
      'CGMDE39521',
      'CGMDE39596',
      'CGMDE40735',
      'CGMDE52766'
  );


--Query to revert (restore all 20)
--UPDATE meta.test_runner_mapping
  SET test_profile = REPLACE(test_profile, 'regression_cls: false', 'regression_cls: true')
  WHERE test_case_id IN (
--      'CGMDE38970',
--      'CGMDE39001',
--      'CGMDE39513',
--      'CGMDE39521',
--      'CGMDE39596',
--      'CGMDE40735',
--      'CGMDE52766'
  );
--update meta.test_runner_mapping set test_profile = '[{regression_cls: false}]' where test_case_id = 'CGMDE-38981'
--update meta.test_runner_mapping set test_profile = '[{regression_cls: true}, {regression_cls_debug: true}]' where test_case_id in ('CGMDE-40735', 'CGMDE-39500')
--update meta.test_runner_mapping set test_case_id = 'CGMDE-39872' where test_case_id in ('CGMDE39872')

-- SELECT * FROM meta.rs_rls_policy_details --Doesn't exists

--Inserts mapping_id, schema, new table name list, masked columns list, group list into meta.rs_cls_mapping
--Inserts rule_description, policy_name into meta.rs_rls_policy_master and meta.rs_rls_policy_details table.


SELECT * from meta.user_access_on_table_columns order by sql_rcv_time desc limit 10

SELECT * FROM meta.cls_test_results where testset_run_wf = 'debug-testset-runner-regression-cls-pt55b'

SELECT distinct username, rs_group, schema_name, table_name, column_name, sql_rcv_time from meta.user_access_on_table_columns where sql_rcv_time in (select max(sql_rcv_time) from meta.user_access_on_table_columns)

SELECT * FROM meta.test_runner_rs_cls_mapping order by mapping_id asc
except
SELECT * FROM meta.rs_cls_mapping_automation  order by mapping_id asc
except
SELECT * FROM meta.test_runner_rs_cls_mapping

select distinct username, rs_group, schema_name, table_name, column_name, sql_rcv_time from meta.user_access_on_table_columns where sql_rcv_time in (select max(sql_rcv_time) from meta.user_access_on_table_columns) 
                    and username = 'cgmev_security_qa4'
                    and rs_group in ('acg_cgm_eve_sit_testing_group4_read', 'acg_cgm_eve_sit_testing_group4_read', 'acg_cgm_eve_sit_testing_group4_read')
                    and schema_name = 'src_saf_sapphire_sit_rls_validated'
                    and table_name in ('cls_test_account_cgmde_39521_20250704073245', 'cls_test_account_cgmde_39521_20250704073245', 'cls_test_account_cgmde_39521_20250704073245')
                    and column_name in ('tag_group', 'plat_source_business_date', 'industry')

select distinct username, rs_group, schema_name, table_name, column_name, sql_rcv_time from meta.user_access_on_table_columns where sql_rcv_time in (select max(sql_rcv_time) from meta.user_access_on_table_columns)
                    and username = 'cgmev_security_qa4'
                    and rs_group in ('acg_cgm_eve_sit_testing_group4_read', 'acg_cgm_eve_sit_testing_group4_read', 'acg_cgm_eve_sit_testing_group4_read')
                    and schema_name = 'src_saf_sapphire_sit_rls_validated'
                    and table_name in ('cls_test_account_cgmde_39521_20250705065326', 'cls_test_account_cgmde_39521_20250705065326', 'cls_test_account_cgmde_39521_20250705065326')
                    
SELECT * from meta.rs_cls_mapping where mapping_id = '3508711'

SELECT distinct table_name, column_name, table_schema, data_type, numeric_precision, numeric_scale FROM INFORMATION_SCHEMA.COLUMNS 
WHERE 
--table_name in ('cls_test_account_cgmde_39521_20250705080702') AND 
table_schema in ('src_saf_sapphire_sit_rls_validated')
