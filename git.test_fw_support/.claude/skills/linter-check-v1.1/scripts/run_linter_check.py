#!/usr/bin/env python3
"""Run the authoritative everest-helm-apps linter stages on ConfigMap and WorkflowTemplate files.

The linter implementation is NOT copied here. At run time this script:
  1. finds the linter repository (default /workspace/cgmde.everest-helm-apps) and stops with exit code 3
     when argo-events/release/non/lint_bitbucket.sh is missing or the lines it needs cannot be found;
  2. reads every tool command line, flag list, regular expression and blocking rule from that script;
  3. reads the tool versions from the lint image Dockerfile (sibling repository cgmde.everest-dockerfiles);
  4. extracts the Python from each ConfigMap with yq (the same step as the linter) and runs the tools.

Usage:
    run_linter_check.py [--env evn|evt|evp] [--linter-repo DIR] [--dockerfiles-repo DIR]
                        [--json FILE] [--pr-title TITLE] [--no-install] [--test-venv DIR] FILE [FILE ...]

Unit tests run in the virtual environment given by --test-venv (default: environment variable
LINTER_TEST_VENV, else /workspace/test_workdir/tmp/agent_venv/venv_linter), with PYTHONPATH removed.
That environment holds the packages and versions of the lint image. When it does not exist, the
skill's own cached environment is used, which lacks pandas, click and SQLAlchemy.

Exit codes: 0 no blocking finding; 1 blocking findings or a required check could not run;
2 usage error; 3 authoritative linter unavailable or unreadable.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

DEFAULT_LINTER_REPO = "/workspace/cgmde.everest-helm-apps"
DEFAULT_TEST_VENV = "/workspace/test_workdir/tmp/agent_venv/venv_linter"
LINT_SCRIPT = "argo-events/release/non/lint_bitbucket.sh"
LINT_DOCKERFILE = "lint/Dockerfile"
PLACEHOLDER = "/changedpython/*py"
CACHE_ROOT = os.path.join(os.path.expanduser("~"), ".cache", "linter-check")
ENV_TO_VALUES = {"evn": ("non", "non"), "evt": ("preprod", "prod"), "evp": ("prod", "prod")}
LINTER_PIN_NAMES = ("ruff", "pylint", "wemake-python-styleguide", "pyright[nodejs]")
TEST_PIN_NAMES = ("pytest", "pytest-cov", "pytest-mock", "pytest-xdist", "coverage")
IMPORT_TO_PIN = {"psycopg2": "psycopg2-binary", "yaml": "pyyaml", "dateutil": "python-dateutil"}
FINDING_RE = re.compile(r"^(?P<path>\S+\.py):(?P<line>\d+):(?:(?P<col>\d+):)?\s*(?P<rest>.*)$")
RULE_RE = re.compile(r"^(?:error:\s*)?(?P<code>[A-Z]{1,5}\d{3,4})\b")
MYPY_CODE_RE = re.compile(r"\[(?P<code>[a-z-]+)\]\s*$")


class LinterUnavailable(Exception):
    """The authoritative linter code or a line this skill reads from it cannot be used."""


def run_command(command, cwd=None, env=None, merge_stderr=True):
    """Run a command with Popen and return (exit code, output); stderr is merged unless merge_stderr is False."""
    try:
        process = subprocess.Popen(
            command, cwd=cwd, env=env, stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT if merge_stderr else subprocess.DEVNULL, text=True,
        )
    except OSError as error:
        return 127, f"cannot start {command[0]}: {error}"
    output, _unused = process.communicate()
    return process.returncode, output


class Linter:
    """Reads commands, patterns and blocking rules from the authoritative linter script."""

    def __init__(self, repo, dockerfiles_repo):
        self.repo = repo
        self.script_path = os.path.join(repo, LINT_SCRIPT)
        if not os.path.isfile(self.script_path):
            raise LinterUnavailable(
                f"authoritative linter not found: {self.script_path}. "
                "Set --linter-repo to the cgmde.everest-helm-apps working tree. No embedded fallback exists."
            )
        with open(self.script_path, encoding="utf8") as handle:
            self.lines = handle.read().split("\n")
        self.dockerfile_path = os.path.join(dockerfiles_repo, LINT_DOCKERFILE)

    def find_line(self, must_start, must_contain=""):
        """Return the first non-comment script line that starts with must_start and contains must_contain."""
        for line in self.lines:
            stripped = line.strip()
            if stripped.startswith(must_start) and must_contain in stripped:
                return stripped
        raise LinterUnavailable(
            f"line not found in {LINT_SCRIPT}: starts with '{must_start}' containing '{must_contain}'. "
            "The linter changed; update the orchestration in this skill, do not guess."
        )

    def find_containing(self, fragment):
        """Return the first script line that contains the fragment."""
        for line in self.lines:
            if fragment in line and not line.strip().startswith("#"):
                return line.strip()
        raise LinterUnavailable(f"line not found in {LINT_SCRIPT}: contains '{fragment}'. The linter changed; update this skill.")

    def commands(self):
        """Tool command lines as written in the linter script, keyed by stage name."""
        mypy_args = re.search(r'MYPY_ARGS="([^"]+)"', self.find_line("MYPY_ARGS=")).group(1)
        return {
            "ruff": self.find_line("ruff check /changedpython/*py", "--extend-select B"),
            "ruff-unused-F401": self.find_line("ruff check /changedpython/*py", "--select F401"),
            "ruff-unused-ARG": self.find_line("ruff check /changedpython/*py", "--extend-select ARG"),
            "pylint": self.find_line("pylint /changedpython/*py --disable E0401"),
            "pylint-unused-W0612": re.search(r"\$\((pylint [^)]*)\)", self.find_containing("pylint /changedpython/*py --disable=all --enable W0612")).group(1),
            "flake8-WPS": self.find_line("flake8 --select WPS"),
            "mypy": "mypy " + mypy_args + " --cache-dir={cache}/mypy /changedpython/*py",
        }

    def pyright_config(self):
        """The pyrightconfig.json text the linter writes."""
        line = self.find_line("echo '{\"typeCheckingMode\"")
        return re.search(r"echo '(\{.*\})' > pyrightconfig.json", line).group(1)

    def is_blocking(self, marker):
        """True when the linter sets a failure flag within a few lines after the marker message."""
        for index, line in enumerate(self.lines):
            if marker in line and "ERRORHERE" in line:
                for follow in self.lines[index:]:
                    stripped = follow.strip()
                    if stripped == "fi":
                        return False
                    if stripped.startswith("#"):
                        continue
                    if "FOLDERFAIL=1" in stripped or "/parallel_rc.txt" in stripped:
                        return True
                return False
        raise LinterUnavailable(f"marker not found in {LINT_SCRIPT}: {marker}")

    def pins(self):
        """Pinned package versions from the lint image Dockerfile."""
        if not os.path.isfile(self.dockerfile_path):
            raise LinterUnavailable(f"lint image Dockerfile not found: {self.dockerfile_path}")
        with open(self.dockerfile_path, encoding="utf8") as handle:
            text = handle.read()
        found = {}
        for name, version in re.findall(r"([A-Za-z0-9_.\-]+(?:\[[a-z]+\])?)==([0-9][A-Za-z0-9.+]*)", text):
            found.setdefault(name.lower().replace("_", "-"), (name, version))
        uninstall = re.findall(r"pip3? uninstall -y ([A-Za-z0-9_.\-]+)", text)
        base_image = re.search(r"FROM \S*python:([0-9.]+)", text)
        return found, uninstall, base_image.group(1) if base_image else "unknown"

    def wftemplate_rules(self):
        """Regular expressions of the WorkflowTemplate checks, read from the script."""
        exit_line = self.find_line("if [ $(grep -cE '^ +onExit: exit-handler'")
        exit_exclude = re.search(r"grep -vE '([^']*)'", exit_line).group(1)
        arg_line = self.find_line("for f in $(grep -R ' parameters:'")
        arg_exclude = re.search(r"grep -vE '([^']*)'", arg_line).group(1)
        has_source = self.find_containing("hassource=$(sed 's/#.*//'")
        arg_pattern = re.search(r"grep -E '([^']*)'", has_source).group(1)
        return exit_exclude, arg_exclude, arg_pattern


def ensure_env(linter, install):
    """Create or reuse a virtual environment with the tool versions pinned by the lint image."""
    pins, uninstall, base_image = linter.pins()
    wanted = []
    for name in LINTER_PIN_NAMES + TEST_PIN_NAMES:
        entry = pins.get(name)
        if entry:
            wanted.append(f"{entry[0]}=={entry[1]}")
    wanted.append("mypy")
    digest = hashlib.sha256((" ".join(sorted(wanted)) + sys.version.split()[0]).encode()).hexdigest()[:12]
    env_dir = os.path.join(CACHE_ROOT, f"env-{digest}")
    ready_marker = os.path.join(env_dir, ".ready")
    notes = [f"lint image python base: {base_image}; this run: {sys.version.split()[0]}"]
    unavailable = {}
    if not os.path.exists(ready_marker):
        if not install:
            return env_dir, notes, {"all": "environment not built and --no-install given"}
        os.makedirs(CACHE_ROOT, exist_ok=True)
        code, output = run_command([sys.executable, "-m", "venv", env_dir])
        if code != 0:
            return env_dir, notes, {"all": "venv creation failed: " + output[-200:]}
        pip = os.path.join(env_dir, "bin", "pip")
        for requirement in wanted:
            code, output = run_command([pip, "install", "-q", "--disable-pip-version-check", requirement])
            if code != 0:
                unavailable[requirement] = output.strip().split("\n")[-1][:200]
        for package in uninstall:
            run_command([pip, "uninstall", "-y", "-q", package])
        with open(ready_marker, "w", encoding="utf8") as handle:
            json.dump(unavailable, handle)
    else:
        with open(ready_marker, encoding="utf8") as handle:
            unavailable = json.load(handle)
    notes.append("tool pins: " + ", ".join(wanted))
    return env_dir, notes, unavailable


def render_file(path, env_name, linter, work_dir):
    """Return (rendered path, line map or None, mode). Whole-line Helm guards are removed; other Helm needs helm."""
    with open(path, encoding="utf8") as handle:
        original = handle.read().split("\n")
    guard = re.compile(r"^\{\{-?\s*(if|end|else)\b.*\}\}\s*$")
    other_helm = [line for line in original if "{{" in line and not guard.match(line)]
    base = os.path.basename(path)
    rendered = os.path.join(work_dir, "rendered_" + base)
    if not other_helm:
        kept = [(number, line) for number, line in enumerate(original, start=1) if not guard.match(line)]
        with open(rendered, "w", encoding="utf8") as handle:
            handle.write("\n".join(line for _number, line in kept))
        return rendered, [number for number, _line in kept], "guards removed"
    chart_src = os.path.join(linter.repo, "argo-events")
    chart_dir = os.path.join(work_dir, "chart-" + base)
    shutil.copytree(chart_src, chart_dir, ignore=shutil.ignore_patterns("tests", "release", ".git"))
    kind_dir = "script" if re.search(r"^kind:\s*ConfigMap", "\n".join(original), re.M) else "wftemplate"
    target = os.path.join(chart_dir, "templates", kind_dir, base)
    shutil.copy(path, target)
    values_name, environment = ENV_TO_VALUES[env_name]
    command = [
        "helm", "template", "argo-events", chart_dir, "-f", os.path.join(linter.repo, "values.yaml"),
        "-f", os.path.join(chart_src, f"quasar-{values_name}-values.yaml"),
        "--set", "cluster_context.applicationService=quasar", "--set", f"cluster_context.pipelineBranch={env_name}",
        "--set", f"cluster_context.environment={environment}", "--show-only", f"templates/{kind_dir}/{base}", "--debug",
    ]
    code, output = run_command(command, merge_stderr=False)
    segment = []
    inside = False
    for line in output.split("\n"):
        if line.startswith("# Source: "):
            inside = line.endswith(f"templates/{kind_dir}/{base}")
        elif inside and line == "---":
            break
        elif inside:
            segment.append(line)
    if not segment:
        raise RuntimeError(f"helm template produced no output for {base} (exit {code}): " + output.strip()[-200:])
    with open(rendered, "w", encoding="utf8") as handle:
        handle.write("\n".join(segment))
    return rendered, None, "helm template (values from the working tree; ArgoCD parameters are not available)"


def extract_python(path, env_name, linter, work_dir, py_dir, counter):
    """Extract .data *.py entries like /extract_py.py. Returns (files, notes)."""
    rendered, line_map, mode = render_file(path, env_name, linter, work_dir)
    code, output = run_command(["yq", "-r", "-o=json", ".data", rendered])
    if code != 0:
        raise RuntimeError("yq failed: " + output.strip()[:300])
    data = json.loads(output) if output.strip() not in ("", "null") else {}
    with open(path, encoding="utf8") as handle:
        original = handle.read().split("\n")
    files = []
    for key, value in data.items():
        if not key.endswith(".py"):
            continue
        extracted = os.path.join(py_dir, f"{os.path.splitext(os.path.basename(path))[0]}_{counter}{key}")
        with open(extracted, "w", encoding="utf8") as handle:
            handle.write(value)
        key_line = None
        if line_map is not None:
            for number, line in enumerate(original, start=1):
                if re.match(rf"^\s*{re.escape(key)}:\s*[|>]", line):
                    key_line = number
                    break
        files.append({"yaml": path, "extracted": extracted, "key": key, "key_line": key_line, "mode": mode})
    return files


def parse_findings(output, files, tool, level):
    """Turn tool output lines into finding records, mapped back to the YAML line when possible."""
    by_name = {os.path.basename(item["extracted"]): item for item in files}
    findings = []
    for line in output.split("\n"):
        match = FINDING_RE.match(line.strip())
        if not match:
            continue
        item = by_name.get(os.path.basename(match.group("path")))
        if item is None:
            continue
        rest = match.group("rest")
        rule_match = RULE_RE.match(rest)
        code = rule_match.group("code") if rule_match else (MYPY_CODE_RE.search(rest).group("code") if MYPY_CODE_RE.search(rest) else "")
        py_line = int(match.group("line"))
        findings.append({
            "tool": tool, "level": level, "file": item["yaml"], "python_file": item["extracted"],
            "python_line": py_line, "column": int(match.group("col") or 0),
            "yaml_line": item["key_line"] + py_line if item["key_line"] else None,
            "rule": code, "message": rest[:240],
        })
    return findings


def run_python_stages(linter, files, env_dir, notes, unavailable, py_dir, results):
    """Run every Python stage with the flags from the linter script."""
    bin_dir = os.path.join(env_dir, "bin")
    cache = os.path.join(CACHE_ROOT, "cache")
    py_paths = [item["extracted"] for item in files]
    blocking_markers = {
        "ruff": "python specific lint fail for", "ruff-unused-F401": "python unused specific ruff fail for",
        "ruff-unused-ARG": "python unused specific ruff fail for", "pylint": "python specific pylint fail for",
        "pylint-unused-W0612": "python unused specific pylint fail for", "flake8-WPS": "python specific WPS flake8 fail for",
        "mypy": "python specific mypy fail for",
    }
    for name, text in linter.commands().items():
        tool = text.split()[0]
        executable = os.path.join(bin_dir, tool)
        if not os.path.exists(executable):
            results.append({"stage": name, "status": "unavailable", "blocking": True,
                            "reason": f"{tool} is not installed in {env_dir} ({unavailable})", "findings": []})
            continue
        tokens = shlex.split(re.sub(r"\s*>>?\s*\S+$", "", text.replace("{cache}", cache)))
        expanded = []
        for token in tokens:
            if token == PLACEHOLDER:
                expanded += py_paths
            elif token.startswith("/changedpython/"):
                continue
            else:
                expanded.append(token)
        expanded = [part for part in expanded if part != "--per-file-ignores"]
        expanded[0] = executable
        code, output = run_command(expanded, cwd=py_dir)
        blocking = linter.is_blocking(blocking_markers[name])
        level = "ERROR" if blocking else "WARNING"
        findings = parse_findings(output, files, name, level)
        failed = code != 0 or bool(findings)
        results.append({
            "stage": name, "status": "failed" if failed else "passed", "blocking": blocking and failed,
            "reason": "" if not failed else f"exit code {code}; blocking per linter script: {blocking}", "findings": findings,
        })
    pyright = os.path.join(bin_dir, "pyright")
    if os.path.exists(pyright):
        config_path = os.path.join(py_dir, "pyrightconfig.json")
        with open(config_path, "w", encoding="utf8") as handle:
            handle.write(linter.pyright_config())
        code, output = run_command([pyright] + py_paths, cwd=py_dir)
        counts = re.search(r"(\d+) errors?, (\d+) warnings?", output)
        usable = counts is not None
        results.append({
            "stage": "pyright", "status": ("passed" if code == 0 else "warnings") if usable else "unavailable",
            "blocking": False, "reason": output.strip().split("\n")[-1][:200], "findings": parse_findings(output, files, "pyright", "WARNING"),
        })
    else:
        results.append({"stage": "pyright", "status": "unavailable", "blocking": False,
                        "reason": f"pyright is not installed in {env_dir}", "findings": []})


def run_wftemplate_checks(linter, path, results):
    """Exit-handler and argument-validation checks, with their regular expressions read from the linter script."""
    with open(path, encoding="utf8") as handle:
        text = handle.read()
    if not re.search(r"^kind:\s*WorkflowTemplate", text, re.M):
        return
    exit_exclude, arg_exclude, arg_pattern = linter.wftemplate_rules()
    pseudo_path = "/all/argo-events/templates/wftemplate/" + os.path.basename(path)
    findings = []
    if not re.search(r"^ +onExit: exit-handler", text, re.M) and not re.search(exit_exclude, pseudo_path):
        findings.append({"tool": "wftemplate-exit-handler", "level": "ERROR", "file": path, "yaml_line": None, "rule": "exit-handler",
                         "message": "exit-handler missing: add `onExit: exit-handler` and an exit-handler template"})
    has_params = re.search(r" parameters:\n.*name:", text) is not None
    uncommented = "\n".join(re.sub(r"#.*", "", line) for line in text.split("\n"))
    if has_params and not re.search(arg_pattern, uncommented) and not re.search(arg_exclude, pseudo_path):
        findings.append({"tool": "wftemplate-arg-validation", "level": "ERROR", "file": path, "yaml_line": None, "rule": "arg-validation",
                         "message": "has input parameters but no argument validation line (pattern from the linter script)"})
    results.append({"stage": "wftemplate-checks", "status": "failed" if findings else "passed", "blocking": bool(findings),
                    "reason": f"path assumed for exclusion lists: {pseudo_path}", "findings": findings})


def test_runner(test_venv, env_dir):
    """Return (pytest command, environment, label) for the unit tests.

    The test virtual environment is used when it has python and pytest; its environment drops
    PYTHONPATH so that test_tools code on the session path cannot be imported. Otherwise the
    skill's own environment is used, with the process environment unchanged.
    """
    test_python = os.path.join(test_venv, "bin", "python")
    if os.path.exists(test_python) and os.path.exists(os.path.join(test_venv, "bin", "pytest")):
        clean_env = {name: value for name, value in os.environ.items() if name != "PYTHONPATH"}
        return [test_python, "-m", "pytest"], clean_env, f"test venv {test_venv}"
    pytest = os.path.join(env_dir, "bin", "pytest")
    return ([pytest] if os.path.exists(pytest) else None), None, f"skill environment {env_dir}"


def run_unit_test_stage(linter, files, env_dir, py_dir, results, test_venv=DEFAULT_TEST_VENV):
    """Emulated unit-test requirement: a test file must exist in argo-events/tests and give coverage above 0%."""
    pytest_command, run_env, runner_label = test_runner(test_venv, env_dir)
    tests_dir = os.path.join(linter.repo, "argo-events", "tests")
    for item in files:
        module = item["key"][:-3]
        candidates = [name for name in (f"test_{module}.py", f"test_{module.replace('_', '-')}.py") if os.path.isfile(os.path.join(tests_dir, name))]
        if not candidates:
            results.append({"stage": "unit-tests", "status": "failed", "blocking": True, "reason": "test file missing", "findings": [{
                "tool": "unit-tests", "level": "ERROR", "file": item["yaml"], "yaml_line": None, "rule": "tests-missing",
                "message": f"unit tests must be added in {tests_dir}/test_{module}.py for {item['key']} (the linter checks coverage above 0%)"}]})
            continue
        if pytest_command is None:
            results.append({"stage": "unit-tests", "status": "unavailable", "blocking": True, "reason": "pytest not installed", "findings": []})
            continue
        run_dir = tempfile.mkdtemp(prefix="unit-", dir=os.path.dirname(py_dir))
        shutil.copy(item["extracted"], os.path.join(run_dir, item["key"]))
        for name in candidates:
            shutil.copy(os.path.join(tests_dir, name), run_dir)
        code, output = run_command([*pytest_command, "-q", "--disable-warnings", f"--cov={module}", "--cov-report", "term"], cwd=run_dir, env=run_env)
        percent = re.search(rf"{re.escape(item['key'])}\s+\d+\s+\d+\s+(\d+(?:\.\d+)?)%", output)
        covered = float(percent.group(1)) if percent else 0.0
        label = f"{item['key']} coverage {covered}% (pytest exit {code}, {runner_label}); the linter also compares with the non branch"
        if code in (2, 3, 4):
            results.append({"stage": "unit-tests", "status": "unavailable", "blocking": False, "findings": [],
                            "reason": f"pytest could not collect or run the tests (exit {code}), often a missing dependency: " + output.strip()[-160:]})
            continue
        failed = code != 0 or covered == 0.0
        results.append({"stage": "unit-tests", "status": "failed" if failed else "passed", "blocking": failed,
                        "reason": label, "findings": []})


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--env", choices=sorted(ENV_TO_VALUES), default="evn")
    parser.add_argument("--linter-repo", default=os.environ.get("LINTER_REPO", DEFAULT_LINTER_REPO))
    parser.add_argument("--dockerfiles-repo", default=None)
    parser.add_argument("--json", dest="json_path")
    parser.add_argument("--pr-title", default="")
    parser.add_argument("--no-install", action="store_true")
    parser.add_argument("--test-venv", default=os.environ.get("LINTER_TEST_VENV", DEFAULT_TEST_VENV),
                        help="virtual environment for the unit tests (default: LINTER_TEST_VENV or " + DEFAULT_TEST_VENV + ")")
    args = parser.parse_args()
    dockerfiles = args.dockerfiles_repo or os.path.join(os.path.dirname(args.linter_repo.rstrip("/")), "cgmde.everest-dockerfiles")
    try:
        linter = Linter(args.linter_repo, dockerfiles)
        linter.commands()
        env_dir, notes, unavailable = ensure_env(linter, not args.no_install)
    except LinterUnavailable as error:
        print(f"LINTER UNAVAILABLE: {error}", file=sys.stderr)
        return 3
    work_dir = tempfile.mkdtemp(prefix="linter-check-")
    py_dir = os.path.join(work_dir, "changedpython")
    os.makedirs(py_dir)
    results = []
    files = []
    for counter, path in enumerate(args.files, start=1):
        if not os.path.isfile(path):
            print(f"file not found: {path}", file=sys.stderr)
            return 2
        with open(path, encoding="utf8") as handle:
            is_configmap = re.search(r"^kind:\s*ConfigMap", handle.read(), re.M) is not None
        if not is_configmap:
            notes.append(f"{os.path.basename(path)}: not a ConfigMap, so no Python is extracted from it (only .data entries are)")
            run_wftemplate_checks(linter, os.path.abspath(path), results)
            continue
        try:
            files += extract_python(os.path.abspath(path), args.env, linter, work_dir, py_dir, counter)
        except (RuntimeError, LinterUnavailable) as error:
            results.append({"stage": "render-extract", "status": "failed", "blocking": True, "reason": f"{path}: {error}", "findings": []})
    try:
        if files:
            run_python_stages(linter, files, env_dir, notes, unavailable, py_dir, results)
            run_unit_test_stage(linter, files, env_dir, py_dir, results, args.test_venv)
    except LinterUnavailable as error:
        print(f"LINTER UNAVAILABLE: {error}", file=sys.stderr)
        return 3
    results.append({"stage": "guard-pr-title", "status": "not_run", "blocking": False, "findings": [],
                    "reason": "needs the pull request diff against the non branch; PR title given: " + (args.pr_title or "none")})
    results.append({"stage": "shellcheck", "status": "not_run", "blocking": False, "findings": [],
                    "reason": "not run by this skill"})
    report = {"linter_repo": args.linter_repo, "linter_script": linter.script_path, "env": args.env, "notes": notes,
              "unavailable_tools": unavailable, "stages": results}
    print_report(report)
    if args.json_path:
        with open(args.json_path, "w", encoding="utf8") as handle:
            json.dump(report, handle, indent=2)
    return 1 if any(stage["blocking"] for stage in results) else 0


def print_report(report):
    """Print a compact human report: one line per stage, then each finding."""
    print(f"linter: {report['linter_script']}  env: {report['env']}")
    for note in report["notes"]:
        print("  note:", note)
    if report["unavailable_tools"]:
        print("  unavailable tools:", report["unavailable_tools"])
    for stage in report["stages"]:
        flag = "BLOCKING" if stage["blocking"] else "non-blocking"
        print(f"[{stage['status'].upper():11}] {stage['stage']:22} findings={len(stage['findings']):3} ({flag}) {stage['reason']}")
        for finding in stage["findings"]:
            where = f"{finding['file']}:{finding.get('yaml_line') or '?'}"
            print(f"    {finding['level']:7} {where} py:{finding.get('python_line', '-')} {finding['rule']} {finding['message'][:140]}")


if __name__ == "__main__":
    sys.exit(main())
