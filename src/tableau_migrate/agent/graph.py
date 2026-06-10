"""LangGraph StateGraph builder for the migration agent.

The graph has four phase nodes:
  ingest → analyze → generate → validate

The validate node has a conditional edge back to generate on failure
(bounded to MAX_REFINEMENT_RETRIES retries) or to END on success.
"""
from __future__ import annotations
from tableau_migrate.agent.state import MigrationState
from tableau_migrate.agent.phases import (
    run_analyze_phase,
    run_decide_phase,
    run_generate_phase,
    run_ingest_phase,
    run_validate_phase,
)
from langgraph.graph import END, StateGraph

import logging
from typing import Any, Literal

logger = logging.getLogger(__name__)


MAX_REFINEMENT_RETRIES: int = 2


def should_stop_after(
    state: dict[str, Any],
) -> Literal["generate", "end"]:
    """Conditional edge function from decide node.

    Routes to END when ``state["config"]["stop_after"]`` is ``"analyze"``.
    Routes to generate otherwise (normal full-pipeline execution).
    """
    stop_after = state.get("config", {}).get("stop_after")
    if stop_after == "analyze":
        return "end"
    return "generate"


def should_refine(
    state: dict[str, Any],
) -> Literal["generate", "done"]:
    """Conditional edge function from validate node.

    Routes back to generate if validation failed and retry limit not reached.
    Routes to done (END) if validation passed or retry limit exhausted.
    """
    needs_refinement = state.get("needs_refinement", False)
    refinement_count = state.get("refinement_count", 0)

    if needs_refinement and refinement_count < MAX_REFINEMENT_RETRIES:
        logger.debug(
            "should_refine → generate (count=%d, max=%d)",
            refinement_count, MAX_REFINEMENT_RETRIES)
        return "generate"
    logger.debug(
        "should_refine → done (needs_refinement=%s, count=%d)",
        needs_refinement, refinement_count)
    return "done"


def build_graph(
    interrupt_before: list[str] | None = None,
    checkpointer: Any = None,
) -> StateGraph:
    """Build and compile the migration LangGraph StateGraph.

    Args:
        interrupt_before: Optional list of node names to interrupt before
                          (for human-in-the-loop assisted mode).
        checkpointer: Optional LangGraph checkpointer for state persistence.

    Returns:
        A compiled LangGraph StateGraph.
    """
    graph = StateGraph(MigrationState)

    graph.add_node("ingest", run_ingest_phase)
    graph.add_node("analyze", run_analyze_phase)
    graph.add_node("decide", run_decide_phase)
    graph.add_node("generate", run_generate_phase)
    graph.add_node("validate", run_validate_phase)

    graph.set_entry_point("ingest")
    graph.add_edge("ingest", "analyze")
    graph.add_edge("analyze", "decide")
    graph.add_conditional_edges(
        "decide",
        should_stop_after,
        {"generate": "generate", "end": END},
    )
    graph.add_edge("generate", "validate")

    graph.add_conditional_edges(
        "validate",
        should_refine,
        {"generate": "generate", "done": END},
    )

    compile_kwargs: dict[str, Any] = {}
    if interrupt_before:
        compile_kwargs["interrupt_before"] = interrupt_before
    if checkpointer is not None:
        compile_kwargs["checkpointer"] = checkpointer

    return graph.compile(**compile_kwargs)
