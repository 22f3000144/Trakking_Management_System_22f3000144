#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

if [[ -x "$ROOT_DIR/.venv/Scripts/python.exe" ]]; then
    PYTHON="$ROOT_DIR/.venv/Scripts/python.exe"
elif [[ -x "$ROOT_DIR/.venv/bin/python" ]]; then
    PYTHON="$ROOT_DIR/.venv/bin/python"
else
    echo "ERROR: Project virtualenv Python was not found in .venv." >&2
    echo "Create it and install backend requirements before running this script." >&2
    exit 1
fi

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
    echo "ERROR: Node.js and npm are required to run the frontend." >&2
    exit 1
fi

if [[ ! -d "$ROOT_DIR/frontend/node_modules" ]]; then
    echo "ERROR: Frontend dependencies are missing. Run 'npm ci' in frontend/ first." >&2
    exit 1
fi

export PYTHONPATH="$ROOT_DIR/backend${PYTHONPATH:+:$PYTHONPATH}"
export CELERY_BROKER_URL="${CELERY_BROKER_URL:-${REDIS_URL:-redis://127.0.0.1:6379/0}}"

echo "Checking backend dependencies and Celery broker..."
"$PYTHON" -c '
import os
import app
import celery_worker
from kombu import Connection

url = os.environ["CELERY_BROKER_URL"]
connection = Connection(url)
connection.connect()
connection.release()
print(f"Celery broker is reachable: {url}")
' || {
    echo "ERROR: Backend dependency import or Redis broker check failed." >&2
    echo "Start a compatible Redis server and install backend/req.txt dependencies." >&2
    exit 1
}

declare -a PIDS=()

cleanup() {
    local pid
    trap - EXIT INT TERM
    for pid in "${PIDS[@]}"; do
        if kill -0 "$pid" 2>/dev/null; then
            kill "$pid" 2>/dev/null || true
        fi
    done
    for pid in "${PIDS[@]}"; do
        wait "$pid" 2>/dev/null || true
    done
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

echo "Starting Flask API at http://127.0.0.1:5000"
"$PYTHON" backend/app.py &
PIDS+=("$!")

echo "Starting Celery worker..."
"$PYTHON" -m celery -A celery_worker.celery_app worker --loglevel=info --pool=solo &
PIDS+=("$!")

echo "Starting Celery Beat..."
"$PYTHON" -m celery -A celery_worker.celery_app beat --loglevel=info \
    --schedule="$ROOT_DIR/backend/celerybeat-schedule" &
PIDS+=("$!")

echo "Starting Vue frontend at http://localhost:5173"
npm --prefix frontend run dev -- --host 127.0.0.1 &
PIDS+=("$!")

echo "All services started. Press Ctrl+C to stop the services started by this script."
set +e
wait -n "${PIDS[@]}"
STATUS=$?
set -e

if [[ "$STATUS" -eq 0 ]]; then
    echo "ERROR: A service exited unexpectedly." >&2
else
    echo "ERROR: A service exited with status $STATUS." >&2
fi
exit 1
