
--Create a new table from the output:
select * into ckuma2.newtable from(
select 
distinct reverse(split_part(reverse(plat_filename), '/',1)) as filename, plat_source_time_zone, plat_source_business_date, plat_source_creation_timestamp, plat_ingestion_type, plat_ingestion_source, plat_batch_id 
from src_mts_calc_validated.revals_data_cgmde20108_20240130_061101
UNION ALL
select 
distinct reverse(split_part(reverse(plat_filename), '/',1)) as filename, plat_source_time_zone, plat_source_business_date, plat_source_creation_timestamp, plat_ingestion_type, plat_ingestion_source, plat_batch_id 
from src_mts_calc_validated.revals_context_cgmde20108_20240130_061101
) a


-- Get all from SVV (Schema and internal table list with size)
SELECT *
FROM svv_table_info order by size desc 

--Get schema level info
SELECT * FROM information_schema.schemata

--Get table level info
SELECT *
FROM INFORMATION_SCHEMA.TABLES
--WHERE table_type = 'BASE TABLE'

select count(*) as row from src_saf_melodi_validated.trade

--row_num example (from superset)

SELECT distinct ROW_NUMBER() OVER (
  ORDER BY raw_table) row_num,
raw_table from meta.validated_mappings
where raw_schema like 'src_futures_odin_%'
group by raw_table
order by row_num


--not like in 
SELECT * from meta.test_results where testset_run_id like '20240226000025'
--and test_case_id like '%CGMDE17196'
--and test_name like '%Odin%'
and regression_result not in ('PASS', '')

-- like any

SELECT  * from meta.test_results  where testset_run_id like '%20240228192213%' 
and test_case_id like any (ARRAY['CGMDE12901', '%12915', 'CGMDE13089'])
order by test_case_id 

-- except | extract comparison from two tables | @ | single wild character
select raw_table 
from meta.control_file_config where raw_schema = 'src_saf_olm_raw' 
except
select raw_table
from meta.validated_mappings 
where raw_schema = 'src_saf_olm_raw' and column_name like '%tag@_%' escape '@'
group by raw_table;

--not empty and null
SELECT * from meta.test_runner_config where NULLIF(error_type, '') IS NOT NULL


-- Get count of failed TC in OB regression with names (update Limit number to adjust regression time-period)
WITH  regression 
        AS ( SELECT test_case_id , count(test_case_id) as failed_count, STRING_AGG(testset_run_id, ', ' order by testset_run_id DESC) as testset_run_id_list from( 
              SELECT test_case_id, testset_run_id from meta.test_results where testset_run_id in (
                select testset_run_id from meta.testset_regression_result trr 
                where testset_run_wf like 'testset-runner-regression-ob%'
                order by testset_run_id desc
                limit 15
              ) and regression_result != 'PASS' group by testset_run_id, test_case_id ) GROUP BY test_case_id ),
      names
        AS (SELECT test_case_id, test_set from meta.test_runner_mapping where test_case_id in (select test_case_id from regression))
        
SELECT regression.test_case_id, names.test_set, regression.failed_count, regression.testset_run_id_list from regression INNER JOIN names ON regression.test_case_id = names.test_case_id


-- Get s3_object_key list
SELECT CAST(evt_json ->> 'Message' AS JSONB) -> 'Records' -> 0 -> 's3' -> 'object' ->> 'key' s3_object_key,
                   CAST(evt_json ->> 'Message' AS JSONB) -> 'Records' -> 0 -> 's3' -> 'object' ->> 'size' obj_size,
                   *
            FROM meta.s3landing_sqs
            WHERE (CAST(evt_json ->> 'Message' AS JSONB) -> 'Records' -> 0 -> 's3' -> 'object' ->> 'key') like '%landing/apisrvrdata/cgmde_dev/src_saf_sapphire_raw/user/Sapphire_20231017_20231017130139.ctl%'
            AND sqs_tstamp >= '2024-05-09';


--String_to_array and convert to rows # Get schema names in regression
SELECT ROW_NUMBER() OVER(ORDER BY (SELECT 1)) AS ItemNo, schema_nm from meta.test_runner_config
where test_case_id in (
  SELECT
  unnest(string_to_array(
    (select list_of_executed_tc from meta.testset_regression_result trr 
    where testset_run_wf like 'testset-runner-regression-ob%'
    order by testset_run_id desc
    limit 1)
  , ', '
  )) AS parts
)
group by schema_nm

--Get substring
SELECT 
  substring(file_name_regex_groups, position('"plat_source_business_date", "type": "date"' in file_name_regex_groups), length('"plat_source_business_date", "type": "date"')) as plat_source
from meta.control_file_config where raw_schema = 'src_saf_sapphire_raw'
GROUP BY plat_source

--Group, Distinct, With, Concat, String_agg, build table
WITH regression 
  as (SELECT 
        DISTINCT test_case_id,
        testset_run_id, 
        regression_result,
        testset_run_wf
      FROM 
        meta.test_results_snapshot)
SELECT 
    testset_run_id, 
    CONCAT( SUM(CASE WHEN regression_result = 'PASS' THEN 1 ELSE 0 END) ,'/' , COUNT(DISTINCT test_case_id) ) as pass_ratio,
    STRING_AGG(DISTINCT test_case_id::text, ',') as list_of_executed_tc,
    STRING_AGG(DISTINCT CASE WHEN regression_result != 'PASS' THEN test_case_id::text END, ',') as list_of_fail_tc,
    testset_run_wf
FROM 
    regression
WHERE 
    testset_run_wf like 'snapshot-tc-automation%'
GROUP BY 
    testset_run_id, testset_run_wf
order by testset_run_id desc
limit 14;



--Summarize test results #union to get pass minus fail value
select  testset_run_id, testset_run_wf, sum (tc_failed) as fail, sum (tc_passed)  as pass
from
(
select testset_run_id, testset_run_wf, count(*) as TC_FAILED, 0 as TC_PASSED from meta.test_results_snapshot where testset_run_wf like 'snapshot-tc-automation%' and regression_result = 'FAIL'
group by testset_run_id,testset_run_wf 
union
select testset_run_id, testset_run_wf,  0 as TC_FAILED, count(*) as TC_PASSED  from meta.test_results_snapshot where testset_run_wf like 'snapshot-tc-automation%' and regression_result = 'PASS'
group by testset_run_id,testset_run_wf 
)
GROUP by testset_run_id,testset_run_wf order by testset_run_id desc
limit 5;

--UDF || inner replace regexp_replace

CREATE OR REPLACE FUNCTION f_replace_substring(input_string VARCHAR(8192))
RETURNS VARCHAR(8192)
STABLE
AS $$
  import re
  return re.sub(r'(s3://quasar-datalake-evns-[^,]*,)[^,]*', r'\1', input_string)
$$ LANGUAGE plpythonu;
SELECT 
    REGEXP_REPLACE(
        REGEXP_REPLACE(
            REGEXP_REPLACE(
                f_replace_substring(rowdetails), 
                ',[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2},', ',,'  -- Replace date and time (YYYY-MM-DD HH:MI:SS)
            ), 
            ',[0-9]{4}-[0-9]{2}-[0-9]{2},', ',,'  -- Replace date (YYYY-MM-DD)
        ), 
        ',[0-9]{14},', ',,'  -- Replace 14 digit numeric values
    ) as row_details 
FROM meta.raw_to_validated_failed_rows_cgmde21008_20240523_043632;


-- Get first column of type decimal from each table [Subquery]
SELECT raw_schema, raw_table, column_name
FROM (
    SELECT raw_schema, raw_table, column_name,
           ROW_NUMBER() OVER (PARTITION BY raw_table ORDER BY column_name) as rn
    FROM meta.validated_mappings
    WHERE raw_schema = 'src_sernova_raw'
      AND raw_table IN ('mbl_settlements', 'mbl_collateral_balances_235900', 'mbl_third_party_fees', 'mbl_accounts', 'mbl_cashflows_1m', 'mbl_collateral_balances', 
                        'mbl_compressed_transactions', 'mbl_fees', 'mbl_interest', 'mbl_legal_entities', 'mbl_margin_contracts', 'mbl_margin_summary', 
                        'mbl_settlements_vm_detail', 'mbl_transactions', 'mbl_upcoming_cpns_mats', 'mbl_upcoming_resets_1m', 'mbl_settlements_rec', 
                        'lch_im_house_eod_margin_split', 'lch_im_client_eod_margin_split', 'lch_otc_portfolio_cash_settlement_scm', 
                        'lch_otc_portfolio_cash_settlement_client', 'lch_collateral_and_exposure_summary', 'lch_sod_non_cash_collateral_holdings', 
                        'lch_itd_pps_movement_detail', 'lch_daily_exchange_rates')
      AND trg_type like 'decimal%'
) subquery
WHERE rn = 1;

-- List all table names starting with 'test_' in the current schema
SELECT *
FROM information_schema.tables
WHERE table_name LIKE 'test\_%' ESCAPE '\'
  --AND table_schema = 'public'; -- Change 'public' to your schema if needed