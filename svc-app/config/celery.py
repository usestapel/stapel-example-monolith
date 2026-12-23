"""Project Celery app: binds every ``@shared_task`` to this project's settings."""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.base")

app = Celery("app")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
# The current app is thread-local; request threads must not fall back to the
# unconfigured default one.
app.set_default()
