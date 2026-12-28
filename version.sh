#!/usr/bin/env bash
# PlayHub's version is the first heading in frontend/CHANGELOG.md, e.g. "## 2.0.0 (2026-12-28)".
# The website, the images, the git tag and the GitHub release all get it from there.
#   ./version.sh           the version
#   ./version.sh --notes   its release notes
#   ./version.sh --check   the version, or an error if it isn't ready to be released
set -euo pipefail
cd "$(dirname "$0")"
file=frontend/CHANGELOG.md
heading=$(grep -m1 '^## ' "$file")
version=$(sed -nE 's/^## ([0-9]+\.[0-9]+\.[0-9]+) \(.+\)$/\1/p' <<<"$heading")
[ -n "$version" ] || { echo "$file: '$heading' must look like '## 2.1.0 (2027-01-31)' or '## 2.1.0 (unreleased)'" >&2; exit 1; }

notes() { awk '/^## /{n++; next} n==1' "$file"; }

case "${1:-}" in
  "") echo "$version" ;;
  --notes) notes ;;
  --check)
    grep -qE '\([0-9]{4}-[0-9]{2}-[0-9]{2}\)$' <<<"$heading" || { echo "$file: give $version its release date" >&2; exit 1; }
    notes | grep -q '^- ' || { echo "$file: $version has no release notes" >&2; exit 1; }
    echo "$version" ;;
  *) sed -n '2,7p' "$0"; exit 2 ;;
esac
