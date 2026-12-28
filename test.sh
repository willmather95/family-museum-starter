#!/bin/sh
# Runs every test. Needs Python 3.9 or newer and Node 22 or newer.
set -eu
cd "$(dirname "$0")"
export PYTHON="${PYTHON:-python3}"
export PYTHONDONTWRITEBYTECODE=1
if ! command -v node >/dev/null 2>&1; then
  echo "Node was not found, so the page and Worker tests cannot run. Install Node 22 or newer." >&2
  echo "You do not need Node to build your museum." >&2
  exit 1
fi
echo "Python: reading, privacy, output"
"$PYTHON" -m unittest discover -s tests
echo "Node: relationships, search, tree picture, login gate"
node --test tests/kin.test.cjs tests/relations.test.cjs tests/tree.test.cjs tests/page.test.cjs worker/worker.test.mjs
echo "All tests passed."
