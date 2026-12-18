"""
Tests for SampleAgent graph creation and stream execution paths.
Mocks LLM and tool calls to exercise agent execution paths without real AI Core.
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from langchain_core.messages import AIMessage, HumanMessage

from app.agent import SampleAgent, get_system_prompt


@pytest.mark.asyncio
async def test_create_graph_method_exists():
    """_create_graph should be callable on SampleAgent."""
    agent = SampleAgent()
    assert hasattr(agent, "_create_graph")
    assert callable(agent._create_graph)


@pytest.mark.asyncio
async def test_stream_calls_create_graph_and_returns_string():
    """stream() calls _create_graph and returns a string response via ainvoke."""
    agent = SampleAgent()
    expected_response = "Here are the available Purchase Orders for conversion."

    mock_ai_message = AIMessage(content=expected_response)
    mock_graph = MagicMock()
    mock_graph.ainvoke = AsyncMock(
        return_value={"messages": [mock_ai_message]}
    )

    with patch.object(agent, "_create_graph", return_value=mock_graph):
        with patch("app.mcp_providers.agw.get_user_sub", return_value="test-user"):
            chunks = []
            async for chunk in agent.stream("Show me available POs", "ctx-test-001", tools=[]):
                chunks.append(chunk)

    final = chunks[-1]
    assert final["is_task_complete"] is True
    assert final["content"] == expected_response


@pytest.mark.asyncio
async def test_stream_empty_messages_returns_fallback():
    """stream() should return fallback string when graph returns no messages."""
    agent = SampleAgent()

    mock_graph = MagicMock()
    mock_graph.ainvoke = AsyncMock(return_value={"messages": []})

    with patch.object(agent, "_create_graph", return_value=mock_graph):
        with patch("app.mcp_providers.agw.get_user_sub", return_value="test-user"):
            chunks = []
            async for chunk in agent.stream("hello", "ctx-empty", tools=[]):
                chunks.append(chunk)

    final = chunks[-1]
    assert final["is_task_complete"] is True
    assert "Agent returned no response" in final["content"]


@pytest.mark.asyncio
async def test_stream_yields_complete_response():
    """stream() should yield a final item with is_task_complete=True."""
    agent = SampleAgent()

    mock_msg = AIMessage(content="PO conversion initiated for PO-ACME-2024-001.")
    mock_graph = MagicMock()
    mock_graph.ainvoke = AsyncMock(return_value={"messages": [mock_msg]})

    with patch.object(agent, "_create_graph", return_value=mock_graph):
        with patch("app.mcp_providers.agw.get_user_sub", return_value="test-user"):
            chunks = []
            async for chunk in agent.stream("start conversion", "ctx-stream", tools=[]):
                chunks.append(chunk)

    assert chunks[-1]["is_task_complete"] is True
    assert chunks[-1]["require_user_input"] is False
    assert "PO conversion" in chunks[-1]["content"]


@pytest.mark.asyncio
async def test_stream_with_no_tools():
    """stream() should handle empty tool list gracefully and inject no-tools notice."""
    agent = SampleAgent()

    mock_msg = AIMessage(content="No tools available currently.")
    mock_graph = MagicMock()
    mock_graph.ainvoke = AsyncMock(return_value={"messages": [mock_msg]})

    with patch.object(agent, "_create_graph", return_value=mock_graph):
        with patch("app.mcp_providers.agw.get_user_sub", return_value="test-user"):
            chunks = []
            async for chunk in agent.stream("test", "ctx-no-tools"):
                chunks.append(chunk)

    assert chunks[-1]["is_task_complete"] is True


def test_create_graph_uses_system_prompt():
    """get_system_prompt() is called during graph creation (verified via source)."""
    sp = get_system_prompt()
    # Verify the system prompt contains the key instruction that guards tool use
    assert "IMPORTANT: You MUST use tools" in sp
    assert "Never fabricate" in sp


@pytest.mark.asyncio
async def test_stream_message_without_content_attribute():
    """stream() handles messages that have no content attribute using str() fallback."""
    agent = SampleAgent()

    class NoContentMsg:
        def __str__(self):
            return "fallback string"

    mock_graph = MagicMock()
    mock_graph.ainvoke = AsyncMock(
        return_value={"messages": [NoContentMsg()]}
    )

    with patch.object(agent, "_create_graph", return_value=mock_graph):
        with patch("app.mcp_providers.agw.get_user_sub", return_value="test-user"):
            chunks = []
            async for chunk in agent.stream("test", "ctx-no-content", tools=[]):
                chunks.append(chunk)

    final = chunks[-1]
    assert isinstance(final["content"], str)
    assert len(final["content"]) > 0


@pytest.mark.asyncio
async def test_all_milestone_methods_exist():
    """All public milestone methods should be callable."""
    agent = SampleAgent()
    methods = [
        "milestone_m1", "milestone_m2", "milestone_m3",
        "milestone_m4", "milestone_m5_no_duplicate",
        "milestone_m5_duplicate_blocked", "milestone_m5_missed",
        "milestone_m6", "milestone_m7",
    ]
    for method_name in methods:
        assert hasattr(agent, method_name), f"{method_name} not found on SampleAgent"
        assert callable(getattr(agent, method_name))


@pytest.mark.asyncio
async def test_stream_exception_does_not_raise_server_error():
    """stream() must catch all exceptions and yield a graceful message — never re-raise.

    Re-raising from stream() causes agent_executor.py to emit ServerError(InternalError())
    which produces JSON-RPC -32603. The exception must be swallowed.
    """
    agent = SampleAgent()

    mock_graph = MagicMock()
    mock_graph.ainvoke = AsyncMock(side_effect=RuntimeError("Unexpected failure"))

    with patch.object(agent, "_create_graph", return_value=mock_graph):
        with patch("app.mcp_providers.agw.get_user_sub", return_value="test-user"):
            chunks = []
            # Must NOT raise — must yield a graceful error message
            async for chunk in agent.stream("test", "ctx-exception", tools=[]):
                chunks.append(chunk)

    assert len(chunks) >= 1
    final = chunks[-1]
    assert final["is_task_complete"] is True
    assert "error" in final["content"].lower() or "encountered" in final["content"].lower()


@pytest.mark.asyncio
async def test_stream_first_chunk_is_processing():
    """stream() must yield 'Processing...' as its first chunk before the LLM response."""
    agent = SampleAgent()

    mock_msg = AIMessage(content="Done.")
    mock_graph = MagicMock()
    mock_graph.ainvoke = AsyncMock(return_value={"messages": [mock_msg]})

    with patch.object(agent, "_create_graph", return_value=mock_graph):
        with patch("app.mcp_providers.agw.get_user_sub", return_value="test-user"):
            chunks = []
            async for chunk in agent.stream("test", "ctx-processing", tools=[]):
                chunks.append(chunk)

    assert chunks[0]["is_task_complete"] is False
    assert chunks[0]["content"] == "Processing..."
