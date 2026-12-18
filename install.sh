#!/usr/bin/env bash
set -euo pipefail

HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

installed=0
for src in "$ROOT"/skills/*/*/; do
  [ -d "$src" ] || continue
  rel="${src#"$ROOT"/skills/}"          # e.g. media/piccoma-download/
  dst="$HERMES_HOME/skills/${rel%/}"
  mkdir -p "$(dirname "$dst")"
  rm -rf "$dst"
  cp -r "$src" "$dst"
  find "$dst" -path '*/scripts/*' -name '*.py' -exec chmod +x {} +
  echo "installed: $dst"
  installed=$((installed + 1))
done

echo
echo "$installed skill(s) installed under $HERMES_HOME/skills"
echo "load with: skill_view(name='reverse-engineering') / skill_view(name='piccoma-download')"
