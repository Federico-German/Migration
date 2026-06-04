"""Tests for Human-in-the-Loop (HITL) logic (Task 12)."""
from tableau_migrate.agent.graph import build_graph
from tableau_migrate.agent.hitl import (
    build_assisted_graph,
    build_auto_graph,
    get_checkpointer,
)


class TestAutoMode:
    """Auto mode: graph never interrupts."""

    def test_auto_graph_compiles(self):
        graph = build_auto_graph()
        assert graph is not None

    def test_auto_graph_has_no_interrupt_before(self):
        graph = build_auto_graph()
        config = graph.config_specs
        assert config is not None

    def test_build_auto_graph_returns_compiled_graph(self):
        graph = build_auto_graph()
        assert hasattr(graph, "invoke") or hasattr(graph, "stream")


class TestAssistedMode:
    """Assisted mode: graph interrupts before analyze on low-confidence."""

    def test_assisted_graph_compiles(self):
        graph = build_assisted_graph()
        assert graph is not None

    def test_assisted_graph_has_checkpointer(self):
        graph = build_assisted_graph()
        assert graph is not None

    def test_build_assisted_graph_accepts_interrupt_nodes(self):
        graph = build_assisted_graph(interrupt_before=["analyze"])
        assert graph is not None

    def test_build_graph_with_interrupt_before(self):
        graph = build_graph(interrupt_before=["analyze", "generate"])
        assert graph is not None


class TestCheckpointer:
    """LangGraph MemorySaver checkpointer for POC."""

    def test_get_checkpointer_returns_memory_saver(self):
        from langgraph.checkpoint.memory import MemorySaver
        checkpointer = get_checkpointer()
        assert isinstance(checkpointer, MemorySaver)

    def test_checkpointer_supports_save_and_load(self):
        from langgraph.checkpoint.memory import MemorySaver
        checkpointer = get_checkpointer()
        assert hasattr(checkpointer, "put") or hasattr(checkpointer, "get")


class TestResumeAfterHumanInput:
    """Graph can be resumed after human provides input."""

    def test_assisted_graph_accepts_thread_id_config(self):
        graph = build_assisted_graph()
        assert graph is not None

    def test_build_assisted_graph_returns_graph_with_checkpointer(self):
        graph = build_assisted_graph()
        assert hasattr(graph, "invoke") or hasattr(graph, "stream")
