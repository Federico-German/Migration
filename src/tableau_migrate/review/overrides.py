"""Field override persistence and LookML patching."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from tableau_migrate.review.schemas import FieldOverrideEntry

_OVERRIDES_FILE = "field_overrides.json"


def save_override(run_dir: Path, entry: FieldOverrideEntry) -> None:
    """Persist a field override to ``{run_dir}/field_overrides.json``.

    If an entry for the same ``field`` already exists it is replaced;
    otherwise the new entry is appended.
    """
    overrides = load_overrides(run_dir)
    existing = {e.field: i for i, e in enumerate(overrides)}
    if entry.field in existing:
        overrides[existing[entry.field]] = entry
    else:
        overrides.append(entry)

    overrides_file = run_dir / _OVERRIDES_FILE
    overrides_file.write_text(
        json.dumps(
            [json.loads(e.model_dump_json()) for e in overrides],
            indent=2,
        )
    )


def load_overrides(run_dir: Path) -> list[FieldOverrideEntry]:
    """Load field overrides from disk.

    Returns an empty list if the overrides file does not exist.
    """
    overrides_file = run_dir / _OVERRIDES_FILE
    if not overrides_file.exists():
        return []
    data: list[dict[str, Any]] = json.loads(overrides_file.read_text())
    return [FieldOverrideEntry(**item) for item in data]


def apply_overrides(run_dir: Path) -> list[str]:
    """Patch generated ``.lkml`` files with accepted human overrides.

    Finds each field block in the corresponding view file and replaces
    it with the override LookML.  Returns the list of relative file
    paths that were actually modified.
    """
    overrides = load_overrides(run_dir)
    if not overrides:
        return []

    lookml_dir = run_dir / "lookml" / "views"
    if not lookml_dir.exists():
        return []

    patched: list[str] = []
    for entry in overrides:
        view_file = lookml_dir / f"{entry.view}.view.lkml"
        if not view_file.exists():
            continue

        field_name = entry.field.split(".", 1)[-1]
        content = view_file.read_text()
        new_content = _replace_field_block(content, field_name, entry.lookml)
        if new_content != content:
            view_file.write_text(new_content)
            rel = str(view_file.relative_to(run_dir))
            if rel not in patched:
                patched.append(rel)

    return patched


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

_FIELD_TYPES = r"(?:dimension|measure|dimension_group|filter|parameter)"


def _replace_field_block(content: str, field_name: str, replacement: str) -> str:
    """Replace the LookML block for *field_name* with *replacement*.

    Handles nested braces by counting opening/closing braces from the
    point the block header is found.
    """
    pattern = re.compile(
        r"^(\s*)" + _FIELD_TYPES + r":\s+" + re.escape(field_name) + r"\s*\{",
        re.MULTILINE,
    )
    match = pattern.search(content)
    if not match:
        return content

    start = match.start()
    brace_start = match.end() - 1  # position of the opening '{'
    depth = 0
    pos = brace_start
    for pos, ch in enumerate(content[brace_start:], start=brace_start):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                break

    end = pos + 1  # one past the closing '}'
    indent = match.group(1)
    indented = "\n".join(
        indent + line if line.strip() else line
        for line in replacement.strip().splitlines()
    )
    return content[:start] + indented + content[end:]
