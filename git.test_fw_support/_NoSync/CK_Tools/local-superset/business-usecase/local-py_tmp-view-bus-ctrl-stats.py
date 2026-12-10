#!/usr/bin/python3
"""Count how many included views hold a value in plat_bus_ctrl_validation_status or plat_bus_ctrl_timestamp_utc.

Why: the CLS rewrite drops the LEFT JOIN to the _tts table and replaces these two columns
(which come from the _tts table) with CAST(NULL AS <type>). A view that returns a value in
either column today would lose data after the rewrite.

Input:
    The included views of the latest report run of each environment, read from
    outcome/<env>-<timestamp>/redshift_selection.csv (outcome Included or Included by User).
    Use --selection to point at a different file.

What it runs (read only, one SELECT per view):
    SELECT COUNT(*), COUNT(<status column>), COUNT(<timestamp column>),
           COUNT(CASE WHEN either column IS NOT NULL THEN 1 END)
    FROM <schema>.<view>
    A value means NOT NULL. A view the run user cannot read, or one without these columns,
    is recorded with the error and the run continues.

Credentials: connections.ini next to this script, or ../local-superset/ (same file as local-superset.py).
Keys come from [redshift.<env>], then [redshift], then [common].

Output: outcome-stats/<env>-<UTC timestamp>/
    view_stats.csv      one row per included view
    schema_summary.csv  one row per schema
    summary.txt         the totals

Only the package redshift_connector is needed (pip install redshift_connector).
"""
import argparse
import configparser
import csv
import getpass
import glob
import os
import sys
import time
from datetime import datetime, timezone

import redshift_connector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
INI_FILE_NAME = "connections.ini"
ENGINE = "redshift"
INI_SEARCH_PATHS = (
    os.path.join(SCRIPT_DIR, INI_FILE_NAME),
    os.path.join(SCRIPT_DIR, os.pardir, "local-superset", INI_FILE_NAME),
)
REPORT_OUTCOME_DIR = os.path.join(SCRIPT_DIR, "outcome")
STATS_OUTCOME_DIR = os.path.join(SCRIPT_DIR, "outcome-stats")
SELECTION_FILE_NAME = "redshift_selection.csv"
INCLUDED_OUTCOMES = ("Included", "Included by User")
ENVIRONMENTS = ("evn", "evt", "evp")
STATUS_COLUMN = "plat_bus_ctrl_validation_status"
TIMESTAMP_COLUMN = "plat_bus_ctrl_timestamp_utc"
DEFAULT_TIMEOUT_SECONDS = 300
PROGRESS_EVERY = 25
STATS_SQL = (
    f"SELECT COUNT(*) AS total_rows, COUNT({STATUS_COLUMN}) AS status_values, "
    f"COUNT({TIMESTAMP_COLUMN}) AS timestamp_values, "
    f"COUNT(CASE WHEN {STATUS_COLUMN} IS NOT NULL OR {TIMESTAMP_COLUMN} IS NOT NULL THEN 1 END) AS rows_with_either "
    "FROM {schema}.{view}"
)
VIEW_COLUMNS = (
    "schema_name", "view_name", "total_rows", "status_values", "timestamp_values",
    "rows_with_either", "has_any_value", "has_status_value", "has_timestamp_value", "error",
)


def find_ini(explicit_path):
    """Return the ini path: the --ini value, else next to this script, else ../local-superset/."""
    candidates = (explicit_path,) if explicit_path else INI_SEARCH_PATHS
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            return os.path.abspath(candidate)
    raise SystemExit(f"{INI_FILE_NAME} not found in: " + ", ".join(c for c in candidates if c))


def load_ini_settings(ini_path, env):
    """Return connection settings for env: [redshift.env], then [redshift], then [common]; password from file, env var, prompt."""
    config = configparser.ConfigParser(interpolation=None)
    config.read(ini_path)
    env_section = f"{ENGINE}.{env}"
    if env_section not in config:
        raise SystemExit(f"Section [{env_section}] not found in {ini_path}")
    sections = [config[name] for name in (env_section, ENGINE, "common") if name in config]

    def pick(key, default=""):
        for section in sections:
            value = (section.get(key) or "").strip()
            if value:
                return value
        return default

    password = pick("password").strip("'\"")
    if not password:
        password = os.environ.get(pick("password_env", "REDSHIFT_PASSWORD"), "")
    if not password:
        password = getpass.getpass(f"Redshift password for {pick('username')} on {env}: ")
    return {
        "host": pick("host"), "port": int(pick("port", "5439")), "database": pick("dbname", "main"),
        "user": pick("username", "redshift"), "password": password,
        "timeout": int(pick("timeout_seconds", str(DEFAULT_TIMEOUT_SECONDS))),
    }


def confirm_production(env):
    """EVP is production: require ENABLE_EVP=true or a typed confirmation."""
    if env != "evp" or os.environ.get("ENABLE_EVP", "").lower() == "true":
        return True
    return input("EVP is production (read-only counts). Type EVP to continue: ").strip() == "EVP"


def latest_selection_file(env):
    """Return the redshift_selection.csv of the newest report run of env, or None."""
    folders = sorted(glob.glob(os.path.join(REPORT_OUTCOME_DIR, f"{env}-*", SELECTION_FILE_NAME)))
    return folders[-1] if folders else None


def read_included_views(selection_path):
    """Return the sorted distinct (schema, view) pairs the report included."""
    with open(selection_path, newline="", encoding="utf-8") as handle:
        rows = csv.DictReader(handle)
        pairs = {
            (row["schema_name"], row["view_name"])
            for row in rows
            if row["table"] == "view" and row["outcome"] in INCLUDED_OUTCOMES
        }
    return sorted(pairs, key=lambda pair: (pair[0].lower(), pair[1].lower()))


def quote_identifier(name):
    """Quote a schema or view name for use in SQL."""
    return '"' + name.replace('"', '""') + '"'


def view_stats(cursor, schema, view):
    """Run the count query for one view and return its result row dict."""
    result = {"schema_name": schema, "view_name": view, "error": ""}
    cursor.execute(STATS_SQL.format(schema=quote_identifier(schema), view=quote_identifier(view)))
    total, status_values, timestamp_values, either = cursor.fetchone()
    result.update({
        "total_rows": total, "status_values": status_values, "timestamp_values": timestamp_values,
        "rows_with_either": either, "has_any_value": either > 0,
        "has_status_value": status_values > 0, "has_timestamp_value": timestamp_values > 0,
    })
    return result


def error_row(schema, view, error, password):
    """Row for a view whose count failed; the password is masked if it appears in the text."""
    message = " ".join(str(error).split()).replace(password, "***")[:300]
    return {
        "schema_name": schema, "view_name": view, "total_rows": "", "status_values": "",
        "timestamp_values": "", "rows_with_either": "", "has_any_value": "",
        "has_status_value": "", "has_timestamp_value": "", "error": message,
    }


def run_counts(settings, views):
    """Count the two columns for every view on one connection; return one row per view."""
    connection = redshift_connector.connect(
        host=settings["host"], port=settings["port"], database=settings["database"],
        user=settings["user"], password=settings["password"], timeout=settings["timeout"],
    )
    rows = []
    started = time.monotonic()
    try:
        cursor = connection.cursor()
        for index, (schema, view) in enumerate(views, start=1):
            try:
                rows.append(view_stats(cursor, schema, view))
            except Exception as error:  # pylint: disable=broad-except
                connection.rollback()
                rows.append(error_row(schema, view, error, settings["password"]))
            finally:
                connection.rollback()
            if index % PROGRESS_EVERY == 0 or index == len(views):
                print(f"  {index}/{len(views)} views, {int(time.monotonic() - started)}s", flush=True)
    finally:
        connection.close()
    return rows


def schema_summary(rows):
    """One row per schema: views checked, views with a value, errors."""
    summary = {}
    for row in rows:
        entry = summary.setdefault(row["schema_name"], {"views": 0, "with_any_value": 0, "no_value": 0, "errors": 0})
        entry["views"] += 1
        if row["error"]:
            entry["errors"] += 1
        elif row["has_any_value"]:
            entry["with_any_value"] += 1
        else:
            entry["no_value"] += 1
    return [{"schema_name": name, **summary[name]} for name in sorted(summary, key=str.lower)]


def totals_text(env, selection_path, rows):
    """Plain-text totals for one environment."""
    ok = [row for row in rows if not row["error"]]
    with_any = [row for row in ok if row["has_any_value"]]
    with_status = [row for row in ok if row["has_status_value"]]
    with_timestamp = [row for row in ok if row["has_timestamp_value"]]
    both = [row for row in ok if row["has_status_value"] and row["has_timestamp_value"]]
    lines = [
        f"Environment: {env}",
        f"Included views read from: {selection_path}",
        f"Included views: {len(rows)}",
        f"Counted successfully: {len(ok)}",
        f"Count failed (no access, missing column, timeout): {len(rows) - len(ok)}",
        f"Views with a value in either column: {len(with_any)}",
        f"  value in {STATUS_COLUMN}: {len(with_status)}",
        f"  value in {TIMESTAMP_COLUMN}: {len(with_timestamp)}",
        f"  value in both columns: {len(both)}",
        f"Views with no value in either column: {len(ok) - len(with_any)}",
        f"Rows with a value in either column, all counted views: {sum(row['rows_with_either'] for row in ok)}",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(env, selection_path, rows):
    """Write view_stats.csv, schema_summary.csv and summary.txt; return the folder."""
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    folder = os.path.join(STATS_OUTCOME_DIR, f"{env}-{stamp}")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "view_stats.csv"), "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=VIEW_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    summary_rows = schema_summary(rows)
    with open(os.path.join(folder, "schema_summary.csv"), "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=("schema_name", "views", "with_any_value", "no_value", "errors"))
        writer.writeheader()
        writer.writerows(summary_rows)
    text = totals_text(env, selection_path, rows)
    with open(os.path.join(folder, "summary.txt"), "w", encoding="utf-8") as handle:
        handle.write(text)
    print(text)
    return folder


def run_environment(env, args):
    """Run the whole check for one environment; return an exit code (0 done)."""
    selection_path = args.selection or latest_selection_file(env)
    if not selection_path or not os.path.isfile(selection_path):
        print(f"[{env}] no {SELECTION_FILE_NAME} found under {REPORT_OUTCOME_DIR}; run the report first or pass --selection")
        return 1
    views = read_included_views(selection_path)
    if args.max_views:
        views = views[: args.max_views]
    print(f"[{env}] {len(views)} included views from {selection_path}")
    if args.dry_run:
        if views:
            print("  first query:", STATS_SQL.format(schema=quote_identifier(views[0][0]), view=quote_identifier(views[0][1])))
        return 0
    settings = load_ini_settings(find_ini(args.ini), env)
    print(f"[{env}] connecting {settings['user']}@{settings['host']}:{settings['port']}/{settings['database']}")
    try:
        rows = run_counts(settings, views)
    except Exception as error:  # pylint: disable=broad-except
        print(f"[{env}] connection failed ({type(error).__name__}): {str(error).replace(settings['password'], '***')[:300]}")
        return 1
    folder = write_outputs(env, selection_path, rows)
    print(f"[{env}] written: {folder}")
    return 0


def choose_environments(choice):
    """Return the environments to run: the --env value, else ask."""
    if not choice:
        choice = input("Run on which environment (evn, evt, evp, all): ").strip().lower()
    if choice == "all":
        return ENVIRONMENTS
    if choice not in ENVIRONMENTS:
        raise SystemExit("Environment must be evn, evt, evp or all")
    return (choice,)


def main():
    """Parse the options and run the check on the chosen environments."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n", maxsplit=1)[0])
    parser.add_argument("--env", help="evn, evt, evp or all (asked when omitted)")
    parser.add_argument("--ini", default="", help="path to connections.ini")
    parser.add_argument("--selection", default="", help="redshift_selection.csv to read instead of the latest run (single environment)")
    parser.add_argument("--max_views", type=int, default=0, help="check only the first N views (for a quick test)")
    parser.add_argument("--dry_run", action="store_true", help="list the views and the first query, do not connect")
    args = parser.parse_args()
    chosen = choose_environments(args.env.lower() if args.env else "")
    if args.selection and len(chosen) > 1:
        raise SystemExit("--selection works with one environment")
    declined = tuple(env for env in chosen if not args.dry_run and not confirm_production(env))
    for env in declined:
        print(f"[{env}] skipped: production run not confirmed")
    results = {env: 1 if env in declined else run_environment(env, args) for env in chosen}
    print("Result: " + ", ".join(f"{env}={'done' if code == 0 else 'FAILED'}" for env, code in results.items()))
    sys.exit(0 if all(code == 0 for code in results.values()) else 1)


if __name__ == "__main__":
    main()
