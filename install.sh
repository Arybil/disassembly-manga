#!/usr/bin/env bash
set -euo pipefail

HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/skills/reverse-engineering"
DST="$HERMES_HOME/skills/software-development/reverse-engineering"

mkdir -p "$(dirname "$DST")"
rm -rf "$DST"
cp -r "$SRC" "$DST"
chmod +x "$DST/scripts/"*.py

echo "installed: $DST"
echo "load with: skill_view(name='reverse-engineering')"
