from celery import Celery, Task
from celery.schedules import crontab

import config
from app import app


class FlaskTask(Task):
    def __call__(self, *args, **kwargs):
        with app.app_context():
            return self.run(*args, **kwargs)


celery_app = Celery(
    "trekking",
    broker=config.CELERY_BROKER_URL,
    backend=config.CELERY_RESULT_BACKEND,
    include=["tasks"],
)
celery_app.Task = FlaskTask
celery_app.conf.update(
    timezone="Asia/Kolkata",
    enable_utc=True,
    beat_schedule={
        "daily-trek-reminders": {
            "task": "tasks.send_daily_reminders",
            "schedule": crontab(hour=8, minute=0),
        },
        "monthly-trekking-report": {
            "task": "tasks.send_monthly_report",
            "schedule": crontab(hour=8, minute=0, day_of_month=1),
        },
    },
)
