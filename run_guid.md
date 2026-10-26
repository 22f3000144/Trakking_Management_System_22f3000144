# Running the application

## Run all services with Bash

From Git Bash, WSL, or another Bash shell at the project root, run:

```bash
bash ./run.sh
```

The script checks that the project Python environment and frontend dependencies exist and that the configured Redis broker is reachable before starting Flask, the Celery worker, Celery Beat, and Vite. It stops the services it started when you press Ctrl+C or when one of them exits. Redis must already be running. To use a non-default Redis or SMTP server, export `REDIS_URL` and the `MAIL_*` variables in that Bash terminal before running the script.

Install dependencies first if needed:

```bash
./.venv/Scripts/python.exe -m pip install -r ./backend/req.txt
cd frontend && npm ci
```

On Linux/WSL, use `./.venv/bin/python` instead of `./.venv/Scripts/python.exe` when creating or installing into the virtual environment.

## Run services separately in PowerShell

Open four PowerShell terminals from the project root and run one command group in each.
These activation commands are for PowerShell. If your terminal prompt is Bash (for example, Git Bash or WSL), switch it to PowerShell before running them; Bash cannot execute `Activate.ps1`.

## Terminal 1: Flask backend

```powershell
cd backend
..\.venv\Scripts\Activate.ps1
python app.py
```

The API starts at `http://localhost:5000`.

## Terminal 2: Vue frontend

```powershell
cd frontend
npm run dev
```

The frontend starts at `http://localhost:5173`.

## Terminal 3: Redis

```powershell
redis-cli ping
```

If this returns `PONG`, Redis is already running and you do not need to start another server. If it does not, start Redis:

```powershell
redis-server
```

Redis must be installed and available on `PATH`; the application expects it at `localhost:6379` by default.
The current Windows Redis service reports version 5, so the backend requirements constrain the Python Redis client to a compatible release. After updating dependencies, install them from the project root with:

```powershell
.\.venv\Scripts\python.exe -m pip install -r .\backend\req.txt
```

## Service configuration

PowerShell environment variables are local to each terminal. Before starting Flask and the Celery worker, set the Redis and SMTP values in both terminals. Replace the SMTP placeholders with the settings provided by your mail service:

```powershell
$env:REDIS_URL = "redis://localhost:6379/0"
$env:MAIL_SERVER = "<your-smtp-host>"
$env:MAIL_PORT = "587"
$env:MAIL_USE_TLS = "true"
$env:MAIL_USERNAME = "<your-smtp-username>"
$env:MAIL_PASSWORD = "<your-smtp-password>"
$env:MAIL_DEFAULT_SENDER = "<verified-sender-address>"
```

Use the same `REDIS_URL` in the Celery Beat terminal. Restart Flask, the worker, and Beat after changing these settings. Without SMTP configuration, jobs can run but email delivery will fail against the default local test-server address.

For local booking-confirmation testing, MailHog's SMTP defaults are `127.0.0.1:1025` with TLS disabled, which match the application's default mail settings. Open the MailHog web interface (typically `http://127.0.0.1:8025`), book an upcoming open trek as a user, and look for a message with the subject `Trek booking confirmed: <trek name>`. If MailHog is running on another host or port, set `MAIL_SERVER` and `MAIL_PORT` before starting Flask.

## Terminal 4: Celery worker

Run this terminal from the project root:

```powershell
$env:PYTHONPATH = Join-Path $PWD "backend"
.\.venv\Scripts\python.exe -m celery -A celery_worker.celery_app worker --loglevel=info --pool=solo
```

For scheduled jobs, start Celery Beat in an additional terminal from the project root:

```powershell
$env:PYTHONPATH = Join-Path $PWD "backend"
.\.venv\Scripts\python.exe -m celery -A celery_worker.celery_app beat --loglevel=info
```
