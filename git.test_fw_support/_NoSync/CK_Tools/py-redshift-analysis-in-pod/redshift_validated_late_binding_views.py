#!/usr/bin/python3
"""List the views that are NOT late-binding and end in _tmp, in every Redshift schema ending in _validated.

Read-only: every statement executed is a SELECT or SHOW (checked before each run).

Required environment variables (names and values taken from
rendered_everest-cls-mapping-tmp-view-report-wftmpl.yaml and
rendered_cls_mapping_tmp_view_report.yaml). All must be set and non-empty:

    REDSHIFT_USERNAME   Redshift user name (template value: redshift)
    REDSHIFT_PASSWORD   Redshift password (template: secret redshift-user, key password)
    REDSHIFT_ENDPOINT   Redshift host name (set by the approle-config ConfigMap
                        in the template, not in the template's own env list)
    REDSHIFT_PORT       Integer from 1 to 65535 (template value: 5439)
    REDSHIFT_DBNAME     Database name (template value: main)
    ENVIRONMENT_NAME    One of: evn, evt, evp (template value: evn)

Output: one table of (schema, view), sorted by schema then view. Only schemas that have
such views appear. A view is late-binding when pg_get_late_binding_view_cols() returns it;
all views come from pg_views.

Exit codes: 0 done (also when no schema matches), 1 validation, connection or query failure.
"""
import contextlib
import logging
import os
import sys

from sqlalchemy import __version__ as SQLALCHEMY_VERSION
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

try:
    # Same dialect handling as the supplied script: SQLAlchemy 2.x needs the
    # Redshift dialect, the generic postgresql dialect sends a statement Redshift rejects.
    import sqlalchemy_redshift  # noqa: F401  # pylint: disable=unused-import
    HAS_REDSHIFT_DIALECT = True
except ImportError:
    HAS_REDSHIFT_DIALECT = False

try:
    SQLALCHEMY_MAJOR = int(SQLALCHEMY_VERSION.split(".")[0])
except ValueError:
    SQLALCHEMY_MAJOR = 0

LOG = logging.getLogger("redshift_validated_late_binding_views")

REQUIRED_ENV_VARS = (
    "REDSHIFT_USERNAME", "REDSHIFT_PASSWORD", "REDSHIFT_ENDPOINT",
    "REDSHIFT_PORT", "REDSHIFT_DBNAME", "ENVIRONMENT_NAME",
)
PASSWORD_ENV_VAR = "REDSHIFT_PASSWORD"
ALLOWED_ENVIRONMENTS = ("evn", "evt", "evp")
VALIDATED_SUFFIX = "_validated"
TMP_SUFFIX = "_tmp"

HEALTH_CHECK_SQL = "SELECT 1"
ALL_VIEWS_SQL = "SELECT v.schemaname, v.viewname FROM pg_views v ORDER BY 1, 2"
# Same catalog function the supplied script uses for late-binding views (R3_LB_BODY).
LATE_BINDING_SQL = (
    "SELECT DISTINCT cols.view_schema AS schema_name, cols.view_name AS view_name "
    "FROM pg_get_late_binding_view_cols() "
    "cols(view_schema name, view_name name, col_name name, col_type varchar, col_num int) "
    "ORDER BY 1, 2"
)


def redact(message, environ):
    """Replace the password, if it appears, in a message."""
    redacted = str(message)
    password = environ.get(PASSWORD_ENV_VAR, "")
    if password:
        redacted = redacted.replace(password, "***")
    return redacted


def validate_environment(environ):
    """Return (port, error list). Error text never contains values of secrets."""
    errors = []
    missing = [name for name in REQUIRED_ENV_VARS if not environ.get(name, "").strip()]
    if missing:
        errors.append("Missing or empty environment variables: " + ", ".join(missing))
    port = None
    if environ.get("REDSHIFT_PORT", "").strip():
        try:
            port = int(environ["REDSHIFT_PORT"].strip())
            if not 1 <= port <= 65535:
                raise ValueError
        except ValueError:
            port = None
            errors.append("REDSHIFT_PORT must be an integer from 1 to 65535")
    env_name = environ.get("ENVIRONMENT_NAME", "").strip()
    if env_name and env_name not in ALLOWED_ENVIRONMENTS:
        errors.append("ENVIRONMENT_NAME must be one of: " + ", ".join(ALLOWED_ENVIRONMENTS))
    return port, errors


def use_redshift_dialect():
    """True for SQLAlchemy 2.x with sqlalchemy-redshift installed (as in the supplied script)."""
    return HAS_REDSHIFT_DIALECT and SQLALCHEMY_MAJOR >= 2


def build_url(environ, port):
    """Build the SQLAlchemy URL with the same driver choice as the supplied script."""
    driver, query = "postgresql", {}
    if use_redshift_dialect():
        driver, query = "redshift+psycopg2", {"sslmode": "require"}
    elif SQLALCHEMY_MAJOR >= 2:
        raise RuntimeError(
            "SQLAlchemy 2.x needs the sqlalchemy-redshift package (the generic postgresql "
            "dialect sends 'show standard_conforming_strings', which Redshift rejects). "
            "Install sqlalchemy-redshift or run in the redshiftloader image."
        )
    return URL.create(
        driver, username=environ["REDSHIFT_USERNAME"], password=environ[PASSWORD_ENV_VAR],
        host=environ["REDSHIFT_ENDPOINT"], port=port, database=environ["REDSHIFT_DBNAME"],
        query=query,
    )


def run_select(connection, sql):
    """Run one statement after checking that it is a SELECT or SHOW; return the rows."""
    if sql.lstrip().split(None, 1)[0].upper() not in ("SELECT", "SHOW"):
        raise ValueError("Only SELECT or SHOW statements are allowed")
    return connection.execute(text(sql)).fetchall()


def print_table(title, rows):
    """Print (schema, view) rows as a table; a schema with no late-binding views never appears."""
    print(f"\n{title} ({len(rows)} views, {len({row[0] for row in rows})} schemas)")
    if not rows:
        print("  (none)")
        return
    width = max(len("SCHEMA"), max(len(row[0]) for row in rows))
    print(f"  {'SCHEMA':<{width}}  VIEW")
    for schema, view in rows:
        print(f"  {schema:<{width}}  {view}")


def main():
    """Validate, connect, list late-binding views per _validated schema."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    environ = os.environ
    port, errors = validate_environment(environ)
    if errors:
        for error in errors:
            LOG.error(error)
        return 1

    with contextlib.ExitStack() as stack:
        try:
            engine = create_engine(build_url(environ, port), future=True)
            stack.callback(engine.dispose)
            connection = engine.connect()
            stack.callback(connection.close)
            run_select(connection, HEALTH_CHECK_SQL)
        except Exception as error:  # pylint: disable=broad-except
            LOG.error("Connection failed: %s: %s", type(error).__name__, redact(error, environ))
            return 1
        LOG.info("Connection ready (ENVIRONMENT_NAME=%s)", environ["ENVIRONMENT_NAME"].strip())

        try:
            late_binding = {
                (schema_name, view_name)
                for schema_name, view_name in run_select(connection, LATE_BINDING_SQL)
            }
            pairs = sorted(
                (schema_name, view_name)
                for schema_name, view_name in run_select(connection, ALL_VIEWS_SQL)
                if schema_name.lower().endswith(VALIDATED_SUFFIX)
                and view_name.lower().endswith(TMP_SUFFIX)
                and (schema_name, view_name) not in late_binding
            )
        except Exception as error:  # pylint: disable=broad-except
            LOG.error("Query failed: %s: %s", type(error).__name__, redact(error, environ))
            return 1

    print_table("Views ending in _tmp that are not late-binding", pairs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
