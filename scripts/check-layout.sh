#!/usr/bin/env bash
# Fails when tracked files fall outside the layout in AGENTS.md.
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"

status=0

# reject <message>: reads offending paths on stdin.
reject() {
  local paths
  paths="$(cat)"
  if [[ -n "$paths" ]]; then
    printf '%s\n%s\n\n' "$1" "$paths" | sed '2,$s/^\(.\)/  \1/'
    status=1
  fi
}

reject "Python is only allowed in Ignition script libraries, the Pico firmware, other/ and scripts/check-jython.py:" < <(
  git ls-files -- '*.py' |
    grep -vE '^(raspberry-pi-pico|other)/|^scripts/check-jython\.py$|/projects/[^/]+/ignition/script-python/.+/code\.py$' || true
)

reject "Unexpected path under roastery/. Ignition files belong in roastery/services/ignition/:" < <(
  git ls-files -- roastery |
    grep -vE '^roastery/(services|prod)/|^roastery/(README\.md|docker-compose\.yml|\.env\.example|\.gitignore|scripts/docker-bootstrap\.sh)$' || true
)

if [[ "$status" -ne 0 ]]; then
  echo "See AGENTS.md for where each kind of change goes."
fi
exit "$status"
