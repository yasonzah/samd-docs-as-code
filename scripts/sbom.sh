#!/bin/sh
# Write the SBOM of the demonstration. A separate environment contains only its packages,
# so the tools for documents and tests do not appear as parts of the software.
set -eu
cd "$(dirname "$0")/.."
rm -rf build/runtime build/sbom-tool
python -m venv --without-pip build/runtime
python -m pip --python build/runtime/bin/python install -q --disable-pip-version-check -r requirements-cuffnote.txt
python -m venv build/sbom-tool
build/sbom-tool/bin/python -m pip install -q --disable-pip-version-check -r requirements-sbom.txt
build/sbom-tool/bin/cyclonedx-py environment --output-reproducible -o build/sbom.json build/runtime/bin/python
