"""Read-only query runner for Redshift (EVN, EVT, EVP) and PostgreSQL (Aurora, same environments).

Files (keep all in the same directory):
    local-superset.py   this script
    connections.ini     both engines: [common] Redshift login and timeouts, [redshift] port and database,
                        [redshift.<env>] host, [postgres.<env>] Superset endpoint and database id
    user-query.sql      the query to run (outcome CSV goes to ./outcome/)

Usage:
    python local-superset.py           # environment from the '--env: evn|evt|evp' first line, else prompt
    python local-superset.py evt       # environment given on the command line

The engine comes from an optional '--engine: redshift|postgres' line directly below '--env:'.
Without it the engine is redshift.

Redshift: direct connection with redshift_connector. The password is read from the ini file, then the env var
named by password_env, then a prompt.
PostgreSQL: there is no direct route to Aurora from a laptop container, so the query goes through the Superset
REST API like test_tools 'auto.py superset query --db aurora': login, CSRF token, then /api/v1/sqllab/execute/.
Superset logs in to Aurora with its own database user. Credentials come only from EVEQA_USER / EVEQA_PASSWORD.
Passwords and tokens are never printed or written to the output.
"""
import configparser
import csv
import getpass
import os
import re
import sys
import uuid
from datetime import datetime, timezone

import redshift_connector
import requests

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INI_PATH = os.path.join(BASE_DIR, "connections.ini")
QUERY_PATH = os.path.join(BASE_DIR, "user-query.sql")
OUTCOME_DIR = os.path.join(BASE_DIR, "outcome")

ENVIRONMENTS = ("evn", "evt", "evp")
ENGINES = ("redshift", "postgres")
DEFAULT_ENGINE = "redshift"
# Last resort when connections.ini lacks a key (Redshift only; PostgreSQL settings are in SUPERSET_* below).
REDSHIFT_DEFAULTS = {"label": "Redshift", "port": "5439", "dbname": "main", "username": "redshift",
                     "password_env": "REDSHIFT_PASSWORD"}
# PostgreSQL via Superset. The env vars are the ones test_tools scripts/<env>.sh export for one environment,
# so they are used only as a pair and only when the endpoint is for the requested environment.
SUPERSET_ENDPOINT_ENV = "SUPERSET_ENDPOINT"
SUPERSET_DATABASE_ID_ENV = "SUPERSET_AURORA_DB_ID"
SUPERSET_USER_ENV = "EVEQA_USER"
SUPERSET_PASSWORD_ENV = "EVEQA_PASSWORD"
CA_BUNDLE_ENVS = ("REQUESTS_CA_BUNDLE", "SSL_CERT_FILE")
# Superset sends at most 10000 rows per synchronous result (measured on EVN: query.rows 100000, 10000 sent).
DEFAULT_MAX_ROWS = 10000
# limitingFactor values meaning the requested queryLimit cut the result.
TRUNCATING_FACTORS = ("DROPDOWN", "QUERY_AND_DROPDOWN")
DIRECTIVE = re.compile(r"^\s*--\s*(\w+)\s*:\s*(\w+)\s*$")
DIRECTIVE_KEYS = ("env", "engine")
ALLOWED_FIRST_KEYWORDS = ("SELECT", "WITH")
# Keywords that can start the main statement after a WITH list; only SELECT is allowed.
MAIN_STATEMENT_KEYWORDS = ("SELECT", "VALUES", "TABLE", "INSERT", "UPDATE", "DELETE", "MERGE")
# Whole words that must not appear outside string literals and quoted identifiers.
FORBIDDEN_WORDS = (
    "INSERT", "UPDATE", "DELETE", "MERGE", "TRUNCATE", "DROP", "CREATE", "ALTER", "RENAME",
    "GRANT", "REVOKE", "COPY", "UNLOAD", "CALL", "EXECUTE", "PREPARE", "VACUUM", "ANALYZE",
    "LOCK", "SET", "RESET", "INTO", "REFRESH", "CANCEL",
    "PG_TERMINATE_BACKEND", "PG_CANCEL_BACKEND",  # functions that change the server, not DDL but not read only
)
# PostgreSQL only: functions that write, run SQL text, reach other servers or read server files.
POSTGRES_FORBIDDEN_WORDS = (
    "DO", "LISTEN", "NOTIFY", "UNLISTEN", "DISCARD", "CHECKPOINT", "REINDEX",
    "NEXTVAL", "SETVAL", "SET_CONFIG", "PG_NOTIFY", "PG_RELOAD_CONF", "PG_ROTATE_LOGFILE",
    "PG_SWITCH_WAL", "PG_PROMOTE", "PG_READ_FILE", "PG_READ_BINARY_FILE", "PG_LS_DIR", "PG_STAT_FILE",
    "PG_FILE_WRITE", "PG_LOGICAL_EMIT_MESSAGE", "QUERY_TO_XML", "QUERY_TO_XMLSCHEMA",
    "QUERY_TO_XML_AND_XMLSCHEMA", "CURSOR_TO_XML", "TS_STAT",
)
POSTGRES_FORBIDDEN_PREFIXES = (
    "LO_", "DBLINK", "PG_ADVISORY_", "PG_TRY_ADVISORY_", "PG_STAT_RESET", "PG_CREATE_", "PG_DROP_",
    "PG_REPLICATION_ORIGIN_",
)
DEFAULT_TIMEOUT_SECONDS = 300
DEFAULT_CONNECT_TIMEOUT_SECONDS = 30


class QueryRejected(Exception):
    """Raised when the SQL is not a single read-only SELECT or WITH ... SELECT."""


class SupersetError(Exception):
    """Raised when a Superset call fails or the result is incomplete; the message holds no secret."""


def read_directives(sql_text):
    """Return {'env': x, 'engine': y} from the '--key: value' lines at the top of the file.

    Scanning starts at the first non-empty line and stops at the first line that is not an
    env or engine directive, so a file whose first line is not '--env:' has no directives.
    Raises SystemExit when a directive is given twice.
    """
    directives = {}
    for line in sql_text.splitlines():
        if not line.strip():
            if directives:
                break
            continue
        match = DIRECTIVE.match(line)
        if not match or match.group(1).lower() not in DIRECTIVE_KEYS:
            break
        key = match.group(1).lower()
        if key in directives:
            raise SystemExit(f"Directive '--{key}:' is given more than once")
        directives[key] = match.group(2).lower()
    return directives


def mask_literals_and_comments(sql, engine=DEFAULT_ENGINE):
    """Return the SQL with comments, string literals and quoted identifiers blanked out.

    Handles -- line comments, nested /* */ block comments, '...' strings with '' escapes
    and "..." identifiers with "" escapes. For postgres, E'...' strings also honour backslash
    escapes, so the mask ends where the server ends the string. Raises QueryRejected on an
    unterminated item.
    """
    out, i, n = [], 0, len(sql)
    while i < n:
        char, nxt = sql[i], sql[i + 1] if i + 1 < n else ""
        if char == "-" and nxt == "-":
            end = sql.find("\n", i)
            i = n if end == -1 else end
            out.append(" ")
        elif char == "/" and nxt == "*":
            depth, i = 1, i + 2
            while i < n and depth:
                if sql.startswith("/*", i):
                    depth, i = depth + 1, i + 2
                elif sql.startswith("*/", i):
                    depth, i = depth - 1, i + 2
                else:
                    i += 1
            if depth:
                raise QueryRejected("Unterminated block comment")
            out.append(" ")
        elif char in ("'", '"'):
            backslash_escapes = (engine == "postgres" and char == "'" and i > 0 and sql[i - 1] in "eE"
                                 and (i < 2 or not (sql[i - 2].isalnum() or sql[i - 2] in "_$")))
            i += 1
            while True:
                if i >= n:
                    raise QueryRejected("Unterminated quoted string or identifier")
                if backslash_escapes and sql[i] == "\\":
                    i += 2
                    continue
                if sql[i] == char:
                    if i + 1 < n and sql[i + 1] == char:
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            out.append(" ")
        else:
            out.append(char)
            i += 1
    return "".join(out)


def find_forbidden(words, engine):
    """Return the sorted forbidden words for engine; postgres adds its own words and prefixes."""
    upper_words = {word.upper() for word in words}
    found = {word for word in upper_words if word in FORBIDDEN_WORDS}
    if engine == "postgres":
        found |= {word for word in upper_words if word in POSTGRES_FORBIDDEN_WORDS
                  or word.startswith(POSTGRES_FORBIDDEN_PREFIXES)}
    return sorted(found)


def top_level_words(statement):
    """Return the words of a masked statement that are outside every parenthesis, upper-cased."""
    words, depth = [], 0
    for token in re.findall(r"[A-Za-z_][A-Za-z_0-9$]*|[()]", statement):
        if token == "(":
            depth += 1
        elif token == ")":
            depth = max(depth - 1, 0)
        elif depth == 0:
            words.append(token.upper())
    return words


def validate_query(sql_text, engine=DEFAULT_ENGINE):
    """Check the whole SQL before connecting. Return the statement without a trailing semicolon.

    Only SELECT queries run, in every environment: one SELECT, or WITH ... SELECT whose main
    statement (the first top-level SELECT/VALUES/TABLE/INSERT/UPDATE/DELETE/MERGE) is SELECT.
    No DDL, DML or SHOW. Both engines reject FORBIDDEN_WORDS. Postgres also rejects
    POSTGRES_FORBIDDEN_WORDS, POSTGRES_FORBIDDEN_PREFIXES and any '$' (dollar quoting is not masked).
    Raises QueryRejected with the reason.
    """
    if engine not in ENGINES:
        raise QueryRejected(f"Unknown engine '{engine}'")
    masked = mask_literals_and_comments(sql_text, engine)
    if not masked.strip():
        raise QueryRejected("The query is empty")
    statements = [part for part in masked.split(";") if part.strip()]
    if len(statements) != 1:
        raise QueryRejected("Exactly one statement is allowed (multiple statements found)")
    if engine == "postgres" and "$" in statements[0]:
        raise QueryRejected("Dollar-quoted strings and $n parameters are not allowed")
    words = re.findall(r"[A-Za-z_][A-Za-z_0-9$]*", statements[0])
    if not words or words[0].upper() not in ALLOWED_FIRST_KEYWORDS:
        raise QueryRejected("Only SELECT or WITH ... SELECT statements are allowed")
    if words[0].upper() == "WITH":
        main_keyword = next((word for word in top_level_words(statements[0]) if word in MAIN_STATEMENT_KEYWORDS), None)
        if main_keyword != "SELECT":
            raise QueryRejected("WITH must be followed by a SELECT as the main statement")
    forbidden = find_forbidden(words, engine)
    if forbidden:
        raise QueryRejected("Forbidden keyword(s): " + ", ".join(forbidden))
    return sql_text.strip().rstrip(";").strip()


def load_settings(env, engine=DEFAULT_ENGINE):
    """Return connection settings for env and engine from connections.ini.

    Each key is looked up in [<engine>.<env>], then [<engine>], then [common].
    Raises SystemExit when the ini file or the [<engine>.<env>] section is missing.
    """
    if not os.path.isfile(INI_PATH):
        raise SystemExit(f"Missing {INI_PATH}")
    config = configparser.ConfigParser(interpolation=None)
    config.read(INI_PATH)
    env_section = f"{engine}.{env}"
    if env_section not in config:
        raise SystemExit(f"Section [{env_section}] not found in {INI_PATH}")
    sections = [config[name] for name in (env_section, engine, "common") if name in config]

    def pick(key, default=""):
        for section in sections:
            value = (section.get(key) or "").strip()
            if value:
                return value
        return default

    if engine == "postgres":
        return superset_settings(env, pick)
    return redshift_settings(env, pick)


def redshift_settings(env, pick):
    """Return Redshift settings; missing keys fall back to REDSHIFT_DEFAULTS.

    The password is resolved last: ini 'password', then the env var named by password_env, then a prompt.
    """
    defaults = REDSHIFT_DEFAULTS
    password = pick("password").strip("'\"")
    if not password:
        password = os.getenv(pick("password_env", defaults["password_env"]), "")
    if not password:
        password = getpass.getpass(f"{defaults['label']} password for {pick('username')} on {env}: ")
    return {
        "engine": "redshift", "host": pick("host"), "port": int(pick("port", defaults["port"])),
        "dbname": pick("dbname", defaults["dbname"]), "user": pick("username", defaults["username"]),
        "password": password, "timeout": int(pick("timeout_seconds", str(DEFAULT_TIMEOUT_SECONDS))),
        "sslmode": pick("sslmode"),
    }


def superset_settings(env, pick):
    """Return Superset settings for PostgreSQL on env.

    endpoint and database_id come from the ini; when the ini has no endpoint, SUPERSET_ENDPOINT and
    SUPERSET_AURORA_DB_ID are used together, and only if the endpoint host names this environment.
    The login is EVEQA_USER / EVEQA_PASSWORD only; [common] username is the Redshift login and is not used.
    Raises SystemExit when a value is missing or the env var endpoint is for another environment.
    """
    endpoint, database_id = pick("endpoint"), pick("database_id")
    if not endpoint:
        endpoint = os.getenv(SUPERSET_ENDPOINT_ENV, "").strip()
        if not endpoint:
            raise SystemExit(f"No Superset endpoint for {env}: set endpoint in [postgres.{env}] of {INI_PATH} "
                             f"or {SUPERSET_ENDPOINT_ENV}")
        if f".{env}." not in f".{endpoint.lower()}.":
            raise SystemExit(f"{SUPERSET_ENDPOINT_ENV} is not a {env} endpoint; set endpoint in [postgres.{env}]")
        database_id = database_id or os.getenv(SUPERSET_DATABASE_ID_ENV, "").strip()
    if not database_id.isdigit():
        raise SystemExit(f"No numeric Superset database_id for {env}: set it in [postgres.{env}] of {INI_PATH}")
    user, password = os.getenv(SUPERSET_USER_ENV, ""), os.getenv(SUPERSET_PASSWORD_ENV, "")
    if not user or not password:
        raise SystemExit(f"Set {SUPERSET_USER_ENV} and {SUPERSET_PASSWORD_ENV} for the Superset login")
    if not endpoint.startswith(("http://", "https://")):
        endpoint = f"https://{endpoint}"
    ca_bundle = next((os.environ[name] for name in CA_BUNDLE_ENVS if os.getenv(name)), "")
    return {
        "engine": "postgres", "endpoint": endpoint.rstrip("/"), "database_id": int(database_id),
        "user": user, "password": password, "max_rows": int(pick("max_rows", str(DEFAULT_MAX_ROWS))),
        "timeout": int(pick("timeout_seconds", str(DEFAULT_TIMEOUT_SECONDS))),
        "connect_timeout": int(pick("connect_timeout_seconds", str(DEFAULT_CONNECT_TIMEOUT_SECONDS))),
        "verify": ca_bundle if ca_bundle and os.path.exists(ca_bundle) else True,
    }


def confirm_production(env):
    """EVP is production: require ENABLE_EVP=true or a typed confirmation."""
    if env != "evp" or os.getenv("ENABLE_EVP", "").lower() == "true":
        return
    if input("EVP is production (read-only query). Type EVP to continue: ").strip() != "EVP":
        raise SystemExit("EVP run cancelled")


def connect_redshift(settings):
    """Open a Redshift connection with redshift_connector."""
    kwargs = {
        "host": settings["host"], "port": settings["port"], "database": settings["dbname"],
        "user": settings["user"], "password": settings["password"], "timeout": settings["timeout"],
    }
    if settings["sslmode"]:
        kwargs["sslmode"] = settings["sslmode"]
    return redshift_connector.connect(**kwargs)


def superset_error(step, response):
    """Return a SupersetError for a failed HTTP response, using Superset's error messages when present."""
    try:
        body = response.json()
        detail = "; ".join(item.get("message", "") for item in body.get("errors", [])) or body.get("message", "")
    except ValueError:
        detail = response.text
    return SupersetError(f"{step} HTTP {response.status_code}: {str(detail)[:500]}")


def superset_query(settings, sql):
    """Run sql through the Superset SQL Lab API and return (column names, rows).

    Same calls as test_tools SupersetClient: POST /api/v1/security/login (provider ldap), GET
    /api/v1/security/csrf_token/ with the JWT, then POST /api/v1/sqllab/execute/ (synchronous) with the JWT,
    the CSRF header and the session cookie. No token is cached. Superset appends LIMIT queryLimit+1, so
    queryLimit is max_rows. Raises SupersetError when the result was cut by queryLimit or by the server's
    display limit, so no row is lost silently.
    """
    base, timeout = settings["endpoint"], (settings["connect_timeout"], settings["timeout"])
    tokens = []
    try:
        with requests.Session() as session:
            session.verify = settings["verify"]
            response = session.post(f"{base}/api/v1/security/login", timeout=timeout, json={
                "username": settings["user"], "password": settings["password"], "provider": "ldap", "refresh": True})
            if response.status_code != 200:
                raise superset_error("Superset login", response)
            tokens.append(response.json()["access_token"])
            headers = {"Authorization": f"Bearer {tokens[0]}"}
            response = session.get(f"{base}/api/v1/security/csrf_token/", headers=headers, timeout=timeout)
            if response.status_code != 200:
                raise superset_error("Superset CSRF token", response)
            tokens.append(response.json()["result"])
            headers.update({"x-csrftoken": tokens[1], "Referer": base, "Accept": "application/json"})
            response = session.post(f"{base}/api/v1/sqllab/execute/", headers=headers, timeout=timeout, json={
                "client_id": uuid.uuid4().hex[:11], "database_id": settings["database_id"], "json": True,
                "runAsync": False, "schema": None, "sql": sql, "sql_editor_id": "local-superset",
                "tab": "local-superset", "tmp_table_name": "", "select_as_cta": False, "ctas_method": "TABLE",
                "queryLimit": settings["max_rows"], "expand_data": True})
            if response.status_code != 200:
                raise superset_error("Superset execute", response)
            result = response.json()
    except SupersetError as error:
        raise SupersetError(mask_secret(str(error), *tokens)) from None
    except Exception as error:  # pylint: disable=broad-except
        raise SupersetError(f"{type(error).__name__}: {mask_secret(str(error), *tokens)}") from None
    if result.get("status") != "success":
        raise SupersetError(f"Superset execute status '{result.get('status')}'")
    data, query = result.get("data") or [], result.get("query") or {}
    if query.get("limitingFactor") in TRUNCATING_FACTORS or len(data) != query.get("rows", len(data)):
        raise SupersetError(f"Result has more rows than Superset returns ({len(data)} received, max_rows "
                            f"{settings['max_rows']}); add a LIMIT or narrow the query. Nothing was saved.")
    columns = [column["name"] for column in result.get("columns") or []]
    return columns, [tuple(row.get(name) for name in columns) for row in data]


def run_query(settings, sql):
    """Run the validated read-only query and return (column names, rows).

    PostgreSQL goes through Superset; Redshift connects directly and rolls back before closing.
    """
    if settings.get("engine", DEFAULT_ENGINE) == "postgres":
        return superset_query(settings, sql)
    connection = connect_redshift(settings)
    try:
        cursor = connection.cursor()
        cursor.execute(sql)
        columns = [description[0].decode() if isinstance(description[0], bytes) else description[0]
                   for description in cursor.description or []]
        rows = cursor.fetchall() if cursor.description else []
        return columns, rows
    finally:
        try:
            connection.rollback()
        finally:
            connection.close()


def write_csv(label, sql, columns, rows):
    """Write the query, headers and rows to outcome/<label>_<UTC timestamp>.csv; return the path."""
    os.makedirs(OUTCOME_DIR, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    path = os.path.join(OUTCOME_DIR, f"{label}_{stamp}.csv")
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["query", sql])
        writer.writerow(columns)
        writer.writerows(rows)
    return path


def choose_env(from_file, from_arg):
    """Pick the environment: command line, then first-line directive, else prompt."""
    for candidate in (from_arg, from_file):
        if candidate:
            if candidate.lower() not in ENVIRONMENTS:
                raise SystemExit(f"Environment must be one of: {', '.join(ENVIRONMENTS)} (got '{candidate}')")
            return candidate.lower()
    while True:
        answer = input(f"Environment ({'/'.join(ENVIRONMENTS)}): ").strip().lower()
        if answer in ENVIRONMENTS:
            return answer
        print("Please enter evn, evt or evp.")


def choose_engine(from_file):
    """Return the engine from the '--engine:' directive, else redshift; SystemExit on an unknown value."""
    if not from_file:
        return DEFAULT_ENGINE
    if from_file.lower() not in ENGINES:
        raise SystemExit(f"Engine must be one of: {', '.join(ENGINES)} (got '{from_file}')")
    return from_file.lower()


def mask_secret(message, *secrets):
    """Return message with every non-empty secret replaced by ***."""
    for secret in secrets:
        if secret:
            message = message.replace(secret, "***")
    return message


def main():
    """Read user-query.sql, validate it, run it on the chosen environment and engine and save the CSV."""
    if not os.path.isfile(QUERY_PATH):
        print(f"Missing {QUERY_PATH}")
        return 1
    with open(QUERY_PATH, encoding="utf-8") as handle:
        sql_text = handle.read()
    directives = read_directives(sql_text)
    env = choose_env(directives.get("env"), sys.argv[1] if len(sys.argv) > 1 else "")
    engine = choose_engine(directives.get("engine"))
    label = env if engine == DEFAULT_ENGINE else f"{env}-{engine}"
    try:
        sql = validate_query(sql_text, engine)
    except QueryRejected as error:
        print(f"Query rejected, nothing was run: {error}")
        return 1
    confirm_production(env)
    settings = load_settings(env, engine)
    if engine == "postgres":
        print(f"[{label}] Superset {settings['endpoint']} database_id {settings['database_id']} "
              f"as {SUPERSET_USER_ENV}, max_rows {settings['max_rows']}")
    else:
        print(f"[{label}] connecting {settings['user']}@{settings['host']}:{settings['port']}/{settings['dbname']}")
    try:
        columns, rows = run_query(settings, sql)
    except Exception as error:  # pylint: disable=broad-except
        message = mask_secret(str(error), settings["password"], settings["user"] if engine == "postgres" else "")
        print(f"[{label}] FAILED ({type(error).__name__}): {message[:500]}")
        return 1
    path = write_csv(label, sql, columns, rows)
    print(f"[{label}] {len(rows)} row(s)" + (" (empty result)" if not rows else "") + f" -> {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
