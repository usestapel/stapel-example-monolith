"""A model that keeps CDN refs the wrong way, for the audit test only."""
from django.db import models


class LooseReference(models.Model):
    note = models.CharField(max_length=255, blank=True, default="")
    payload = models.JSONField(default=dict, blank=True)

    class Meta:
        app_label = "nonclaiming"
