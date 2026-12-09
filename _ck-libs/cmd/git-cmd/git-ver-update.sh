#!/usr/bin/env bash
# Build and install git from kernel.org into ~/.local (Debian package git is left untouched).
# Usage:
## ./git-ver-update.sh              # install latest release
## ./git-ver-update.sh 2.55.0       # install a specific release
## ./git-ver-update.sh --list       # list available releases
# Commands used:
#   curl <kernel.org>/sha256sums.asc, <tarball>   # list releases and download the source
#   sha256sum --check                             # verify the download
#   dpkg-query -W, sudo apt-get install           # check and install build dependencies
#   tar -xzf, make all install                    # unpack, build and install into ~/.local

set -euo pipefail

BASE_URL="https://www.kernel.org/pub/software/scm/git"
PREFIX="$HOME/.local"
BUILD_DEPS=(build-essential libssl-dev libcurl4-openssl-dev zlib1g-dev libexpat1-dev gettext)
WORKDIR=""

usage() {
  sed -n '2,11p' "$0" | sed 's/^## \{0,1\}//; s/^# //'
}

print_path_hint() {
  echo "In already-open shells, run 'hash -r' so bash stops using the cached old git path."
  if [ "$(command -v git)" != "$PREFIX/bin/git" ]; then
    echo "Note: PATH resolves git to $(command -v git), not $PREFIX/bin/git. Add this to the end of ~/.bashrc:"
    echo "  export PATH=\"$PREFIX/bin:\$PATH\""
  fi
}

fetch_checksums() {
  curl -fsSL --max-time 60 "$BASE_URL/sha256sums.asc"
}

list_versions() {
  grep -oE 'git-[0-9]+\.[0-9]+\.[0-9]+\.tar\.gz$' <<<"$1" \
    | sed -E 's/^git-(.*)\.tar\.gz$/\1/' \
    | sort -uV
}

install_missing_deps() {
  local missing=() pkg
  for pkg in "${BUILD_DEPS[@]}"; do
    if ! dpkg-query -W -f='${db:Status-Status}' "$pkg" 2>/dev/null | grep -qx installed; then
      missing+=("$pkg")
    fi
  done
  if [ "${#missing[@]}" -eq 0 ]; then
    echo "Build dependencies already installed."
    return
  fi
  echo "Installing missing build dependencies: ${missing[*]}"
  sudo apt-get update
  sudo apt-get install -y --no-install-recommends "${missing[@]}"
}

main() {
  local requested="${1:-latest}"

  case "$requested" in
    -h|--help) usage; exit 0 ;;
    --list|latest) ;;
    *)
      if [[ ! "$requested" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
        echo "Error: version must look like 2.56.0 (got '$requested')." >&2
        exit 1
      fi
      ;;
  esac

  local checksums versions
  checksums="$(fetch_checksums)"
  versions="$(list_versions "$checksums")"
  if [ -z "$versions" ]; then
    echo "Error: no releases found in $BASE_URL/sha256sums.asc." >&2
    exit 1
  fi

  if [ "$requested" = "--list" ]; then
    echo "$versions"
    exit 0
  fi

  local version="$requested"
  if [ "$version" = "latest" ]; then
    version="$(tail -n 1 <<<"$versions")"
  elif ! grep -qx "$version" <<<"$versions"; then
    echo "Error: git $version is not available. Latest releases:" >&2
    tail -n 10 <<<"$versions" >&2
    exit 1
  fi

  if [ -x "$PREFIX/bin/git" ] && [ "$("$PREFIX/bin/git" --version)" = "git version $version" ]; then
    echo "git $version is already installed at $PREFIX/bin/git."
    print_path_hint
    exit 0
  fi

  install_missing_deps

  local tarball="git-$version.tar.gz"
  WORKDIR="$(mktemp -d)"
  trap 'rm -rf "$WORKDIR"' EXIT
  cd "$WORKDIR"

  echo "Downloading $tarball..."
  curl -fL --max-time 600 -o "$tarball" "$BASE_URL/$tarball"
  awk -v f="$tarball" '$2 == f' <<<"$checksums" > checksum
  test -s checksum
  sha256sum --check checksum

  tar -xzf "$tarball"
  cd "git-$version"

  local make_flags=(prefix="$PREFIX" NO_TCLTK=YesPlease)
  if ! command -v cargo >/dev/null 2>&1; then
    echo "cargo not found; building without the optional Rust components (NO_RUST)."
    make_flags+=(NO_RUST=YesPlease)
  fi

  echo "Building git $version into $PREFIX..."
  make -j"$(nproc)" "${make_flags[@]}" all
  make "${make_flags[@]}" install

  echo "Installed: $("$PREFIX/bin/git" --version)"
  print_path_hint
}

main "$@"