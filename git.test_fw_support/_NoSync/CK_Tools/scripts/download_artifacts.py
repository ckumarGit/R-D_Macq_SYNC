#!/usr/bin/env python3
"""Download the output artifacts of an Argo workflow into the current directory.

Give it one or more Argo URLs. It works out which environment (evn, evt, evp)
each URL belongs to from the host name, finds a working token for that
environment (regenerating one only when needed), and downloads every output
artifact.

Accepted URLs
  Artifact URL, any depth below the node:
    https://<host>/artifact-files/<ns>/<archived-workflows|workflows>/<id>/<node>/
    https://<host>/artifact-files/<ns>/<kind>/<id>/<node>/outputs/<artifact>/<file>
  Argo UI workflow URL (all nodes that have artifacts, or the node in ?nodeId=):
    https://<host>/workflows/<ns>/<workflow>?tab=workflow
    https://<host>/archived-workflows/<ns>/<uid>

A workflow that has finished and left the cluster is found in the archive by
name automatically.

Layout (inside the folder you run it from)
  ./<artifact name>/<file>            when the URLs resolve to one node
  ./<node>/<artifact name>/<file>     when more than one node is involved
  e.g. ./current-ddl/current-ddl-..._p4.sql, ./proposed-ddl/tmp_view_remediat_....sql

Tokens (one per environment, never printed)
  Order of use for an environment E (EVN, EVT or EVP); the first that the Argo
  server accepts is used:
    1. environment variable ARGO_TOKEN_E
    2. the token file  ~/.argo/env_tokens.sh  (variable ARGO_TOKEN_E)
       (override the location with ARGO_TOKEN_FILE)
    3. environment variable ARGO_TOKEN, when ARGO_SERVER points at E
    4. ~/.argo/env.sh (written by `auto.py argowf refresh-token`), when its
       ARGO_SERVER points at E
  A token that works is saved to the token file, so each environment keeps its
  own variable and the file can be sourced. When none works, a new one is
  requested with `auto.py argowf refresh-token --force` in a private HOME, so
  your ~/.argo/env.sh is never overwritten. That needs auto.py on PATH and
  EVEQA_USER / EVEQA_PASSWORD set.

Only GET requests are made to Argo. Files that already exist with identical
content are reported as already present unless --force is given. Python
standard library only.
"""
import argparse
import filecmp
import html
import json
import os
import re
import shutil
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from subprocess import PIPE, STDOUT, Popen

ARTIFACT_URL_RE = re.compile(
    r"^(?P<origin>https?://[^/]+)/artifact-files/(?P<namespace>[^/]+)/"
    r"(?P<kind>archived-workflows|workflows)/(?P<workflow>[^/]+)/(?P<node>[^/]+)"
    r"(?:/outputs/(?P<artifact>[^/]+))?(?:/.*)?$"
)
UI_URL_RE = re.compile(
    r"^(?P<origin>https?://[^/]+)/(?P<kind>archived-workflows|workflows)/"
    r"(?P<namespace>[^/]+)/(?P<workflow>[^/]+)/?$"
)
ENVIRONMENT_RE = re.compile(r"\.(evn|evt|evp)\.")
EXPORT_RE = re.compile(r"""^\s*export\s+(\w+)=(?:"([^"]*)"|'([^']*)'|(\S*))\s*$""")
HREF_RE = re.compile(r'<a href="([^"]+)">')
VALIDATION_PATH = "/api/v1/archived-workflows?listOptions.limit=1"
DEFAULT_TOKEN_FILE = os.path.join("~", ".argo", "env_tokens.sh")
DEFAULT_ENV_SH = os.path.join("~", ".argo", "env.sh")
ATTEMPTS = 3
TIMEOUT_SECONDS = 120
REFRESH_TIMEOUT_SECONDS = 300
CHUNK_BYTES = 1024 * 1024
DEFAULT_LOG_NAME = "main.log"


class DownloadError(Exception):
    """Raised for a problem the user can act on (bad URL, token, HTTP error)."""


class AuthError(DownloadError):
    """The server refused the token (HTTP 401 or 403)."""


class NotFoundError(DownloadError):
    """The server answered HTTP 404."""


# ---------------------------------------------------------------------------
# URLs and environments
# ---------------------------------------------------------------------------
def environment_of(host_or_url):
    """Return evn, evt or evp from a host name or URL, or raise."""
    match = ENVIRONMENT_RE.search(host_or_url)
    if match is None:
        raise DownloadError(
            f"Cannot tell the environment (evn, evt or evp) from the host in {host_or_url[:100]}"
        )
    return match.group(1)


def parse_url(url):
    """Extract what is needed from an Argo artifact URL or workflow page URL.

    Args:
        url: Artifact-files URL (any depth) or UI workflow URL.

    Returns:
        Dict with origin, namespace, kind, workflow (uid for archived
        workflows, name for live ones), node (None when not in the URL),
        artifact (None when not in the URL) and environment (evn, evt, evp).

    Raises:
        DownloadError: When the URL is not an Argo URL of a known shape or the
            environment cannot be told from the host name.
    """
    parsed = urllib.parse.urlsplit(url.strip())
    bare = urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, "", ""))
    match = ARTIFACT_URL_RE.match(bare)
    info = None
    if match is not None:
        info = match.groupdict()
    else:
        match = UI_URL_RE.match(bare)
        if match is not None:
            node_ids = urllib.parse.parse_qs(parsed.query).get("nodeId") or [None]
            info = dict(match.groupdict(), node=node_ids[0], artifact=None)
    if info is None:
        raise DownloadError(
            f"Not a recognised Argo URL: {url.strip()[:140]}\n"
            "  expected https://<host>/artifact-files/<ns>/<archived-workflows|workflows>/<id>/<node>/...\n"
            "       or  https://<host>/<archived-workflows|workflows>/<ns>/<workflow>"
        )
    info["environment"] = environment_of(info["origin"])
    return info


# ---------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------
def open_url(url, token):
    """Open a URL with retries; return the response. Raises DownloadError."""
    last_error = "unknown error"
    for attempt in range(1, ATTEMPTS + 1):
        request = urllib.request.Request(url, headers={"Authorization": token})
        try:
            return urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS)  # noqa: S310
        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                raise AuthError(f"HTTP {error.code} from the Argo server: the token was refused.") from error
            if error.code == 404:
                raise NotFoundError(f"HTTP 404: not found: {url}") from error
            last_error = f"HTTP {error.code}"
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last_error = f"{type(error).__name__}: {error}"
        if attempt < ATTEMPTS:
            time.sleep(2 * attempt)
    raise DownloadError(f"Download failed after {ATTEMPTS} attempts ({last_error}): {url}")


def read_text(url, token):
    with open_url(url, token) as response:
        return response.read().decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------
# Tokens: one per environment
# ---------------------------------------------------------------------------
def as_bearer(token):
    """Normalise a token to 'Bearer <value>'."""
    token = token.strip().strip('"').strip("'").strip()
    if not token:
        return ""
    return token if token.startswith("Bearer ") else f"Bearer {token}"


def read_exports(path):
    """Return {variable: value} from the `export NAME="value"` lines of a shell file."""
    values = {}
    try:
        with open(os.path.expanduser(path), encoding="utf-8") as handle:
            for line in handle:
                match = EXPORT_RE.match(line)
                if match:
                    values[match.group(1)] = next(group for group in match.groups()[1:] if group is not None)
    except OSError:
        return {}
    return values


def token_file_path():
    return os.path.expanduser(os.environ.get("ARGO_TOKEN_FILE") or DEFAULT_TOKEN_FILE)


def save_token(environment, token):
    """Store the token as ARGO_TOKEN_<ENV> in the token file (mode 600), keeping the other environments."""
    path = token_file_path()
    values = {name: value for name, value in read_exports(path).items() if name.startswith("ARGO_TOKEN_")}
    values[f"ARGO_TOKEN_{environment.upper()}"] = as_bearer(token)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    lines = [
        "#!/bin/bash",
        "# One Argo token per environment. Maintained by download_artifacts.py; source it to use them.",
    ] + [f'export {name}="{values[name]}"' for name in sorted(values)]
    partial = f"{path}.tmp"
    descriptor = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")
    os.replace(partial, path)
    os.chmod(path, 0o600)


def candidate_tokens(environment):
    """Return [(source, token)] for the environment, best first, without duplicates."""
    variable = f"ARGO_TOKEN_{environment.upper()}"
    found = [
        (f"environment variable {variable}", os.environ.get(variable, "")),
        (f"token file {token_file_path()}", read_exports(token_file_path()).get(variable, "")),
    ]
    server_env = os.environ.get("ARGO_SERVER", "")
    if os.environ.get("ARGO_TOKEN") and ENVIRONMENT_RE.search(server_env) and environment_of(server_env) == environment:
        found.append(("environment variable ARGO_TOKEN", os.environ["ARGO_TOKEN"]))
    env_sh = read_exports(DEFAULT_ENV_SH)
    env_sh_server = env_sh.get("ARGO_SERVER", "")
    if env_sh.get("ARGO_TOKEN") and ENVIRONMENT_RE.search(env_sh_server) and environment_of(env_sh_server) == environment:
        found.append(("~/.argo/env.sh", env_sh["ARGO_TOKEN"]))
    unique = []
    for source, token in found:
        token = as_bearer(token)
        if token and token not in [existing for _source, existing in unique]:
            unique.append((source, token))
    return unique


def token_works(origin, token):
    """True when the Argo server accepts the token; False on 401/403; raises on other errors."""
    try:
        with open_url(origin + VALIDATION_PATH, token):
            return True
    except AuthError:
        return False


def regenerate_token(environment, origin):
    """Request a new token for the environment with auto.py in a private HOME and return it."""
    auto = shutil.which("auto.py")
    if auto is None:
        raise DownloadError(
            f"No working {environment} token, and auto.py was not found on PATH to create one. "
            f"Set ARGO_TOKEN_{environment.upper()} or run `auto.py argowf refresh-token` for {environment}."
        )
    split = urllib.parse.urlsplit(origin)
    private_home = tempfile.mkdtemp(prefix=f"argo-token-{environment}-")
    try:
        child_env = {key: value for key, value in os.environ.items() if key != "ARGO_TOKEN"}
        child_env["HOME"] = private_home
        child_env["ARGO_SERVER"] = f"{split.hostname}:{split.port or 443}"
        process = Popen([auto, "argowf", "refresh-token", "--force"], stdout=PIPE, stderr=STDOUT, text=True, env=child_env)
        try:
            output, _ = process.communicate(timeout=REFRESH_TIMEOUT_SECONDS)
        except Exception:
            process.kill()
            process.communicate()
            raise DownloadError(f"Creating a {environment} token timed out after {REFRESH_TIMEOUT_SECONDS}s.") from None
        token = as_bearer(read_exports(os.path.join(private_home, ".argo", "env.sh")).get("ARGO_TOKEN", ""))
        if process.returncode != 0 or not token:
            last_line = [line for line in (output or "").splitlines() if line.strip()][-1:] or ["no output"]
            raise DownloadError(
                f"Creating a {environment} token failed (exit {process.returncode}): {last_line[0][:200]}. "
                "Check that EVEQA_USER and EVEQA_PASSWORD are set."
            )
        return token
    finally:
        shutil.rmtree(private_home, ignore_errors=True)


def ensure_token(environment, origin, report):
    """Return a token the Argo server accepts for the environment, regenerating only if none works."""
    for source, token in candidate_tokens(environment):
        if token_works(origin, token):
            report(f"  token {environment}: valid ({source})")
            if source != f"token file {token_file_path()}":
                save_token(environment, token)
                report(f"  token {environment}: saved to {token_file_path()} as ARGO_TOKEN_{environment.upper()}")
            return token
        report(f"  token {environment}: not accepted ({source})")
    report(f"  token {environment}: none works, creating a new one ...")
    token = regenerate_token(environment, origin)
    if not token_works(origin, token):
        raise DownloadError(f"A new {environment} token was created but the server does not accept it.")
    save_token(environment, token)
    report(f"  token {environment}: new token created and saved to {token_file_path()} as ARGO_TOKEN_{environment.upper()}")
    return token


# ---------------------------------------------------------------------------
# Workflow records and artifacts
# ---------------------------------------------------------------------------
def workflow_api_url(info):
    if info["kind"] == "archived-workflows":
        return f"{info['origin']}/api/v1/archived-workflows/{info['workflow']}"
    return f"{info['origin']}/api/v1/workflows/{info['namespace']}/{info['workflow']}"


def find_archived(info, token):
    """Find the archived record of a workflow that is no longer live; return an updated info dict."""
    query = urllib.parse.urlencode({
        "namespace": info["namespace"], "namePrefix": info["workflow"], "listOptions.limit": 10,
    })
    page = json.loads(read_text(f"{info['origin']}/api/v1/archived-workflows?{query}", token))
    for item in page.get("items") or []:
        if item["metadata"]["name"] == info["workflow"]:
            return dict(info, kind="archived-workflows", workflow=item["metadata"]["uid"])
    raise DownloadError(
        f"Workflow {info['workflow']} is neither live nor archived on {info['origin']}."
    )


def load_workflow(info, token, report):
    """Return (info, workflow record); falls back to the archive when the workflow is no longer live."""
    try:
        return info, json.loads(read_text(workflow_api_url(info), token))
    except NotFoundError:
        if info["kind"] != "workflows":
            raise
        info = find_archived(info, token)
        report(f"  note: the workflow is no longer live; using its archived record ({info['workflow']})")
        return info, json.loads(read_text(workflow_api_url(info), token))


def node_artifacts(node_record):
    """Return {artifact name: file name hint} for a node record."""
    found = {}
    for artifact in (node_record.get("outputs") or {}).get("artifacts") or []:
        path = artifact.get("path") or ""
        found[artifact["name"]] = os.path.basename(path.rstrip("/")) if path else ""
    return found


def safe_name(name):
    """Return a plain file or folder name, or raise when it could escape the target folder."""
    cleaned = urllib.parse.unquote(html.unescape(name))
    if not cleaned or cleaned in (".", "..") or "/" in cleaned or "\\" in cleaned or "\x00" in cleaned:
        raise DownloadError(f"Refusing unsafe name from the server: {name!r}")
    return cleaned


def list_directory(url, token):
    """Return the entries of an artifact-files directory listing (names, '/'-suffixed for folders)."""
    entries = []
    for href in HREF_RE.findall(read_text(url, token)):
        if href in ("..", "../"):
            continue
        entries.append(href[2:] if href.startswith("./") else href)
    return entries


def save(url, destination, token, force):
    """Stream one file to destination.

    Returns:
        Tuple (status, size). Status is "downloaded" or "skipped" (the file
        already exists with identical content). A file is skipped without
        downloading when the server states its size and it matches; when the
        server gives no size, the file is fetched and compared with the copy on
        disk.
    """
    os.makedirs(os.path.dirname(destination) or ".", exist_ok=True)
    with open_url(url, token) as response:
        expected = response.headers.get("Content-Length")
        exists = os.path.isfile(destination)
        if not force and expected is not None and exists and os.path.getsize(destination) == int(expected):
            return "skipped", int(expected)
        partial = destination + ".part"
        written = 0
        with open(partial, "wb") as handle:
            while True:
                chunk = response.read(CHUNK_BYTES)
                if not chunk:
                    break
                handle.write(chunk)
                written += len(chunk)
        if expected is not None and written != int(expected):
            os.remove(partial)
            raise DownloadError(f"Incomplete download ({written} of {expected} bytes): {url}")
    if not force and exists and os.path.getsize(destination) == written and filecmp.cmp(partial, destination, shallow=False):
        os.remove(partial)
        return "skipped", written
    os.replace(partial, destination)
    return "downloaded", written


def download_directory(url, target, token, force, counts):
    """Download a directory artifact (and sub-folders) into target. Returns the file count."""
    total = 0
    for entry in list_directory(url, token):
        name = safe_name(entry.rstrip("/"))
        quoted = urllib.parse.quote(name)
        if entry.endswith("/"):
            total += download_directory(f"{url}{quoted}/", os.path.join(target, name), token, force, counts)
            continue
        status, size = save(f"{url}{quoted}", os.path.join(target, name), token, force)
        counts[status] += 1
        counts["bytes"] += size if status == "downloaded" else 0
        total += 1
    return total


def download_artifact(info, node, artifact, file_hint, root, token, force, counts):
    """Download one artifact (directory or single file) under root/<artifact>/."""
    base = f"{info['origin']}/artifact-files/{info['namespace']}/{info['kind']}/{info['workflow']}/{node}/outputs/"
    quoted = urllib.parse.quote(safe_name(artifact))
    target = os.path.join(root, safe_name(artifact))
    try:
        entries = list_directory(f"{base}{quoted}/", token)
    except AuthError:
        raise
    except DownloadError:
        entries = []  # not a directory artifact (some routes answer 500/404 for a file); try it as a file
    if entries:
        return download_directory(f"{base}{quoted}/", target, token, force, counts)
    name = safe_name(file_hint) if file_hint else DEFAULT_LOG_NAME
    status, size = save(f"{base}{quoted}", os.path.join(target, name), token, force)
    counts[status] += 1
    counts["bytes"] += size if status == "downloaded" else 0
    return 1


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------
def read_urls(arguments):
    """URLs from the command line, else standard input (one per line)."""
    urls = [url for url in arguments if url.strip()]
    if urls:
        return urls
    if sys.stdin.isatty():
        print("Paste Argo URL(s), one per line; finish with an empty line:", file=sys.stderr)
    collected = []
    for line in sys.stdin:
        if not line.strip():
            if collected:
                break
            continue
        collected.append(line.strip())
    return collected


def say(message):
    print(message, flush=True)


def plan_targets(urls, tokens):
    """Resolve the URLs to a list of (info, node, artifacts) targets, one per node."""
    requested = {}
    for url in urls:
        info = parse_url(url)
        key = (info["origin"], info["namespace"], info["kind"], info["workflow"])
        entry = requested.setdefault(key, {"info": info, "nodes": {}, "whole": False})
        if info["node"]:
            entry["nodes"].setdefault(info["node"], set())
            if info["artifact"]:
                entry["nodes"][info["node"]].add(urllib.parse.unquote(info["artifact"]))
        else:
            entry["whole"] = True
    targets = []
    for entry in requested.values():
        info = entry["info"]
        token = tokens(info["environment"], info["origin"])
        say(f"Workflow: {info['workflow']}  [{info['environment']}]")
        try:
            info, workflow = load_workflow(info, token, say)
            nodes = (workflow.get("status") or {}).get("nodes") or {}
        except AuthError:
            raise
        except DownloadError as error:
            if entry["whole"] or not entry["nodes"]:
                raise
            say(f"  note: the workflow record could not be read ({error}); using the URL's artifacts only")
            nodes = {}
        wanted = dict(entry["nodes"])
        if entry["whole"]:
            for node_id, record in nodes.items():
                if node_artifacts(record):
                    wanted.setdefault(node_id, set())
        for node_id, from_url in wanted.items():
            if nodes and node_id not in nodes:
                raise DownloadError(f"Node {node_id} was not found in workflow {info['workflow']}.")
            artifacts = node_artifacts(nodes.get(node_id) or {})
            for name in from_url:
                artifacts.setdefault(name, "")
            targets.append((info, node_id, artifacts))
    return targets


def run(urls, root, force):
    """Download everything the URLs point to. Returns the exit code."""
    if not urls:
        raise DownloadError("No URL given.")
    cache = {}

    def tokens(environment, origin):
        if environment not in cache:
            cache[environment] = ensure_token(environment, origin, say)
        return cache[environment]

    targets = plan_targets(urls, tokens)
    if not targets:
        raise DownloadError("No node with output artifacts was found.")
    exit_code = 0
    for info, node_id, artifacts in targets:
        token = tokens(info["environment"], info["origin"])
        target_root = root if len(targets) == 1 else os.path.join(root, node_id)
        say(f"Node: {node_id}")
        counts = {"downloaded": 0, "skipped": 0, "bytes": 0}
        for name, file_hint in artifacts.items():
            try:
                files = download_artifact(info, node_id, name, file_hint, target_root, token, force, counts)
                say(f"  {name}: {files} file(s) -> {os.path.join(target_root, name)}")
            except AuthError:
                raise
            except DownloadError as error:
                exit_code = 1
                print(f"  {name}: FAILED: {error}", file=sys.stderr)
        say(f"  done: {counts['downloaded']} downloaded ({counts['bytes']:,} bytes), {counts['skipped']} already present")
    return exit_code


def main():
    parser = argparse.ArgumentParser(
        description="Download the output artifacts of an Argo workflow (evn, evt or evp) into the current directory.",
    )
    parser.add_argument("urls", nargs="*", help="Argo artifact or workflow URL(s). Read from stdin when omitted.")
    parser.add_argument("--force", action="store_true", help="Download again even when identical files exist.")
    arguments = parser.parse_args()
    try:
        return run(read_urls(arguments.urls), os.getcwd(), arguments.force)
    except DownloadError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
