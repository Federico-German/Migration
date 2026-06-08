"""Tests for the ReAct loop engine (Task 18.3 + Task 2 logging)."""
from unittest.mock import MagicMock, patch
from langchain_core.messages import AIMessage, ToolCall, ToolMessage
from langchain_core.tools import tool


def _make_mock_llm(responses):
    """Return a mock LLM that returns successive AIMessage objects."""
    mock = MagicMock()
    mock.invoke.side_effect = responses
    mock.bind_tools.return_value = mock
    return mock


def _ai_msg(content="done", tool_calls=None, usage=None):
    """Helper to create a minimal AIMessage."""
    msg = AIMessage(content=content)
    if tool_calls:
        msg.tool_calls = tool_calls
    else:
        msg.tool_calls = []
    if usage:
        msg.usage_metadata = usage
    else:
        msg.usage_metadata = {
            "input_tokens": 10, "output_tokens": 5, "total_tokens": 15,
        }
    return msg


@tool
def dummy_tool(x: str) -> str:
    """A dummy tool for testing."""
    return f"result:{x}"


class TestReactLoopNoToolCalls:
    """18.3.1 — LLM returns no tool calls → loop returns final message immediately."""

    def test_no_tool_calls_returns_immediately(self):
        from tableau_migrate.agent.react import _run_react_loop
        llm = _make_mock_llm([_ai_msg("final answer")])
        result = _run_react_loop(
            llm=llm,
            tools=[dummy_tool],
            system_prompt="You are helpful.",
            user_message="Do something.",
            max_iterations=5,
        )
        assert result["final_message"].content == "final answer"
        assert llm.invoke.call_count == 1

    def test_result_has_token_usage_key(self):
        from tableau_migrate.agent.react import _run_react_loop
        llm = _make_mock_llm([_ai_msg("done")])
        result = _run_react_loop(
            llm=llm, tools=[], system_prompt="s", user_message="u",
            max_iterations=3,
        )
        assert "token_usage" in result
        assert isinstance(result["token_usage"], dict)


class TestReactLoopToolExecution:
    """18.3.2 — tool call → tool executed → ToolMessage appended → loop continues."""

    def test_tool_call_executed_and_loop_continues(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(
            name="dummy_tool", args={"x": "hello"}, id="tc1"
        )
        first_response = _ai_msg("thinking", tool_calls=[tool_call])
        second_response = _ai_msg("all done")

        llm = _make_mock_llm([first_response, second_response])

        result = _run_react_loop(
            llm=llm,
            tools=[dummy_tool],
            system_prompt="You are helpful.",
            user_message="Call the tool.",
            max_iterations=5,
        )
        assert llm.invoke.call_count == 2
        assert result["final_message"].content == "all done"

    def test_tool_result_appears_in_message_history(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(
            name="dummy_tool", args={"x": "world"}, id="tc2"
        )
        first_response = _ai_msg("thinking", tool_calls=[tool_call])
        second_response = _ai_msg("finished")

        llm = _make_mock_llm([first_response, second_response])
        _run_react_loop(
            llm=llm, tools=[dummy_tool],
            system_prompt="s", user_message="u", max_iterations=5,
        )
        second_call_messages = llm.invoke.call_args_list[1][0][0]
        tool_messages = [
            m for m in second_call_messages
            if isinstance(m, ToolMessage)
        ]
        assert len(tool_messages) == 1
        assert "result:world" in tool_messages[0].content


class TestReactLoopMaxIterations:
    """18.3.3 — loop terminates at max_iterations, returns last response."""

    def test_terminates_at_max_iterations(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(
            name="dummy_tool", args={"x": "x"}, id="tc_inf"
        )

        always_calls_tool = _ai_msg("still thinking", tool_calls=[tool_call])

        llm = MagicMock()
        llm.invoke.return_value = always_calls_tool
        llm.bind_tools.return_value = llm

        result = _run_react_loop(
            llm=llm, tools=[dummy_tool],
            system_prompt="s", user_message="u", max_iterations=3,
        )
        assert llm.invoke.call_count <= 3
        assert "final_message" in result


class TestReactLoopHallucinatedTool:
    """18.3.4 — unknown tool name → error ToolMessage, loop continues."""

    def test_unknown_tool_gets_error_message(self):
        from tableau_migrate.agent.react import _run_react_loop

        bad_call = ToolCall(
            name="nonexistent_tool", args={"x": "v"}, id="tc_bad"
        )
        first = _ai_msg("trying", tool_calls=[bad_call])
        second = _ai_msg("recovered")

        llm = _make_mock_llm([first, second])
        _run_react_loop(
            llm=llm, tools=[dummy_tool],
            system_prompt="s", user_message="u", max_iterations=5,
        )
        second_call_messages = llm.invoke.call_args_list[1][0][0]
        tool_messages = [
            m for m in second_call_messages
            if isinstance(m, ToolMessage)
        ]
        assert len(tool_messages) == 1
        assert "nonexistent_tool" in tool_messages[0].content.lower() \
            or "error" in tool_messages[0].content.lower() \
            or "unknown" in tool_messages[0].content.lower()


class TestReactLoopTokenUsage:
    """18.3.5 — token usage accumulated across all LLM calls."""

    def test_token_usage_summed_across_calls(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(
            name="dummy_tool", args={"x": "a"}, id="tc_tok"
        )
        first = _ai_msg("step1", tool_calls=[tool_call])
        first.usage_metadata = {
            "input_tokens": 100,
            "output_tokens": 50,
            "total_tokens": 150,
        }
        second = _ai_msg("done")
        second.usage_metadata = {
            "input_tokens": 80,
            "output_tokens": 30,
            "total_tokens": 110,
        }

        llm = _make_mock_llm([first, second])
        result = _run_react_loop(
            llm=llm, tools=[dummy_tool],
            system_prompt="s", user_message="u", max_iterations=5,
        )
        usage = result["token_usage"]
        assert usage["input_tokens"] == 180
        assert usage["output_tokens"] == 80
        assert usage["total_tokens"] == 260


class TestReactLoopIterationsCount:
    """Task 2 — result["iterations"] tracks LLM call count."""

    def test_iterations_is_one_when_no_tool_calls(self):
        from tableau_migrate.agent.react import _run_react_loop

        llm = _make_mock_llm([_ai_msg("done")])
        result = _run_react_loop(
            llm=llm, tools=[], system_prompt="s",
            user_message="u", max_iterations=5,
        )
        assert result["iterations"] == 1

    def test_iterations_counts_each_llm_call(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(name="dummy_tool", args={"x": "a"}, id="t1")
        first = _ai_msg("thinking", tool_calls=[tool_call])
        second = _ai_msg("done")
        llm = _make_mock_llm([first, second])

        result = _run_react_loop(
            llm=llm, tools=[dummy_tool], system_prompt="s",
            user_message="u", max_iterations=5,
        )
        assert result["iterations"] == 2

    def test_iterations_capped_at_max(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(name="dummy_tool", args={"x": "x"}, id="t2")
        always_calls = _ai_msg("loop", tool_calls=[tool_call])

        llm = MagicMock()
        llm.invoke.return_value = always_calls
        llm.bind_tools.return_value = llm

        result = _run_react_loop(
            llm=llm, tools=[dummy_tool], system_prompt="s",
            user_message="u", max_iterations=3,
        )
        assert result["iterations"] <= 3


class TestReactLoopToolCallsList:
    """Task 2 — result["tool_calls"] list with name and duration_ms."""

    def test_tool_calls_empty_when_no_tools_invoked(self):
        from tableau_migrate.agent.react import _run_react_loop

        llm = _make_mock_llm([_ai_msg("done")])
        result = _run_react_loop(
            llm=llm, tools=[], system_prompt="s",
            user_message="u", max_iterations=5,
        )
        assert result["tool_calls"] == []

    def test_tool_calls_contains_one_entry_per_tool_call(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(name="dummy_tool", args={"x": "v"}, id="t3")
        first = _ai_msg("thinking", tool_calls=[tool_call])
        second = _ai_msg("done")
        llm = _make_mock_llm([first, second])

        result = _run_react_loop(
            llm=llm, tools=[dummy_tool], system_prompt="s",
            user_message="u", max_iterations=5,
        )
        assert len(result["tool_calls"]) == 1
        assert result["tool_calls"][0]["name"] == "dummy_tool"

    def test_tool_calls_entry_has_duration_ms(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(name="dummy_tool", args={"x": "v"}, id="t4")
        first = _ai_msg("thinking", tool_calls=[tool_call])
        second = _ai_msg("done")
        llm = _make_mock_llm([first, second])

        result = _run_react_loop(
            llm=llm, tools=[dummy_tool], system_prompt="s",
            user_message="u", max_iterations=5,
        )
        entry = result["tool_calls"][0]
        assert "duration_ms" in entry
        assert isinstance(entry["duration_ms"], int)
        assert entry["duration_ms"] >= 0

    def test_tool_calls_entry_has_success_flag(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(name="dummy_tool", args={"x": "v"}, id="t5")
        first = _ai_msg("thinking", tool_calls=[tool_call])
        second = _ai_msg("done")
        llm = _make_mock_llm([first, second])

        result = _run_react_loop(
            llm=llm, tools=[dummy_tool], system_prompt="s",
            user_message="u", max_iterations=5,
        )
        assert result["tool_calls"][0]["success"] is True

    def test_two_tool_calls_across_iterations(self):
        from tableau_migrate.agent.react import _run_react_loop

        @tool
        def another_tool(y: str) -> str:
            """Another tool."""
            return f"other:{y}"

        tc1 = ToolCall(name="dummy_tool", args={"x": "a"}, id="t6a")
        tc2 = ToolCall(name="another_tool", args={"y": "b"}, id="t6b")
        first = _ai_msg("step1", tool_calls=[tc1])
        second = _ai_msg("step2", tool_calls=[tc2])
        third = _ai_msg("done")
        llm = _make_mock_llm([first, second, third])

        result = _run_react_loop(
            llm=llm,
            tools=[dummy_tool, another_tool],
            system_prompt="s",
            user_message="u",
            max_iterations=5,
        )
        assert len(result["tool_calls"]) == 2
        names = [tc["name"] for tc in result["tool_calls"]]
        assert "dummy_tool" in names
        assert "another_tool" in names


class TestReactLoopReasoningTexts:
    """result['reasoning_texts'] captures LLM text content from each iteration."""

    def test_reasoning_texts_present_in_result(self):
        from tableau_migrate.agent.react import _run_react_loop

        llm = _make_mock_llm(
            [_ai_msg("I analyzed the model and found 3 views.")])
        result = _run_react_loop(
            llm=llm, tools=[], system_prompt="s",
            user_message="u", max_iterations=5,
        )
        assert "reasoning_texts" in result
        assert isinstance(result["reasoning_texts"], list)

    def test_reasoning_texts_captures_ai_content(self):
        from tableau_migrate.agent.react import _run_react_loop

        llm = _make_mock_llm(
            [_ai_msg("The view has 5 dimensions and 2 measures.")])
        result = _run_react_loop(
            llm=llm, tools=[], system_prompt="s",
            user_message="u", max_iterations=5,
        )
        assert len(result["reasoning_texts"]) == 1
        assert "5 dimensions" in result["reasoning_texts"][0]

    def test_reasoning_texts_across_multiple_iterations(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(name="dummy_tool", args={"x": "a"}, id="tr1")
        first = _ai_msg("Step 1: reading the model", tool_calls=[tool_call])
        second = _ai_msg("Step 2: enrichment complete")
        llm = _make_mock_llm([first, second])

        result = _run_react_loop(
            llm=llm, tools=[dummy_tool], system_prompt="s",
            user_message="u", max_iterations=5,
        )
        assert len(result["reasoning_texts"]) == 2
        assert "Step 1" in result["reasoning_texts"][0]
        assert "Step 2" in result["reasoning_texts"][1]

    def test_reasoning_texts_skips_empty_content(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(name="dummy_tool", args={"x": "a"}, id="tr2")
        first = _ai_msg("", tool_calls=[tool_call])
        second = _ai_msg("Final reasoning here")
        llm = _make_mock_llm([first, second])

        result = _run_react_loop(
            llm=llm, tools=[dummy_tool], system_prompt="s",
            user_message="u", max_iterations=5,
        )
        assert len(result["reasoning_texts"]) == 1
        assert "Final reasoning" in result["reasoning_texts"][0]


class TestReactLoopLoggerEmission:
    """Task 2 — logger param: react_iter events emitted per iteration."""

    def _make_mock_logger(self):
        logger = MagicMock()
        logger.emit = MagicMock()
        return logger

    def test_logger_none_does_not_raise(self):
        from tableau_migrate.agent.react import _run_react_loop

        llm = _make_mock_llm([_ai_msg("done")])
        result = _run_react_loop(
            llm=llm, tools=[], system_prompt="s",
            user_message="u", max_iterations=3, logger=None,
        )
        assert "iterations" in result

    def test_logger_emit_called_once_per_iteration(self):
        from tableau_migrate.agent.react import _run_react_loop

        tool_call = ToolCall(name="dummy_tool", args={"x": "a"}, id="t7")
        first = _ai_msg("thinking", tool_calls=[tool_call])
        second = _ai_msg("done")
        llm = _make_mock_llm([first, second])
        logger = self._make_mock_logger()

        _run_react_loop(
            llm=llm, tools=[dummy_tool], system_prompt="s",
            user_message="u", max_iterations=5,
            logger=logger, phase="analyze", context="ds1",
        )
        assert logger.emit.call_count == 2

    def test_react_iter_event_has_required_fields(self):
        from tableau_migrate.agent.react import _run_react_loop

        llm = _make_mock_llm([_ai_msg("done")])
        logger = self._make_mock_logger()

        _run_react_loop(
            llm=llm, tools=[], system_prompt="s",
            user_message="u", max_iterations=5,
            logger=logger, phase="generate", context="orders",
        )
        call_kwargs = logger.emit.call_args[0][0]
        assert call_kwargs["event"] == "react_iter"
        assert call_kwargs["phase"] == "generate"
        assert call_kwargs["context"] == "orders"
        assert "iteration" in call_kwargs
        assert "tool_calls" in call_kwargs
        assert "token_usage" in call_kwargs

    def test_react_iter_iteration_is_one_indexed(self):
        from tableau_migrate.agent.react import _run_react_loop

        llm = _make_mock_llm([_ai_msg("done")])
        logger = self._make_mock_logger()

        _run_react_loop(
            llm=llm, tools=[], system_prompt="s",
            user_message="u", max_iterations=5,
            logger=logger, phase="analyze", context="ds",
        )
        call_kwargs = logger.emit.call_args[0][0]
        assert call_kwargs["iteration"] == 1
