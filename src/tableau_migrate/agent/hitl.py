"""Human-in-the-Loop (HITL) configuration for the LangGraph agent.

Provides two graph builder variants:
- build_auto_graph: no interrupts, runs to completion
- build_assisted_graph: uses interrupt_before + MemorySaver for checkpointing

The MemorySaver checkpointer is appropriate for the POC; swap to a
persistent checkpointer (e.g., SqliteSaver) for production use.
"""
from __future__ import annotations

from langgraph.checkpoint.memory import MemorySaver

from tableau_migrate.agent.graph import build_graph

_DEFAULT_ASSISTED_NODES = ["analyze"]


def get_checkpointer() -> MemorySaver:
    """Return a fresh MemorySaver checkpointer for LangGraph.

    MemorySaver stores checkpoints in-process memory. Suitable for POC;
    replace with a persistent checkpointer for multi-session use.
    """
    return MemorySaver()


def build_auto_graph():
    """Build a compiled graph with no interrupts (fully automatic mode).

    Returns:
        A compiled LangGraph StateGraph that runs all phases without pausing.
    """
    return build_graph(interrupt_before=None)


def build_assisted_graph(
    interrupt_before: list[str] | None = None,
):
    """Build a compiled graph with checkpointing for assisted (HITL) mode.

    The graph uses a MemorySaver checkpointer so it can be interrupted and
    resumed with human input.

    Args:
        interrupt_before: Node names to interrupt before. Defaults to
                          ["analyze"] so the human can review the semantic
                          model before LookML generation begins.

    Returns:
        A compiled LangGraph StateGraph with a MemorySaver checkpointer.
    """
    nodes = interrupt_before if interrupt_before is not None else _DEFAULT_ASSISTED_NODES
    checkpointer = get_checkpointer()
    return build_graph(interrupt_before=nodes, checkpointer=checkpointer)
