"""Architecture tests: keep the layers clean.

If someone later puts SQL in a controller or Flask code in a service, these
tests fail. This stops the new system from slowly turning back into the
legacy "everything mixed together" design (CS-01, CS-02, CS-04).
"""
import ast
import re
from pathlib import Path

import pytest

from migration.schema_sql import SCHEMA_FILE, schema_sql

APP = Path(__file__).resolve().parents[1] / "app"


def imports_of(folder: Path):
    found = {}
    for file in folder.rglob("*.py"):
        names = set()
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                names.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                names.add(node.module)
        found[file.relative_to(APP).as_posix()] = names
    return found


RULES = [
    # (layer folder, import prefixes it must NOT use, why)
    ("domain", ("flask", "sqlalchemy", "app.models", "app.repositories", "app.services", "app.web"),
     "domain must be pure Python"),
    ("services", ("flask", "app.web"), "services must not know about the web"),
    ("repositories", ("flask", "app.services", "app.web"), "data access must not call upwards"),
    ("web", ("sqlalchemy", "app.repositories", "app.db"),
     "controllers must go through services, not the database"),
]


@pytest.mark.parametrize("layer, banned, why", RULES, ids=[r[0] for r in RULES])
def test_layer_rules(layer, banned, why):
    problems = [f"{f} imports {name}"
                for f, names in imports_of(APP / layer).items()
                for name in names if name.startswith(banned)]
    assert not problems, f"{why}: {problems}"


def test_no_swing_style_print_stack_traces_or_bare_excepts():
    for file in APP.rglob("*.py"):
        text = file.read_text(encoding="utf-8")
        assert not re.search(r"(?<![\w.])print\(", text), file
        assert "except:" not in text, file


def test_schema_sql_file_is_up_to_date():
    assert SCHEMA_FILE.read_text(encoding="utf-8") == schema_sql(), \
        "Run: python -m migration.schema_sql"
