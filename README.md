# Souvenir Store POS – Software Reengineering Project

We took an old Java Swing point-of-sale app
([yangzai/unit1-ca](https://github.com/yangzai/unit1-ca)) and reengineered it
into a layered Python web app with a real database, following all six phases of
the Software Reengineering Process Model.

## What is in this repo

| Folder | What it is |
|---|---|
| [`legacy/`](legacy/) | The original Java code, data and scripts, **unchanged** (baseline) |
| [`legacy-harness/`](legacy-harness/) | `LegacyProbe.java` – runs the real legacy classes to record "golden" answers and prove bugs |
| [`pos/`](pos/) | The **reengineered system** (Flask + SQLAlchemy + SQLite) |
| [`docs/`](docs/) | All documentation, one file per phase |

## Documentation

| # | Document | Phase |
|---|---|---|
| 1 | [Inventory Analysis](docs/01-inventory-analysis.md) | Inventory Analysis |
| 2 | [Legacy System Documentation](docs/02-legacy-system-documentation.md) | Document Restructuring |
| 3 | [Reverse Engineering & Smells](docs/03-reverse-engineering.md) | Reverse Engineering |
| 4 | [Refactoring Log](docs/04-code-restructuring.md) | Code Restructuring |
| 5 | [Data Restructuring & Migration](docs/05-data-restructuring.md) | Data Restructuring |
| 6 | [Forward Engineering](docs/06-forward-engineering.md) | Forward Engineering |
| 7 | [Risk Register](docs/07-risk-register.md) | Throughout |
| 8 | [Testing](docs/08-testing.md) | Throughout |
| 9 | [Work Distribution](docs/09-work-distribution.md) | – |

## Quick start

```bash
python -m venv .venv
.venv/Scripts/activate                 # Linux/macOS: source .venv/bin/activate
pip install -r pos/requirements.txt
cd pos
python -m migration.migrate_legacy --source ../legacy/data-sample --reset
python run.py                          # http://127.0.0.1:5000
python -m pytest                       # 91 tests
```

Log in with a store keeper from `legacy/data-sample/Storekeepers.dat`.
