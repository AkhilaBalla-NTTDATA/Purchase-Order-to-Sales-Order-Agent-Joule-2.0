"""
Unit tests for the SampleAgent class and system prompt structure.
Tests run offline — LLM and MCP tools are mocked.
"""

import logging
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from app.agent import SampleAgent, get_system_prompt, _log_milestone


def test_get_system_prompt_contains_all_workflow_steps():
    sp = get_system_prompt()
    assert "PO Identification" in sp
    assert "PO Extraction" in sp
    assert "Customer Identification" in sp
    assert "Material Matching" in sp
    assert "Material Ranking" in sp
    assert "Duplicate Check" in sp
    assert "User Approval" in sp
    assert "Sales Order Creation" in sp


def test_get_system_prompt_contains_nine_steps():
    sp = get_system_prompt()
    # Verify all 9 steps are referenced
    for i in range(1, 10):
        assert f"{i}." in sp or f"Step {i}" in sp


def test_get_system_prompt_contains_all_absolute_rules():
    sp = get_system_prompt()
    rules = [
        "ONE_DOCUMENT_PER_SESSION",
        "RESOLVE_BEFORE_BACKEND",
        "VALIDATE_BEFORE_PERSIST",
        "APPROVAL_REQUIRED",
        "DUPLICATE_HARD_BLOCK",
        "NO_FABRICATION",
        "VERBATIM_ERRORS",
        "BACKEND_LINK_ONLY",
    ]
    for rule in rules:
        assert rule in sp, f"Rule {rule} not found in system prompt"


def test_get_system_prompt_contains_five_mcp_servers():
    sp = get_system_prompt()
    servers = [
        "file-upload-mcp-server",
        "document-ai-mcp-server",
        "cpg-search-mcp-server",
        "database-check-mcp-server",
        "so-creation-mcp-server",
    ]
    for server in servers:
        assert server in sp, f"MCP server {server} not referenced in system prompt"


def test_get_system_prompt_contains_all_14_tools():
    sp = get_system_prompt()
    tools = [
        "listUploadedDocuments", "getDocumentByName", "initiateSalesOrderProcess",
        "extractPurchaseOrder", "savePurchaseOrderData", "searchCustomers",
        "validateCustomerId", "saveCustomerSelection",
        "searchHistoricalMaterials", "searchMaterialCatalog", "rankMaterialCandidates",
        "validateMaterialId", "saveMaterialSelection", "reviewAndCreateSalesOrder",
    ]
    for tool in tools:
        assert tool in sp, f"Tool {tool} not referenced in system prompt"


def test_get_system_prompt_references_principal_propagation():
    sp = get_system_prompt()
    assert "SALES_ORDER_CREATION_FOR_PP" in sp
    assert "Principal Propagation" in sp or "OAuth2UserTokenExchange" in sp


def test_sample_agent_instantiates():
    agent = SampleAgent()
    assert agent is not None
    # SDK-managed attributes set in __init__
    assert agent.llm is not None
    assert agent._checkpointer is not None
    assert agent._summarization_middleware is not None


def test_log_milestone_achieved_format(caplog):
    with caplog.at_level(logging.INFO):
        _log_milestone("M1", "achieved", "test message", ref="doc-123", key="val")
    assert "M1.achieved: test message | ref=doc-123 | key=val" in caplog.text


def test_log_milestone_missed_format(caplog):
    with caplog.at_level(logging.WARNING):
        _log_milestone("M5", "missed", "check failed", ref="doc-123", error="timeout")
    assert "M5.missed: check failed | ref=doc-123 | error=timeout" in caplog.text


def test_log_milestone_ignores_none_kwargs(caplog):
    with caplog.at_level(logging.INFO):
        _log_milestone("M7", "achieved", "created", ref="doc-123", so=None)
    # None values should be excluded
    assert "so=None" not in caplog.text
    assert "M7.achieved: created | ref=doc-123" in caplog.text


@pytest.mark.asyncio
async def test_sample_agent_stream_with_mocked_tools():
    """Agent stream() yields a response dict with expected keys."""
    agent = SampleAgent()
    mock_tools = []

    # Mock _create_graph so no real LLM call is made
    mock_ai_msg = MagicMock()
    mock_ai_msg.content = "Here are the available Purchase Orders."
    mock_graph = MagicMock()
    mock_graph.ainvoke = AsyncMock(return_value={"messages": [mock_ai_msg]})

    with patch.object(agent, "_create_graph", return_value=mock_graph):
        with patch("app.mcp_providers.agw.get_user_sub", return_value="test-user"):
            results = []
            async for chunk in agent.stream("list documents", "ctx-001", tools=mock_tools):
                results.append(chunk)

    # First chunk is "Processing...", second is the final response
    assert len(results) == 2
    result = results[-1]
    assert result["is_task_complete"] is True
    assert result["require_user_input"] is False
    assert "Purchase Orders" in result["content"]


@pytest.mark.asyncio
async def test_sample_agent_milestone_m1_called():
    agent = SampleAgent()
    with patch("app.agent._instrument_m1", new_callable=AsyncMock) as mock_m1:
        await agent.milestone_m1("doc-ref-123", "PO-TEST.pdf", success=True)
        mock_m1.assert_called_once_with("doc-ref-123", "PO-TEST.pdf", True, None)


@pytest.mark.asyncio
async def test_sample_agent_milestone_m7_failure():
    agent = SampleAgent()
    with patch("app.agent._instrument_m7", new_callable=AsyncMock) as mock_m7:
        await agent.milestone_m7(
            "doc-ref-123", success=False,
            s4hana_error="Sold-to party not found"
        )
        mock_m7.assert_called_once()


def test_skills_directory_has_all_four_skills():
    import os
    skills_dir = os.path.join(os.path.dirname(__file__), "../app/skills")
    assert os.path.exists(skills_dir), "skills/ directory missing"
    expected_skills = [
        "po-extraction-workflow",
        "customer-matching-workflow",
        "material-matching-workflow",
        "duplicate-check-and-review",
    ]
    for skill in expected_skills:
        skill_md = os.path.join(skills_dir, skill, "SKILL.md")
        assert os.path.exists(skill_md), f"SKILL.md missing for {skill}"


def test_skill_md_frontmatter_valid():
    """Each SKILL.md must have name and description in frontmatter."""
    import os
    skills_dir = os.path.join(os.path.dirname(__file__), "../app/skills")
    for skill_name in os.listdir(skills_dir):
        skill_path = os.path.join(skills_dir, skill_name, "SKILL.md")
        if os.path.exists(skill_path):
            content = open(skill_path).read()
            assert "name:" in content, f"SKILL.md for {skill_name} missing 'name:' in frontmatter"
            assert "description:" in content, f"SKILL.md for {skill_name} missing 'description:' in frontmatter"


def test_no_sap_cloud_sdk_agentgateway_import():
    """Ensure agent.py does not import directly from sap_cloud_sdk.agentgateway at module level."""
    import os
    agent_src = open(
        os.path.join(os.path.dirname(__file__), "../app/agent.py")
    ).read()
    # agentgateway imports are only allowed in mcp_providers/agw.py, not agent.py
    assert "from sap_cloud_sdk.agentgateway" not in agent_src
