"""Keyword-based search tools for the curated knowledge base.

The tool interface (query: str -> str) is backend-agnostic: swap the
search implementation to embeddings later without changing tool signatures.
"""
from __future__ import annotations

import re
from pathlib import Path

_KNOWLEDGE_ROOT = Path(__file__).parent

_TABLEAU_DIRS = [
    _KNOWLEDGE_ROOT / "tableau" / "functions",
    _KNOWLEDGE_ROOT / "tableau" / "concepts",
]

_LOOKML_DIRS = [
    _KNOWLEDGE_ROOT / "lookml" / "syntax",
    _KNOWLEDGE_ROOT / "lookml" / "patterns",
    _KNOWLEDGE_ROOT / "migration",
]

_NO_MATCH_MSG = (
    "No relevant documentation found for '{query}'. "
    "Try a different search term or check the knowledge base files directly."
)

_MAX_CONTENT_CHARS = 4000


def _load_md_files(dirs: list[Path]) -> list[tuple[str, str]]:
    """Load all markdown files from the given directories.

    Returns a list of (filename, content) tuples.
    """
    docs: list[tuple[str, str]] = []
    for d in dirs:
        if not d.exists():
            continue
        for f in sorted(d.glob("*.md")):
            try:
                docs.append((f.stem, f.read_text(encoding="utf-8")))
            except OSError:
                pass
    return docs


def _score_doc(query: str, content: str) -> float:
    """Score a document against a query using keyword matching.

    Returns a float score (higher = more relevant).
    """
    query_tokens = set(re.findall(r"\w+", query.lower()))
    if not query_tokens:
        return 0.0

    content_lower = content.lower()
    score = 0.0
    for token in query_tokens:
        count = len(re.findall(r"\b" + re.escape(token) + r"\b", content_lower))
        score += count

    headline_matches = sum(
        1
        for line in content.splitlines()
        if line.startswith("#")
        and any(token in line.lower() for token in query_tokens)
    )
    score += headline_matches * 3.0

    return score


def _truncate(text: str, max_chars: int = _MAX_CONTENT_CHARS) -> str:
    if len(text) <= max_chars:
        return text
    return text[:max_chars] + "\n\n[... content truncated ...]"


def _search(query: str, dirs: list[Path]) -> str:
    """Core search function. Searches docs in `dirs` for `query`."""
    if not query.strip():
        docs = _load_md_files(dirs)
        if not docs:
            return _NO_MATCH_MSG.format(query=query)
        names = ", ".join(name for name, _ in docs)
        return f"Available documentation files: {names}"

    docs = _load_md_files(dirs)
    if not docs:
        return _NO_MATCH_MSG.format(query=query)

    scored = [(score, name, content) for name, content in docs
              if (score := _score_doc(query, content)) > 0]

    if not scored:
        return _NO_MATCH_MSG.format(query=query)

    scored.sort(key=lambda x: x[0], reverse=True)
    top_score, top_name, top_content = scored[0]

    if top_score == 0:
        return _NO_MATCH_MSG.format(query=query)

    result_parts = [f"## From: {top_name}\n"]
    result_parts.append(_truncate(top_content))

    if len(scored) > 1:
        second_score, second_name, second_content = scored[1]
        if second_score > 0 and second_score >= top_score * 0.3:
            result_parts.append(f"\n\n## Also relevant: {second_name}\n")
            result_parts.append(_truncate(second_content, max_chars=2000))

    return "\n".join(result_parts)


def search_tableau_docs(query: str) -> str:
    """Search the Tableau knowledge base for documentation relevant to `query`.

    Args:
        query: A natural language or keyword query about Tableau functions,
               concepts, or migration patterns.

    Returns:
        Relevant documentation content as a string, or a helpful message
        if no match is found.
    """
    return _search(query, _TABLEAU_DIRS)


def search_lookml_docs(query: str) -> str:
    """Search the LookML knowledge base for documentation relevant to `query`.

    Args:
        query: A natural language or keyword query about LookML syntax,
               patterns, or migration mappings.

    Returns:
        Relevant documentation content as a string, or a helpful message
        if no match is found.
    """
    return _search(query, _LOOKML_DIRS)
