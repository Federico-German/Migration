"""Shared aggregate-function detection utilities for LookML generation."""
from __future__ import annotations

import re
from typing import Optional

_AGG_FUNCTION_RE = re.compile(
    r"\b(SUM|COUNT|AVG|MIN|MAX|COUNT_DISTINCT)\s*\(",
    re.IGNORECASE,
)


def _has_aggregate_function(sql: Optional[str]) -> bool:
    """Return True if *sql* contains a SQL aggregate function call.

    Matches ``SUM(``, ``COUNT(``, ``AVG(``, ``MIN(``, ``MAX(``,
    and ``COUNT_DISTINCT(`` (case-insensitive).  A bare column name
    like ``summary`` or ``count_road`` will **not** match because the
    regex requires ``(`` after the function name.
    """
    if not sql:
        return False
    return bool(_AGG_FUNCTION_RE.search(sql))
