--env: evn
--engine: postgres
-- Do the column checks work without access? Tests the 95 EVN views the normal-user run lost.
-- attr_cols             = R3A (pg_attribute), used for ordinary views
-- late_binding_cols     = R3C (pg_get_late_binding_view_cols), used for late-binding views
-- info_schema_cols      = information_schema.columns, the source used by R5 (plat_batch_id type)
-- in_pg_views           = N1 (pg_views), Part C
-- ddl_says_late_binding = the definition contains WITH NO SCHEMA BINDING
-- Reading: a view with 0 columns here, where a user with access sees more than 0, is hidden by privileges.

       
SELECT current_database() AS db, current_user AS login, version() AS version, (SELECT count(*) FROM pg_namespace) AS schemas, (SELECT count(*) FROM pg_class WHERE relkind IN ('r','v')) AS tables_and_views