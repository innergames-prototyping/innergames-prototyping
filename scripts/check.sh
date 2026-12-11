#!/usr/bin/env sh
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)

cd "$ROOT"
adr_context=$(ls context/decisions)
adr_docs=$(ls docs/decisions | grep -vx meta.json || true)
if [ "$adr_context" != "$adr_docs" ]; then
    echo "scripts/check.sh: context/decisions/ and docs/decisions/ must hold the same files (see .claude/rules/adr-pairs.md)" >&2
    for f in $adr_context; do
        [ -e "docs/decisions/$f" ] || echo "  only in context/decisions/: $f" >&2
    done
    for f in $adr_docs; do
        [ -e "context/decisions/$f" ] || echo "  only in docs/decisions/: $f" >&2
    done
    exit 1
fi

if ! command -v uv >/dev/null 2>&1; then
    echo "scripts/check.sh: uv is not installed or not on PATH" >&2
    exit 1
fi

cd "$ROOT/backend"
uv lock --check
uv run --frozen ruff check --config pyproject.toml . ../scripts
uv run --frozen ruff format --check --config pyproject.toml . ../scripts
uv run --frozen mypy
uv run --frozen pytest -q
