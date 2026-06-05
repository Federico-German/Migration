"""LangGraph state definition for the migration agent.

MigrationState is a TypedDict used as the shared state for the LangGraph
StateGraph. The reasoning_log uses an append-only reducer so records from
all phases accumulate without overwriting.
"""
from __future__ import annotations

import operator
from typing import Annotated, Any

from typing_extensions import TypedDict


def reasoning_log_reducer(
    existing: list[dict], new: list[dict]
) -> list[dict]:
    """Append-only reducer for the reasoning_log field.

    Equivalent to operator.add — new records are appended after existing.
    Records from previous phases are never overwritten or removed.
    """
    return operator.add(existing, new)


def decision_log_reducer(
    existing: list[dict], new: list[dict]
) -> list[dict]:
    """Append-only reducer for decision_log and unsupported_features fields."""
    return operator.add(existing, new)


def messages_reducer(
    existing: list, new: list
) -> list:
    """Append-only reducer for the messages field."""
    return operator.add(existing, new)


class MigrationState(TypedDict):
    """Shared state for the LangGraph migration agent.

    Sections:
        - Input: parameters supplied by the CLI.
        - Ingestion output: deterministic XML parsing result.
        - Analyze output: LLM-driven semantic model and reasoning.
        - Generate output: LLM-generated LookML artifacts.
        - Validate output: validation results and feedback loop state.
        - Human-in-the-loop: pending decisions and human responses.
        - LangGraph messages: accumulated LLM conversation context.
    """

    # Input
    input_path: str
    output_dir: str
    mode: str
    config: dict[str, Any]

    # Ingestion output (deterministic)
    raw_inventory: dict[str, Any]
    normalized_model: str
    semantic_graph_json: str

    # Analyze output (LLM-driven)
    semantic_model: dict[str, Any]
    reasoning_log: Annotated[list[dict[str, Any]], reasoning_log_reducer]

    # Generate output (LLM-driven)
    migration_plan: dict[str, Any]
    generated_artifacts: dict[str, str]

    # Validate output
    validation_results: list[dict[str, Any]]
    needs_refinement: bool
    refinement_feedback: str
    refinement_count: int

    # Decision output (from decide phase)
    decision_log: Annotated[list[dict[str, Any]], decision_log_reducer]
    unsupported_features: Annotated[list[dict[str, Any]], decision_log_reducer]

    # Human-in-the-loop
    pending_human_decisions: list[dict[str, Any]]
    human_responses: list[dict[str, Any]]

    # LangGraph messages
    messages: Annotated[list, messages_reducer]
