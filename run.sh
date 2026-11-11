#!/usr/bin/env bash

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if [[ -x "$ROOT_DIR/.venv/Scripts/python.exe" ]]; then
    PYTHON="$ROOT_DIR/.venv/Scripts/python.exe"
elif [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
    PYTHON="$ROOT_DIR/.venv/bin/python"
else
    PYTHON=python
fi

export PYTHONPATH="$ROOT_DIR/backend${PYTHONPATH:+:$PYTHONPATH}"
export CELERY_BROKER_URL="${CELERY_BROKER_URL:-${REDIS_URL:-redis://127.0.0.1:6379/0}}"

"$PYTHON" backend/app.py &
"$PYTHON" -m celery -A celery_worker.celery_app worker --loglevel=info --pool=solo &
"$PYTHON" -m celery -A celery_worker.celery_app beat --loglevel=info \
    --schedule="$ROOT_DIR/backend/celerybeat-schedule" &
npm --prefix frontend run dev -- --host 127.0.0.1 &

wait
