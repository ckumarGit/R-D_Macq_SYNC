#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
CERT_SRC="${SCRIPT_DIR}/certs"

# ============================================================
# 1. CA Certificates
# ============================================================

if [ -f "${CERT_SRC}/ca-bundle.crt" ]; then
    sudo cp "${CERT_SRC}/ca-bundle.crt" /ca-bundle.crt
    sudo mkdir -p /usr/local/share/ca-certificates/macquarie
    sudo cp /ca-bundle.crt /usr/local/share/ca-certificates/macquarie/Macquarie-CA-Bundle.crt
    sudo update-ca-certificates
fi

if [ -f "${CERT_SRC}/internet_bundle.pem" ]; then
    sudo cp "${CERT_SRC}/internet_bundle.pem" /internet_bundle.pem
fi

if [ -f "${CERT_SRC}/openssl.cnf" ]; then
    sudo cp "${CERT_SRC}/openssl.cnf" /etc/ssl/openssl.cnf
    sudo chmod 644 /etc/ssl/openssl.cnf
fi

CURL_CACERT=""
if [ -f /internet_bundle.pem ]; then
    CURL_CACERT="--cacert /internet_bundle.pem"
fi

echo "CA certificates installed."

# ============================================================
# 2. APT system packages
# ============================================================

sudo apt-get update
sudo apt-get install -y --no-install-recommends \
    build-essential file dos2unix bzip2 vim jq bc \
    postgresql-client procps ca-certificates gnupg ripgrep tmux \
    libxcursor1 libgtk-3-0 libgdk-pixbuf2.0-0 \
    libpangocairo-1.0-0 libcairo-gobject2 \
    librsvg2-bin
sudo apt-get clean
sudo rm -rf /var/lib/apt/lists/*

echo "APT packages installed."

# ============================================================
# 3. CLI tools
# ============================================================

ARCH=$(uname -m)
if [ "$ARCH" = "aarch64" ]; then
    BIN_ARCH="aarch64"; GH_ARCH="arm64"; HELM_ARCH="arm64"; HADOLINT_ARCH="arm64"; TRIVY_ARCH="ARM64"
else
    BIN_ARCH="x86_64"; GH_ARCH="amd64"; HELM_ARCH="amd64"; HADOLINT_ARCH="x86_64"; TRIVY_ARCH="64bit"
fi

DOCKER_VERSION="${DOCKERVERSION:-26.1.4}"
DOCKER_COMPOSE_VERSION="${DOCKERCOMPOSEVERSION:-2.24.1}"
GH_VERSION="${GHVERSION:-2.90.0}"
HELM_VERSION="${HELMVERSION:-3.18.1}"
ARGO_VERSION="${ARGOVERSION:-3.4.11}"
ARGOCD_VERSION="${ARGOCDVERSION:-v2.13.6}"
HADOLINT_VERSION="${HADOLINTVERSION:-2.14.0}"
TRIVY_VERSION="${TRIVYVERSION:-0.70.0}"
YQ_VERSION="${YQVERSION:-4.45.1}"
KUBECTL_VERSION="${KUBECTLVERSION:-1.32.8}"
KUBECTL_VERSION="${KUBECTL_VERSION#v}"  # strip an optional leading 'v' — the URL below adds it

if ! command -v docker &>/dev/null; then
    curl -fsSL ${CURL_CACERT} "https://download.docker.com/linux/static/stable/${BIN_ARCH}/docker-${DOCKER_VERSION}.tgz" -o /tmp/docker.tgz
    tar -xzf /tmp/docker.tgz -C /tmp
    sudo cp /tmp/docker/docker /usr/local/bin/
    sudo chmod +x /usr/local/bin/docker
    rm -rf /tmp/docker /tmp/docker.tgz
fi

if ! command -v docker-compose &>/dev/null; then
    curl -fsSL ${CURL_CACERT} "https://github.com/docker/compose/releases/download/v${DOCKER_COMPOSE_VERSION}/docker-compose-linux-${BIN_ARCH}" -o /tmp/docker-compose
    sudo mv /tmp/docker-compose /usr/local/bin/docker-compose
    sudo chmod +x /usr/local/bin/docker-compose
fi

if ! command -v gh &>/dev/null; then
    curl -fsSL ${CURL_CACERT} "https://github.com/cli/cli/releases/download/v${GH_VERSION}/gh_${GH_VERSION}_linux_${GH_ARCH}.tar.gz" -o /tmp/gh.tar.gz
    tar -xzf /tmp/gh.tar.gz -C /tmp
    sudo mv /tmp/gh_${GH_VERSION}_linux_${GH_ARCH}/bin/gh /usr/local/bin/gh
    sudo chmod +x /usr/local/bin/gh
    rm -rf /tmp/gh.tar.gz /tmp/gh_${GH_VERSION}_linux_${GH_ARCH}
fi

if ! command -v helm &>/dev/null; then
    curl -fsSL ${CURL_CACERT} "https://get.helm.sh/helm-v${HELM_VERSION}-linux-${HELM_ARCH}.tar.gz" | tar -xz -C /tmp
    sudo mv /tmp/linux-${HELM_ARCH}/helm /usr/local/bin/helm
    rm -rf /tmp/linux-${HELM_ARCH}
fi

if ! command -v argo &>/dev/null; then
    curl -fsSL ${CURL_CACERT} "https://github.com/argoproj/argo-workflows/releases/download/v${ARGO_VERSION}/argo-linux-${HELM_ARCH}.gz" -o /tmp/argo.gz
    gunzip /tmp/argo.gz
    chmod +x /tmp/argo
    sudo mv /tmp/argo /usr/local/bin/argo
fi

if ! command -v argocd &>/dev/null; then
    curl -fsSL ${CURL_CACERT} \
      "https://github.com/argoproj/argo-cd/releases/download/${ARGOCD_VERSION}/argocd-linux-${HELM_ARCH}" \
      -o /tmp/argocd
    chmod +x /tmp/argocd
    sudo mv /tmp/argocd /usr/local/bin/argocd
fi

if ! command -v kubectl &>/dev/null; then
    curl -fsSL ${CURL_CACERT} "https://dl.k8s.io/release/v${KUBECTL_VERSION}/bin/linux/${GH_ARCH}/kubectl" -o /tmp/kubectl
    chmod +x /tmp/kubectl
    sudo mv /tmp/kubectl /usr/local/bin/kubectl
fi

if ! command -v hadolint &>/dev/null; then
    curl -fsSL ${CURL_CACERT} "https://github.com/hadolint/hadolint/releases/download/v${HADOLINT_VERSION}/hadolint-Linux-${HADOLINT_ARCH}" -o /tmp/hadolint
    sudo mv /tmp/hadolint /usr/local/bin/hadolint
    sudo chmod +x /usr/local/bin/hadolint
fi

if ! command -v trivy &>/dev/null; then
    curl -fsSL ${CURL_CACERT} "https://github.com/aquasecurity/trivy/releases/download/v${TRIVY_VERSION}/trivy_${TRIVY_VERSION}_Linux-${TRIVY_ARCH}.tar.gz" -o /tmp/trivy.tar.gz
    tar -xzf /tmp/trivy.tar.gz -C /tmp trivy
    sudo mv /tmp/trivy /usr/local/bin/trivy
    sudo chmod +x /usr/local/bin/trivy
    rm -f /tmp/trivy.tar.gz
fi

if ! command -v yq &>/dev/null || ! yq --version 2>&1 | grep -q "mikefarah"; then
    curl -fsSL ${CURL_CACERT} "https://github.com/mikefarah/yq/releases/download/v${YQ_VERSION}/yq_linux_${GH_ARCH}" -o /tmp/yq
    sudo mv /tmp/yq /usr/local/bin/yq
    sudo chmod +x /usr/local/bin/yq
fi

echo "CLI tools installed."

# ============================================================
# 4. Python requirements — installed into the base image's own interpreter,
#    root-owned and shared by every user of this container. This Feature
#    already runs as root, so no venv/chown is needed here. Fast-moving,
#    per-container-create overlays (eveqa-tools, nimbus) are installed later
#    by postCreateCommand via sudo into this same shared site — see
#    setup.d/eveqa-tools.sh.
# ============================================================

if [ -n "${DEXD_PIP_CONFIG_FILE:-}" ] && [ -f "${DEXD_PIP_CONFIG_FILE}" ]; then
    export PIP_CONFIG_FILE="${DEXD_PIP_CONFIG_FILE}"
fi
# uv does not read PIP_CONFIG_FILE (see UV_MIRROR_ARGS below), so the requirements.txt
# install loses the 120s timeout floor that file sets for pip. Restore it explicitly.
export UV_HTTP_TIMEOUT=120

# Direct access to pypi.org is blocked on the corporate network during the
# devcontainer Feature build step (dexd's PIP_INDEX_URL/pip.conf wiring only
# applies at container runtime, via postStartCommand, too late for this
# script). Use Macquarie's Artifactory PyPI mirror as the primary index
# instead of pypi.org, which times out on every retry rather than failing fast.
#
# These must come AFTER the `install` subcommand: --index-url/--extra-index-url
# are install-command options, not general pip options, so `pip --index-url ...
# install` fails with "no such option: --index-url".
ARTIFACTORY_PYPI_HOST="artifactory.devtools.syd.c1.macquarie.com"
PIP_MIRROR_ARGS=(
    --trusted-host "${ARTIFACTORY_PYPI_HOST}"
    --index-url "https://${ARTIFACTORY_PYPI_HOST}/artifactory/api/pypi/pypi-package-index/simple"
    --extra-index-url "https://${ARTIFACTORY_PYPI_HOST}/artifactory/api/pypi/pypi-remote/simple"
    --extra-index-url "https://${ARTIFACTORY_PYPI_HOST}/artifactory/api/pypi/shared-pypi/simple"
)
# uv accepts --trusted-host only as a silent pip-compat no-op — it does not error, it
# just has no effect; --allow-insecure-host is the flag that actually takes effect.
# Kept as a separate array because the bootstrap install below stays on pip (uv can't
# install itself).
# uv's default --index-strategy is first-index: it resolves a package name against
# the first configured index that has ANY version of it and never checks the others,
# unlike pip which searches all configured indexes for the best version. With 3
# indexes configured below, that can fail to resolve a version pip would have found.
# unsafe-best-match restores pip-equivalent cross-index resolution.
UV_MIRROR_ARGS=(
    --allow-insecure-host "${ARTIFACTORY_PYPI_HOST}"
    --index-strategy unsafe-best-match
    --index-url "https://${ARTIFACTORY_PYPI_HOST}/artifactory/api/pypi/pypi-package-index/simple"
    --extra-index-url "https://${ARTIFACTORY_PYPI_HOST}/artifactory/api/pypi/pypi-remote/simple"
    --extra-index-url "https://${ARTIFACTORY_PYPI_HOST}/artifactory/api/pypi/shared-pypi/simple"
)

python3 -m pip install "${PIP_MIRROR_ARGS[@]}" --upgrade pip uv

if [ -f "${SCRIPT_DIR}/requirements.txt" ]; then
    python3 -m uv pip install --system "${UV_MIRROR_ARGS[@]}" \
        --allow-insecure-host github.com \
        --allow-insecure-host codeload.github.com \
        -r "${SCRIPT_DIR}/requirements.txt"
fi

# python3/pip are individually symlinked into /usr/local/bin by the base image's own
# python Feature — that base interpreter's real scripts directory itself is not on
# PATH. Follow the same convention for every console script (dbt, jupyter, and later
# auto/configure-bashrc/nimbus in eveqa-tools.sh) rather than adding a new PATH entry.
SCRIPTS_DIR="$(python3 -c 'import sysconfig; print(sysconfig.get_path("scripts"))')"
for f in "${SCRIPTS_DIR}"/*; do
    sudo ln -sf "$f" /usr/local/bin/
done

echo "Python environment installed."
