import os
from datetime import timedelta

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)

SECRET_KEY = os.environ.get("SECRET_KEY", "local-development-secret-change-me")
JWT_SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "local-jwt-secret-change-me")
SQLALCHEMY_DATABASE_URI = os.environ.get(
    "DATABASE_URL",
    f"sqlite:///{os.path.join(INSTANCE_DIR, 'trekking.db')}",
)
SQLALCHEMY_TRACK_MODIFICATIONS = False
JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=12)

REDIS_URL = os.environ.get("REDIS_URL")
CACHE_TYPE = os.environ.get("CACHE_TYPE", "SimpleCache" if not REDIS_URL else "RedisCache")
CACHE_REDIS_URL = os.environ.get("CACHE_REDIS_URL", REDIS_URL or "")
CACHE_DEFAULT_TIMEOUT = int(os.environ.get("CACHE_DEFAULT_TIMEOUT", "60"))
CELERY_BROKER_URL = os.environ.get(
    "CELERY_BROKER_URL", REDIS_URL or "redis://127.0.0.1:6379/0"
)
CELERY_RESULT_BACKEND = os.environ.get(
    "CELERY_RESULT_BACKEND", REDIS_URL or "redis://127.0.0.1:6379/1"
)

MAIL_SERVER = os.environ.get("MAIL_SERVER", "127.0.0.1")
MAIL_PORT = int(os.environ.get("MAIL_PORT", "1025"))
MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "false").lower() == "true"
MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")
MAIL_DEFAULT_SENDER = os.environ.get("MAIL_DEFAULT_SENDER", "noreply@sangsafar")

ADMIN_NAME = os.environ.get("ADMIN_NAME", "admin")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@sangsafar.com")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "Admin@123")
DEBUG = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
