"""Deploy gate for the unclaimed-media sweep.

    manage.py cdn_claims_gate

1. ``cdn_claims_sync`` twice: the second pass must be measured, with no failed
   publish and ``added: 0``.
2. ``cdn_claims_audit``: no hit and no skipped model. Exempt columns are
   listed by name (``CDN_EXEMPT_FIELDS`` / ``STAPEL_CDN_CLAIMS``).

Exit 0 means ``CDN_SWEEP_UNCLAIMED_ENABLED`` may be turned on. The closing
dry-run probe is information only: a freshly abandoned upload always shows up.
"""
import io
import json

from django.apps import apps
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from stapel_core.django.cdn.claims import exempt_fields


def _run_json(command: str, *args) -> tuple[dict, str | None]:
    """The command's JSON report, and its error if it exited non-zero."""
    out = io.StringIO()
    error = None
    try:
        call_command(command, *args, "--json", stdout=out)
    except CommandError as exc:
        error = str(exc)
    return json.loads(out.getvalue()), error


class Command(BaseCommand):
    help = "Exit 0 only when it is safe to schedule the unclaimed-media sweep."

    def handle(self, *args, **options):
        first, first_error = _run_json("cdn_claims_sync")
        second, second_error = _run_json("cdn_claims_sync")
        audit, audit_error = _run_json("cdn_claims_audit")

        problems = [error for error in (first_error, second_error) if error]
        totals = second["totals"]
        if not totals["measured"]:
            problems.append("claims sync is unmeasured (cdn.refs_sync unreachable)")
        elif totals["added"] != 0:
            problems.append(f"second claims sync still added {totals['added']} claim(s)")
        for hit in audit["hits"]:
            problems.append(
                f"{hit['model']}.{hit['field']}: {hit['rows']} row(s) hold refs outside a claim"
            )
        for skipped in audit["skipped"]:
            problems.append(f"{skipped['model']} was not audited: {skipped['reason']}")
        if audit_error and not audit["hits"]:
            problems.append(audit_error)

        self.stdout.write(
            f"claims sync: first pass added {first['totals']['added']}, "
            f"second added {totals['added']}, measured {totals['measured']}, "
            f"unresolved {totals['unresolved']}"
        )
        for model in apps.get_models():
            for name, reason in sorted(exempt_fields(model).items()):
                self.stdout.write(f"exempt: {model._meta.label}.{name}: {reason}")

        probe = io.StringIO()
        call_command("cdn_sweep_unclaimed", "--dry-run", "--as-of", "+49h", "--json", stdout=probe)
        self.stdout.write(
            f"info: a sweep 49h from now would reap "
            f"{json.loads(probe.getvalue())['candidate_count']} row(s)"
        )

        if problems:
            raise CommandError(
                "CDN claims gate FAILED, keep the sweep off:\n  " + "\n  ".join(problems)
            )
        self.stdout.write("CDN claims gate passed.")
