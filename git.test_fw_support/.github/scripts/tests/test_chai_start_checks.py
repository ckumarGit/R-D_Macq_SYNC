import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock


SCRIPT_PATH = Path(__file__).parents[1] / "chai-start-checks.py"
SPEC = importlib.util.spec_from_file_location("chai_start_checks", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

EVN_ORIGIN = MODULE.ARGO_SERVERS["evn"]
REDSHIFT_ROW = ("main", "ckuma2", "09bc8343-66bf-4986-9a69-74504c50c2b8", 4147, 131799)
POSTGRES_ROW = ("postgres", "postgres", "PostgreSQL 17.9 on aarch64-unknown-linux-gnu", 6938, 74075)
COLUMNS = {
    "redshift": ["db", "login", "namespace", "schemas", "tables_and_views"],
    "postgres": ["db", "login", "version", "schemas", "tables_and_views"],
}


class _NotFound(Exception):
    pass


def fake_superset(rows=None, settings_error=None, run_error=None):
    """A stand-in for local-superset.py with the three functions the check uses."""
    rows = rows or {"redshift": [REDSHIFT_ROW], "postgres": [POSTGRES_ROW]}
    calls = []
    module = types.SimpleNamespace(calls=calls, getpass=None)

    def validate_query(sql, engine):
        calls.append(("validate_query", engine))
        return sql

    def load_settings(env, engine):
        calls.append(("load_settings", env, engine))
        if settings_error:
            raise settings_error
        if engine == "redshift":
            return {"engine": "redshift", "password": "pw-secret", "user": "ckuma2", "timeout": 300}
        return {"engine": "postgres", "password": "eveqa-secret", "user": "eveqa-user", "timeout": 300, "connect_timeout": 30}

    def run_query(settings, sql):
        calls.append(("run_query", settings["engine"], settings["timeout"], sql))
        if run_error:
            raise run_error
        return COLUMNS[settings["engine"]], rows[settings["engine"]]

    module.validate_query, module.load_settings, module.run_query = validate_query, load_settings, run_query
    return module


def fake_argo(tokens=(("~/.argo/env.sh", "Bearer good"),), accepted=("Bearer good",), renewed=None, status=None, delay=0):
    """A stand-in for download_artifacts.py; records every call and never touches the network."""
    calls = []
    module = types.SimpleNamespace(
        calls=calls, TIMEOUT_SECONDS=120, ATTEMPTS=3,
        VALIDATION_PATH="/api/v1/archived-workflows?listOptions.limit=1", NotFoundError=_NotFound,
    )

    def environment_of(host):
        for name in ("evn", "evt", "evp"):
            if f".{name}." in host:
                return name
        raise ValueError(f"no environment in {host}")

    def candidate_tokens(environment):
        calls.append(("candidate_tokens", environment))
        return list(tokens)

    def token_works(origin, token):
        calls.append(("token_works", origin, token, module.TIMEOUT_SECONDS, module.ATTEMPTS))
        return token in accepted

    def regenerate_token(environment, origin):
        calls.append(("regenerate_token", os.environ.get("PATH"), os.environ.get("PYTHONPATH")))
        if renewed is None:
            raise RuntimeError("auto.py failed")
        return renewed

    def read_text(url, token):
        calls.append(("read_text", url, module.TIMEOUT_SECONDS))
        return "{}"

    def load_workflow(info, token, report):
        calls.append(("load_workflow", info["origin"], info["namespace"], info["workflow"]))
        time.sleep(delay)
        if status is None:
            raise RuntimeError("Workflow x is neither live nor archived on host")
        return dict(info, kind=status[1]), {"status": {"phase": status[0]}}

    module.environment_of = environment_of
    module.candidate_tokens, module.token_works, module.regenerate_token = candidate_tokens, token_works, regenerate_token
    module.read_text, module.load_workflow = read_text, load_workflow
    return module


class CheckRunBase(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ)
        patcher.start()
        self.addCleanup(patcher.stop)
        for name in MODULE.SECRET_ENV_NAMES:
            os.environ.pop(name, None)

    def run_checks(self, superset=None, argo=None, **arguments):
        superset = superset or fake_superset()
        argo = argo or fake_argo()
        modules = {"download_artifacts": argo, "local_superset": superset}
        lines = []
        with mock.patch.object(MODULE, "load_locked_module", side_effect=lambda name, _path: modules[name]):
            ok = MODULE.run_checks(emit=lines.append, **arguments)
        return ok, lines, superset, argo


class DatabaseCheckTests(CheckRunBase):
    def test_all_ok_on_evn_by_default(self):
        ok, lines, superset, argo = self.run_checks()
        self.assertTrue(ok, lines)
        self.assertEqual(len(lines), 3)
        self.assertTrue(lines[0].startswith("Argo evn: OK token accepted (~/.argo/env.sh); archived list "))
        self.assertIn("live list (auth)", lines[0])
        self.assertTrue(lines[1].startswith("Redshift evn: OK db main, login ckuma2, namespace 09bc8343-"))
        self.assertIn("4147 schemas, 131799 tables and views", lines[1])
        self.assertTrue(lines[1].endswith("(= baseline)"))
        self.assertTrue(lines[2].startswith("Postgres evn: OK db postgres, login postgres, PostgreSQL 17.9"))

    def test_calls_validate_then_load_then_run_with_exact_sql(self):
        _, _, superset, _ = self.run_checks()
        redshift_calls = [call for call in superset.calls if "redshift" in call]
        self.assertEqual([call[0] for call in redshift_calls], ["validate_query", "load_settings", "run_query"])
        self.assertEqual(redshift_calls[1], ("load_settings", "evn", "redshift"))
        self.assertEqual(redshift_calls[2][3], MODULE.REDSHIFT_SQL)
        postgres_run = [call for call in superset.calls if call[0] == "run_query" and call[1] == "postgres"][0]
        self.assertEqual(postgres_run[3], MODULE.POSTGRES_SQL)
        self.assertIn("version() AS version", MODULE.POSTGRES_SQL)
        self.assertNotIn("current_namespace", MODULE.POSTGRES_SQL)

    def test_database_timeouts_are_capped(self):
        _, _, superset, _ = self.run_checks()
        timeouts = [call[2] for call in superset.calls if call[0] == "run_query"]
        self.assertEqual(timeouts, [30, 30])

    def test_redshift_namespace_mismatch_is_not_available(self):
        rows = {"redshift": [REDSHIFT_ROW[:2] + ("other-namespace",) + REDSHIFT_ROW[3:]], "postgres": [POSTGRES_ROW]}
        ok, lines, _, _ = self.run_checks(superset=fake_superset(rows=rows))
        self.assertFalse(ok)
        self.assertIn("Redshift evn: not available: differs from baseline: namespace other-namespace", lines[1])

    def test_failure_is_masked_and_one_line(self):
        error = RuntimeError("login failed for eveqa-user with eveqa-secret\nsecond line")
        ok, lines, _, _ = self.run_checks(superset=fake_superset(run_error=error))
        self.assertFalse(ok)
        self.assertEqual(lines[2], "Postgres evn: not available: RuntimeError: login failed for *** with ***")
        self.assertTrue(all("\n" not in line for line in lines))

    def test_environment_secrets_are_masked(self):
        with mock.patch.dict(os.environ, {"REDSHIFT_PASSWORD": "rs-pass-123"}):
            error = RuntimeError("bad password rs-pass-123")
            _, lines, _, _ = self.run_checks(superset=fake_superset(run_error=error))
        self.assertNotIn("rs-pass-123", "\n".join(lines))

    def test_eveqa_user_masked_in_failures_but_ok_login_kept(self):
        os.environ["EVEQA_USER"] = "ckuma2"
        ok, lines, _, _ = self.run_checks()
        self.assertTrue(ok)
        self.assertIn("login ckuma2", lines[1])
        _, lines, _, _ = self.run_checks(superset=fake_superset(run_error=RuntimeError("user ckuma2 refused")))
        self.assertEqual(lines[1], "Redshift evn: not available: RuntimeError: user *** refused")

    def test_missing_password_never_prompts(self):
        superset = fake_superset()
        with mock.patch("builtins.input", side_effect=AssertionError("prompted")):
            ok, lines, _, _ = self.run_checks(superset=superset)
        self.assertTrue(ok)
        superset.load_settings = lambda env, engine: superset.getpass.getpass("x")
        _, line = MODULE.check_database(superset, "redshift", "evn")
        self.assertTrue(line.startswith("Redshift evn: not available: REDSHIFT_PASSWORD not set"), line)
        self.assertIn(".env", line)

    def test_system_exit_from_settings_is_reported(self):
        superset = fake_superset(settings_error=SystemExit("Set EVEQA_USER and EVEQA_PASSWORD for the Superset login"))
        ok, lines, _, _ = self.run_checks(superset=superset)
        self.assertFalse(ok)
        self.assertEqual(lines[2], "Postgres evn: not available: Set EVEQA_USER and EVEQA_PASSWORD for the Superset login")

    def test_unloadable_local_superset(self):
        argo = fake_argo()

        def loader(name, _path):
            if name == "local_superset":
                raise MODULE.CheckError("cannot load local-superset.py: ModuleNotFoundError: redshift_connector")
            return argo

        lines = []
        with mock.patch.object(MODULE, "load_locked_module", side_effect=loader):
            ok = MODULE.run_checks(emit=lines.append)
        self.assertFalse(ok)
        self.assertEqual(lines[1], "Redshift evn: not available: cannot load local-superset.py: ModuleNotFoundError: redshift_connector")
        self.assertTrue(lines[2].startswith("Postgres evn: not available: "))

    def test_evt_uses_evt_settings_and_baseline(self):
        rows = {
            "redshift": [("main", "ckuma2", "d18e2d09-7ad1-4c6a-9ab9-11c4d2b59c73", 2217, 48507)],
            "postgres": [("postgres", "ro_postgres", "PostgreSQL 17.9", 6909, 464)],
        }
        ok, lines, superset, _ = self.run_checks(superset=fake_superset(rows=rows), environment="evt")
        self.assertIn(("load_settings", "evt", "redshift"), superset.calls)
        self.assertTrue(lines[0].startswith("Argo evt: OK"))
        self.assertTrue(lines[1].startswith("Redshift evt: OK"))
        self.assertTrue(lines[2].startswith("Postgres evt: OK"))
        self.assertTrue(ok)

    def test_evp_is_refused(self):
        with self.assertRaises(MODULE.CheckError):
            MODULE.run_checks(environment="evp", emit=lambda _line: None)
        code, _, stderr = _run_main("--env", "evp")
        self.assertEqual(code, 2)
        self.assertEqual(len(stderr.strip().splitlines()), 1)


class ArgoCheckTests(CheckRunBase):
    def test_list_calls_only_without_workflow_and_get_only(self):
        _, _, _, argo = self.run_checks()
        urls = [call[1] for call in argo.calls if call[0] == "read_text"]
        self.assertEqual(
            urls,
            [EVN_ORIGIN + "/api/v1/archived-workflows?listOptions.limit=1", EVN_ORIGIN + "/api/v1/workflows/auth?listOptions.limit=1"],
        )
        self.assertFalse(any(call[0] == "load_workflow" for call in argo.calls))

    def test_list_limits_are_lowered_and_restored(self):
        _, _, _, argo = self.run_checks()
        self.assertTrue(all(call[2] == 30 for call in argo.calls if call[0] == "read_text"))
        token_call = [call for call in argo.calls if call[0] == "token_works"][0]
        self.assertEqual(token_call[3:], (30, 1))
        self.assertEqual((argo.TIMEOUT_SECONDS, argo.ATTEMPTS), (120, 3))

    def test_first_accepted_stored_token_is_used_and_nothing_saved(self):
        argo = fake_argo(tokens=(("environment variable ARGO_TOKEN_EVN", "Bearer old"), ("~/.argo/env.sh", "Bearer good")))
        ok, lines, _, argo = self.run_checks(argo=argo)
        self.assertTrue(ok)
        self.assertIn("token accepted (~/.argo/env.sh)", lines[0])
        self.assertFalse(hasattr(argo, "save_token"))
        self.assertFalse(any(call[0] == "regenerate_token" for call in argo.calls))

    def test_renewal_needed_with_no_renew(self):
        argo = fake_argo(accepted=())
        ok, lines, _, argo = self.run_checks(argo=argo, allow_renew=False)
        self.assertFalse(ok)
        self.assertEqual(lines[0], "Argo evn: not available: renewal needed (no stored evn token accepted; tried 1)")
        self.assertFalse(any(call[0] == "regenerate_token" for call in argo.calls))

    def test_renewal_uses_test_tools_paths_for_that_call_only(self):
        argo = fake_argo(accepted=("Bearer renewed-token-0123456789",), renewed="Bearer renewed-token-0123456789")
        old_path = "/projects/cgmalpha.test_tools/scripts:/usr/bin:/projects/cgmalpha.test_tools/testset_lib"
        old_pythonpath = "/projects/cgmalpha.test_tools:/projects/cgmalpha.test_tools/scripts"
        with mock.patch.dict(os.environ, {"PATH": old_path, "PYTHONPATH": old_pythonpath}):
            ok, lines, _, argo = self.run_checks(argo=argo)
            self.assertEqual((os.environ["PATH"], os.environ["PYTHONPATH"]), (old_path, old_pythonpath))
        self.assertTrue(ok, lines)
        self.assertIn("renewed by regenerate_token (not saved)", lines[0])
        _, path, pythonpath = [call for call in argo.calls if call[0] == "regenerate_token"][0]
        self.assertEqual(path, "/workspace/cgmalpha.test_tools/scripts:/usr/bin:/workspace/cgmalpha.test_tools/testset_lib")
        self.assertEqual(pythonpath, "/workspace/cgmalpha.test_tools:/workspace/cgmalpha.test_tools/scripts")
        self.assertNotIn("/projects/", path + pythonpath)

    def test_renewal_failure_is_reported(self):
        ok, lines, _, _ = self.run_checks(argo=fake_argo(accepted=(), renewed=None))
        self.assertFalse(ok)
        self.assertEqual(lines[0], "Argo evn: not available: RuntimeError: auto.py failed")

    def test_token_is_masked(self):
        argo = fake_argo(tokens=(("x", "Bearer tok-12345"),), accepted=("Bearer tok-12345",))
        argo.read_text = mock.Mock(side_effect=RuntimeError("401 for token tok-12345"))
        ok, lines, _, _ = self.run_checks(argo=argo)
        self.assertFalse(ok)
        self.assertNotIn("tok-12345", lines[0])
        self.assertIn("***", lines[0])

    def test_server_environment_must_match(self):
        ok, lines, _, _ = self.run_checks(argo_server="https://argowf.evt.example.invalid")
        self.assertFalse(ok)
        self.assertIn("is evt, not evn", lines[0])
        ok, lines, _, _ = self.run_checks(argo_server="http://argowf.evn.example.invalid")
        self.assertIn("must be an https URL", lines[0])

    def test_named_workflow_reports_status(self):
        argo = fake_argo(status=("Succeeded", "archived-workflows"))
        ok, lines, _, argo = self.run_checks(argo=argo, workflow="testset-robot-runner-main-v2-20260526101734hqswb")
        self.assertTrue(ok, lines)
        self.assertEqual(len(lines), 4)
        self.assertTrue(lines[3].startswith("Argo workflow testset-robot-runner-main-v2-20260526101734hqswb: Succeeded (archived), "))
        self.assertIn(("load_workflow", EVN_ORIGIN, "auth", "testset-robot-runner-main-v2-20260526101734hqswb"), argo.calls)

    def test_named_workflow_not_found(self):
        ok, lines, _, _ = self.run_checks(argo=fake_argo(status=None), workflow="wf-1")
        self.assertFalse(ok)
        self.assertEqual(lines[3], "Argo workflow wf-1: not available: RuntimeError: Workflow x is neither live nor archived on host")

    def test_named_workflow_cap(self):
        argo = fake_argo(status=("Running", "workflows"), delay=1.0)
        with mock.patch.object(MODULE, "WORKFLOW_CAP_SECONDS", 0.05):
            ok, lines, _, _ = self.run_checks(argo=argo, workflow="wf-slow")
        self.assertFalse(ok)
        self.assertEqual(lines[3], "Argo workflow wf-slow: not available: timed out after 0.05 s")

    def test_invalid_workflow_name(self):
        ok, lines, _, argo = self.run_checks(workflow="../../x?y=1")
        self.assertFalse(ok)
        self.assertIn("not a valid workflow name", lines[1])
        self.assertFalse(any(call[0] == "load_workflow" for call in argo.calls))


class LockedModuleTests(unittest.TestCase):
    def test_real_locked_modules_load_without_bytecode_and_expose_the_used_api(self):
        cache_dirs = [MODULE.LOCAL_SUPERSET_PATH.parent / "__pycache__", MODULE.DOWNLOAD_ARTIFACTS_PATH.parent / "__pycache__"]
        before = {str(path): sorted(os.listdir(path)) if path.is_dir() else None for path in cache_dirs}
        saved_flag = sys.dont_write_bytecode
        try:
            superset = MODULE.load_locked_module("local_superset_probe", MODULE.LOCAL_SUPERSET_PATH)
            argo = MODULE.load_locked_module("download_artifacts_probe", MODULE.DOWNLOAD_ARTIFACTS_PATH)
        finally:
            sys.dont_write_bytecode = saved_flag
        after = {str(path): sorted(os.listdir(path)) if path.is_dir() else None for path in cache_dirs}
        self.assertEqual(after, before)
        for name in ("validate_query", "load_settings", "run_query", "getpass"):
            self.assertTrue(hasattr(superset, name), name)
        for name in ("candidate_tokens", "token_works", "regenerate_token", "read_text", "load_workflow",
                     "environment_of", "VALIDATION_PATH", "TIMEOUT_SECONDS", "ATTEMPTS"):
            self.assertTrue(hasattr(argo, name), name)
        self.assertEqual(argo.VALIDATION_PATH, "/api/v1/archived-workflows?listOptions.limit=1")
        self.assertEqual(argo.environment_of(MODULE.ARGO_SERVERS["evn"]), "evn")
        self.assertEqual(superset.validate_query(MODULE.REDSHIFT_SQL, "redshift"), MODULE.REDSHIFT_SQL)
        self.assertEqual(superset.validate_query(MODULE.POSTGRES_SQL, "postgres"), MODULE.POSTGRES_SQL)
        with self.assertRaises(superset.QueryRejected):
            superset.validate_query("DROP TABLE t", "redshift")

    def test_missing_module_file(self):
        with self.assertRaises(MODULE.CheckError):
            MODULE.load_locked_module("missing", Path(__file__).parent / "no-such-file.py")


class HelperTests(unittest.TestCase):
    def test_rewrite_paths_puts_required_first_and_dedupes(self):
        value = "/projects/cgmalpha.test_tools/scripts:/bin:/projects/cgmalpha.test_tools/scripts:/projects/cgmalpha.test_toolsX"
        self.assertEqual(
            MODULE._rewrite_test_tools_paths(value, "/workspace/cgmalpha.test_tools/scripts"),
            "/workspace/cgmalpha.test_tools/scripts:/bin:/projects/cgmalpha.test_toolsX",
        )
        self.assertEqual(MODULE._rewrite_test_tools_paths("", "/workspace/cgmalpha.test_tools"), "/workspace/cgmalpha.test_tools")

    def test_mask_handles_bearer_prefix(self):
        self.assertEqual(MODULE._mask("a abc b Bearer abc", ["Bearer abc"]), "a *** b ***")


def _run_main(*argv):
    stdout, stderr = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        try:
            code = MODULE.main(list(argv))
        except SystemExit as exit_error:
            code = exit_error.code
    return code, stdout.getvalue(), stderr.getvalue()


class CommandLineTests(unittest.TestCase):
    def test_main_exit_codes(self):
        with mock.patch.object(MODULE, "run_checks", return_value=True) as run:
            self.assertEqual(_run_main()[0], 0)
        run.assert_called_once()
        self.assertEqual(run.call_args.args[:4], ("evn", None, None, True))
        with mock.patch.object(MODULE, "run_checks", return_value=False):
            self.assertEqual(_run_main("--no-renew")[0], 1)



class IsolatedInterpreterTests(unittest.TestCase):
    """Critic finding 6: under python3 -I -B the secret env vars still arrive; PYTHONPATH is ignored."""

    def run_isolated(self, arguments, extra_env):
        with tempfile.TemporaryDirectory() as shadow:
            (Path(shadow) / "argparse.py").write_text("raise ImportError('shadowed by PYTHONPATH')\n", encoding="utf-8")
            environment = dict(os.environ, PYTHONPATH=shadow, **extra_env)
            process = subprocess.Popen(
                [sys.executable, "-I", "-B"] + arguments,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=environment,
            )
            stdout, stderr = process.communicate(timeout=60)
        return process.returncode, stdout.decode(), stderr.decode()

    def test_secret_env_vars_reach_the_script_under_isolation(self):
        values = {"REDSHIFT_PASSWORD": "rs-test-value", "EVEQA_USER": "user-test-value", "EVEQA_PASSWORD": "pw-test-value"}
        probe = (
            "import importlib.util, sys\n"
            f"spec = importlib.util.spec_from_file_location('chai_start_checks', {str(SCRIPT_PATH)!r})\n"
            "module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)\n"
            "names = ('REDSHIFT_PASSWORD', 'EVEQA_USER', 'EVEQA_PASSWORD')\n"
            "print(sys.flags.isolated, sys.dont_write_bytecode, [module.os.environ.get(n) for n in names])\n"
        )
        code, stdout, stderr = self.run_isolated(["-c", probe], values)
        self.assertEqual(code, 0, stderr)
        self.assertEqual(stdout.strip(), "1 True ['rs-test-value', 'user-test-value', 'pw-test-value']")

    def test_script_help_runs_isolated_despite_shadowing_pythonpath(self):
        code, stdout, stderr = self.run_isolated([str(SCRIPT_PATH), "--help"], {})
        self.assertEqual(code, 0, stderr)
        self.assertIn("--no-renew", stdout)

if __name__ == "__main__":
    unittest.main()
