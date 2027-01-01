# One entry point for every gate. `make check` needs no network.
PY := python3
PROSE := .test-artifacts/prose.md
# Our own documents inside data/research/, which .slopcheck.json skips because the rest is collected text.
RESEARCH_DOCS := data/research/sources/data-sources.md

.PHONY: check build test data quotes-bill quotes links infer prose design serve final progress browser-quotes claims status paths projects projects-status nexus probe-sources releases replay-releases releases-pending releases-gate

check: build test data quotes-bill claims releases-gate prose design
	@echo "make check: all gates green"

build:
	$(PY) tools/build.py

test:
	$(PY) -m unittest discover -s tests -q
	node --test tests/search.test.cjs tests/redirects.test.cjs

data:
	$(PY) tools/check_data.py

quotes-bill:
	$(PY) tools/check_quotes.py --bill-only

# Claims in coverage and the passed-text passages to check them against. Fails while a
# claim collected in a sweep sits on a coverage item with no row (or skip reason) in data/claims.json.
claims:
	$(PY) tools/claim_sections.py check
	$(PY) tools/claim_sections.py pending

# Network: what happened on the floor since data/research/floor_state.json (exit 10 = touches the bill).
status:
	-$(PY) tools/refresh_status.py

# Reader paths alone, against the baseline in tests/reader_paths.json (serve site/ first).
paths:
	node tools/reader_paths.cjs $(if $(WRITE),--write,)

# Network: fetches every cited page (cached under data/cache/).
quotes:
	$(PY) tools/check_quotes.py

links:
	$(PY) tools/check_links.py

# Calls Claude Sonnet through the `claude` CLI, one request at a time.
infer:
	$(PY) tools/infer_check.py

prose:
	@mkdir -p .test-artifacts
	$(PY) tools/check_data.py --dump-prose $(PROSE) > /dev/null
	cp $(RESEARCH_DOCS) .test-artifacts/
	$(PY) tools/slop_writing.py --no-review --fail-on WARN site/index.html site/agencies.html site/agencies site/projects.html site/federal-projects.html site/law.html site/history.html site/tracker.html site/app.js site/shell.js site/projects.js site/federal.js site/search.js README.md REFRESH.md docs $(addprefix .test-artifacts/,$(notdir $(RESEARCH_DOCS))) $(PROSE)

design:
	$(PY) tools/slop_design.py --no-review --fail-on WARN site/styles.css site/shell.css site/signal.css site/federal.css site/index.html site/agencies.html site/projects.html site/federal-projects.html site/law.html site/history.html site/tracker.html $(wildcard site/law/*.html)

serve:
	$(PY) -m http.server 8766 --bind 127.0.0.1 --directory site

# Browser checks in order (perf, reader paths, UAT, click crawl), each logged under .test-artifacts/final/.
# Needs NODE_PATH pointing at a node_modules with playwright. The click crawl takes about 34 minutes;
# `make final SKIP=clicks` runs the three short ones.
final:
	$(PY) tools/final_checks.py $(if $(SKIP),--skip $(SKIP),)

# Is a `make final` run moving? Prints each step's state; exits 2 if it stalled or died.
progress:
	$(PY) tools/final_checks.py --status

# Reads every page `make quotes` could not reach in a scripted Chrome and tests its quotes.
# `make browser-quotes WRITE=1` records each quote it found in data/checks/browser.json.
browser-quotes:
	$(PY) tools/browser_quotes.py $(if $(WRITE),--write,)

# Project sources (Permitting Dashboard, Federal Register) into data/projects/. Raw responses come
# from the committed snapshot in data/projects/raw/; only one it lacks is downloaded.
# `make projects SOURCE=dashboard` fetches one source and rebuilds the rest from the snapshot;
# REFRESH=1 fetches again and writes a new snapshot; OFFLINE=1 downloads nothing.
projects:
	$(PY) tools/projects.py $(if $(SOURCE),--source $(SOURCE),) $(if $(REFRESH),--refresh,) $(if $(OFFLINE),--offline,)

# Is a `make projects` run moving? Reads data/cache/projects/status.json; exits 2 if the run died.
projects-status:
	$(PY) tools/projects.py --status

# The federal project list, before and after signing: data/nexus/, rebuilt from the committed responses in
# data/nexus/raw/. REFRESH=1 reads the sources again (about 15 minutes); SOURCE=blm with it reads one.
nexus:
	$(PY) tools/nexus.py $(if $(SOURCE),--source $(SOURCE),) $(if $(REFRESH),--refresh,)

# Network: is each agency newsroom and feed in data/research/sources/registry.json still readable by a script?
# WRITE=1 records the results. Exits non-zero when a source that answered last time has stopped.
probe-sources:
	$(PY) tools/sources/releases.py probe $(if $(WRITE),--write,)

# Network: items in those sources that name the law, appended to data/research/releases/leads.jsonl.
releases:
	$(PY) tools/sources/releases.py collect

# Offline: every lead re-derived from the response stored beside it in data/research/releases/raw/.
replay-releases:
	$(PY) tools/sources/releases.py replay

# Leads nobody has marked read or dismissed yet (mark one with tools/sources/releases.py mark).
releases-pending:
	$(PY) tools/sources/releases.py pending

# Fails when a lead's page is in the site data without a read mark in triage.json.
releases-gate:
	$(PY) tools/sources/releases.py gate
