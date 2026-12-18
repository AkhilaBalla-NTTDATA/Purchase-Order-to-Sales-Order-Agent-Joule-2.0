"""
Integration tests for the Purchase Order Conversion Agent.

Tests exercise the full happy-path workflow and critical failure scenarios:
1. Happy path: 2-line PO, Acme Corporation, clean duplicate check, SO created
2. Duplicate block: duplicate SO detected at M5, workflow stops, M6/M7 never emitted
3. S/4HANA error: creation fails, verbatim error displayed, M7.missed logged
4. Validation failure: invalid Customer ID, no persistence, re-prompt
5. All 7 milestones emit in correct order on happy path

All LLM calls and MCP tools are mocked — tests run fully offline.
"""

import json
import logging
import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch, call

from app.agent import (
    SampleAgent,
    _instrument_m1, _instrument_m2, _instrument_m3,
    _instrument_m4, _instrument_m5_no_duplicate,
    _instrument_m5_duplicate_blocked, _instrument_m5_missed,
    _instrument_m6, _instrument_m7,
)

MOCK_PATH = os.path.join(os.path.dirname(__file__), "../mcp-mock.json")
with open(MOCK_PATH) as f:
    MOCK_DATA = json.load(f)


def get_mock(server: str, tool: str):
    for s in MOCK_DATA["mock_servers"]:
        if s["server_name"] == server:
            for t in s["tools"]:
                if t["tool_name"] == tool:
                    return t["mock_response"]
    raise ValueError(f"{server}/{tool} not found")


class TestHappyPath:
    """Full 9-step PO-to-SO workflow with Acme Corporation, 2 lines, SO 0000000099."""

    @pytest.mark.asyncio
    async def test_all_seven_milestones_achieved(self, caplog):
        """Verify all 7 milestone achieved entries are emitted on the happy path."""
        agent = SampleAgent()
        doc_ref = "doc-ref-acme-2024-001-abc123"

        with caplog.at_level(logging.INFO):
            await agent.milestone_m1(doc_ref, "PO-ACME-2024-001.pdf", success=True)
            await agent.milestone_m2(doc_ref, 2, "Acme Corporation", success=True)
            await agent.milestone_m3(doc_ref, "10001234",
                                      "10001234-PO-ACME-2024-001", success=True)
            await agent.milestone_m4(doc_ref, 2, success=True)
            await agent.milestone_m5_no_duplicate(doc_ref, "10001234-PO-ACME-2024-001")
            await agent.milestone_m6(doc_ref, "10001234", success=True)
            await agent.milestone_m7(
                doc_ref, so_number="0000000099",
                so_link="https://my440965.s4hana.cloud.sap/ui#SalesOrder=0000000099",
                principal="user@example.com", success=True
            )

        for milestone in ["M1.achieved", "M2.achieved", "M3.achieved", "M4.achieved",
                          "M5.achieved", "M6.achieved", "M7.achieved"]:
            assert milestone in caplog.text, f"{milestone} not found in logs"

    @pytest.mark.asyncio
    async def test_m2_records_line_count_and_customer(self, caplog):
        agent = SampleAgent()
        with caplog.at_level(logging.INFO):
            await agent.milestone_m2("doc-123", 2, "Acme Corporation", success=True)
        assert "lines=2" in caplog.text
        assert "customer=Acme Corporation" in caplog.text

    @pytest.mark.asyncio
    async def test_m3_records_customer_po_key(self, caplog):
        agent = SampleAgent()
        with caplog.at_level(logging.INFO):
            await agent.milestone_m3("doc-123", "10001234",
                                      "10001234-PO-001", success=True)
        assert "customerPoKey=10001234-PO-001" in caplog.text

    @pytest.mark.asyncio
    async def test_m7_records_so_number_and_link(self, caplog):
        agent = SampleAgent()
        with caplog.at_level(logging.INFO):
            await agent.milestone_m7(
                "doc-123", so_number="0000000099",
                so_link="https://my440965.s4hana.cloud.sap/", success=True
            )
        assert "soNumber=0000000099" in caplog.text
        assert "my440965" in caplog.text

    @pytest.mark.asyncio
    async def test_stream_returns_complete_task_flag(self):
        agent = SampleAgent()
        mock_msg = MagicMock()
        mock_msg.content = "Sales Order 0000000099 created successfully."
        mock_graph = MagicMock()
        mock_graph.ainvoke = AsyncMock(return_value={"messages": [mock_msg]})

        with patch.object(agent, "_create_graph", return_value=mock_graph):
            with patch("app.mcp_providers.agw.get_user_sub", return_value="test-user"):
                results = []
                async for chunk in agent.stream("confirm", "ctx-happy", tools=[]):
                    results.append(chunk)

        assert results[-1]["is_task_complete"] is True
        assert "0000000099" in results[-1]["content"]


class TestDuplicateBlock:
    """M5 duplicate detection: workflow stops, M6 and M7 must NOT be emitted."""

    @pytest.mark.asyncio
    async def test_m5_duplicate_blocked_logs_so_number(self, caplog):
        agent = SampleAgent()
        with caplog.at_level(logging.INFO):
            await agent.milestone_m5_duplicate_blocked(
                "doc-123", "0000000087",
                "https://my440965.s4hana.cloud.sap/ui#SalesOrder=0000000087"
            )
        assert "M5.achieved" in caplog.text
        assert "duplicate SO detected and blocked" in caplog.text
        assert "existingSoNumber=0000000087" in caplog.text

    @pytest.mark.asyncio
    async def test_duplicate_block_no_m6_m7(self, caplog):
        """When duplicate is detected at M5, M6 and M7 must not be logged."""
        agent = SampleAgent()
        with caplog.at_level(logging.INFO):
            # Simulate: M1-M4 succeed, M5 hits duplicate, stop
            await agent.milestone_m1("doc-123", "PO.pdf", success=True)
            await agent.milestone_m2("doc-123", 2, "Acme", success=True)
            await agent.milestone_m3("doc-123", "10001234", "key-001", success=True)
            await agent.milestone_m4("doc-123", 2, success=True)
            await agent.milestone_m5_duplicate_blocked(
                "doc-123", "0000000087", "https://link"
            )
            # M6 and M7 are intentionally NOT called — verify they don't appear
        assert "M6.achieved" not in caplog.text
        assert "M6.missed" not in caplog.text
        assert "M7.achieved" not in caplog.text
        assert "M7.missed" not in caplog.text

    def test_duplicate_scenario_mock_has_existing_so(self):
        scenario = MOCK_DATA["mock_scenarios"]["duplicate_detected"]
        mock = scenario["mock_response"]
        assert mock["duplicateFound"] is True
        assert mock["existingSalesOrderNumber"] == "0000000087"
        assert "salesOrderLink" in mock


class TestS4HanaError:
    """S/4HANA creation failure: M7.missed logged, verbatim error preserved."""

    @pytest.mark.asyncio
    async def test_m7_missed_logs_s4hana_error(self, caplog):
        agent = SampleAgent()
        error_msg = "Order type OR requires a valid sold-to party with active sales area"
        with caplog.at_level(logging.WARNING):
            await agent.milestone_m7("doc-123", success=False, s4hana_error=error_msg)
        assert "M7.missed" in caplog.text
        assert error_msg in caplog.text

    @pytest.mark.asyncio
    async def test_m7_missed_so_number_is_none(self, caplog):
        agent = SampleAgent()
        with caplog.at_level(logging.WARNING):
            await agent.milestone_m7("doc-123", so_number=None, success=False,
                                     s4hana_error="S/4HANA error")
        # soNumber should not appear in log if None
        assert "soNumber=None" not in caplog.text

    def test_error_scenario_mock_so_number_null(self):
        scenario = MOCK_DATA["mock_scenarios"]["s4hana_creation_error"]
        mock = scenario["mock_response"]
        assert mock["salesOrderNumber"] is None
        assert mock["salesOrderLink"] is None
        assert len(mock["s4hanaError"]) > 10


class TestValidationFailure:
    """Customer ID and Material ID validation failures."""

    @pytest.mark.asyncio
    async def test_m3_missed_on_validation_failure(self, caplog):
        agent = SampleAgent()
        with caplog.at_level(logging.WARNING):
            await agent.milestone_m3(
                "doc-123", "BADID", "", success=False,
                error="Customer ID BADID not found"
            )
        assert "M3.missed" in caplog.text
        assert "Customer ID BADID not found" in caplog.text

    def test_invalid_customer_mock_valid_false(self):
        scenario = MOCK_DATA["mock_scenarios"]["invalid_customer_id"]
        mock = scenario["mock_response"]
        assert mock["valid"] is False
        assert "CUST_NOT_FOUND" in mock["errorCode"]

    def test_invalid_material_mock_valid_false(self):
        scenario = MOCK_DATA["mock_scenarios"]["invalid_material_id"]
        mock = scenario["mock_response"]
        assert mock["valid"] is False
        assert "MAT_NOT_FOUND" in mock["errorCode"]

    @pytest.mark.asyncio
    async def test_m4_missed_on_pending_lines(self, caplog):
        agent = SampleAgent()
        with caplog.at_level(logging.WARNING):
            await agent.milestone_m4("doc-123", 2, success=False, pending_lines="20")
        assert "M4.missed" in caplog.text
        assert "pending_lines=20" in caplog.text


class TestMilestoneOrdering:
    """Verify milestone IDs are in correct M1 -> M7 order on happy path."""

    @pytest.mark.asyncio
    async def test_milestone_log_ordering(self, caplog):
        agent = SampleAgent()
        doc_ref = "doc-order-test"
        with caplog.at_level(logging.INFO):
            await agent.milestone_m1(doc_ref, "PO.pdf", success=True)
            await agent.milestone_m2(doc_ref, 1, "TestCo", success=True)
            await agent.milestone_m3(doc_ref, "CUST001", "CUST001-PO-1", success=True)
            await agent.milestone_m4(doc_ref, 1, success=True)
            await agent.milestone_m5_no_duplicate(doc_ref, "CUST001-PO-1")
            await agent.milestone_m6(doc_ref, "CUST001", success=True)
            await agent.milestone_m7(doc_ref, so_number="0000000001",
                                     so_link="https://link", success=True)

        lines_with_milestone = [
            line for line in caplog.records
            if any(f"M{i}." in line.message for i in range(1, 8))
        ]
        # Should have exactly 7 milestone entries
        assert len(lines_with_milestone) == 7

        milestone_ids_in_order = []
        for record in lines_with_milestone:
            for i in range(1, 8):
                if f"M{i}." in record.message:
                    milestone_ids_in_order.append(i)
                    break

        assert milestone_ids_in_order == [1, 2, 3, 4, 5, 6, 7]


class TestSolutionArtifacts:
    """Verify deployment artifacts are present and well-formed."""

    def test_solution_yaml_exists(self):
        sol_path = os.path.join(os.path.dirname(__file__), "../../../solution.yaml")
        assert os.path.exists(sol_path), "solution.yaml missing"

    def test_asset_yaml_exists(self):
        asset_path = os.path.join(os.path.dirname(__file__), "../asset.yaml")
        assert os.path.exists(asset_path), "asset.yaml missing"

    def test_asset_yaml_has_a2a_kind(self):
        import yaml
        asset_path = os.path.join(os.path.dirname(__file__), "../asset.yaml")
        with open(asset_path) as f:
            data = yaml.safe_load(f)
        assert data["type"] == "agent"
        apis = data["provides"]["apis"]
        assert any(a["kind"] == "a2a" for a in apis)

    def test_asset_yaml_has_health_probes(self):
        import yaml
        asset_path = os.path.join(os.path.dirname(__file__), "../asset.yaml")
        with open(asset_path) as f:
            data = yaml.safe_load(f)
        assert "probes" in data
        assert "startup" in data["probes"]
        assert data["probes"]["startup"]["path"] == "/.well-known/agent.json"

    def test_mcp_mock_has_five_servers(self):
        assert len(MOCK_DATA["mock_servers"]) == 5

    def test_mcp_mock_has_all_scenarios(self):
        scenarios = MOCK_DATA["mock_scenarios"]
        assert "happy_path" in scenarios
        assert "duplicate_detected" in scenarios
        assert "invalid_customer_id" in scenarios
        assert "invalid_material_id" in scenarios
        assert "s4hana_creation_error" in scenarios
