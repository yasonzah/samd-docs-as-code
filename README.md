# SaMD documentation as code

Training project: documentation for CuffNote, a fictional blood pressure diary, managed as code. Requirements, risks, and test cases are YAML records. Scripts check them, build the traceability matrix, and publish the result as a website.

CuffNote does not exist. Do not use this repository for patient care or as evidence of conformity.

## Structure

| Path | Content |
| --- | --- |
| `data/` | Requirements, risks, test cases, software items, SOUP, and project policy. Edit these files. |
| `templates/` | Empty entries with comments. Copy them into `data/`. |
| `schemas/` | JSON Schema for each record type |
| `openapi/` | API description |
| `docs/` | Website pages. `docs/generated/` is written by the script. |
| `styles/` | Vale rules |
| `scripts/samd.py` | Checks and page generator |
| `tests/` | Tests that break a record and expect the check to fail |

## Local use

You need Python 3.12 or later, Node.js 22 or later, and [Vale](https://vale.sh) 3.

1. Run `make install`.
2. Edit a file in `data/`.
3. Run `make render` to update the generated pages.
4. Run `make all` to run the checks and build the site in `site/`.

## Standards

The records follow IEC 62304:2006+A1:2015 and ISO 14971:2019. The repository cites clause numbers and does not reproduce the text of the standards.
