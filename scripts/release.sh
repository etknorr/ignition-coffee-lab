#!/usr/bin/env bash
# Releases HEAD as the next patch version when the deployed files changed.
# For a new minor or major version, push that tag by hand.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

last="$(git tag --list 'v[0-9]*.[0-9]*.[0-9]*' --sort=-version:refname | sed -n 1p)"

if [[ -z "$last" ]]; then
  next=v0.1.0
elif git diff --quiet "$last" HEAD -- roastery/services; then
  echo "No change under roastery/services since $last."
  exit 0
else
  next="${last%.*}.$((${last##*.} + 1))"
fi

echo "Releasing $next"
if [[ "${DRY_RUN:-}" == 1 ]]; then
  exit 0
fi
gh release create "$next" --target "$(git rev-parse HEAD)" --title "$next" --generate-notes
