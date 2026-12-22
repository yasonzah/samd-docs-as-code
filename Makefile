.PHONY: install render check kb api site all
install:
	python -m pip install -r requirements.txt
	npm ci
render:
	python scripts/samd.py render
check:
	python -m pytest -q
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
