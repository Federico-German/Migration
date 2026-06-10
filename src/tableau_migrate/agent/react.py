"""ReAct loop engine for LLM-driven phase nodes.

Provides ``_run_react_loop``: a self-contained reason → act → observe
loop that drives the analyze and generate phases.  The loop is not
coupled to LangGraph state — it takes plain inputs and returns a plain
dict, making it easy to unit-test with a mock LLM.
"""
from __future__ import annotations
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

import logging
import time
from typing import Any

_log = logging.getLogger(__name__)


def _time_tool_call(
    tool_map: dict,
    tool_name: str,
    tool_args: Any,
) -> tuple[str, int, bool]:
    """Invoke a tool and measure its wall-clock duration.

    Args:
        tool_map: Mapping of tool name to LangChain tool object.
        tool_name: Name of the tool to invoke.
        tool_args: Arguments to pass to the tool.

    Returns:
        Tuple of (result_str, duration_ms, success).
    """
    t0 = time.perf_counter()
    success = True
    if tool_name not in tool_map:
        result = (
            f"Error: unknown tool '{tool_name}'. "
            f"Available tools: {list(tool_map.keys())}"
        )
        success = False
    else:
        try:
            result = str(tool_map[tool_name].invoke(tool_args))
        except Exception as exc:
            result = f"Tool error: {exc}"
            success = False
    duration_ms = int((time.perf_counter() - t0) * 1000)
    return result, duration_ms, success


def _run_react_loop(
    llm: Any,
    tools: list,
    system_prompt: str,
    user_message: str,
    max_iterations: int = 10,
    logger: Any = None,
    phase: str = "",
    context: str = "",
) -> dict[str, Any]:
    """Run a ReAct (reason + act) loop until the LLM stops calling tools.

    Args:
        llm: A LangChain chat model (or mock).  The model is called with
             the accumulated message list on every iteration.
        tools: List of LangChain tool objects available to the LLM.
        system_prompt: System message content for the LLM.
        user_message: Initial human message content.
        max_iterations: Hard cap on the number of LLM calls.  When
                        reached the last response is returned even if
                        tool calls are still pending.
        logger: Optional RunLogger.  When provided, emits one
                ``react_iter`` event per LLM call.
        phase: Phase name for the ``react_iter`` event (e.g. "analyze").
        context: Datasource or view name for the ``react_iter`` event.

    Returns:
        A dict with:
        - ``final_message``: The last ``AIMessage`` produced.
        - ``token_usage``: Cumulative ``{input_tokens, output_tokens,
          total_tokens}`` across all LLM calls in the loop.
        - ``iterations``: Number of LLM calls made.
        - ``tool_calls``: List of ``{name, duration_ms, success}`` dicts
          for every tool call executed across all iterations.
    """
    tool_map = {t.name: t for t in tools}

    messages: list = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_message),
    ]

    token_usage: dict[str, int] = {
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
    }

    last_response: AIMessage = AIMessage(content="")
    bound_llm = llm.bind_tools(tools) if tools else llm
    iterations = 0
    all_tool_calls: list[dict[str, Any]] = []
    reasoning_texts: list[str] = []

    for _ in range(max_iterations):
        _log.debug(
            "phase=%s ctx=%s iter=%d/%d — calling LLM (%d msgs)",
            phase, context, iterations + 1, max_iterations, len(messages))
        response: AIMessage = bound_llm.invoke(messages)
        _log.debug(
            "phase=%s ctx=%s iter=%d — LLM responded",
            phase, context, iterations + 1)
        last_response = response
        iterations += 1

        usage = getattr(response, "usage_metadata", None) or {}
        iter_tokens = {
            "input_tokens": usage.get("input_tokens", 0),
            "output_tokens": usage.get("output_tokens", 0),
            "total_tokens": usage.get("total_tokens", 0),
        }
        token_usage["input_tokens"] += iter_tokens["input_tokens"]
        token_usage["output_tokens"] += iter_tokens["output_tokens"]
        token_usage["total_tokens"] += iter_tokens["total_tokens"]

        content = getattr(response, "content", "") or ""
        if content.strip():
            reasoning_texts.append(content)

        tool_calls = getattr(response, "tool_calls", []) or []

        iter_tool_records: list[dict[str, Any]] = []
        if tool_calls:
            messages.append(response)

            for tc in tool_calls:
                tool_name = tc["name"] if isinstance(tc, dict) else tc.name
                tool_args = tc["args"] if isinstance(tc, dict) else tc.args
                tool_id = tc["id"] if isinstance(tc, dict) else tc.id

                _log.debug(
                    "phase=%s ctx=%s — calling tool '%s'",
                    phase, context, tool_name)
                tool_result, duration_ms, success = _time_tool_call(
                    tool_map, tool_name, tool_args
                )
                _log.debug(
                    "phase=%s ctx=%s — tool '%s' done (%dms, ok=%s)",
                    phase, context, tool_name, duration_ms, success)
                record = {
                    "name": tool_name,
                    "duration_ms": duration_ms,
                    "success": success,
                }
                iter_tool_records.append(record)
                all_tool_calls.append(record)

                messages.append(
                    ToolMessage(content=tool_result, tool_call_id=tool_id)
                )

        if logger is not None:
            logger.emit({
                "event": "react_iter",
                "phase": phase,
                "context": context,
                "iteration": iterations,
                "tool_calls": iter_tool_records,
                "token_usage": iter_tokens,
            })

        if not tool_calls:
            _log.debug(
                "phase=%s ctx=%s — no tool calls, loop done after %d iters",
                phase, context, iterations)
            break

    return {
        "final_message": last_response,
        "token_usage": token_usage,
        "iterations": iterations,
        "tool_calls": all_tool_calls,
        "reasoning_texts": reasoning_texts,
    }
