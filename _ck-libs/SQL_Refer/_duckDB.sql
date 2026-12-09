
--baseline: /Users/ckuma2/Downloads/DBeaver_LocalDB/tmp/initial_margin_report_hlba_snap_20250403_20250412232237_20250412232258_000.parquet
--current: /Users/ckuma2/Downloads/DBeaver_LocalDB/tmp/rupesh_current_initial_margin_report_df_hlba_hlba_snap_20250403_20251014045349_20251014045528_000.parquet


DROP TABLE IF EXISTS hlba_chai_baseline;
CREATE TABLE hlba_chai_baseline AS 
SELECT * FROM read_parquet('/Users/ckuma2/SourceTree/test_tools/.tmp_execution/hlba/run2-debug-rupesh/compare/initial_margin_report_hlba_snap_20250403_20250412232237_20250412232258_000.parquet');

DROP TABLE IF EXISTS hlba_chai_current;
CREATE TABLE hlba_chai_current AS 
SELECT * FROM read_parquet('/Users/ckuma2/SourceTree/test_tools/.tmp_execution/hlba/run2-debug-rupesh/compare/initial_margin_report_df_hlba_hlba_snap_20250403_20251022133136_20251022133229_000.parquet');


select * EXCLUDE (initial_margin_report_sk, plat_batch_id, plat_con_timestamp_utc) from hlba_chai_baseline
except
select * EXCLUDE (initial_margin_report_sk, plat_batch_id, plat_con_timestamp_utc) from hlba_chai_current
except
select * EXCLUDE (initial_margin_report_sk, plat_batch_id, plat_con_timestamp_utc) from hlba_chai_baseline




SELECT
    a.collateral_currency_code,
    a.counterparty_ccn,
    a.gcs_account_id,
    a.futures_division_clearing_entity_ccn,
    a.exchange_mic_code AS base_exchange_mic_code,
    b.exchange_mic_code AS target_exchange_mic_code,
    a.exchange_ccn AS base_exchange_ccn,
    b.exchange_ccn AS target_exchange_ccn,
    a.initial_margin_amt AS base_initial_margin_amt,
    b.initial_margin_amt AS target_initial_margin_amt
FROM
    '/Users/ckuma2/SourceTree/test_tools/.tmp_execution/hlba/run2-debug-rupesh/compare/initial_margin_report_hlba_snap_20250403_20250412232237_20250412232258_000.parquet' a
JOIN
    '/Users/ckuma2/SourceTree/test_tools/.tmp_execution/hlba/run2-debug-rupesh/compare/initial_margin_report_df_hlba_hlba_snap_20250403_20251022133136_20251022133229_000.parquet' b
ON
    a.collateral_currency_code = b.collateral_currency_code AND
    a.counterparty_ccn = b.counterparty_ccn AND
    a.gcs_account_id = b.gcs_account_id AND
    a.futures_division_clearing_entity_ccn = b.futures_division_clearing_entity_ccn
WHERE
    a.exchange_mic_code != b.exchange_mic_code OR
    a.exchange_ccn != b.exchange_ccn OR
    a.initial_margin_amt != b.initial_margin_amt
LIMIT 100;


DROP TABLE IF EXISTS hlba_chai_unload;
CREATE TABLE hlba_chai_unload AS 
SELECT * FROM read_parquet('/Users/ckuma2/Downloads/push/file.parquet');


SELECT * from hlba_chai_unload
