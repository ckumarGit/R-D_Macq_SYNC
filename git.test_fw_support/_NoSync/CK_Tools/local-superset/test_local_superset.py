import contextlib
import importlib.util
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT_PATH = Path(__file__).parent / "local-superset.py"
SPEC = importlib.util.spec_from_file_location("local_superset", SCRIPT_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)

FAKE_SECRET = "Fake-Secret-123!"
FAKE_USER = "Fake-Eveqa-User"
FAKE_JWT = "Fake-Jwt-Token-456"
FAKE_CSRF = "Fake-Csrf-Token-789"
SUPERSET_ENV = {"EVEQA_USER": FAKE_USER, "EVEQA_PASSWORD": FAKE_SECRET}
INI_TEXT = (
    "[common]\nusername = tester\npassword_env = T_PW\ntimeout_seconds = 99\n\n"
    "[redshift]\nport = 5439\ndbname = main\n\n"
    "[redshift.evn]\nhost = rs.evn\n\n"
    "[redshift.evt]\nhost = rs.evt\nusername = rs_evt_user\n\n"
    "[postgres]\nmax_rows = 50\n\n"
    "[postgres.evn]\nendpoint = https://superset.evn.example\ndatabase_id = 200\n\n"
    "[postgres.evt]\nendpoint = superset.evt.example/\ndatabase_id = 34\nmax_rows = 7\n"
)


class GuardBothEnginesTest(unittest.TestCase):
    REJECTED = (
        "DROP VIEW v",
        "CREATE OR REPLACE VIEW v AS SELECT 1",
        "SELECT 1; DROP TABLE t",
        "INSERT INTO t VALUES (1)",
        "SELECT * INTO new_t FROM t",
        "WITH x AS (DELETE FROM t RETURNING *) SELECT * FROM x",
        "COPY t TO '/tmp/x'",
        "SET search_path = x",
        "SELECT pg_terminate_backend(1)",
        "SELECT pg_cancel_backend(1)",
        "",
        "-- only a comment",
        "SELECT 'unterminated",
        "SHOW search_path",
        "SHOW TABLES",
        "WITH a AS (SELECT 1) VALUES (1)",
        "WITH a AS (SELECT 1) TABLE a",
        "WITH a AS (SELECT 1) INSERT INTO t SELECT * FROM a",
        "WITH a AS (SELECT 1)",
        "CREATE TABLE t AS SELECT 1",
        "CREATE TEMP TABLE t (a int)",
        "ALTER TABLE t ADD COLUMN b int",
        "TRUNCATE t",
        "GRANT SELECT ON t TO u",
        "REVOKE SELECT ON t FROM u",
        "COMMENT ON TABLE t IS 'x'",
        "ANALYZE t",
        "VACUUM t",
        "UPDATE t SET a = 1",
        "DELETE FROM t",
        "EXPLAIN SELECT 1",
        "BEGIN",
        "VALUES (1)",
        "SELECT 1 FROM t FOR UPDATE",
    )
    ACCEPTED = (
        "SELECT 'drop table x'",
        "SELECT 1;",
        "WITH a AS (SELECT 1 AS n) SELECT n FROM a",
        "WITH a AS (SELECT 1 AS n), b (m) AS (SELECT n FROM a) SELECT m FROM b",
        "with recursive r(n) as (select 1 union all select n + 1 from r where n < 3) select n from r",
        "SELECT a FROM (SELECT 1 AS a) s UNION SELECT 2",
        'SELECT "drop" FROM t -- drop table t',
        "--env: evn\n--engine: postgres\nSELECT current_database()",
    )

    def test_rejects_on_both_engines(self):
        for engine in MODULE.ENGINES:
            for sql in self.REJECTED:
                with self.subTest(engine=engine, sql=sql), self.assertRaises(MODULE.QueryRejected):
                    MODULE.validate_query(sql, engine)

    def test_accepts_on_both_engines(self):
        for engine in MODULE.ENGINES:
            for sql in self.ACCEPTED:
                with self.subTest(engine=engine, sql=sql):
                    self.assertTrue(MODULE.validate_query(sql, engine))

    def test_default_engine_is_redshift(self):
        self.assertEqual(MODULE.validate_query("SELECT 1;"), "SELECT 1")

    def test_unknown_engine_rejected(self):
        with self.assertRaises(MODULE.QueryRejected):
            MODULE.validate_query("SELECT 1", "mysql")


class GuardPostgresTest(unittest.TestCase):
    POSTGRES_REJECTED = (
        "DO $$ BEGIN DELETE FROM t; END $$",
        "SELECT $$x$$",
        "SELECT $1",
        "SELECT nextval('s')",
        "SELECT setval('s', 1)",
        "SELECT set_config('x', 'y', false)",
        "SELECT pg_read_file('/etc/passwd')",
        "SELECT pg_read_binary_file('/x')",
        "SELECT lo_import('/x')",
        "SELECT lo_export(1, '/x')",
        "SELECT lo_unlink(1)",
        "SELECT dblink_exec('c', 'DELETE FROM t')",
        "SELECT * FROM dblink('c', 'SELECT 1') AS t(a int)",
        "SELECT pg_advisory_lock(1)",
        "SELECT pg_notify('c', 'x')",
        "SELECT pg_reload_conf()",
        "SELECT query_to_xml('DELETE FROM t', true, false, '')",
        "SELECT pg_create_restore_point('x')",
        "SELECT pg_drop_replication_slot('x')",
        "SELECT pg_stat_reset()",
        "SELECT pg_catalog.lo_import('/x')",
        "SELECT E'\\'', setval('s', 1), '\\''",
        "SELECT E'abc\\",
    )
    POSTGRES_ACCEPTED = (
        "SELECT E'it\\'s' AS a",
        "SELECT 'nextval(1)'",
        "SELECT currval_note FROM t",
        "SELECT version(), current_user, (SELECT count(*) FROM pg_namespace)",
        "SELECT count(*) FROM pg_class WHERE relkind IN ('r','v')",
        "SELECT name FROM t WHERE name LIKE 'e%'",
    )

    def test_postgres_specific_rejects(self):
        for sql in self.POSTGRES_REJECTED:
            with self.subTest(sql=sql), self.assertRaises(MODULE.QueryRejected):
                MODULE.validate_query(sql, "postgres")

    def test_postgres_accepts(self):
        for sql in self.POSTGRES_ACCEPTED:
            with self.subTest(sql=sql):
                self.assertTrue(MODULE.validate_query(sql, "postgres"))

    def test_redshift_word_list_unchanged(self):
        self.assertEqual(MODULE.validate_query("SELECT nextval_col, \"$x\" FROM t", "redshift"),
                         "SELECT nextval_col, \"$x\" FROM t")


class DirectiveTest(unittest.TestCase):
    def test_env_and_engine(self):
        self.assertEqual(MODULE.read_directives("--env: evt\n--engine: Postgres\nSELECT 1"),
                         {"env": "evt", "engine": "postgres"})

    def test_engine_absent_defaults_to_redshift(self):
        directives = MODULE.read_directives("--env: evn\n-- a note\nSELECT 1")
        self.assertEqual(directives, {"env": "evn"})
        self.assertEqual(MODULE.choose_engine(directives.get("engine")), "redshift")

    def test_leading_blank_lines_and_stop_at_query(self):
        self.assertEqual(MODULE.read_directives("\n\n-- env: evp\nSELECT 1\n--engine: postgres"),
                         {"env": "evp"})

    def test_first_line_not_directive_means_none(self):
        self.assertEqual(MODULE.read_directives("-- note\n--env: evn\nSELECT 1"), {})

    def test_stale_comment_lines_are_not_directives(self):
        self.assertEqual(MODULE.read_directives("--env: evn\n-- attr_cols = R3A\n--engine: postgres\nSELECT 1"),
                         {"env": "evn"})

    def test_invalid_engine_clear_error(self):
        with self.assertRaises(SystemExit) as raised:
            MODULE.choose_engine("oracle")
        self.assertIn("Engine must be one of: redshift, postgres (got 'oracle')", str(raised.exception))

    def test_duplicate_directive_error(self):
        with self.assertRaises(SystemExit):
            MODULE.read_directives("--env: evn\n--env: evt\nSELECT 1")


class SettingsTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.ini = Path(self.tempdir.name) / "connections.ini"
        self.ini.write_text(INI_TEXT)
        self.patcher = mock.patch.object(MODULE, "INI_PATH", str(self.ini))
        self.patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.tempdir.cleanup()

    def test_redshift_settings(self):
        with mock.patch.dict(os.environ, {"T_PW": FAKE_SECRET}):
            settings = MODULE.load_settings("evn")
        self.assertEqual((settings["engine"], settings["host"], settings["port"], settings["dbname"],
                          settings["user"], settings["password"], settings["sslmode"]),
                         ("redshift", "rs.evn", 5439, "main", "tester", FAKE_SECRET, ""))

    def test_postgres_settings_from_ini(self):
        with mock.patch.dict(os.environ, dict(SUPERSET_ENV, REQUESTS_CA_BUNDLE=str(self.ini))):
            settings = MODULE.load_settings("evn", "postgres")
        self.assertEqual((settings["engine"], settings["endpoint"], settings["database_id"], settings["max_rows"],
                          settings["timeout"], settings["connect_timeout"], settings["verify"]),
                         ("postgres", "https://superset.evn.example", 200, 50, 99, 30, str(self.ini)))
        self.assertEqual((settings["user"], settings["password"]), (FAKE_USER, FAKE_SECRET))

    def test_postgres_does_not_use_redshift_login(self):
        with mock.patch.dict(os.environ, dict(SUPERSET_ENV, T_PW="redshift-pw")):
            settings = MODULE.load_settings("evn", "postgres")
        self.assertNotEqual(settings["user"], "tester")
        self.assertNotEqual(settings["password"], "redshift-pw")

    def test_postgres_lookup_order_and_scheme(self):
        with mock.patch.dict(os.environ, SUPERSET_ENV):
            settings = MODULE.load_settings("evt", "postgres")
        self.assertEqual((settings["endpoint"], settings["database_id"], settings["max_rows"]),
                         ("https://superset.evt.example", 34, 7))  # [postgres.evt] beats [postgres]

    def test_postgres_requires_eveqa_credentials(self):
        for missing in ("EVEQA_USER", "EVEQA_PASSWORD"):
            env = {key: value for key, value in SUPERSET_ENV.items() if key != missing}
            with self.subTest(missing=missing), mock.patch.dict(os.environ, env, clear=True), \
                    self.assertRaises(SystemExit) as raised:
                MODULE.load_settings("evn", "postgres")
            self.assertIn("Set EVEQA_USER and EVEQA_PASSWORD", str(raised.exception))

    def test_postgres_env_var_fallback_as_pair(self):
        self.ini.write_text("[postgres.evn]\n\n[postgres.evt]\n")
        env = dict(SUPERSET_ENV, SUPERSET_ENDPOINT="https://superset.evn.example", SUPERSET_AURORA_DB_ID="200")
        with mock.patch.dict(os.environ, env, clear=True):
            settings = MODULE.load_settings("evn", "postgres")
            self.assertEqual((settings["endpoint"], settings["database_id"], settings["max_rows"]),
                             ("https://superset.evn.example", 200, 10000))
            with self.assertRaises(SystemExit) as raised:
                MODULE.load_settings("evt", "postgres")   # the env var endpoint is for evn
        self.assertIn("SUPERSET_ENDPOINT is not a evt endpoint", str(raised.exception))

    def test_postgres_missing_endpoint_or_database_id(self):
        self.ini.write_text("[postgres.evn]\n\n[postgres.evt]\nendpoint = https://superset.evt.example\n")
        with mock.patch.dict(os.environ, dict(SUPERSET_ENV, SUPERSET_AURORA_DB_ID="200"), clear=True):
            with self.assertRaises(SystemExit) as raised:
                MODULE.load_settings("evn", "postgres")
            self.assertIn("No Superset endpoint for evn", str(raised.exception))
            with self.assertRaises(SystemExit) as raised:
                MODULE.load_settings("evt", "postgres")   # ini endpoint: the env var id is not borrowed
            self.assertIn("No numeric Superset database_id for evt", str(raised.exception))

    def test_lookup_order_env_section_then_engine_then_common_then_defaults(self):
        with mock.patch.dict(os.environ, {"T_PW": "common-pw"}):
            evt_redshift = MODULE.load_settings("evt", "redshift")
        self.assertEqual(evt_redshift["user"], "rs_evt_user")      # [redshift.evt] beats [common]
        self.assertEqual(evt_redshift["password"], "common-pw")    # [common] password_env; [redshift.evt] has none
        self.assertEqual(evt_redshift["port"], 5439)               # falls through to [redshift]

    def test_built_in_defaults_when_no_key_anywhere(self):
        self.ini.write_text("[redshift.evn]\nhost = h\n")
        with mock.patch.dict(os.environ, {"REDSHIFT_PASSWORD": FAKE_SECRET}):
            redshift = MODULE.load_settings("evn", "redshift")
        self.assertEqual((redshift["port"], redshift["dbname"], redshift["user"], redshift["password"]),
                         (5439, "main", "redshift", FAKE_SECRET))

    def test_password_in_ini_beats_env_var(self):
        with_password = f"password = '{FAKE_SECRET}'\npassword_env = T_PW\n"
        self.ini.write_text(INI_TEXT.replace("password_env = T_PW\n", with_password, 1))
        with mock.patch.dict(os.environ, {"T_PW": "from-env"}):
            self.assertEqual(MODULE.load_settings("evn", "redshift")["password"], FAKE_SECRET)

    def test_missing_section_names_section_and_file(self):
        for engine in MODULE.ENGINES:
            with self.subTest(engine=engine), mock.patch.dict(os.environ, SUPERSET_ENV), \
                    self.assertRaises(SystemExit) as raised:
                MODULE.load_settings("evp", engine)
            self.assertIn(f"Section [{engine}.evp] not found in {self.ini}", str(raised.exception))

    def test_engine_section_without_env_section_is_missing(self):
        self.ini.write_text("[common]\nusername = u\n\n[postgres]\nmax_rows = 1\n")
        with self.assertRaises(SystemExit) as raised:
            MODULE.load_settings("evn", "postgres")
        self.assertIn("[postgres.evn]", str(raised.exception))

    def test_missing_ini(self):
        self.ini.unlink()
        with self.assertRaises(SystemExit) as raised:
            MODULE.load_settings("evn", "postgres")
        self.assertIn(f"Missing {self.ini}", str(raised.exception))

    def test_prompt_when_no_password(self):
        with mock.patch.dict(os.environ, {}, clear=True), \
                mock.patch.object(MODULE.getpass, "getpass", return_value=FAKE_SECRET) as prompt:
            settings = MODULE.load_settings("evn", "redshift")
        self.assertEqual(settings["password"], FAKE_SECRET)
        self.assertNotIn(FAKE_SECRET, prompt.call_args[0][0])
        self.assertIn("Redshift password for tester", prompt.call_args[0][0])

    def test_postgres_never_prompts(self):
        with mock.patch.dict(os.environ, {}, clear=True), mock.patch.object(MODULE.getpass, "getpass") as prompt, \
                self.assertRaises(SystemExit):
            MODULE.load_settings("evn", "postgres")
        prompt.assert_not_called()

    def test_no_password_printed(self):
        output = io.StringIO()
        with mock.patch.dict(os.environ, dict(SUPERSET_ENV, T_PW=FAKE_SECRET)), contextlib.redirect_stdout(output), \
                contextlib.redirect_stderr(output):
            for engine in MODULE.ENGINES:
                MODULE.load_settings("evn", engine)
        self.assertNotIn(FAKE_SECRET, output.getvalue())


class MainTest(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.query = Path(self.tempdir.name) / "user-query.sql"
        self.patches = [mock.patch.object(MODULE, "QUERY_PATH", str(self.query)),
                        mock.patch.object(MODULE, "OUTCOME_DIR", str(Path(self.tempdir.name) / "outcome")),
                        mock.patch.object(MODULE.sys, "argv", ["local-superset.py"])]
        for patcher in self.patches:
            patcher.start()
        self.settings = {"engine": "postgres", "endpoint": "https://superset.evn.example", "database_id": 200,
                         "user": FAKE_USER, "password": FAKE_SECRET, "max_rows": 10, "timeout": 5,
                         "connect_timeout": 2, "verify": True}
        self.redshift_settings = {"engine": "redshift", "host": "h", "port": 1, "dbname": "d", "user": "u",
                                  "password": FAKE_SECRET, "timeout": 5, "sslmode": ""}

    def tearDown(self):
        for patcher in self.patches:
            patcher.stop()
        self.tempdir.cleanup()

    def run_main(self, sql_text):
        self.query.write_text(sql_text)
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = MODULE.main()
        return code, output.getvalue()

    def test_rejected_before_any_connection(self):
        for engine in MODULE.ENGINES:
            for env in MODULE.ENVIRONMENTS:
                for sql in ("DROP TABLE t", "CREATE TABLE t AS SELECT 1", "SHOW TABLES", "SELECT 1; SELECT 2",
                            "INSERT INTO t VALUES (1)"):
                    self.assert_rejected_without_connecting(engine, env, sql)

    def test_rejected_without_any_http_or_driver_call(self):
        with mock.patch.object(MODULE.requests, "Session") as session, \
                mock.patch.object(MODULE.redshift_connector, "connect") as connect:
            for engine in MODULE.ENGINES:
                code, output = self.run_main(f"--env: evp\n--engine: {engine}\nDELETE FROM t")
                self.assertEqual(code, 1)
                self.assertIn("Query rejected, nothing was run", output)
        session.assert_not_called()
        connect.assert_not_called()

    def assert_rejected_without_connecting(self, engine, env, sql):
        """main() must reject sql for engine and env before loading settings or connecting."""
        with self.subTest(engine=engine, env=env, sql=sql), \
                mock.patch.object(MODULE, "load_settings") as load, \
                mock.patch.object(MODULE, "run_query") as run:
            code, output = self.run_main(f"--env: {env}\n--engine: {engine}\n{sql}")
            self.assertEqual(code, 1)
            self.assertIn("Query rejected, nothing was run", output)
            load.assert_not_called()
            run.assert_not_called()

    def test_error_message_masks_secret(self):
        error = RuntimeError(f"bad password {FAKE_SECRET} for {FAKE_USER}")
        with mock.patch.object(MODULE, "load_settings", return_value=self.settings), \
                mock.patch.object(MODULE, "run_query", side_effect=error):
            code, output = self.run_main("--env: evn\n--engine: postgres\nSELECT 1")
        self.assertEqual(code, 1)
        self.assertNotIn(FAKE_SECRET, output)
        self.assertNotIn(FAKE_USER, output)
        self.assertIn("[evn-postgres] FAILED", output)

    def test_success_output_has_no_secret_and_csv_label(self):
        with mock.patch.object(MODULE, "load_settings", return_value=self.settings) as load, \
                mock.patch.object(MODULE, "run_query", return_value=(["a"], [(1,)])):
            code, output = self.run_main("--env: evn\n--engine: postgres\nSELECT 1")
        self.assertEqual(code, 0)
        load.assert_called_once_with("evn", "postgres")
        self.assertNotIn(FAKE_SECRET, output)
        self.assertNotIn(FAKE_USER, output)
        self.assertIn("[evn-postgres] Superset https://superset.evn.example database_id 200 as EVEQA_USER", output)
        self.assertIn("evn-postgres_", output)

    def test_no_engine_runs_redshift(self):
        with mock.patch.object(MODULE, "load_settings", return_value=self.redshift_settings) as load, \
                mock.patch.object(MODULE, "run_query", return_value=(["a"], [])):
            code, output = self.run_main("--env: evn\nSELECT 1")
        self.assertEqual(code, 0)
        load.assert_called_once_with("evn", "redshift")
        self.assertIn("[evn] 0 row(s)", output)

    def test_invalid_engine_exits(self):
        with self.assertRaises(SystemExit):
            self.run_main("--env: evn\n--engine: oracle\nSELECT 1")


def fake_response(status, body=None, text=""):
    """Return a mock requests response with status_code, json() and text."""
    response = mock.MagicMock(status_code=status, text=text or str(body))
    if body is None:
        response.json.side_effect = ValueError("no json")
    else:
        response.json.return_value = body
    return response


def execute_body(rows, columns=("a",), query_rows=None, factor="NOT_LIMITED"):
    """Return a Superset /sqllab/execute/ success body like the one measured on EVN."""
    return {"status": "success", "columns": [{"name": name, "type": "INT", "is_dttm": False} for name in columns],
            "data": rows, "query": {"rows": len(rows) if query_rows is None else query_rows,
                                    "limitingFactor": factor}}


class SupersetTest(unittest.TestCase):
    SETTINGS = {"engine": "postgres", "endpoint": "https://superset.evn.example", "database_id": 200,
                "user": FAKE_USER, "password": FAKE_SECRET, "max_rows": 10, "timeout": 5, "connect_timeout": 2,
                "verify": "/ca.pem"}

    def run_with(self, *responses):
        """Run superset_query with the session returning login, CSRF and execute responses in order."""
        with mock.patch.object(MODULE.requests, "Session") as session_class:
            session = session_class.return_value.__enter__.return_value
            calls = list(responses)
            session.post.side_effect = [calls[0]] + calls[2:3]
            session.get.side_effect = calls[1:2]
            try:
                return MODULE.run_query(self.SETTINGS, "SELECT 1"), session
            except MODULE.SupersetError as error:
                error.session = session
                raise

    def ok(self, body):
        return (fake_response(200, {"access_token": FAKE_JWT}), fake_response(200, {"result": FAKE_CSRF}),
                fake_response(200, body))

    def test_login_csrf_execute_calls(self):
        (columns, rows), session = self.run_with(*self.ok(execute_body([{"a": 1}, {"a": None}])))
        self.assertEqual((columns, rows), (["a"], [(1,), (None,)]))
        self.assertEqual(session.verify, "/ca.pem")
        login, execute = session.post.call_args_list
        self.assertEqual(login.args[0], "https://superset.evn.example/api/v1/security/login")
        self.assertEqual(login.kwargs["json"], {"username": FAKE_USER, "password": FAKE_SECRET,
                                                "provider": "ldap", "refresh": True})
        csrf = session.get.call_args
        self.assertEqual(csrf.args[0], "https://superset.evn.example/api/v1/security/csrf_token/")
        self.assertEqual(csrf.kwargs["headers"]["Authorization"], f"Bearer {FAKE_JWT}")
        self.assertEqual(execute.args[0], "https://superset.evn.example/api/v1/sqllab/execute/")
        self.assertEqual(execute.kwargs["headers"]["x-csrftoken"], FAKE_CSRF)
        self.assertEqual(execute.kwargs["headers"]["Authorization"], f"Bearer {FAKE_JWT}")
        body = execute.kwargs["json"]
        self.assertEqual((body["database_id"], body["sql"], body["queryLimit"], body["runAsync"], body["schema"]),
                         (200, "SELECT 1", 10, False, None))
        self.assertEqual(execute.kwargs["timeout"], (2, 5))

    def test_column_order_and_duplicate_names(self):
        body = execute_body([{"b": 2, "a": 1, "a__1": 3}], columns=("a", "b", "a__1"))
        (columns, rows), _ = self.run_with(*self.ok(body))
        self.assertEqual((columns, rows), (["a", "b", "a__1"], [(1, 2, 3)]))

    def test_empty_result(self):
        (columns, rows), _ = self.run_with(*self.ok(execute_body([])))
        self.assertEqual((columns, rows), (["a"], []))

    def test_own_limit_is_not_truncation(self):
        (_, rows), _ = self.run_with(*self.ok(execute_body([{"a": 1}], factor="QUERY")))
        self.assertEqual(rows, [(1,)])

    def test_row_limit_fails_loudly(self):
        cases = (execute_body([{"a": 1}] * 10, factor="DROPDOWN"),
                 execute_body([{"a": 1}] * 10, factor="QUERY_AND_DROPDOWN"),
                 execute_body([{"a": 1}] * 10, query_rows=100000))   # server display cap: fewer rows sent
        for body in cases:
            with self.subTest(body=body["query"]), self.assertRaises(MODULE.SupersetError) as raised:
                self.run_with(*self.ok(body))
            self.assertIn("Result has more rows than Superset returns", str(raised.exception))

    def test_login_failure(self):
        with self.assertRaises(MODULE.SupersetError) as raised:
            self.run_with(fake_response(401, {"message": "Invalid login"}))
        self.assertIn("Superset login HTTP 401: Invalid login", str(raised.exception))
        raised.exception.session.get.assert_not_called()

    def test_csrf_failure(self):
        with self.assertRaises(MODULE.SupersetError) as raised:
            self.run_with(fake_response(200, {"access_token": FAKE_JWT}), fake_response(500, None, "boom"))
        self.assertIn("Superset CSRF token HTTP 500: boom", str(raised.exception))
        self.assertEqual(raised.exception.session.post.call_count, 1)

    def test_execute_error_uses_superset_messages(self):
        error_body = {"errors": [{"message": 'relation "x" does not exist', "error_type": "GENERIC"}]}
        with self.assertRaises(MODULE.SupersetError) as raised:
            self.run_with(*self.ok(None)[:2], fake_response(500, error_body))
        self.assertIn('Superset execute HTTP 500: relation "x" does not exist', str(raised.exception))

    def test_execute_status_not_success(self):
        with self.assertRaises(MODULE.SupersetError) as raised:
            self.run_with(*self.ok({"status": "failed", "data": []}))
        self.assertIn("status 'failed'", str(raised.exception))

    def test_tokens_and_password_masked_in_errors(self):
        leaky = fake_response(400, {"message": f"bad token {FAKE_JWT} {FAKE_CSRF}"})
        with self.assertRaises(MODULE.SupersetError) as raised:
            self.run_with(*self.ok(None)[:2], leaky)
        for secret in (FAKE_JWT, FAKE_CSRF, FAKE_SECRET):
            self.assertNotIn(secret, str(raised.exception))

    def test_network_error_wrapped_and_masked(self):
        with mock.patch.object(MODULE.requests, "Session") as session_class:
            session = session_class.return_value.__enter__.return_value
            session.post.side_effect = MODULE.requests.ConnectionError("timed out")
            with self.assertRaises(MODULE.SupersetError) as raised:
                MODULE.run_query(self.SETTINGS, "SELECT 1")
        self.assertIn("ConnectionError: timed out", str(raised.exception))

    def test_main_prints_no_secret_or_token(self):
        with tempfile.TemporaryDirectory() as tempdir:
            query = Path(tempdir) / "user-query.sql"
            query.write_text("--env: evn\n--engine: postgres\nSELECT 1")
            output = io.StringIO()
            with mock.patch.object(MODULE, "QUERY_PATH", str(query)), \
                    mock.patch.object(MODULE, "OUTCOME_DIR", str(Path(tempdir) / "outcome")), \
                    mock.patch.object(MODULE.sys, "argv", ["local-superset.py"]), \
                    mock.patch.object(MODULE, "load_settings", return_value=self.SETTINGS), \
                    contextlib.redirect_stdout(output):
                with mock.patch.object(MODULE.requests, "Session") as session_class:
                    session = session_class.return_value.__enter__.return_value
                    login, csrf, execute = self.ok(execute_body([{"a": 1}]))
                    session.post.side_effect = [login, execute]
                    session.get.side_effect = [csrf]
                    self.assertEqual(MODULE.main(), 0)
                csv_text = next((Path(tempdir) / "outcome").glob("evn-postgres_*.csv")).read_text()
        for secret in (FAKE_SECRET, FAKE_USER, FAKE_JWT, FAKE_CSRF):
            self.assertNotIn(secret, output.getvalue() + csv_text)
        self.assertIn("\na\n1\n", csv_text)


class RedshiftConnectionTest(unittest.TestCase):
    def test_run_query_redshift_rolls_back_and_closes(self):
        connection = mock.MagicMock()
        connection.cursor.return_value.description = [(b"a",)]
        connection.cursor.return_value.fetchall.return_value = [(1,)]
        with mock.patch.object(MODULE, "connect_redshift", return_value=connection) as opener:
            self.assertEqual(MODULE.run_query({"engine": "redshift"}, "SELECT 1"), (["a"], [(1,)]))
        opener.assert_called_once()
        connection.rollback.assert_called_once()
        connection.close.assert_called_once()

    def test_run_query_postgres_never_opens_redshift(self):
        with mock.patch.object(MODULE, "connect_redshift") as opener, \
                mock.patch.object(MODULE, "superset_query", return_value=(["a"], [])) as superset:
            MODULE.run_query({"engine": "postgres"}, "SELECT 1")
        opener.assert_not_called()
        superset.assert_called_once()

    def test_connect_redshift_kwargs(self):
        settings = {"host": "h", "port": 5439, "dbname": "main", "user": "u", "password": FAKE_SECRET,
                    "timeout": 7, "sslmode": ""}
        with mock.patch.object(MODULE.redshift_connector, "connect") as connect:
            MODULE.connect_redshift(settings)
        self.assertEqual(connect.call_args.kwargs, {"host": "h", "port": 5439, "database": "main", "user": "u",
                                                    "password": FAKE_SECRET, "timeout": 7})


if __name__ == "__main__":
    unittest.main()
