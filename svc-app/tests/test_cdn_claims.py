"""Seam tests: the installed libraries keep a holder's media through the sweep.

Every write goes through the module's own HTTP API, every upload through the
real stapel-cdn view, and the sweep is the real one with the clock past the
TTL. ``sweep_survival`` also uploads an unattached control before each sweep and
fails unless the sweep reaped it.
"""
import io
import json

import pytest
from django.core.management import CommandError, call_command
from stapel_cdn.tasks import SWEEP_TASK_NAME
from stapel_cdn.testing import sweep_survival
from stapel_core.django.cdn.claims import registered_claims
from stapel_core.django.cdn.tasks import CLAIMS_SYNC_TASK_NAME

from config.cdn_beat import get_project_cdn_beat_schedule
from tests.nonclaiming.models import LooseReference

pytestmark = pytest.mark.django_db

#: Every model of this assembly that stores CDN refs, each proven below.
HOLDERS = {"profiles.Profile", "categories.Category", "categories.Feature"}


@pytest.fixture
def user(django_user_model):
    return django_user_model.objects.create_user(
        username="holder", email="holder@example.com", password="x-Passw0rd-x"
    )


@pytest.fixture
def staff(django_user_model):
    return django_user_model.objects.create_user(
        username="editor", email="editor@example.com", password="x-Passw0rd-x",
        is_staff=True, is_superuser=True,
    )


def _ok(response):
    assert response.status_code in (200, 201), (response.status_code, response.content)
    return response.json()


def _assert_control_removed(media, user):
    """An upload nobody attached loses its row and its file to the same sweep."""
    control = media.upload_image(user, kind="avatar")
    row = media.resolve(control)
    storage, name = row.original.storage, row.original.name
    assert storage.exists(name)
    media.sweep(owner=user)
    assert media.resolve(control) is None
    assert not storage.exists(name)


def test_every_holder_of_this_assembly_is_listed():
    """A new holder (a new module, a new ref field) needs its own proof here."""
    assert {claim.label for claim in registered_claims()} == HOLDERS


def test_attached_avatar_survives_sweep(api_client, user):
    api_client.force_authenticate(user)
    with sweep_survival() as media:
        ref = media.upload_image(user, kind="avatar")
        _ok(api_client.patch(
            "/profiles/api/v1/me", {"avatar": ref, "avatar_source": "cdn"}, format="json"
        ))
        media.assert_survives(ref)
        _assert_control_removed(media, user)
        assert media.resolve(ref) is not None

        # Detaching releases the claim, and only then is the avatar collected.
        _ok(api_client.patch(
            "/profiles/api/v1/me", {"avatar": "", "avatar_source": "file"}, format="json"
        ))
        media.assert_reaped(ref)


def test_category_icons_survive_sweep(api_client, staff):
    api_client.force_authenticate(staff)
    with sweep_survival() as media:
        catalog = media.upload_image(staff, kind="avatar")
        carousel = media.upload_image(staff, kind="avatar")
        _ok(api_client.post(
            "/categories/api/v1/categories/",
            {"name": "Bikes", "slug": "bikes",
             "catalog_icon": catalog, "carousel_icon": carousel},
            format="json",
        ))
        media.assert_survives(catalog)
        media.assert_survives(carousel)
        _assert_control_removed(media, staff)


def test_feature_icon_survives_sweep(api_client, staff):
    api_client.force_authenticate(staff)
    with sweep_survival() as media:
        ref = media.upload_image(staff, kind="avatar")
        _ok(api_client.post(
            "/categories/api/v1/features/",
            {"name": "Colour", "slug": "colour", "icon": ref, "config": {"type": "string"}},
            format="json",
        ))
        media.assert_survives(ref)
        _assert_control_removed(media, staff)


def _run(command, *args):
    out = io.StringIO()
    call_command(command, *args, stdout=out)
    return out.getvalue()


def test_gate_passes_after_a_normal_write(api_client, user):
    api_client.force_authenticate(user)
    with sweep_survival() as media:
        ref = media.upload_image(user, kind="avatar")
        _ok(api_client.patch(
            "/profiles/api/v1/me", {"avatar": ref, "avatar_source": "cdn"}, format="json"
        ))
        media.flush_commit_hooks()
        assert "CDN claims gate passed." in _run("cdn_claims_gate")


@pytest.mark.parametrize("field", ["note", "payload"])
def test_audit_reports_a_ref_no_field_claims(user, field):
    """The audit is what sees, before the sweep does, a ref nobody claims."""
    with sweep_survival() as media:
        ref = media.upload_image(user, kind="avatar")
    LooseReference.objects.create(**{field: ref if field == "note" else {"images": [ref]}})

    out = io.StringIO()
    with pytest.raises(CommandError) as failure:
        call_command("cdn_claims_audit", "--json", stdout=out)
    assert failure.value.returncode == 1
    assert json.loads(out.getvalue())["hits"] == [
        {"model": "nonclaiming.LooseReference", "field": field, "rows": 1, "sampled": 1}
    ]
    with pytest.raises(CommandError, match=rf"nonclaiming\.LooseReference\.{field}"):
        _run("cdn_claims_gate")


def test_sweep_is_scheduled_only_on_request_and_never_without_the_reconcile():
    def tasks(*, sweep_enabled):
        return [
            e["task"]
            for e in get_project_cdn_beat_schedule(sweep_enabled=sweep_enabled).values()
        ]

    off, on = tasks(sweep_enabled=False), tasks(sweep_enabled=True)
    assert SWEEP_TASK_NAME not in off
    assert SWEEP_TASK_NAME in on
    for scheduled in (off, on):
        assert scheduled.count(CLAIMS_SYNC_TASK_NAME) == 2
        assert "stapel_cdn.tasks.retry_unprocessed" in scheduled


def test_every_beat_entry_names_a_task_the_worker_knows(settings):
    from config.celery import app

    app.loader.import_default_modules()
    names = {entry["task"] for entry in settings.CELERY_BEAT_SCHEDULE.values()}
    assert not names - set(app.tasks)
