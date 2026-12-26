.PHONY: demo install render test check kb api site all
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
	python scripts/samd.py check
	npx redocly lint openapi/openapi.yaml
	vale docs README.md
	python scripts/kb.py check
kb:
	python scripts/kb.py build
api:
	npx redocly build-docs openapi/openapi.yaml -o docs/api/reference.html
site: api
	mkdocs build --strict
all: check kb site
