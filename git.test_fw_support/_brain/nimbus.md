# Nimbus CLI

Nimbus is a command line interface (CLI) that gives each developer an isolated Kubernetes namespace
(Everest Sandbox) to deploy and test `cgmde.everest-helm-apps` code without affecting other developers
or the shared non-prod (evn) environment.

- Source repo: `/Users/ckuma2/SourceTree/cgmde.nimbus` on the Mac, `/workspace/cgmde.nimbus` in the Docker container
  (packages `nimbus`, `nimbus_common`; `nimbus_server` is server-side only)
- Design: [Confluence - Solution Design](https://macquarie.atlassian.net/wiki/spaces/CGMDE/pages/1078525953/Solution+Design+-+Everest+Sandboxed+Development)
- Quickstart: [Confluence - Nimbus CLI Quickstart](https://macquarie.atlassian.net/wiki/x/vMR_Rg)

```mermaid
flowchart LR
    Start([Start]) --> Install[Install CLI]
    Install --> Path[Add nimbus to PATH]
    Path --> Config[Set repo root\nand SSL cert]
    Config --> Init[Run nimbus init]
    Init --> Work[Apply, test\nor ingest]
    Work --> Done([End])

    classDef start fill:#e8f1fb,stroke:#2f5d8a,color:#102a43
    classDef action fill:#eaf7ed,stroke:#3a7d44,color:#16351b
    class Start,Done start
    class Install,Path,Config,Init,Work action
```

## Install (macOS)

### Prerequisites

| Tool | Version | Notes |
|---|---|---|
| Python | >= 3.12.1 | The installer calls `python` (not `python3`) |
| kubectl | 1.32.x recommended | For `exec`, `logs`, inspecting your namespace |
| Helm | >= 3.12 | Optional; fallback templating, DBT workflows |
| Docker | any | Optional; only for Bash unit tests |

### Steps

1. Make `python` resolve to Python 3.12.1+.
   - On this Mac `python` does not exist and `python3` is 3.11.4, so the installer fails with
     `Python is not installed...`.
   - A zsh `alias` does **not** work: `bash install_nimbus_cli.sh` runs a new shell that never sees aliases.
   - Newer versions exist in `/usr/local/bin` (`python3.12` ... `python3.15`). Use either option:

   Option A - global `python` command (used on this Mac):

   ```zsh
   mkdir -p ~/bin
   ln -sf /usr/local/bin/python3.13 ~/bin/python
   echo 'export PATH="$HOME/bin:$PATH"' >> ~/.zshrc
   exec zsh
   python -V
   ```

   Option B - project virtual environment (isolated; must `source .venv/bin/activate` in each new terminal):

   ```zsh
   cd /Users/ckuma2/SourceTree/cgmde.nimbus
   python3.13 -m venv .venv
   source .venv/bin/activate
   ```

2. Run the installer from the repo root:

   ```zsh
   cd /Users/ckuma2/SourceTree/cgmde.nimbus
   bash install_nimbus_cli.sh
   ```

   It checks the Python version, then runs `pip install -e ./nimbus_common` and `pip install -e ./nimbus`
   (falls back to `uv pip install` when pip is missing, e.g. in a uv-created venv).

3. Put the `nimbus` command on PATH. With Option A, pip installs to the user site and warns:
   `The script nimbus is installed in '/Users/ckuma2/Library/Python/3.13/bin' which is not on PATH.`

   ```zsh
   echo 'export PATH="$HOME/Library/Python/3.13/bin:$PATH"' >> ~/.zshrc
   exec zsh
   command -v nimbus
   ```

   Appending to `~/.zshrc` is permanent for new zsh terminals; `exec zsh` applies it to the current one.
   Bash scripts and GUI apps do not read `~/.zshrc`.

4. Verify: `nimbus --help`

## Install (Docker container, Linux ARM)

Checked 2026-10-27 in the `[evn]` dev container (`uname -m` = `aarch64`, user `ckuma2`).

- Default `python` is `/opt/venv/bin/python`. `/opt/venv` is owned by `root` and not writable, so the
  installer fails with `[Errno 13] Permission denied: '/opt/venv/lib/python3.12/site-packages/...'`.
  Fix: use a project venv, then run the installer.

  ```bash
  cd /workspace/cgmde.nimbus
  python -m venv .venv          # creates /workspace/cgmde.nimbus/.venv
  source .venv/bin/activate
  bash install_nimbus_cli.sh
  ```

- **Blocker:** `nimbus` then fails on start with
  `OSError: .../gotemplate/bind/template_linux.so: cannot open shared object file: No such file or directory`.
  The file exists. It is built for `x86-64`, and the container CPU is ARM (`aarch64`), so Linux cannot load it.
  `go_template.py` picks the library by operating system only (`platform.system()`), not by CPU.
- Fix options (none applied yet):
  - Build an ARM copy from `gotemplate/src` with Go (Go is not installed in the container) and load it
    when `platform.machine()` is `aarch64`.
  - Run the container as `linux/amd64`. `--platform linux/amd64` is a `docker run` flag, not a `nimbus` flag.

### Updating

The install is editable (`-e`), so `git pull` in `cgmde.nimbus` updates the CLI immediately.
Re-run `bash install_nimbus_cli.sh` only when dependencies change.

## First-time setup

```zsh
nimbus set repo_root_folder /Users/ckuma2/SourceTree/cgmde.everest-helm-apps
nimbus set ssl_cert_path /path/to/corporate-ca-bundle.pem
nimbus init                      # prompts for username and password
nimbus init -r <GEN-ACC-SECRET>  # also creates the Redshift user; required before any `nimbus ingest` command
```

- `repo_root_folder` is required by `init`, `apply`, `unit-test`, `restart-sqs`, `ingest init`,
  `ingest kafka-init` and `ingest config-init`. `ingest batch`, `ingest events` and `ingest reset-offsets` do not read it.
- `ssl_cert_path` is always required by `init`, even when `plat_api_base_url` is `http://`: `init` writes it
  into the kube config and uses it to call Grafana. Only the PlatAPI call itself skips it for `http://`.
- `init` gets namespace tokens from PlatAPI, updates your kube config, caches your namespace and username,
  looks up the latest `nimbus-sqs` image tag in Grafana (same username and password), and creates the
  Nimbus Simple Queue Service (SQS)/LocalStack pod (in-namespace S3 used for Argo workflow log archiving).
- Running `init` **without** `-r` removes the cached Redshift account, so `nimbus ingest ...` stops working
  until you run `nimbus init -r <GEN-ACC-SECRET>` again.

## Command reference

Global option: `nimbus -v <command>` enables debug logging.

| Command | Purpose |
|---|---|
| `nimbus init [-n] [-r SECRET]` | Get Elastic Kubernetes Service (EKS) tokens via PlatAPI and initialise your dev namespace. `-n` recreates the namespace (**deletes everything in it**). `-r` sends the Redshift generic account secret name to PlatAPI and caches it. |
| `nimbus apply [OPTIONS] FILE...` | Render (Go template, falls back to Helm) and apply YAML files to your namespace. |
| `nimbus unit-test FILE...` | Run unit test files. |
| `nimbus set CONFIG VALUE` | Set a config value. |
| `nimbus get CONFIG` | Print a config value. |
| `nimbus unset CONFIG` | Remove a config value. |
| `nimbus restart-sqs` | Recreate the Nimbus SQS/LocalStack Deployment, ConfigMap and Service. In-namespace S3 data not yet synced is lost. |

Command names use dashes (`unit-test`, `restart-sqs`), not underscores.

### `nimbus apply` options

| Option | Meaning |
|---|---|
| `-d`, `--disable-dependency-extraction` | Apply only the given files; do not pull in dependent YAMLs. |
| `-s`, `--disable-auto-add-s3-tokens` | Do not mount the `aws-s3-tokens` ConfigMap into workflows (needed for Everest S3 access). |
| `-e`, `--apply-env [evn\|evt\|evp]` | Which environment's code to apply (default `evn`). Sets `mutablePipelineBranch` to the chosen value; `evn` sets `mutableEnvironment=non`, `evt`/`evp` set `mutableEnvironment=prod`. |

File paths may be absolute or relative to `repo_root_folder`, and must be inside it.

```zsh
nimbus apply argo-workflows/my-app/workflow.yaml
nimbus apply -d -e evt path/a.yaml path/b.yaml
```

### `nimbus ingest` subcommands

All require `nimbus init -r <GEN-ACC-SECRET>` to have been run first.

| Command | Purpose |
|---|---|
| `nimbus ingest init [-a] [-o] [-t] [-e ENV]` | Initialise batch/events ingestion components. `-a` Optionality File Load, `-o` Orchestration, `-t` Tracking Service. |
| `nimbus ingest config-init FILE...` | Apply ingestion ConfigMap YAMLs (Kafka connector, tracking service config). |
| `nimbus ingest batch DATA_FILES LANDING_PATH [-c CTL_FILES]` | Batch ingest into Redshift. Lists are `;`-separated. `LANDING_PATH` like `/landing/SCHEMA/TABLE/`. Folders are not searched recursively. |
| `nimbus ingest kafka-init DEPLOYMENT_FILE` | Initialise a Kafka Sink Connector from its `deployment.yaml`, plus dependencies. |
| `nimbus ingest events DATA_FILES TOPIC [-t REPORT_FILES] [-o REPORT_TOPIC]` | Events ingestion into a Kafka topic, optionally with tracking reports. |
| `nimbus ingest reset-offsets GROUP TOPIC (--to-earliest\|--to-latest\|--to-offset N)` | Reset sink connector consumer offsets. Use un-prefixed names. Scale the connector down first. |

```zsh
nimbus ingest batch "data/a.csv;data/b.csv" /landing/my_schema/my_table/ -c "data/a.ctl;data/b.ctl"
```

## Config keys

| Key | Required | Meaning |
|---|---|---|
| `repo_root_folder` | Yes | Path to the `cgmde.everest-helm-apps` checkout |
| `ssl_cert_path` | Yes for `init` | Certificate authority bundle used for PlatAPI, Grafana and the kube config |
| `plat_api_base_url` | No | Override PlatAPI URL (e.g. local test PlatAPI) |

Files (base folder from `platformdirs.user_data_dir(".temp", "Nimbus")`):

| OS | Base folder |
|---|---|
| macOS | `~/Library/Application Support/.temp` |
| Linux (Docker container) | `~/.local/share/.temp` |

- Config: `<base>/Config/config.yaml`
- Cache (namespace, username, token expiry, Redshift account): `<base>/Cache`

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `Python is not installed, please install Python 3.12 or higher` | No `python` command on PATH. See Install step 1. |
| `Python 3.12.1 or higher is required` | `python` points at an older version. Re-point the symlink or venv. |
| `zsh: command not found: nimbus` after a successful install | Scripts folder not on PATH. See Install step 3. |
| `Permission denied: '/opt/venv/lib/python3.12/site-packages/...'` (Docker) | `/opt/venv` is root-owned. Use a project venv. See Install (Docker container). |
| `.../template_linux.so: cannot open shared object file` (Docker) | CPU mismatch: library is `x86-64`, container is `aarch64`. See Install (Docker container). |
| `Repository root folder not set` | `nimbus set repo_root_folder <path-to-everest-helm-apps>` |
| `Could not find ssl_cert_path in config file` | `nimbus set ssl_cert_path <ca-bundle.pem>` |
| `Redshift user has not been created in your Nimbus namespace yet` | Run `nimbus init -r <GEN-ACC-SECRET>` before `nimbus ingest ...` |
| `Filepath ... is not in the repository folder` | Apply/test files must be inside `repo_root_folder`. |
| `No such command 'unit_test'` | Use dashes: `unit-test`, `restart-sqs`, `kafka-init`, `reset-offsets`, `config-init`. |
| Expired or invalid tokens | Re-run `nimbus init` (add `-r <GEN-ACC-SECRET>` if you use `nimbus ingest`). |
