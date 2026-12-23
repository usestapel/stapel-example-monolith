"""Every scheduled CDN job of this project, in one place.

The claim reconcile and the collector that trusts it are declared together:
the sweep deletes unclaimed uploads for good, so it joins the schedule only
once ``manage.py cdn_claims_gate`` has passed on this deployment.
"""
from stapel_cdn.tasks import SWEEP_TASK_NAME, get_cdn_beat_schedule
from stapel_core.django.cdn.tasks import get_cdn_claims_beat_schedule


def get_project_cdn_beat_schedule(*, sweep_enabled: bool) -> dict:
    media_jobs = {
        name: entry
        for name, entry in get_cdn_beat_schedule().items()
        if sweep_enabled or entry["task"] != SWEEP_TASK_NAME
    }
    return {**get_cdn_claims_beat_schedule(), **media_jobs}
