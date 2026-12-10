#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

# Enable the repository's commit-msg hook (see CONTRIBUTING.md) so contributors
# don't need a separate setup step for it.
if [ "$(git config --get core.hooksPath || true)" != ".githooks" ]; then
  git config core.hooksPath .githooks
  echo "Enabled the repository's git hooks (core.hooksPath=.githooks)."
fi

echo "==> Checking Poetry lock file"
poetry check --lock

echo "==> Checking Ruff formatting"
poetry run ruff format --check --diff .

echo "==> Running Pyright"
poetry run pyright

echo "==> Running Pylint"
poetry run pylint app scripts/mint_api_key.py

echo "==> Running Bandit"
poetry run bandit -r app scripts/mint_api_key.py --exclude '*_test.py,app/conftest.py'

echo "==> Running Pytest"
poetry run pytest

echo "==> Running commit-msg hook tests"
python3 -m unittest discover -s .githooks

echo "All checks passed."
