#!/usr/bin/env python3
"""Chai start checks: Redshift, Postgres and Argo on evn (one line per check).

A Claude step after the SessionStart report. evn is the default environment
when the user names none (--env overrides); the Argo namespace is always auth
(no option). EVP is never checked. Each check prints "<check>: OK ..." or
"<check>: not available: <reason>" with secrets masked.

    Redshift  local-superset.py (locked, loaded with importlib):
              validate_query(sql, engine), load_settings(env, engine),
              run_query(settings, sql). The password comes from
              REDSHIFT_PASSWORD, set by sourcing local-superset/.env in the
              calling shell; there is never a prompt. Passes when the
              namespace equals the baseline; counts are reported only.
    Postgres  the same calls with engine postgres (Superset REST API, needs
              EVEQA_USER / EVEQA_PASSWORD and REQUESTS_CA_BUNDLE).
    Argo      download_artifacts.py (locked, GET only): a stored token from
              candidate_tokens() accepted by token_works(); without a
              workflow name only the archived and live (namespace auth) list
              calls with limit 1. With --workflow NAME: live status, else the
              archived record, in a worker thread capped at 120 s while the
              database checks run. No token is saved. When no stored token
              works, regenerate_token() runs with PATH and PYTHONPATH pointed
              at /workspace/cgmalpha.test_tools for that call only (skipped
              with --no-renew).

Nothing is written: no CSV, no token file, no bytecode next to the locked
files (sys.dont_write_bytecode). Exit 0 when every check is OK, else 1.

Example (from the brief; .env is sourced in the same process):
    cd /workspace/git.test_fw_support/_NoSync/CK_Tools/local-superset && \\
      ( set -a; . ./.env; set +a; \\
        python3 -I -B /workspace/git.test_fw_support/.github/scripts/chai-start-checks.py )
"""

import argparse
import contextlib
import importlib.util
import os
import re
import sys
import threading
import time
import types
import urllib.parse
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
LOCAL_SUPERSET_PATH = REPO_ROOT / "_NoSync" / "CK_Tools" / "local-superset" / "local-superset.py"
DOWNLOAD_ARTIFACTS_PATH = REPO_ROOT / "_NoSync" / "CK_Tools" / "scripts" / "download_artifacts.py"
ENV_FILE_PATH = LOCAL_SUPERSET_PATH.parent / ".env"
TEST_TOOLS_ROOT = "/workspace/cgmalpha.test_tools"
OLD_TEST_TOOLS_ROOT = "/projects/cgmalpha.test_tools"
START_ENVIRONMENTS = ("evn", "evt")
DEFAULT_ENVIRONMENT = "evn"
ARGO_SERVERS = {
    "evn": "https://argowf.evn.dataeks.syd.quasar.non.s1.macquarie.com",
    "evt": "https://argowf.evt.dataeks.syd.quasar.s1.macquarie.com",  # verified 2026-12-09: live list in auth answered
}
ARGO_NAMESPACE = "auth"
ARGO_LIVE_LIST_PATH = f"/api/v1/workflows/{ARGO_NAMESPACE}?listOptions.limit=1"
REDSHIFT_SQL = (
    "SELECT current_database() AS db, current_user AS login, current_namespace AS namespace, "
    "(SELECT count(*) FROM pg_namespace) AS schemas, "
    "(SELECT count(*) FROM pg_class WHERE relkind IN ('r','v')) AS tables_and_views"
)
POSTGRES_SQL = (
    "SELECT current_database() AS db, current_user AS login, version() AS version, "
    "(SELECT count(*) FROM pg_namespace) AS schemas, "
    "(SELECT count(*) FROM pg_class WHERE relkind IN ('r','v')) AS tables_and_views"
)
BASELINES = {
    ("redshift", "evn"): {"db": "main", "login": "ckuma2", "namespace": "09bc8343-66bf-4986-9a69-74504c50c2b8"},
    ("redshift", "evt"): {"db": "main", "login": "ckuma2", "namespace": "d18e2d09-7ad1-4c6a-9ab9-11c4d2b59c73"},
    ("postgres", "evn"): {"db": "postgres", "login": "postgres"},
    ("postgres", "evt"): {"db": "postgres", "login": "ro_postgres"},
}
DB_TIMEOUT_SECONDS = 30
ARGO_LIST_TIMEOUT_SECONDS = 30
WORKFLOW_CAP_SECONDS = 120
WORKFLOW_NAME_PATTERN = re.compile(r"^[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?$")
PASSWORD_AND_TOKEN_ENV_NAMES = (
    "REDSHIFT_PASSWORD", "EVEQA_PASSWORD",
    "ARGO_TOKEN", "ARGO_TOKEN_EVN", "ARGO_TOKEN_EVT", "ARGO_TOKEN_EVP",
)
# OK lines carry the database login from the query result, so EVEQA_USER is masked in failure reasons only.
SECRET_ENV_NAMES = PASSWORD_AND_TOKEN_ENV_NAMES + ("EVEQA_USER",)


class CheckError(Exception):
    """Raised with a user-facing reason when a check cannot run."""


class _OneLineParser(argparse.ArgumentParser):
    def error(self, message):
        self.exit(2, f"error: {message}\n")


def _first_line(text):
    for line in str(text).splitlines():
        if line.strip():
            return line.strip()
    return ""


def _mask(text, secrets):
    for secret in sorted((value for value in secrets if value), key=len, reverse=True):
        text = text.replace(secret, "***")
        bare = secret[len("Bearer "):] if secret.startswith("Bearer ") else ""
        if bare:
            text = text.replace(bare, "***")
    return text


def _no_prompt(*_args, **_kwargs):
    raise CheckError(
        "REDSHIFT_PASSWORD not set; source local-superset/.env in the same process "
        f"(.env {'exists' if ENV_FILE_PATH.is_file() else 'missing'})"
    )


def _reason(error):
    if isinstance(error, SystemExit):
        return _first_line(error.code) or "exited"
    text = _first_line(error)
    name = type(error).__name__
    if isinstance(error, CheckError) or not text:
        return text or name
    return f"{name}: {text}"


def _rewrite_test_tools_paths(value, required_first):
    entries = []
    for entry in (value or "").split(os.pathsep):
        if not entry:
            continue
        if entry == OLD_TEST_TOOLS_ROOT or entry.startswith(OLD_TEST_TOOLS_ROOT + "/"):
            entry = TEST_TOOLS_ROOT + entry[len(OLD_TEST_TOOLS_ROOT):]
        if entry not in entries:
            entries.append(entry)
    if required_first in entries:
        entries.remove(required_first)
    return os.pathsep.join([required_first] + entries)


@contextlib.contextmanager
def _test_tools_environment():
    saved = {name: os.environ.get(name) for name in ("PATH", "PYTHONPATH")}
    os.environ["PATH"] = _rewrite_test_tools_paths(saved["PATH"], f"{TEST_TOOLS_ROOT}/scripts")
    os.environ["PYTHONPATH"] = _rewrite_test_tools_paths(saved["PYTHONPATH"], TEST_TOOLS_ROOT)
    try:
        yield
    finally:
        for name, value in saved.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


@contextlib.contextmanager
def _argo_limits(module, timeout_seconds, attempts):
    saved = (module.TIMEOUT_SECONDS, module.ATTEMPTS)
    module.TIMEOUT_SECONDS, module.ATTEMPTS = timeout_seconds, attempts
    try:
        yield
    finally:
        module.TIMEOUT_SECONDS, module.ATTEMPTS = saved


def load_locked_module(name, path):
    """Load a locked script by path without writing bytecode next to it.

    Raises:
        CheckError: the file is missing or fails to import.
    """
    sys.dont_write_bytecode = True
    if not Path(path).is_file():
        raise CheckError(f"{path} not found")
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as error:  # an import failure must become "not available", not a crash
        raise CheckError(f"cannot load {Path(path).name}: {_reason(error)}") from error
    return module


def environment_secrets(extra=(), names=SECRET_ENV_NAMES):
    """Return the secret values to mask: the named environment variables plus extra."""
    return [os.environ.get(name, "") for name in names] + list(extra)


def check_database(superset_module, engine, environment):
    """Run the start query for one engine and environment.

    Args:
        superset_module: the loaded local-superset.py module.
        engine: "redshift" or "postgres".
        environment: "evn" or "evt".

    Returns:
        (ok, line). Redshift is OK only when db, login and namespace equal
        the baseline; Postgres when db and login do. Counts are reported.
    """
    label = f"{'Redshift' if engine == 'redshift' else 'Postgres'} {environment}"
    sql = REDSHIFT_SQL if engine == "redshift" else POSTGRES_SQL
    started = time.monotonic()
    settings = {}
    try:
        superset_module.getpass = types.SimpleNamespace(getpass=_no_prompt)
        validated = superset_module.validate_query(sql, engine)
        settings = superset_module.load_settings(environment, engine)
        settings["timeout"] = min(int(settings.get("timeout", DB_TIMEOUT_SECONDS)), DB_TIMEOUT_SECONDS)
        if engine == "postgres":
            settings["connect_timeout"] = min(int(settings.get("connect_timeout", DB_TIMEOUT_SECONDS)), DB_TIMEOUT_SECONDS)
        columns, rows = superset_module.run_query(settings, validated)
        if len(rows) != 1:
            raise CheckError(f"expected 1 row, got {len(rows)}")
        result = dict(zip(columns, rows[0]))
    except (Exception, SystemExit) as error:  # every failure becomes one "not available" line
        secrets = environment_secrets([settings.get("password", ""), settings.get("user", "")])
        return False, f"{label}: not available: {_mask(_reason(error), secrets)}"
    seconds = time.monotonic() - started
    baseline = BASELINES.get((engine, environment), {})
    mismatches = [
        f"{key} {result.get(key)!s} (baseline {expected})"
        for key, expected in baseline.items()
        if str(result.get(key)) != expected
    ]
    third = f"namespace {result.get('namespace')}" if engine == "redshift" else f"{_first_line(result.get('version', ''))[:40]}"
    summary = (
        f"db {result.get('db')}, login {result.get('login')}, {third}, "
        f"{result.get('schemas')} schemas, {result.get('tables_and_views')} tables and views, {seconds:.1f} s"
    )
    if mismatches:
        return False, f"{label}: not available: differs from baseline: {'; '.join(mismatches)} ({summary})"
    suffix = " (= baseline)" if baseline else " (no baseline)"
    return True, f"{label}: OK {summary}{suffix}"


def argo_token(argo_module, environment, origin, allow_renew=True):
    """Return (token, source) for a stored token the server accepts.

    No token is saved. Without an accepted stored token, regenerate_token()
    runs with PATH and PYTHONPATH pointed at /workspace/cgmalpha.test_tools
    for that call only, unless allow_renew is False.

    Raises:
        CheckError: no token works (or renewal is needed but not allowed).
    """
    refused = []
    for source, token in argo_module.candidate_tokens(environment):
        if argo_module.token_works(origin, token):
            return token, source
        refused.append(source)
    if not allow_renew:
        raise CheckError(f"renewal needed (no stored {environment} token accepted; tried {len(refused)})")
    with _test_tools_environment():
        token = argo_module.regenerate_token(environment, origin)
    if not argo_module.token_works(origin, token):
        raise CheckError(f"a renewed {environment} token was refused by the server")
    return token, "renewed by regenerate_token (not saved)"


def check_argo_lists(argo_module, origin, token):
    """GET the archived and live (namespace auth) lists with limit 1; return the timing text."""
    timings = []
    for label, path in (("archived list", argo_module.VALIDATION_PATH), (f"live list ({ARGO_NAMESPACE})", ARGO_LIVE_LIST_PATH)):
        started = time.monotonic()
        argo_module.read_text(origin + path, token)
        timings.append(f"{label} {time.monotonic() - started:.1f} s")
    return ", ".join(timings)


def workflow_status(argo_module, origin, token, name):
    """Return the status text of a named workflow: live first, then the archive."""
    info = {"origin": origin, "namespace": ARGO_NAMESPACE, "kind": "workflows", "workflow": name, "node": None, "artifact": None}
    started = time.monotonic()
    info, record = argo_module.load_workflow(info, token, lambda _message: None)
    phase = (record.get("status") or {}).get("phase") or "unknown"
    where = "archived" if info["kind"] == "archived-workflows" else "live"
    return f"{phase} ({where}), {time.monotonic() - started:.1f} s"


class _WorkflowThread(threading.Thread):
    def __init__(self, argo_module, origin, token, name):
        super().__init__(daemon=True)
        self.arguments = (argo_module, origin, token, name)
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = workflow_status(*self.arguments)
        except Exception as error:  # reported by the main thread
            self.error = error


def run_checks(environment=DEFAULT_ENVIRONMENT, workflow=None, argo_server=None, allow_renew=True, emit=print):
    """Run all start checks and emit one line each; return True when all are OK.

    Args:
        environment: "evn" (default) or "evt"; EVP is refused.
        workflow: optional Argo workflow name (namespace auth).
        argo_server: optional https URL; default only for evn.
        allow_renew: allow regenerate_token() when no stored token works.
        emit: callable taking one output line.
    """
    if environment not in START_ENVIRONMENTS:
        raise CheckError(f"environment {environment!r} is not allowed at start (evn or evt; never evp)")
    all_ok = True
    token = ""

    def report(ok, line, extra_secrets=()):
        nonlocal all_ok
        all_ok = all_ok and ok
        names = PASSWORD_AND_TOKEN_ENV_NAMES if ok else SECRET_ENV_NAMES
        emit(_mask(line, environment_secrets(extra_secrets, names)))

    argo_label = f"Argo {environment}"
    argo_module = origin = None
    worker = None
    try:
        origin = (argo_server or ARGO_SERVERS.get(environment, "")).rstrip("/")
        if not origin:
            raise CheckError(f"no Argo server known for {environment}; pass --argo-server")
        split = urllib.parse.urlsplit(origin)
        if split.scheme != "https" or not split.hostname:
            raise CheckError("--argo-server must be an https URL")
        argo_module = load_locked_module("download_artifacts", DOWNLOAD_ARTIFACTS_PATH)
        server_environment = argo_module.environment_of(split.hostname)
        if server_environment != environment:
            raise CheckError(f"server {split.hostname} is {server_environment}, not {environment}")
        with _argo_limits(argo_module, ARGO_LIST_TIMEOUT_SECONDS, 1):
            token, source = argo_token(argo_module, environment, origin, allow_renew)
            timings = check_argo_lists(argo_module, origin, token)
        report(True, f"{argo_label}: OK token accepted ({source}); {timings}", [token])
    except Exception as error:  # every failure becomes one "not available" line
        report(False, f"{argo_label}: not available: {_reason(error)}", [token])
        argo_module = None

    if workflow:
        if not WORKFLOW_NAME_PATTERN.match(workflow):
            report(False, f"Argo workflow {workflow[:80]}: not available: not a valid workflow name")
        elif argo_module is None:
            report(False, f"Argo workflow {workflow}: not available: Argo check failed")
        else:
            worker = _WorkflowThread(argo_module, origin, token, workflow)
            worker.start()
            worker_started = time.monotonic()

    try:
        superset_module = load_locked_module("local_superset", LOCAL_SUPERSET_PATH)
    except CheckError as error:
        superset_module = None
        for engine_label in ("Redshift", "Postgres"):
            report(False, f"{engine_label} {environment}: not available: {_reason(error)}")
    if superset_module is not None:
        for engine in ("redshift", "postgres"):
            report(*check_database(superset_module, engine, environment))

    if worker is not None:
        worker.join(max(0.0, WORKFLOW_CAP_SECONDS - (time.monotonic() - worker_started)))
        if worker.is_alive():
            report(False, f"Argo workflow {workflow}: not available: timed out after {WORKFLOW_CAP_SECONDS} s", [token])
        elif worker.error is not None:
            report(False, f"Argo workflow {workflow}: not available: {_reason(worker.error)}", [token])
        else:
            report(True, f"Argo workflow {workflow}: {worker.result}", [token])
    return all_ok


def _parse_args(argv):
    parser = _OneLineParser(description="Chai start checks (see module docstring).")
    parser.add_argument("--env", choices=START_ENVIRONMENTS, default=DEFAULT_ENVIRONMENT,
                        help="environment; default evn, used when the user names none")
    parser.add_argument("--workflow", help="Argo workflow name in namespace auth (the default; no option to change it) (status, 120 s cap)")
    parser.add_argument("--argo-server", help="https Argo server override (evn and evt have built-in defaults)")
    parser.add_argument("--no-renew", action="store_true", help="never run regenerate_token; report 'renewal needed'")
    return parser.parse_args(argv)


def main(argv=None):
    """Run the command line; return the exit code."""
    arguments = _parse_args(argv)

    def emit(line):
        print(line, flush=True)

    try:
        ok = run_checks(arguments.env, arguments.workflow, arguments.argo_server, not arguments.no_renew, emit)
    except CheckError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
