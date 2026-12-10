# Redshift read-only queries (evn, evt, evp)

Agents run SELECT queries on evn, evt and evp only through `/workspace/git.test_fw_support/_NoSync/CK_Tools/local-superset/local-superset.py`. Read its `README.md` first.

## How to connect

- Set the password once per session, or when `REDSHIFT_PASSWORD` is not set: `. /workspace/git.test_fw_support/_NoSync/CK_Tools/local-superset/.env` (it holds `export REDSHIFT_PASSWORD=...`). Never print it.
  Evidence: the `.env` line, read 2026-11-27; `password_env = REDSHIFT_PASSWORD` in `[common]` of `connections.ini`, checked 2026-12-08.
- Login is `ckuma2` from `[common]` of `connections.ini`; hosts and port come from the `[redshift.evn]`, `[redshift.evt]` and `[redshift.evp]` sections.
- PostgreSQL (Aurora) runs through the same script, `--engine: postgres` in `user-query.sql`, by way of the Superset API as `auto.py` does. See the `PostgreSQL through Superset` section of `local-superset/README.md`.
- To run many queries, load the script with `importlib` and call `validate_query`, `load_settings` and `run_query`. This keeps its guard. Do not write a separate connection.
  Evidence: used on 2026-11-27 for 20 queries on evt and evp.
- EVP asks to type `EVP`; for the agent's own read-only run set `ENABLE_EVP=true` in that process only.
  Evidence: `confirm_production` in `local-superset.py`.
- Use `information_schema.columns` or `pg_table_def` with a schema filter. Never query `svv_columns`.
  Evidence: `local-superset/README.md`, rules built in.

## Guard against DDL

- `validate_query` accepts only one `SELECT` or `WITH ... SELECT`; `SHOW` is rejected, with comments and quoted text blanked first. It rejects `CREATE`, `DROP`, `ALTER`, `GRANT`, `INSERT`, `UPDATE`, `DELETE`, `COPY`, `SET`, `INTO` and more, and `pg_terminate_backend` and `pg_cancel_backend`.
  Evidence: 14 test statements on 2026-11-27, all as expected (for example `DROP VIEW v`, `CREATE OR REPLACE VIEW v AS SELECT 1`, `SELECT 1; DROP TABLE t` rejected; `SELECT 'drop table x'` accepted).
- The check runs before any connection. The connection itself is not set read only, so the guard is the only protection.

## What ckuma2 can do (checked 2026-11-27)

- evt: not a superuser. Groups include `acg_cgm_eve_developers`, `acg_cgm_eve_platformtest_preprod_read`, `acg_cgm_eve_platformtest_preprod_write`. Can SELECT the views in `src_fenergo_steel_thread_tts` (40 views). `ds_evp_db` is not in `svv_redshift_databases`, and a direct query on it fails with "Permission denied to query database created from datashare".
  Evidence: `pg_user`, `pg_group`, `has_table_privilege`, `svv_redshift_databases`, and the error text in the `pvt_datashare.py` run.
- evp: not a superuser. `current_namespace` is `2e83740d-df8a-4a72-aa98-bb7b53307aa2`. `svv_datashares` has 0 rows for this login. No USAGE on schema `src_fenergo_validated` (`has_table_privilege` raised permission denied for the schema). `pg_class` and `pg_namespace` list its views (79 views in that schema).
  Evidence: the queries above, run through `local-superset.py`.
- The namespace on evp equals the producer namespace named in `liquibase/redshift/preprod/000323_datasharing_tgt_fenergo_tts_notxn.sql`, so evp is the cluster that holds `ds_evp`.
  Evidence: that file reads `CREATE DATABASE ds_evp_db WITH PERMISSIONS FROM DATASHARE ds_evp OF NAMESPACE '2e83740d-...'`.

## Glossary

General terms
- DDL: statements that create, change or drop objects (CREATE, ALTER, DROP).
- Superuser: a Redshift user that sees and changes everything.
- Namespace: the id of one Redshift cluster or workgroup.

Project terms
- evn, evt, evp: the non-prod, pre-prod and prod Redshift clusters.
- ds_evp: the data share on the prod cluster; `ds_evp_db` is the database made from it on the consumer.
