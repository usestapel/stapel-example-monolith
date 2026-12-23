"""Django settings for svc-app service."""
from stapel_core.django.settings import *  # type: ignore  # noqa
import os
from pathlib import Path

SERVICE_NAME = "Stapel Example Monolith"
# Root-mounted: this monolith mounts every feature module on its OWN natural
# prefix (see config/urls.py: /auth/api/, /workspaces/api/, …), exactly the
# paths each module would occupy as a standalone microservice — so a project
# can split into services later without breaking clients, and the emitted
# codegen aggregate carries the same per-module slices the modules emit
# themselves. Hence no service-level URL prefix here.
URL_PREFIX = ""
CSRF_COOKIE_NAME = "csrftoken_app"
SESSION_COOKIE_NAME = "stapel_sid_app"
BASE_DIR = Path(__file__).resolve().parent.parent.parent

with open(BASE_DIR / "version.txt") as v_file:
    APP_VERSION_NUMBER = v_file.read().strip()

# THE CONTAINER'S PATHS ARE THE CONTAINER'S, not this file's. Compose mounts
# the shared volumes at /app/staticfiles and /app/media and sets these two env
# vars to point into them; off the container — a laptop, CI, a scaffold test —
# there is no /app and its nearest existing ancestor is /, owned by root. A
# hardcoded container path therefore made `manage.py check` fail everywhere
# that is not a container, which is where the check is most often run.
#
# `stapel_core.storage` (E001/E002) refuses a storage root it cannot create or
# write, and it is right to: a service whose media root is unwritable does not
# fail, it runs DEGRADED — every upload raising PermissionError while the API
# answers 2xx. The fix is a default that is writable wherever the project is
# checked out, not a quieter gate.
STATIC_ROOT = os.getenv("STATIC_ROOT", str(BASE_DIR / "var" / "staticfiles" / "app"))
STATIC_URL = "/staticfiles/app/"
STATICFILES_DIRS = get_staticfiles_dirs(BASE_DIR)
MEDIA_ROOT = os.getenv("MEDIA_ROOT", str(BASE_DIR / "var" / "media" / "app"))
MEDIA_URL = "/media/app/"

# Dev fallbacks live in dev.py; prod.py refuses to start without real values.
SECRET_KEY = os.getenv("SECRET_KEY", "")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", SECRET_KEY)
ALLOWED_HOSTS = ALLOWED_HOSTS + ["svc-app"]  # type: ignore[name-defined]

# Prefix of the dedicated auth service (e.g. "auth") when running in a
# multi-service stack. Leave empty to use Django's own admin login. Canonical
# name (read by stapel_core.django.mounts / AdminLoginRedirectMiddleware) —
# do not rename without updating both sides.
STAPEL_AUTH_SERVICE_PREFIX = os.getenv("STAPEL_AUTH_SERVICE_PREFIX", "")

INSTALLED_APPS = COMMON_INSTALLED_APPS + [
    "stapel_auth",
    "stapel_gdpr",
    "stapel_profiles",
    "stapel_notifications",
    "stapel_workspaces",
    "stapel_billing",
    "stapel_cdn",
    "stapel_translate",
    "stapel_categories",
    "apps.app",
]

MIDDLEWARE = COMMON_MIDDLEWARE

ROOT_URLCONF = "config.urls"
TEMPLATES = get_common_templates(BASE_DIR)
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": get_default_database("stapel_app"),
}

CACHES = {
    "default": {
        **DEFAULT_CACHE,
        "KEY_PREFIX": "app",
    }
}

# URL *name*, not a hardcoded path (house convention: absolute paths break
# under a mount prefix; Django's resolve_url() reverses names lazily).
LOGIN_REDIRECT_URL = "admin:index"
AUTH_USER_MODEL = "users.User"

# Whose users these are, said out loud (stapel-config-lint CFG007). This
# service mounts stapel_auth: it MINTS the tokens and owns the user table,
# so a row is never materialised from somebody else's token. stapel-core
# 0.34 flipped the default to False, which is the value an issuer wants —
# but a security-shaped default is not a declaration, and the linter is
# right that the answer must be in the settings module rather than in
# whatever the installed core happens to default to this release.
JWT_CREATE_USERS_FROM_TOKEN = False

FILE_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024

# Inter-module communication (see docs: module-communication.md).
# Action/Function transports follow the project's broker choice; env vars
# override for per-deployment tuning.
STAPEL_COMM = {
    "ACTION_TRANSPORT": os.getenv("STAPEL_ACTION_TRANSPORT", "inprocess"),
    "FUNCTION_TRANSPORT": os.getenv("STAPEL_FUNCTION_TRANSPORT", "inprocess"),
    # "bus" sends task.* events through the broker (STAPEL_BUS_BACKEND)
    # even when Actions stay in-process — long-running Tasks execute in a
    # dedicated worker instead of the web process.
    "TASK_DISPATCH": os.getenv("STAPEL_TASK_DISPATCH", "action"),
    "NATS_URL": os.getenv("NATS_URL", "nats://nats:4222"),
}

CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", os.getenv("REDIS_URL", "redis://redis:6379/0"))
CELERY_RESULT_BACKEND = CELERY_BROKER_URL
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"
CELERY_TASK_DEFAULT_QUEUE = "app"

# stapel-auth mounts nothing for a surface that is off, and ships them off.
# These are the ones this example has open; password sign-in stays off. Codegen
# turns everything on (settings/codegen.py).
STAPEL_AUTH = {
    # Privileged APIs, one axis each. admin-users (staff or a service API
    # key), admin audit and staff roles (staff).
    "AUTH_ADMIN_API": os.getenv("AUTH_ADMIN_API", "true").lower() == "true",
    # Staff only: CRUD of the keys other services send as X-API-KEY.
    "AUTH_SERVICE_API_KEYS": (
        os.getenv("AUTH_SERVICE_API_KEYS", "true").lower() == "true"
    ),
    # POST oauth2/introspect/; the caller presents one of those keys.
    "AUTH_TOKEN_INTROSPECTION": (
        os.getenv("AUTH_TOKEN_INTROSPECTION", "true").lower() == "true"
    ),
    # Sign-in methods.
    "AUTH_ANONYMOUS": True,
    "AUTH_MAGIC_LINK_LOGIN": True,
    "AUTH_OAUTH_LOGIN": True,
    "AUTH_OAUTH_REGISTRATION": True,
    "AUTH_PASSKEY_LOGIN": True,
    "AUTH_PHONE_LOGIN": True,
    "AUTH_PHONE_REGISTRATION": True,
    "AUTH_QR_LOGIN": True,
    "AUTH_SSO_LOGIN": True,
    "AUTH_SSO_REGISTRATION": True,
}

# The example sells nothing, so it names no payment provider: left at the
# default (Stripe) with no key, the boot fails with stapel_billing.E104. A
# product that sells credits sets its provider and keys here.
STAPEL_BILLING = {"PAYMENT_PROVIDER": None}

# ─── Scheduled workers ─────────────────────────────────────────────────────
# svc-app.yml runs a worker and a beat process, so every module that owns a periodic job
# has to be represented here or the job simply never runs — silently. Each
# module publishes its own schedule as a function instead of a snippet to
# copy: the names, the tasks and the crontabs move with the library, and a
# host that merges the function can never hold a stale copy of them.
#
# stapel_billing.W105 makes that mechanical: a host that HAS a beat schedule
# and does not schedule the three billing workers is reported, because an
# unscheduled credit-lot expiry is retention nobody can see. The gdpr half
# carries the export/closure/DSAR clocks (gdpr 0.5 added the data-owner
# probe and the DSAR deadline sweep).
#
# Both modules import cleanly at settings time (celery + stdlib only, no
# models), which is why this can be a merge here rather than a wiring step
# in AppConfig.ready.
from stapel_billing.tasks import get_billing_beat_schedule  # noqa: E402
from stapel_gdpr.tasks import get_gdpr_beat_schedule  # noqa: E402

from config.cdn_beat import get_project_cdn_beat_schedule  # noqa: E402

# Off until `manage.py cdn_claims_gate` passes (README, "CDN media").
CDN_SWEEP_UNCLAIMED_ENABLED = (
    os.getenv("CDN_SWEEP_UNCLAIMED_ENABLED", "false").lower() == "true"
)

CELERY_BEAT_SCHEDULE = {
    **get_project_cdn_beat_schedule(sweep_enabled=CDN_SWEEP_UNCLAIMED_ENABLED),
    **get_gdpr_beat_schedule(),
    **get_billing_beat_schedule(),
}

# ─── GDPR — the inventory of stores holding personal data ──────────────────
# gdpr.E001 is an Error, not a warning: with no DATA_OWNERS no account
# closure can reach DELETED and every export is reported to the user as
# partial. The map is owner → the subject types that owner can actually
# erase (gdpr 0.5 widened the value from a bare list of names).
#
# Every registered provider must appear (gdpr.E002 names the ones that do
# not): auth, profile, workspaces, billing, media (cdn), notifications,
# translations. Each row says only what that module's erasure surface, at
# the version pinned in requirements.txt, actually erases — claiming a
# subject an owner cannot erase makes the orchestrator wait for a receipt
# that never comes.
STAPEL_GDPR = {
    "DATA_OWNERS": {
        "auth": ["account"],
        "profile": ["account"],
        # stapel-workspaces 0.29: "This module claims two: account and
        # workspace."
        "workspaces": ["account", "workspace"],
        "billing": ["account"],
        # stapel-cdn 0.14's own declaration of what CDNGDPRProvider erases.
        "media": ["account", "workspace", "file", "recording"],
        "notifications": ["account"],
        "translations": ["account"],
    },
    # Bump whenever DATA_OWNERS changes — a closure records the inventory
    # version that certified it (gdpr.W003).
    "DATA_OWNERS_VERSION": "2026-08-23.1",
    # A data export is a ZIP of everything this system knows about a person,
    # so it goes to a root NO static or media location block can reach. Named
    # here rather than left to the default for the same reason STATIC_ROOT and
    # MEDIA_ROOT are named above: this file is what a reader copies.
    #
    # stapel-gdpr 0.7.0 moved the default off MEDIA_ROOT — before it, the
    # archive landed in MEDIA_ROOT/gdpr/exports, which the ordinary
    # `location /media { alias ...; }` serves unauthenticated and cacheable.
    # A root inside MEDIA_ROOT/STATIC_ROOT is now gdpr.E013 and refuses the
    # boot; naming none is gdpr.W013, which matters the moment the celery
    # worker stops sharing a filesystem with the web process (this service is
    # a monolith, so it does — but the example should not teach the shape that
    # breaks when it is split). A deployment that splits them points
    # STORAGES["stapel_gdpr_exports"] at a store both can read instead.
    "EXPORT_ROOT": os.getenv("GDPR_EXPORT_ROOT", str(BASE_DIR / "var" / "private" / "gdpr")),
}

from stapel_core.django.openapi.swagger import get_spectacular_settings
SPECTACULAR_SETTINGS = get_spectacular_settings(
    title="Stapel Example Monolith API",
    description="Stapel Example Monolith service API",
    # Real version (svc-app/version.txt), not the historical "1.0.0"
    # placeholder — this app isn't an installed pip distribution itself
    # (package= would just fall back), so pass the value already resolved
    # above instead of hardcoding a lie into info.version.
    version=APP_VERSION_NUMBER,
)
