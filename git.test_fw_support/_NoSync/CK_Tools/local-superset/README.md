# local-superset

Read-only access from your laptop to Redshift (EVN, EVT, EVP) and PostgreSQL (Aurora, same three environments).
No MCP, no DDL. Redshift: direct connection. PostgreSQL: through the Superset REST API (see below).
Needs `pip install redshift_connector requests`.

## Files

| File | Purpose |
|---|---|
| `connections.ini` | One file for both engines, no secrets. `[common]`: the Redshift username and `password_env`, plus timeouts. `[redshift]`: port, database; `[redshift.<env>]`: host. `[postgres]`: `max_rows`; `[postgres.<env>]`: Superset `endpoint` and `database_id`. Tracked in git, so never put a password in it; the Redshift password comes from `.env` (`REDSHIFT_PASSWORD`), which is git-ignored. |
| `user-query.sql` | The one query to run. First line `--env: evn` (or evt, evp) picks the environment. Optional next line `--engine: postgres` (or `redshift`) picks the engine. |
| `local-superset.py` | Runs `user-query.sql` on one environment and engine and saves the result. |
| `test_local_superset.py` | Unit tests, no network: `python3 -m unittest test_local_superset` in this folder. |
| `business-usecase/` | Scripts built on the same connection method for a specific job (see below). |

## Run a single query

1. Edit `user-query.sql`: one `SELECT` or `WITH ... SELECT` (nothing else), with `--env: <env>` on line 1.
2. Optional: `--engine: redshift` or `--engine: postgres` on the line straight after `--env:`.
   Without it the engine is `redshift`, so older files run as before. Any other value stops with an error.
3. Run `python local-superset.py` (or `python local-superset.py evt` to override the environment).
4. The result goes to `outcome/<env>_<UTC time>.csv` for Redshift, `outcome/<env>-postgres_<UTC time>.csv`
   for PostgreSQL, with the query on the first row.

```
--env: evn
--engine: postgres
SELECT current_database(), current_user
```

Directives are read only from the top of the file: from the first non-empty line until the first line that is
not `--env:` or `--engine:`. A directive further down is ignored.

Rules built in:
- The query is checked before any network call. Only one `SELECT` or `WITH ... SELECT` runs, in every environment; DDL, DML, `SHOW` and anything else are rejected.
- EVP is production for both engines: it asks you to type `EVP` before connecting (or set `ENABLE_EVP=true`).
- The directive takes one environment only. There is no `all`.
- Blocked too: `pg_terminate_backend` and `pg_cancel_backend`. Neither route is read only on the server side
  (the Redshift connection is not opened read only; the Superset Aurora database sent a test `INSERT` to the database, which
  refused it only because the table did not exist), so the check above is the protection.
- PostgreSQL adds its own blocked list: `DO`, `LISTEN`, `NOTIFY`, `DISCARD`, `CHECKPOINT`, `REINDEX`, `nextval`,
  `setval`, `set_config`, `pg_read_file`, `pg_ls_dir`, `pg_reload_conf`, `query_to_xml` and similar, and every
  `lo_*`, `dblink*`, `pg_advisory_*`, `pg_create_*`, `pg_drop_*` and `pg_stat_reset*` function. Any `$` is rejected
  (dollar quoting and `$1` parameters), and `E'...'` strings are masked with their backslash escapes.
- An agent can load the script with `importlib` and call `validate_query(sql, engine)`, `load_settings(env, engine)`
  then `run_query` for many queries (`engine` defaults to `redshift`); Redshift password: `. .env` first.
- Use `information_schema.columns` or `pg_table_def` with a schema filter. Never query `svv_columns`.

## Redshift login

The username is `[common] username`. The password comes from `password` in the file, else the env var named by
`password_env` (default `REDSHIFT_PASSWORD`, so `. .env` as before), else a prompt. To use another login or variable
for one environment, add the key to `[redshift]` or `[redshift.<env>]`; the narrowest section wins
(`[redshift.<env>]`, then `[redshift]`, then `[common]`).

## PostgreSQL through Superset

Aurora cannot be reached directly from this container, so PostgreSQL queries use the same Superset REST API calls
as test_tools `auto.py superset query --db aurora` (`testset_lib/testset_lib_superset_client.py`), without its
token or result cache:

1. `POST /api/v1/security/login` with `EVEQA_USER` / `EVEQA_PASSWORD` (provider `ldap`).
2. `GET /api/v1/security/csrf_token/` with the JWT.
3. `POST /api/v1/sqllab/execute/` (synchronous) with the JWT, the CSRF header and the session cookie.

- Endpoint and database id per environment are in `[postgres.<env>]` (values from test_tools
  `scripts/evn.sh`, `evt.sh`, `evp.sh`). Without `endpoint` there, `SUPERSET_ENDPOINT` and `SUPERSET_AURORA_DB_ID`
  are used together, and only if the endpoint host names the requested environment.
- Login: only the env vars `EVEQA_USER` and `EVEQA_PASSWORD`; no prompt, no `[common]` username. Superset connects
  to Aurora with its own database user (`current_user` is `postgres`). The CA bundle comes from
  `REQUESTS_CA_BUNDLE` or `SSL_CERT_FILE`.
- Row limit: Superset appends `LIMIT max_rows+1` and sends at most 10000 rows per result (measured on EVN). If the
  result is larger than `max_rows` or than what Superset sends, the run fails and nothing is saved; add a `LIMIT`
  or narrow the query.
- Values come back as JSON: timestamps as ISO text, numerics as numbers. Duplicate column names come back
  renamed by Superset (`a`, `a__1`).
- `timeout_seconds` (default 300) bounds each HTTP call; `connect_timeout_seconds` (default 30) the connection.
- The EVEQA user, password and the tokens are never printed; errors are masked.

## Business-use-case scripts

Use these when a question needs many queries or logic around the results (loops, counts, reports).
The pattern, so an agent can build a new one:
- Standard library plus `redshift_connector` only, one `.py` file.
- Read the same `connections.ini` (`[redshift.<env>]`, `[redshift]`, `[common]`; password from file, env var, then prompt).
  For PostgreSQL, reuse `load_settings(env, "postgres")` and `run_query` from `local-superset.py`.
- Ask for `evn`, `evt`, `evp` or `all`; ask for the EVP confirmation once at the start, before any environment runs.
- Validate that every SQL is read-only. Catch errors per item, roll back, and carry on.
- Write results under an `outcome...` folder: CSV per item, a summary, and a plain-text totals file.
- Add `--dry_run` (show what would run) and `--max_views` or similar (quick test).

Agent prompt: "Read `local-superset/README.md` and `local-superset.py`, then write a script in `business-usecase/` that does X."

### Existing script

`local-py_tmp-view-bus-ctrl-stats.py` counts, for every view the CLS report included, how many hold a value in
`plat_bus_ctrl_validation_status` or `plat_bus_ctrl_timestamp_utc`.

```
python business-usecase/local-py_tmp-view-bus-ctrl-stats.py --env evn --ini connections.ini \
    --selection <path>/redshift_selection.csv --max_views 20
```

- `--ini` is needed here: the script looks for the ini next to itself or in `../local-superset/`, and neither exists in this layout.
- `--selection` points to the `redshift_selection.csv` of a CLS report run. Without it the script looks in `business-usecase/outcome/<env>-*/`. It takes one environment per `--selection`.
- Output: `outcome-stats/<env>-<UTC time>/` with `view_stats.csv`, `schema_summary.csv`, `summary.txt`.
- Views the login cannot read are listed as errors. The super user gives the full picture.
