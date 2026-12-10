# =============================================================================
# cls_backup.py — CLS test environment pre-cleanup backup
# =============================================================================
# PURPOSE
#   Back up all Redshift tables, view DDLs, RLS policy metadata, and Aurora
#   config rows for the 20 CLS TCs before executing cls_cleanup.sql.
#   Run this script FIRST; do not execute cls_cleanup.sql until all parquet
#   files are present and reviewed.
#.  Manual upload the generated file to S3. First copy at s3://quasar-datalake-evns-s3-2-1213bbfd7024/db_backup/cls/25Jul2026/cleanup/
#
# PREREQUISITES
#   Python packages — all already installed in this container (verified from pip list):
#     pandas==2.2.3  pyarrow==23.0.1  redshift_connector==2.1.14
#     SQLAlchemy==2.0.50  psycopg2-binary==2.9.10
#   No install needed. If running in a different environment:
#     pip install pandas pyarrow redshift-connector sqlalchemy psycopg2-binary
#
#   Environment variables — already set in this container (verified from env):
#     export REDSHIFT_ENDPOINT=redshift.evn.redshift.syd.quasar.non.s1.macquarie.com
#     export AURORA_ENDPOINT=aurorapostgres.evnm.datalake.syd.quasar.non.s1.macquarie.com
#     export AURORA_PASSWORD=<already set in container env>
#     (AURORA_PORT defaults to 3306, AURORA_USERNAME to postgres, AURORA_DBNAME to postgres)
#
#   Values not found in env — set the constants below in this script before running:
#     REDSHIFT_DBNAME, REDSHIFT_SUPERUSER_NAME, REDSHIFT_SUPERUSER_PASSWORD
#
# HOW TO RUN
#   From inside the dexd devcontainer (working directory does not matter):
#     python3 /test_tools/regression_suite/CLS/_backup-of-cleanup/cls_backup.py
#
#   Or from the _backup-of-cleanup directory directly:
#     cd /test_tools/regression_suite/CLS/_backup-of-cleanup
#     python3 cls_backup.py
#
#   Use --force to ignore prior log entries and overwrite existing parquets:
#     python3 cls_backup.py --force
#
# OUTPUTS (written to the same directory as this script)
#   Per-object files — one parquet per Redshift object:
#     redshift_view__<schema>__<viewname>.parquet  — DDL definition for each view (one per view)
#     redshift_table__<schema>__<table>.parquet    — full row data per table (one per table)
#   Shared parquets:
#     redshift_rls_policies.parquet                — RLS policy rows that will be dropped
#   Aurora parquets (rows matching the DELETE WHERE clause only):
#     aurora__meta__rs_cls_mapping.parquet
#     aurora__meta__rs_rls_policy_mapping.parquet
#     aurora__meta__rs_rls_policy_master.parquet
# =============================================================================

import logging
import os
import re
import sys
import pandas as pd
import redshift_connector
from sqlalchemy import create_engine, text

# =============================================================================
# CONNECTION CONSTANTS
# Values already known from the container environment are filled in.
# Values marked FILL_ME_IN were not found in env — update before running.
# =============================================================================

# Redshift — known from env
REDSHIFT_ENDPOINT = os.environ.get("REDSHIFT_ENDPOINT", "redshift.evn.redshift.syd.quasar.non.s1.macquarie.com")
REDSHIFT_PORT     = int(os.environ.get("REDSHIFT_PORT", "5439"))

# Redshift — not found in env; fill these in before running
REDSHIFT_DBNAME            = "main"
REDSHIFT_SUPERUSER_NAME    = "redshift"
REDSHIFT_SUPERUSER_PASSWORD = "FIheBrlVasw6teQanepreKunONlSiChoBuhiF=ltiD!wrubRI&IcEsuCho7Hicap"

# Aurora — known from env (AURORA_ENDPOINT and AURORA_PASSWORD are set in container env)
# Port 3306 is correct per testset_lib_aurora_utils.py and aurora_table_backup_restore CLS.py
AURORA_ENDPOINT = os.environ.get("AURORA_ENDPOINT", "aurorapostgres.evnm.datalake.syd.quasar.non.s1.macquarie.com")
AURORA_PORT     = int(os.environ.get("AURORA_PORT", "3306"))
AURORA_USERNAME = os.environ.get("AURORA_USERNAME", "postgres")
AURORA_PASSWORD = os.environ.get("AURORA_PASSWORD", "FILL_ME_IN") # Command: kubectl get secret argo-postgres-config -n auth -o json | jq '.data' | cut -d '"' -f 4 | tr -d '{}' | base64 --decode
AURORA_DBNAME   = os.environ.get("AURORA_DBNAME", "postgres")

# =============================================================================

BACKUP_DIR = os.path.dirname(os.path.abspath(__file__))
SCHEMA = "src_saf_sapphire_sit_rls_validated"
_SENTINEL = "FILL_ME_IN"

# Bug 5 fix: module-level setup includes only StreamHandler (no filesystem access).
# FileHandler is created in _setup_file_logging(), called at the start of main().
_log_fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)
_console_handler = logging.StreamHandler()
_console_handler.setFormatter(_log_fmt)
logger.addHandler(_console_handler)


def _setup_file_logging():
    """Attach a FileHandler to the module logger. Called once at the start of main()."""
    _file_handler = logging.FileHandler(os.path.join(BACKUP_DIR, "cls_backup.log"), mode="a")
    _file_handler.setFormatter(_log_fmt)
    logger.addHandler(_file_handler)


TC_IDS = (
    "cgmde38965", "cgmde40735", "cgmde39513", "cgmde39590", "cgmde39500",
    "cgmde38970", "cgmde39001", "cgmde38981", "cgmde39520", "cgmde39003",
    "cgmde39587", "cgmde40582", "cgmde40054", "cgmde38979", "cgmde38966",
    "cgmde39521", "cgmde39512", "cgmde39872", "cgmde52766", "cgmde39596",
)

# TC numbers only (digits after "cgmde"), used in regex alternation
_tc_nums = "|".join(t[5:] for t in TC_IDS)


def preflight_check():
    """Validate all constants and test both DB connections before any backup runs."""
    errors = []

    # Check for unfilled constants
    unfilled = {
        "REDSHIFT_DBNAME":             REDSHIFT_DBNAME,
        "REDSHIFT_SUPERUSER_NAME":     REDSHIFT_SUPERUSER_NAME,
        "REDSHIFT_SUPERUSER_PASSWORD": REDSHIFT_SUPERUSER_PASSWORD,
        "AURORA_PASSWORD":             AURORA_PASSWORD,
    }
    for name, val in unfilled.items():
        if val == _SENTINEL or not val:
            errors.append(f"  {name} is not set — update the constant in cls_backup.py before running")

    if errors:
        logger.info("ERROR: the following constants must be filled in before running:\n")
        for e in errors:
            logger.info(e)
        logger.info("\nEdit the CONNECTION CONSTANTS section near the top of cls_backup.py.")
        sys.exit(1)

    # Test Redshift connection
    logger.info("Checking Redshift connection ...")
    try:
        conn = redshift_connector.connect(
            host=REDSHIFT_ENDPOINT,
            port=REDSHIFT_PORT,
            database=REDSHIFT_DBNAME,
            user=REDSHIFT_SUPERUSER_NAME,
            password=REDSHIFT_SUPERUSER_PASSWORD,
        )
        conn.close()
        logger.info("OK")
    except Exception as exc:
        logger.info("FAILED")
        errors.append(f"  Redshift connection failed: {exc}")

    # Test Aurora connection (direct SQLAlchemy, port 3306)
    logger.info("Checking Aurora connection    ...")
    try:
        engine = _aurora_engine()
        with engine.connect() as c:
            c.execute(text("SELECT 1"))
        engine.dispose()
        logger.info("OK")
    except Exception as exc:
        logger.info("FAILED")
        errors.append(f"  Aurora connection failed: {exc}")

    if errors:
        logger.info("\nERROR: one or more connection checks failed:\n")
        for e in errors:
            logger.info(e)
        sys.exit(1)

    logger.info("Preflight checks passed.\n")


def _aurora_engine():
    """Return a SQLAlchemy engine for Aurora (port 3306, per testset_lib_aurora_utils.py)."""
    ssl_mode = "disable" if os.environ.get("ENVIRONMENT") == "local" else "require"
    url = (
        f"postgresql://{AURORA_USERNAME}:{AURORA_PASSWORD}"
        f"@{AURORA_ENDPOINT}:{AURORA_PORT}/{AURORA_DBNAME}?sslmode={ssl_mode}"
    )
    return create_engine(url)


def _redshift_conn():
    return redshift_connector.connect(
        host=REDSHIFT_ENDPOINT,
        port=REDSHIFT_PORT,
        database=REDSHIFT_DBNAME,
        user=REDSHIFT_SUPERUSER_NAME,
        password=REDSHIFT_SUPERUSER_PASSWORD,
    )


def _rs_query(conn, sql):
    cursor = conn.cursor()
    cursor.execute(sql)
    cols = [d[0] for d in cursor.description]
    rows = cursor.fetchall()
    cursor.close()
    return pd.DataFrame(rows, columns=cols)


def _aurora_query(engine, sql):
    """Execute a SELECT query via SQLAlchemy engine and return a DataFrame."""
    with engine.connect() as conn:
        return pd.read_sql(sql, conn)


def _load_completed_set(log_path):
    """Parse the backup log and return basenames of parquets that are confirmed present on disk."""
    completed = set()
    pattern = re.compile(r"Written:\s+(\S+\.parquet)")
    with open(log_path, "r") as f:
        for line in f:
            m = pattern.search(line)
            if m:
                completed.add(m.group(1))
    logger.info("Log contains %d Written entries; verifying each file exists in %s ...", len(completed), BACKUP_DIR)
    confirmed = set()
    missing = set()
    for name in completed:
        path = os.path.join(BACKUP_DIR, name)
        if os.path.exists(path):
            confirmed.add(name)
        else:
            missing.add(name)
            logger.info("  Stale log entry (file missing on disk): %s", name)
    logger.info("Confirmed on disk: %d / %d  (stale/missing: %d)", len(confirmed), len(completed), len(missing))
    return confirmed


def _quote_sql_identifier(identifier):
    """Return an identifier quoted for SQL."""
    return '"' + str(identifier).replace('"', '""') + '"'


def _redshift_rls_cleanup_sql(filename):
    """Return DROP RLS POLICY statements from the backed-up policy parquet."""
    path = os.path.join(BACKUP_DIR, filename)
    df = pd.read_parquet(path)
    statements = []
    for polname in df["polname"].dropna().drop_duplicates():
        statements.append(f"DROP RLS POLICY IF EXISTS {_quote_sql_identifier(polname)};")
    return statements


def _aurora_rs_cls_mapping_cleanup_sql():
    """Return cleanup SQL for Aurora rs_cls_mapping rows matching the CLS TC filters."""
    return f"""DELETE FROM meta.rs_cls_mapping
WHERE table_list ~ 'cgmde({_tc_nums})'
   OR table_list ~ 'cgmde_({_tc_nums})'
   OR (target_view_name IS NOT NULL AND (
       target_view_name ~ 'cgmde({_tc_nums})'
    OR target_view_name ~ 'cgmde_({_tc_nums})'
   ));"""


def _aurora_rs_rls_policy_mapping_cleanup_sql():
    """Return cleanup SQL for Aurora rs_rls_policy_mapping rows matching the CLS TC filters."""
    return f"""DELETE FROM meta.rs_rls_policy_mapping
WHERE policy_name ~ 'cgmde({_tc_nums})'
   OR policy_name ~ 'cgmde_({_tc_nums})'
   OR table_list ~ 'cgmde({_tc_nums})'
   OR table_list ~ 'cgmde_({_tc_nums})';"""


def _aurora_rs_rls_policy_master_cleanup_sql():
    """Return cleanup SQL for Aurora rs_rls_policy_master rows matching the CLS TC filters."""
    return f"""DELETE FROM meta.rs_rls_policy_master
WHERE policy_name ~ 'cgmde({_tc_nums})'
   OR policy_name ~ 'cgmde_({_tc_nums})';"""


def _sql_for_parquet(filename):
    """Return SQL statement(s) for a parquet basename, or None to skip."""
    if filename == "redshift_rls_policies.parquet":
        return _redshift_rls_cleanup_sql(filename)
    if filename == "aurora__meta__rs_cls_mapping.parquet":
        return _aurora_rs_cls_mapping_cleanup_sql()
    if filename == "aurora__meta__rs_rls_policy_mapping.parquet":
        return _aurora_rs_rls_policy_mapping_cleanup_sql()
    if filename == "aurora__meta__rs_rls_policy_master.parquet":
        return _aurora_rs_rls_policy_master_cleanup_sql()
    if filename.startswith("redshift_view__"):
        # redshift_view__<schema>__<viewname>.parquet
        parts = filename[len("redshift_view__"):-len(".parquet")].split("__", 1)
        if len(parts) == 2:
            return f"DROP VIEW IF EXISTS {parts[0]}.{parts[1]};"
    if filename.startswith("redshift_table__"):
        # redshift_table__<schema>__<tablename>.parquet
        parts = filename[len("redshift_table__"):-len(".parquet")].split("__", 1)
        if len(parts) == 2:
            return f"DROP TABLE IF EXISTS {parts[0]}.{parts[1]};"
    # Bug 2 fix: warn only for filenames that look like redshift objects but didn't match any branch.
    if filename.startswith("redshift_"):
        logger.warning("No SQL mapping for parquet filename: %s — skipping DROP statement", filename)
    return None


def _append_sql(sql_path, sql_statement):
    if sql_statement is None:
        return
    if isinstance(sql_statement, (list, tuple)):
        statements = sql_statement
    else:
        statements = [sql_statement]
    with open(sql_path, "a") as f:
        for statement in statements:
            f.write(statement + "\n")


def _rebuild_sql_from_log(completed_set, sql_path):
    """Write cls_cleanup.sql from the completed set after a crash recovery."""
    with open(sql_path, "w") as f:
        f.write("-- CLS cleanup SQL (auto-generated from crash recovery)\n-- Review before executing.\n\n")
    for name in sorted(completed_set):
        stmt = _sql_for_parquet(name)
        # aurora__ entries have no SQL to emit; skip silently
        if stmt is not None:
            _append_sql(sql_path, stmt)


def _already_done(filename, completed_set):
    """Return True and log a skip message if this parquet basename is already complete."""
    # Bug 6 fix: callers always pass bare filenames (no directory component),
    # so os.path.basename() was always a no-op. Use the filename directly.
    basename = filename
    if completed_set is not None and basename in completed_set:
        logger.info("Skipping (already backed up): %s", basename)
        return True
    return False


def _save(df, filename, sql_path=None):
    path = os.path.join(BACKUP_DIR, filename)
    df.to_parquet(path, index=False)
    logger.info("Written: %s (%d rows)", os.path.basename(path), len(df))
    if sql_path is not None:
        _append_sql(sql_path, _sql_for_parquet(os.path.basename(filename)))
    return path


def _tc_in_list(col, variant_b=False):
    # Variant A: table names contain cgmdeNNNNN (no underscore before digits)
    # Variant B: table names contain cgmde_NNNNN (underscore before digits)
    # REGEXP_SUBSTR extracts the tc-id token; the IN list filters to our 20 TCs only.
    if variant_b:
        ids = ", ".join(repr("cgmde_" + t[5:]) for t in TC_IDS)
    else:
        ids = ", ".join(repr(t) for t in TC_IDS)
    return f"REGEXP_SUBSTR({col}, '{'cgmde_[0-9]+' if variant_b else 'cgmde[0-9]+'}') IN ({ids})"


def backup_redshift(rs_conn, sql_path=None, completed_set=None):
    # ------------------------------------------------------------------
    # Section A: Metadata — which views exist (used for DDL backup too)
    # ------------------------------------------------------------------
    logger.info("Querying view metadata from pg_views ...")
    # Variant A views: vw_<base>_cgmdeNNNNN_NNNNNNNNNNNNNN
    views_a = _rs_query(rs_conn, f"""
        SELECT schemaname, viewname,
               REGEXP_SUBSTR(viewname, 'cgmde[0-9]+') AS test_case_id,
               REGEXP_SUBSTR(viewname, '[0-9]{{14}}') AS testset_run_id
        FROM pg_views
        WHERE schemaname = '{SCHEMA}'
          AND regexp_instr(viewname, 'cgmde[0-9]+_[0-9]{{14}}') > 0
          AND regexp_instr(viewname, '^vw_') > 0
          AND {_tc_in_list('viewname')}
        ORDER BY viewname
    """)

    # Variant B views: vw_<base>_cgmde_NNNNN_NNNNNNNNNNNNNN
    views_b = _rs_query(rs_conn, f"""
        SELECT schemaname, viewname,
               REGEXP_SUBSTR(viewname, 'cgmde_[0-9]+') AS test_case_id,
               REGEXP_SUBSTR(viewname, '[0-9]{{14}}') AS testset_run_id
        FROM pg_views
        WHERE schemaname = '{SCHEMA}'
          AND regexp_instr(viewname, 'cgmde_[0-9]+_[0-9]{{14}}') > 0
          AND regexp_instr(viewname, 'cgmde[0-9]+_[0-9]{{14}}') = 0
          AND {_tc_in_list('viewname', variant_b=True)}
        ORDER BY viewname
    """)

    views_all = pd.concat([views_a, views_b], ignore_index=True).drop_duplicates(subset=["viewname"])
    logger.info("Found %d views to back up.", len(views_all))

    # ------------------------------------------------------------------
    # Section B: Metadata — which tables exist
    # ------------------------------------------------------------------
    logger.info("Querying table metadata from pg_tables ...")
    # Variant A tables
    tables_a = _rs_query(rs_conn, f"""
        SELECT schemaname, tablename,
               REGEXP_SUBSTR(tablename, 'cgmde[0-9]+') AS test_case_id,
               REGEXP_SUBSTR(tablename, '[0-9]{{14}}') AS testset_run_id
        FROM pg_tables
        WHERE schemaname = '{SCHEMA}'
          AND regexp_instr(tablename, 'cgmde[0-9]+_[0-9]{{14}}') > 0
          AND {_tc_in_list('tablename')}
        ORDER BY tablename
    """)

    # Variant B tables
    tables_b = _rs_query(rs_conn, f"""
        SELECT schemaname, tablename,
               REGEXP_SUBSTR(tablename, 'cgmde_[0-9]+') AS test_case_id,
               REGEXP_SUBSTR(tablename, '[0-9]{{14}}') AS testset_run_id
        FROM pg_tables
        WHERE schemaname = '{SCHEMA}'
          AND regexp_instr(tablename, 'cgmde_[0-9]+_[0-9]{{14}}') > 0
          AND regexp_instr(tablename, 'cgmde[0-9]+_[0-9]{{14}}') = 0
          AND {_tc_in_list('tablename', variant_b=True)}
        ORDER BY tablename
    """)

    tables_all = pd.concat([tables_a, tables_b], ignore_index=True).drop_duplicates(subset=["tablename"])
    logger.info("Found %d tables to back up.", len(tables_all))

    # ------------------------------------------------------------------
    # Section C: RLS policy metadata
    # ------------------------------------------------------------------
    rls_filename = "redshift_rls_policies.parquet"
    if not _already_done(rls_filename, completed_set):
        logger.info("Querying RLS policies ...")
        rls = _rs_query(rs_conn, f"""
            SELECT polname, COUNT(*) AS policy_count
            FROM pg_catalog.svv_rls_policy
            WHERE regexp_instr(polname, 'cgmde({_tc_nums})|cgmde_({_tc_nums})') > 0
            GROUP BY polname
        """)
        _save(rls, rls_filename, sql_path=sql_path)
        new_rls = 1
    else:
        # Bug 4 fix: handle corrupt parquet on resume.
        try:
            rls = pd.read_parquet(os.path.join(BACKUP_DIR, rls_filename))
            new_rls = 0
        except Exception:
            logger.warning("Parquet file exists but could not be read (corrupt?): %s — re-running backup for this object.", rls_filename)
            rls = _rs_query(rs_conn, f"""
                SELECT polname, COUNT(*) AS policy_count
                FROM pg_catalog.svv_rls_policy
                WHERE regexp_instr(polname, 'cgmde({_tc_nums})|cgmde_({_tc_nums})') > 0
                GROUP BY polname
            """)
            _save(rls, rls_filename, sql_path=sql_path)
            new_rls = 1

    # ------------------------------------------------------------------
    # Section D: View DDL — one parquet per view.
    # Views are virtual (no independent row data), so DDL is the only
    # meaningful backup. File naming matches the table row-data convention:
    #   redshift_view__<schema>__<viewname>.parquet
    # Each file contains a single-row DataFrame with columns:
    #   schemaname, viewname, definition
    # ------------------------------------------------------------------
    backed_up_views = 0
    # Bug 1 fix: track newly written views separately from total discovered.
    new_views = 0
    total_views = len(views_all)
    for _, vrow in views_all.iterrows():
        vname = vrow["viewname"]
        # Bug 7 fix: use per-row schemaname instead of global SCHEMA constant.
        view_filename = f"redshift_view__{vrow['schemaname']}__{vname}.parquet"
        if _already_done(view_filename, completed_set):
            backed_up_views += 1
            continue
        logger.info("[%d/%d] Querying view DDL: %s", backed_up_views + 1, total_views, vname)
        view_ddl_df = _rs_query(rs_conn, f"""
            SELECT schemaname, viewname, definition
            FROM pg_views
            WHERE schemaname = '{SCHEMA}'
              AND viewname = {repr(vname)}
        """)
        _save(view_ddl_df, view_filename, sql_path=sql_path)
        backed_up_views += 1
        new_views += 1

    # ------------------------------------------------------------------
    # Section E: Table row data — one parquet file per table.
    #
    #   redshift_table__<schema>__<tablename>.parquet
    #     Full row content of the table before it is dropped.
    #
    # File naming matches the view convention so every object is self-contained.
    # With SCHEMA = src_saf_sapphire_sit_rls_validated, filenames will be
    # long (e.g. redshift_table__src_saf_sapphire_sit_rls_validated__
    # position_copy_cgmde39872_20250608114222.parquet) but remain valid on
    # Linux filesystems (max 255 bytes per component).
    # ------------------------------------------------------------------
    backed_up = 0
    # Bug 1 fix: track newly written tables separately from total discovered.
    new_tables = 0
    total_tables = len(tables_all)
    for _, row in tables_all.iterrows():
        tname = row["tablename"]
        # Bug 7 fix: use per-row schemaname instead of global SCHEMA constant.
        table_filename = f"redshift_table__{row['schemaname']}__{tname}.parquet"
        if _already_done(table_filename, completed_set):
            backed_up += 1
            continue
        logger.info("[%d/%d] Querying table: %s", backed_up + 1, total_tables, tname)
        df = _rs_query(rs_conn, f"SELECT * FROM {SCHEMA}.{tname}")
        _save(df, table_filename, sql_path=sql_path)
        backed_up += 1
        new_tables += 1

    # Bug 1 fix: return new_views, new_tables, new_rls alongside the DataFrames.
    return views_all, tables_all, rls, new_views, new_tables, new_rls


def backup_aurora(engine, sql_path=None, completed_set=None):
    # ------------------------------------------------------------------
    # Aurora backup — rows from three shared static metadata tables.
    # Only rows referencing the 20 CLS TCs are captured.
    # ------------------------------------------------------------------
    cls_map_filename = "aurora__meta__rs_cls_mapping.parquet"
    if not _already_done(cls_map_filename, completed_set):
        cls_map = _aurora_query(engine, f"""
            SELECT * FROM meta.rs_cls_mapping
            WHERE table_list ~ 'cgmde({_tc_nums})'
               OR table_list ~ 'cgmde_({_tc_nums})'
               OR (target_view_name IS NOT NULL AND (
                   target_view_name ~ 'cgmde({_tc_nums})'
                OR target_view_name ~ 'cgmde_({_tc_nums})'
               ))
        """)
        _save(cls_map, cls_map_filename, sql_path=sql_path)
        new_cls_map = True
    else:
        # Bug 4 fix: handle corrupt parquet on resume.
        try:
            cls_map = pd.read_parquet(os.path.join(BACKUP_DIR, cls_map_filename))
            new_cls_map = False
        except Exception:
            logger.warning("Parquet file exists but could not be read (corrupt?): %s — re-running backup for this object.", cls_map_filename)
            cls_map = _aurora_query(engine, f"""
                SELECT * FROM meta.rs_cls_mapping
                WHERE table_list ~ 'cgmde({_tc_nums})'
                   OR table_list ~ 'cgmde_({_tc_nums})'
                   OR (target_view_name IS NOT NULL AND (
                       target_view_name ~ 'cgmde({_tc_nums})'
                    OR target_view_name ~ 'cgmde_({_tc_nums})'
                   ))
            """)
            _save(cls_map, cls_map_filename, sql_path=sql_path)
            new_cls_map = True

    rls_map_filename = "aurora__meta__rs_rls_policy_mapping.parquet"
    if not _already_done(rls_map_filename, completed_set):
        rls_map = _aurora_query(engine, f"""
            SELECT * FROM meta.rs_rls_policy_mapping
            WHERE policy_name ~ 'cgmde({_tc_nums})'
               OR policy_name ~ 'cgmde_({_tc_nums})'
               OR table_list ~ 'cgmde({_tc_nums})'
               OR table_list ~ 'cgmde_({_tc_nums})'
        """)
        _save(rls_map, rls_map_filename, sql_path=sql_path)
        new_rls_map = True
    else:
        # Bug 4 fix: handle corrupt parquet on resume.
        try:
            rls_map = pd.read_parquet(os.path.join(BACKUP_DIR, rls_map_filename))
            new_rls_map = False
        except Exception:
            logger.warning("Parquet file exists but could not be read (corrupt?): %s — re-running backup for this object.", rls_map_filename)
            rls_map = _aurora_query(engine, f"""
                SELECT * FROM meta.rs_rls_policy_mapping
                WHERE policy_name ~ 'cgmde({_tc_nums})'
                   OR policy_name ~ 'cgmde_({_tc_nums})'
                   OR table_list ~ 'cgmde({_tc_nums})'
                   OR table_list ~ 'cgmde_({_tc_nums})'
            """)
            _save(rls_map, rls_map_filename, sql_path=sql_path)
            new_rls_map = True

    rls_master_filename = "aurora__meta__rs_rls_policy_master.parquet"
    if not _already_done(rls_master_filename, completed_set):
        rls_master = _aurora_query(engine, f"""
            SELECT * FROM meta.rs_rls_policy_master
            WHERE policy_name ~ 'cgmde({_tc_nums})'
               OR policy_name ~ 'cgmde_({_tc_nums})'
        """)
        _save(rls_master, rls_master_filename, sql_path=sql_path)
        new_rls_master = True
    else:
        # Bug 4 fix: handle corrupt parquet on resume.
        try:
            rls_master = pd.read_parquet(os.path.join(BACKUP_DIR, rls_master_filename))
            new_rls_master = False
        except Exception:
            logger.warning("Parquet file exists but could not be read (corrupt?): %s — re-running backup for this object.", rls_master_filename)
            rls_master = _aurora_query(engine, f"""
                SELECT * FROM meta.rs_rls_policy_master
                WHERE policy_name ~ 'cgmde({_tc_nums})'
                   OR policy_name ~ 'cgmde_({_tc_nums})'
            """)
            _save(rls_master, rls_master_filename, sql_path=sql_path)
            new_rls_master = True

    # Bug 1 fix: return new_* booleans alongside the DataFrames.
    return cls_map, rls_map, rls_master, new_cls_map, new_rls_map, new_rls_master


def main():
    # Bug 5 fix: attach FileHandler here, not at module import time, so the
    # filesystem is only touched when main() actually runs.
    _setup_file_logging()

    # Bug 3 fix: --force skips loading the completed set, treating this as a fresh run.
    force_mode = "--force" in sys.argv

    preflight_check()

    log_path = os.path.join(BACKUP_DIR, "cls_backup.log")
    sql_path = os.path.join(BACKUP_DIR, "cls_cleanup.sql")

    if force_mode:
        logger.info("Force mode: ignoring prior log entries, will overwrite existing parquets.")
        completed_set = set()
        # Reinitialise the SQL file so --force produces a clean file, not duplicate DROP lines.
        with open(sql_path, "w") as f:
            f.write("-- CLS cleanup SQL\n-- Review before executing.\n\n")
    else:
        completed_set = _load_completed_set(log_path) if os.path.exists(log_path) else set()

        if completed_set and not os.path.exists(sql_path):
            # SQL file was lost but log survived — rebuild from confirmed-present parquets.
            logger.info("SQL file not found — rebuilding from log (%d completed entries).", len(completed_set))
            _rebuild_sql_from_log(completed_set, sql_path)
        elif not os.path.exists(sql_path):
            with open(sql_path, "w") as f:
                f.write("-- CLS cleanup SQL\n-- Review before executing.\n\n")

    if completed_set:
        logger.info("Resuming: %d parquet(s) already confirmed on disk.", len(completed_set))

    aurora_engine = _aurora_engine()
    rs_conn = _redshift_conn()

    logger.info("--- Redshift backup ---")
    # Bug 1 fix: unpack new_views, new_tables, new_rls counters.
    views, tables, rls, new_views, new_tables, new_rls = backup_redshift(
        rs_conn, sql_path=sql_path, completed_set=completed_set
    )

    logger.info("\n--- Aurora backup ---")
    # Bug 1 fix: unpack new_cls_map, new_rls_map, new_rls_master booleans.
    cls_map, rls_map, rls_master, new_cls_map, new_rls_map, new_rls_master = backup_aurora(
        aurora_engine, sql_path=sql_path, completed_set=completed_set
    )

    rs_conn.close()

    # Bug 1 fix: summary shows total discovered and newly written counts separately.
    logger.info("\n--- Summary ---")
    logger.info("Redshift view DDL parquets:        %d total (%d new this run)", len(views), new_views)
    logger.info("Redshift table row-data parquets:  %d total (%d new this run)", len(tables), new_tables)
    logger.info("Redshift RLS policies:             %d rows  (%s this run)  (redshift_rls_policies.parquet)", len(rls), "new" if new_rls else "skipped")
    logger.info("Aurora rs_cls_mapping:             %d rows  (%s this run)", len(cls_map), "new" if new_cls_map else "skipped")
    logger.info("Aurora rs_rls_policy_mapping:      %d rows  (%s this run)", len(rls_map), "new" if new_rls_map else "skipped")
    logger.info("Aurora rs_rls_policy_master:       %d rows  (%s this run)", len(rls_master), "new" if new_rls_master else "skipped")
    logger.info("All parquet files written to: %s", BACKUP_DIR)


if __name__ == "__main__":
    main()
