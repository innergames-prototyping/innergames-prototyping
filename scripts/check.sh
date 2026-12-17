#!/usr/bin/env sh
# Runs the checks of the repository. Usage: scripts/check.sh [backend|frontend]
# Without an argument it runs both. The frontend part needs `npm ci` in frontend/ first.
set -eu

ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
PART=${1:-all}
case "$PART" in
    all | backend | frontend) ;;
    *)
        echo "usage: scripts/check.sh [backend|frontend]" >&2
        exit 2
        ;;
esac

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

if [ "$PART" != frontend ]; then
    cd "$ROOT/backend"
    uv lock --check
    uv run --frozen ruff check --config pyproject.toml . ../scripts
    uv run --frozen ruff format --check --config pyproject.toml . ../scripts
    uv run --frozen mypy
    uv run --frozen pytest -q
fi

if [ "$PART" != backend ]; then
    cd "$ROOT"
    for file in tokens.css components.css; do
        if ! cmp -s "docs/design/$file" "frontend/src/styles/$file"; then
            echo "scripts/check.sh: frontend/src/styles/$file must be a copy of docs/design/$file" >&2
            exit 1
        fi
    done
    if ! command -v npm >/dev/null 2>&1; then
        echo "scripts/check.sh: npm is not installed or not on PATH (the frontend needs Node 24)" >&2
        exit 1
    fi
    if [ ! -d frontend/node_modules ]; then
        echo "scripts/check.sh: run npm ci in frontend/ first" >&2
        exit 1
    fi
    cd "$ROOT/frontend"
    npm run --silent check
fi
