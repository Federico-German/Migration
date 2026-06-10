"""Parallel batched description enrichment for the analyze phase.

After the ReAct loop runs, this module fills in ``description: None``
fields using parallel structured-output LLM calls.
"""
from __future__ import annotations

import json
import logging
import math
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from tableau_migrate.agent.prompts import get_system_prompt
from tableau_migrate.agent.schemas import DescriptionBatch

logger = logging.getLogger(__name__)

_SLIM_KEYS = ("name", "original_name", "lookml_type",
              "datatype", "sql", "formula")


def _enrich_descriptions(
    llm: Any,
    fields: list[dict],
    ds_name: str,
    batch_size: int = 50,
    max_concurrency: int = 5,
) -> dict[str, str]:
    """Generate business-intent descriptions for undescribed fields.

    Sends batches of fields to the LLM using structured output and returns
    a mapping of field name → description for newly described fields only.
    Fields that already have a description are excluded from the LLM call.

    Args:
        llm: A LangChain chat model that supports ``.with_structured_output()``.
        fields: List of field dicts from the semantic model.
        ds_name: Datasource name included in the user message for domain context.
        batch_size: Number of fields per batch (default 50).
        max_concurrency: Max concurrent LLM calls via ``.batch()`` (default 5).

    Returns:
        Dict mapping field name to generated description for undescribed fields.
        Returns empty dict if all fields are already described or on total failure.
    """
    undescribed = [f for f in fields if not f.get("description")]
    if not undescribed:
        return {}

    system_prompt = get_system_prompt("describe")

    n_batches = math.ceil(len(undescribed) / batch_size)
    chunks = [
        undescribed[i * batch_size: (i + 1) * batch_size]
        for i in range(n_batches)
    ]

    structured_llm = llm.with_structured_output(DescriptionBatch)

    descriptions: dict[str, str] = {}
    any_success = False

    for chunk_idx, chunk in enumerate(chunks):
        logger.debug(
            "ds='%s' batch %d/%d (%d fields) — calling LLM",
            ds_name, chunk_idx + 1, n_batches, len(chunk))
        messages = [
            SystemMessage(content=system_prompt),
            HumanMessage(content=_build_user_message(chunk, ds_name)),
        ]
        try:
            results = structured_llm.batch(
                [messages],
                config={"max_concurrency": max_concurrency},
            )
            logger.debug(
                "ds='%s' batch %d/%d — LLM responded",
                ds_name, chunk_idx + 1, n_batches)
            for batch_result in results:
                try:
                    for fd in batch_result.descriptions:
                        descriptions[fd.name] = fd.description
                    any_success = True
                except Exception as exc:
                    logger.error(
                        "Error processing batch result: %s", exc
                    )
        except Exception as exc:
            logger.error(
                "Description enrichment batch failed for datasource %r: %s",
                ds_name,
                exc,
            )

    if not any_success and not descriptions:
        return {}

    return descriptions


def _build_user_message(fields: list[dict], ds_name: str) -> str:
    """Build the user message payload for a description batch."""
    slim_fields = [
        {k: f.get(k) for k in _SLIM_KEYS}
        for f in fields
    ]
    return (
        f"Datasource: {ds_name}\n\n"
        f"Generate one-line business-intent descriptions for each field:\n"
        f"{json.dumps(slim_fields, indent=2)}"
    )
