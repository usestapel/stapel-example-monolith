"""Test settings: postgres as in compose (or ``TEST_DB=sqlite``), no redis."""
import os
import tempfile

from .local import *  # noqa: F401,F403

if os.getenv("TEST_DB") == "sqlite":
    DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
MEDIA_ROOT = tempfile.mkdtemp(prefix="stapel-example-media-")

INSTALLED_APPS = [*INSTALLED_APPS, "tests.nonclaiming"]  # noqa: F405
