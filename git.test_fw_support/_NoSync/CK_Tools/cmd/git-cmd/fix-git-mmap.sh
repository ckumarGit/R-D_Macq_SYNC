#!/usr/bin/env bash
# Fix "mmap failed: No such device" for git repos on Mutagen/selfowner filesystems.
# Usage:
## ./fix-git-mmap.sh                  # fix current directory's repo
## ./fix-git-mmap.sh /path/to/repo    # fix a specific repo
#
# Commands used:
#   python3                                          # write packed-refs entries out as loose refs
#   mv packed-refs packed-refs.bak                   # retire the packed-refs file
#   git config --global core.packedGitWindowSize 0   # global git setting applied by this fix
#   git -C <repo> branch                             # check git works again

set -euo pipefail

REPO="${1:-.}"

if [ ! -d "$REPO/.git" ]; then
  echo "Error: '$REPO' is not a git repository root." >&2
  exit 1
fi

GIT_DIR="$REPO/.git"
PACKED_REFS="$GIT_DIR/packed-refs"

if [ ! -f "$PACKED_REFS" ]; then
  echo "No packed-refs found in $GIT_DIR — nothing to do."
  exit 0
fi

echo "Exploding packed-refs into loose refs..."

python3 - "$GIT_DIR" <<'EOF'
import os, re, sys

git_dir = sys.argv[1]
packed = open(f"{git_dir}/packed-refs").read()
count = 0

for line in packed.splitlines():
    line = line.strip()
    if not line or line.startswith('#') or line.startswith('^'):
        continue
    m = re.match(r'^([0-9a-f]{40})\s+(.+)$', line)
    if not m:
        continue
    sha, ref = m.group(1), m.group(2)
    path = os.path.join(git_dir, ref)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if not os.path.exists(path):
        with open(path, 'w') as f:
            f.write(sha + '\n')
        count += 1

print(f"  {count} loose refs written.")
EOF

mv "$PACKED_REFS" "${PACKED_REFS}.bak"
echo "  packed-refs moved to packed-refs.bak"

# Set globally so it covers all repos and doesn't require touching each repo's .git/config
git config --global core.packedGitWindowSize 0
echo "  core.packedGitWindowSize = 0 set in ~/.gitconfig (global)"

echo "Done. Testing git..."
git -C "$REPO" branch
