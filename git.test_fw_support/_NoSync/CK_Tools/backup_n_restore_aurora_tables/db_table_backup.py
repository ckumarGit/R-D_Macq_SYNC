r"""Backup a table or single-table query result from postgres, redshift, or both.

Required env vars:
    - AURORA_PASSWORD
    - REDSHIFT_PASSWORD

Modes:
    1. Backup from DB using schema.table input.
    2. Backup from DB using a quoted SELECT/WITH query.
    3. View local .parquet backups interactively with --view.
    4. Run one local SQL query against .parquet backups with --sql.

Viewer flow:
    - The viewer keeps one current backup selected.
    - If only one parquet file exists, it is auto-selected.
    - Preview, describe, and query actions run against the current selection.
    - Use the change-selection option only when you want a different backup.

Hardcoded connection values used by this script:
    - Aurora host: aurorapostgres.evnm.datalake.syd.quasar.non.s1.macquarie.com
    - Aurora port: 3306
    - Aurora db: postgres
    - Aurora user: postgres
    - Redshift host: redshift.evn.redshift.syd.quasar.non.s1.macquarie.com
    - Redshift port: 5439
    - Redshift db: main
    - Redshift user: redshift

Get ready-to-paste env lines on EC2 first. Then copy the output into the pod before running:
    On EC2:
        printf "export AURORA_PASSWORD='%s'\nexport REDSHIFT_PASSWORD='%s'\n" \
            "$(kubectl get secret -n auth argo-postgres-config -o jsonpath='{.data.password}' | base64 --decode)" \
            "$(kubectl get secret -n auth redshift-user -o jsonpath='{.data.password}' | base64 --decode)"

    In the pod:
        paste the two export lines printed by the EC2 command above

If you want to confirm the username stored in the secret too:
    kubectl get secret -n auth argo-postgres-config -o json \
        | jq -r '.data | "\(.username | @base64d):\(.password | @base64d)"'
    kubectl get secret -n auth redshift-user -o json \
        | jq -r '.data | "\(.username | @base64d):\(.password | @base64d)"'

Run the script after exporting the decoded passwords:
    python db_table_backup.py meta.snapshot_manifest
    python db_table_backup.py 'select * from meta.snapshot_manifest where snapshot_name = ''daily'''
    python db_table_backup.py "select *
    from meta.snapshot_manifest
    where snapshot_name = 'daily'"
    python db_table_backup.py --query-file ./query.sql
    python db_table_backup.py --view
    python db_table_backup.py --sql 'select * from "redshift_meta.snapshot_manifest" limit 20'

Notes:
    - Pass SQL in single or double quotes so the shell sends it as one argument.
    - Multiline SQL works if the shell keeps it inside one quoted argument.
    - For readable multiline SQL, prefer --query-file.
    - Query mode supports SELECT/WITH statements that resolve to one schema.table.
    - Output files are written to ./db_backup beside this script.
    - In local parquet SQL mode, keep dotted table names inside double quotes.
"""

import argparse
import glob
import os
from pathlib import Path
import re
import sys
from typing import Optional

import duckdb
import pandas as pd
import polars as pl
import redshift_connector
from sqlalchemy import create_engine


BACKUP_DIR = Path(__file__).resolve().parent / "db_backup"
AURORA_ENDPOINT = "aurorapostgres.evnm.datalake.syd.quasar.non.s1.macquarie.com"
AURORA_PORT = 3306
AURORA_DBNAME = "postgres"
AURORA_USERNAME = "postgres"
REDSHIFT_ENDPOINT = "redshift.evn.redshift.syd.quasar.non.s1.macquarie.com"
REDSHIFT_PORT = 5439
REDSHIFT_DBNAME = "main"
REDSHIFT_USERNAME = "redshift"
TABLE_NAME_PATTERN = re.compile(r"^[A-Za-z_][\w$]*\.[A-Za-z_][\w$]*$")
QUERY_PATTERN = re.compile(r"^(select|with)\b", re.IGNORECASE)
QUERY_TABLE_PATTERN = re.compile(
    r"\b(?:from|join)\s+([A-Za-z_][\w$]*\.[A-Za-z_][\w$]*)\b",
    re.IGNORECASE,
)


def _build_parser() -> argparse.ArgumentParser:
    """Build the CLI parser."""
    parser = argparse.ArgumentParser(
        description="Backup a postgres/redshift table or single-table query result.",
        formatter_class=argparse.RawTextHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python db_table_backup.py meta.snapshot_manifest\n"
            "  python db_table_backup.py 'select * from meta.snapshot_manifest'\n"
            "  python db_table_backup.py \"select *\nfrom meta.snapshot_manifest\"\n"
            "  python db_table_backup.py --query-file ./query.sql\n"
            "  python db_table_backup.py --view\n"
            "  python db_table_backup.py --sql 'select * from \"redshift_meta.snapshot_manifest\" limit 20'"
        ),
    )
    parser.add_argument(
        "source",
        nargs="?",
        help="schema.table or a quoted SELECT/WITH query",
    )
    parser.add_argument(
        "--query-file",
        help="Path to a .sql file. Use this for readable multiline queries.",
    )
    parser.add_argument(
        "--view",
        action="store_true",
        help="Interactively browse and query local parquet backups.",
    )
    parser.add_argument(
        "--sql",
        help='Run one local SQL query against parquet backups. Quote dotted table names, for example: select * from "redshift_meta.snapshot_manifest" limit 20',
    )
    return parser


def _get_password(env_name: str) -> str:
    """Return a required password from the environment."""
    password = os.environ.get(env_name, "").strip()
    if not password:
        raise RuntimeError(f"Set {env_name} before running this script.")
    return password


def _get_aurora_engine():
    """Create the Aurora SQLAlchemy engine used by this script."""
    password = _get_password("AURORA_PASSWORD")
    return create_engine(
        f"postgresql://{AURORA_USERNAME}:{password}@{AURORA_ENDPOINT}:{AURORA_PORT}/{AURORA_DBNAME}"
    )


def _get_redshift_connection():
    """Create the Redshift connection used by this script."""
    password = _get_password("REDSHIFT_PASSWORD")
    return redshift_connector.connect(
        host=REDSHIFT_ENDPOINT,
        database=REDSHIFT_DBNAME,
        user=REDSHIFT_USERNAME,
        password=password,
        port=REDSHIFT_PORT,
    )


def _list_parquet_files() -> list[Path]:
    """Return sorted parquet backups from the local backup directory."""
    pattern = str(BACKUP_DIR / "*.parquet")
    return sorted(Path(path) for path in glob.glob(pattern))


def _quote_duckdb_identifier(identifier: str) -> str:
    """Quote a DuckDB identifier so dotted filenames remain usable as table names."""
    escaped = identifier.replace('"', '""')
    return f'"{escaped}"'


def _quote_duckdb_string(value: str) -> str:
    """Quote a DuckDB string literal."""
    escaped = value.replace("'", "''")
    return f"'{escaped}'"


def _get_backup_table_name(parquet_path: Path) -> str:
    """Map a parquet filename to the DuckDB table name used for local querying."""
    return parquet_path.stem


def _register_parquet_tables(connection: duckdb.DuckDBPyConnection) -> dict[str, Path]:
    """Register local parquet files in DuckDB using quoted dotted table names."""
    parquet_files = _list_parquet_files()
    table_map = {}
    for parquet_path in parquet_files:
        table_name = _get_backup_table_name(parquet_path)
        quoted_table_name = _quote_duckdb_identifier(table_name)
        quoted_path = _quote_duckdb_string(str(parquet_path))
        connection.execute(
            f"create or replace view {quoted_table_name} as select * from read_parquet({quoted_path})"
        )
        table_map[table_name] = parquet_path
    return table_map


def _print_available_backups(table_map: dict[str, Path]) -> None:
    """Print numbered parquet backups for selection."""
    for index, table_name in enumerate(table_map, start=1):
        print(f"{index}. {table_name}")


def _pick_backup_table(table_map: dict[str, Path]) -> Optional[str]:
    """Prompt the user to choose one registered parquet backup."""
    if not table_map:
        return None
    choice = input("Select backup number: ").strip()
    if not choice.isdigit():
        print("Invalid selection.")
        return None
    index = int(choice)
    table_names = list(table_map)
    if index < 1 or index > len(table_names):
        print("Invalid selection.")
        return None
    return table_names[index - 1]


def _preview_backup(
    connection: duckdb.DuckDBPyConnection, table_name: str, limit: int = 20
) -> None:
    """Print a small preview from one registered backup."""
    quoted_table_name = _quote_duckdb_identifier(table_name)
    result = connection.execute(
        f"select * from {quoted_table_name} limit {limit}"
    ).fetchdf()
    print(result)


def _describe_backup(connection: duckdb.DuckDBPyConnection, table_name: str) -> None:
    """Print column metadata for one registered backup."""
    quoted_table_name = _quote_duckdb_identifier(table_name)
    result = connection.execute(
        f"describe select * from {quoted_table_name}"
    ).fetchdf()
    print(result)


def _run_interactive_sql(
    connection: duckdb.DuckDBPyConnection, default_table_name: Optional[str] = None
) -> None:
    """Run one interactive SQL query in viewer mode."""
    if default_table_name is not None:
        print(f'Use table name "{default_table_name}" in your SQL.')
    sql_query = input("SQL> ").strip()
    if not sql_query:
        print("SQL is required.")
        return
    try:
        result = connection.execute(sql_query).fetchdf()
        print(result)
    except Exception as exc:
        print(f"sql: {exc}")


def _run_local_sql(sql_query: str) -> int:
    """Run one SQL query against local parquet backups."""
    parquet_files = _list_parquet_files()
    if not parquet_files:
        print("No parquet backups found.")
        return 1

    connection = duckdb.connect()
    try:
        table_map = _register_parquet_tables(connection)
        if not table_map:
            print("No parquet backups found.")
            return 1
        result = connection.execute(sql_query).fetchdf()
        print(result)
        return 0
    except Exception as exc:
        print(f"sql: {exc}")
        return 1
    finally:
        connection.close()


def _view_local_backups() -> int:
    """Interactively browse and query local parquet backups."""
    parquet_files = _list_parquet_files()
    if not parquet_files:
        print("No parquet backups found.")
        return 1

    connection = duckdb.connect()
    try:
        table_map = _register_parquet_tables(connection)
        if not table_map:
            print("No parquet backups found.")
            return 1

        selected_table = None
        if len(table_map) == 1:
            selected_table = next(iter(table_map))

        while True:
            print()
            if selected_table is None:
                print("Current backup: none")
            else:
                print(f"Current backup: {selected_table}")
            print("1. Show backups")
            print("2. Change current backup")
            print("3. Preview current backup")
            print("4. Describe current backup")
            print("5. Query current backup")
            print("6. Query any backup with SQL")
            print("7. Exit")
            choice = input("Select option: ").strip()

            if choice == "1":
                _print_available_backups(table_map)
                continue

            if choice == "2":
                _print_available_backups(table_map)
                table_name = _pick_backup_table(table_map)
                if table_name is None:
                    continue
                selected_table = table_name
                print(f"Current backup set to: {selected_table}")
                continue

            if choice == "3":
                if selected_table is None:
                    print("Select a backup first.")
                    continue
                _preview_backup(connection, selected_table)
                continue

            if choice == "4":
                if selected_table is None:
                    print("Select a backup first.")
                    continue
                _describe_backup(connection, selected_table)
                continue

            if choice == "5":
                if selected_table is None:
                    print("Select a backup first.")
                    continue
                _run_interactive_sql(connection, selected_table)
                continue

            if choice == "6":
                print("Available tables:")
                for table_name in table_map:
                    print(_quote_duckdb_identifier(table_name))
                _run_interactive_sql(connection)
                continue

            if choice == "7":
                return 0

            print("Invalid option.")
    finally:
        connection.close()


def _load_source_text(args: argparse.Namespace, parser: argparse.ArgumentParser) -> str:
    """Read the requested table or SQL input."""
    if args.query_file and args.source:
        parser.error("Use source or --query-file, not both.")
    if args.query_file:
        return Path(args.query_file).read_text(encoding="utf-8").strip()
    if not args.source:
        parser.error("source is required")
    return args.source.strip()


def _normalize_query(query: str) -> str:
    """Trim whitespace and a trailing semicolon."""
    return query.strip().rstrip(";").strip()


def _extract_table_name(query: str) -> str:
    """Return the single schema.table referenced by a SELECT/WITH query."""
    matches = QUERY_TABLE_PATTERN.findall(query)
    unique_matches = []
    seen = set()
    for match in matches:
        lowered = match.lower()
        if lowered not in seen:
            unique_matches.append(match)
            seen.add(lowered)
    if len(unique_matches) != 1:
        raise ValueError("Query must resolve to exactly one schema.table.")
    return unique_matches[0]


def _resolve_source(source: str) -> tuple[str, str]:
    """Resolve CLI input into a query and its base schema.table."""
    if TABLE_NAME_PATTERN.fullmatch(source):
        return f"select * from {source}", source
    if QUERY_PATTERN.match(source):
        query = _normalize_query(source)
        return query, _extract_table_name(query)
    raise ValueError("Input must be schema.table or a SELECT/WITH query.")


def _escape_sql_literal(value: str) -> str:
    """Escape a string for literal use in a simple SQL statement."""
    return value.replace("'", "''")


def _query_postgres(query: str) -> pd.DataFrame:
    """Run a SELECT query against Aurora/Postgres and return a DataFrame."""
    engine = _get_aurora_engine()
    with engine.connect() as connection:
        return pd.read_sql_query(query, connection)


def _query_redshift(query: str) -> pd.DataFrame:
    """Run a SELECT query against Redshift and return a DataFrame."""
    connection = _get_redshift_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(query)
            rows = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
        return pd.DataFrame(rows, columns=columns)
    finally:
        connection.close()


def _table_exists_postgres(schema_name: str, table_name: str) -> bool:
    """Check whether a table exists in postgres."""
    query = (
        "select 1 "
        "from information_schema.tables "
        f"where table_schema = '{_escape_sql_literal(schema_name)}' "
        f"and table_name = '{_escape_sql_literal(table_name)}' "
        "limit 1"
    )
    result = _query_postgres(query)
    return not result.empty


def _table_exists_redshift(schema_name: str, table_name: str) -> bool:
    """Check whether a table exists in redshift."""
    query = (
        "select 1 "
        "from information_schema.tables "
        f"where table_schema = '{_escape_sql_literal(schema_name)}' "
        f"and table_name = '{_escape_sql_literal(table_name)}' "
        "limit 1"
    )
    result = _query_redshift(query)
    return not result.empty


def _prompt_yes_no(message: str) -> bool:
    """Return True only when the user answers yes."""
    if not sys.stdin.isatty():
        return False
    answer = input(message).strip().lower()
    return answer in {"y", "yes"}


def _should_write_json(db_name: str, row_count: int) -> bool:
    """Decide whether to write a JSON backup."""
    if row_count < 100:
        return True
    return _prompt_yes_no(f"{db_name}: {row_count} rows. Write json? [y/N]: ")


def _should_write_csv(db_name: str, row_count: int, column_count: int) -> bool:
    """Decide whether to write a CSV backup."""
    if row_count < 1000 and column_count < 100:
        return True
    return _prompt_yes_no(
        f"{db_name}: {row_count} rows, {column_count} cols. Write csv? [y/N]: "
    )


def _write_parquet(dataframe: pd.DataFrame, output_path: Path) -> None:
    """Write a parquet backup."""
    pl.from_pandas(dataframe).write_parquet(output_path)


def _write_backup_files(dataframe: pd.DataFrame, db_name: str, schema_name: str, table_name: str) -> None:
    """Write the requested backup files with size-based prompts."""
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    base_name = f"{db_name}_{schema_name}.{table_name}"
    row_count = len(dataframe.index)
    column_count = len(dataframe.columns)

    parquet_path = BACKUP_DIR / f"{base_name}.parquet"
    _write_parquet(dataframe, parquet_path)
    print(f"{db_name}: wrote {parquet_path.name}")

    if _should_write_json(db_name, row_count):
        json_path = BACKUP_DIR / f"{base_name}.json"
        dataframe.to_json(json_path, orient="records", lines=True)
        print(f"{db_name}: wrote {json_path.name}")

    if _should_write_csv(db_name, row_count, column_count):
        csv_path = BACKUP_DIR / f"{base_name}.csv"
        dataframe.to_csv(csv_path, index=False)
        print(f"{db_name}: wrote {csv_path.name}")


def _backup_postgres(query: str, schema_name: str, table_name: str) -> None:
    """Run the backup flow for postgres."""
    dataframe = _query_postgres(query)
    _write_backup_files(dataframe, "postgres", schema_name, table_name)


def _backup_redshift(query: str, schema_name: str, table_name: str) -> None:
    """Run the backup flow for redshift."""
    dataframe = _query_redshift(query)
    _write_backup_files(dataframe, "redshift", schema_name, table_name)


def main() -> int:
    """Parse CLI input, detect databases, and write backups."""
    parser = _build_parser()
    args = parser.parse_args()

    if args.view and args.sql:
        print("Use --view or --sql, not both.")
        return 1
    if args.view:
        return _view_local_backups()
    if args.sql:
        return _run_local_sql(args.sql)

    try:
        source = _load_source_text(args, parser)
        query, schema_table = _resolve_source(source)
    except (OSError, ValueError) as exc:
        print(str(exc))
        return 1

    schema_name, table_name = schema_table.split(".", 1)
    matched_databases = []
    lookup_errors = []

    try:
        if _table_exists_postgres(schema_name, table_name):
            matched_databases.append("postgres")
    except Exception as exc:
        lookup_errors.append(f"postgres: {exc}")

    try:
        if _table_exists_redshift(schema_name, table_name):
            matched_databases.append("redshift")
    except Exception as exc:
        lookup_errors.append(f"redshift: {exc}")

    if not matched_databases:
        if lookup_errors:
            print("Lookup failed.")
            for error_message in lookup_errors:
                print(error_message)
            return 1
        print("No matching table found in postgres or redshift.")
        return 1

    backup_succeeded = False

    if "postgres" in matched_databases:
        try:
            _backup_postgres(query, schema_name, table_name)
            backup_succeeded = True
        except Exception as exc:
            print(f"postgres: {exc}")

    if "redshift" in matched_databases:
        try:
            _backup_redshift(query, schema_name, table_name)
            backup_succeeded = True
        except Exception as exc:
            print(f"redshift: {exc}")

    return 0 if backup_succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())