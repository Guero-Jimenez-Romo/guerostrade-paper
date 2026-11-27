#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export GUEROSTRADE_MODO="${GUEROSTRADE_MODO:-paper}"
if [ "$GUEROSTRADE_MODO" != paper ]; then
    printf '%s\n' 'GuerosTrade solo admite ejecución Paper.' >&2
    exit 1
fi
if [ ! -x .venv-paper/bin/python ]; then
    python3.12 -m venv .venv-paper
fi
.venv-paper/bin/python -m pip install -r paper/requirements.txt
npm --prefix paper/ui ci
npm --prefix paper/ui run build
exec .venv-paper/bin/python -m paper.servidor --puerto "${1:-18767}"
