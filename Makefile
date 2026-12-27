BASE ?= origin/main
.PHONY: demo install render test check impact release kb api site all
install:
	python -m pip install -r requirements.txt
	python -m playwright install --only-shell chromium
	npm ci
demo:
	python -m cuffnote
render:
	python scripts/samd.py render
test:
	python -m pytest -q tests/system --junitxml=build/junit.xml; status=$$?; \
	python scripts/trace_results.py build/junit.xml build/trace-report.md && exit $$status
check: test
	python -m pytest -q --ignore=tests/system
	python scripts/evidence.py check build/junit.xml build/evidence.json
	python scripts/samd.py check
	npx redocly lint openapi/openapi.yaml
	vale docs README.md
	python scripts/kb.py check
impact:
	python scripts/impact.py check $(BASE) build/impact-report.md
release: test
	python scripts/evidence.py check build/junit.xml build/evidence.json
	scripts/sbom.sh
	python scripts/release_evidence.py build/release-evidence
kb:
	python scripts/kb.py build
api:
	npx redocly build-docs openapi/openapi.yaml -o docs/api/reference.html
site: api
	mkdocs build --strict
all: check kb site
