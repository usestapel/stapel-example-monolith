# Stapel example monolith — codegen source (docs/flow-system.md §0.1).
#
# The monolith doubles as the all-modules codegen instance: it emits the unified
# OpenAPI schema.json + flows.json + errors.json + localized feature bundles that
# the frontend TS client is generated from.
PYTHON ?= /Users/apple/Projects/stapel/.venv/bin/python
GEN_DIR := codegen/generated

.PHONY: codegen codegen-check pin-staleness-check cdn-claims-gate

# Regenerate the committed backend artifacts.
codegen:
	PYTHON=$(PYTHON) codegen/generate.sh $(abspath $(GEN_DIR))

# Drift gate: regenerate into a temp dir and diff against the committed
# artifacts. Non-zero exit (red CI) on any divergence — the whole point of the
# byte-stable encoding is that a no-op regen is a no-op diff.
#
# The generator's own exit code is checked BEFORE the diff, deliberately, and
# reported with its own distinct message. A generator that fails to run at all
# (missing stapel_tools, a crash, whatever) leaves the temp dir empty; diffing
# an empty dir against a populated one looks identical to "everything in the
# commit is stale" and used to be reported as exactly that ("DRIFT ... run
# make codegen and commit") — a false accusation against the committed
# artifacts that, followed literally, would commit an empty regen over a
# correct aggregate and turn the gate green on nothing. Generator failure and
# artifact drift are different problems with different fixes; this reports
# whichever one actually happened.
codegen-check:
	@tmp=$$(mktemp -d); \
	log=$$(mktemp); \
	if ! PYTHON=$(PYTHON) codegen/generate.sh $$tmp >"$$log" 2>&1; then \
		echo "GENERATOR FAILED: codegen/generate.sh exited non-zero — the committed artifacts were never compared, this is NOT drift. Output:" >&2; \
		cat "$$log" >&2; \
		rm -rf $$tmp "$$log"; exit 1; \
	fi; \
	rm -f "$$log"; \
	if ! diff -ru $(GEN_DIR) $$tmp; then \
		echo "DRIFT: committed codegen artifacts are stale — run 'make codegen' and commit." >&2; \
		rm -rf $$tmp; exit 1; \
	fi; \
	rm -rf $$tmp; \
	echo "codegen artifacts up to date."

# Fleet-release staleness gate: are svc-app/requirements.txt's stapel-* pins
# still current against PyPI, independent of whether local regen matches the
# local commit (that question is blind to release drift by construction — see
# codegen/check_pin_staleness.py's docstring). Needs network access to
# pypi.org; no venv/install required.
pin-staleness-check:
	python3 codegen/check_pin_staleness.py

# Deploy gate for the unclaimed-media sweep (README, "CDN media"). Runs against
# the database the current DJANGO_SETTINGS_MODULE points at.
cdn-claims-gate:
	cd svc-app && $(PYTHON) manage.py cdn_claims_gate
