"""
Tests for all 7 business milestone instrumentation functions.
Verifies both achieved and missed log entries emit correctly.
"""

import logging
import pytest

from app.agent import (
    _instrument_m1, _instrument_m2, _instrument_m3,
    _instrument_m4, _instrument_m5_no_duplicate,
    _instrument_m5_duplicate_blocked, _instrument_m5_missed,
    _instrument_m6, _instrument_m7, _log_milestone,
    get_system_prompt,
)

DOC_REF = "doc-ref-test-abc123"


@pytest.mark.asyncio
async def test_m1_achieved(caplog):
    with caplog.at_level(logging.INFO):
        await _instrument_m1(DOC_REF, "PO-TEST-001.pdf", success=True)
    assert "M1.achieved" in caplog.text
    assert "PO document identified" in caplog.text
    assert DOC_REF in caplog.text
    assert "PO-TEST-001.pdf" in caplog.text


@pytest.mark.asyncio
async def test_m1_missed(caplog):
    with caplog.at_level(logging.WARNING):
        await _instrument_m1(DOC_REF, "PO-TEST-001.pdf", success=False,
                             error="file not found")
    assert "M1.missed" in caplog.text
    assert "file not found" in caplog.text


@pytest.mark.asyncio
async def test_m2_achieved(caplog):
    with caplog.at_level(logging.INFO):
        await _instrument_m2(DOC_REF, 2, "Acme Corporation", success=True)
    assert "M2.achieved" in caplog.text
    assert "PO extracted and saved" in caplog.text
    assert "lines=2" in caplog.text
    assert "customer=Acme Corporation" in caplog.text


@pytest.mark.asyncio
async def test_m2_missed(caplog):
    with caplog.at_level(logging.WARNING):
        await _instrument_m2(DOC_REF, 0, "", success=False,
                             error="extraction timeout")
    assert "M2.missed" in caplog.text
    assert "extraction timeout" in caplog.text


@pytest.mark.asyncio
async def test_m3_achieved(caplog):
    with caplog.at_level(logging.INFO):
        await _instrument_m3(DOC_REF, "10001234", "10001234-PO-001", success=True)
    assert "M3.achieved" in caplog.text
    assert "customer confirmed and persisted" in caplog.text
    assert "customerId=10001234" in caplog.text
    assert "customerPoKey=10001234-PO-001" in caplog.text


@pytest.mark.asyncio
async def test_m3_missed(caplog):
    with caplog.at_level(logging.WARNING):
        await _instrument_m3(DOC_REF, "BADID", "", success=False,
                             error="customer not found")
    assert "M3.missed" in caplog.text


@pytest.mark.asyncio
async def test_m4_achieved(caplog):
    with caplog.at_level(logging.INFO):
        await _instrument_m4(DOC_REF, 2, success=True)
    assert "M4.achieved" in caplog.text
    assert "all material selections confirmed" in caplog.text
    assert "line_count=2" in caplog.text


@pytest.mark.asyncio
async def test_m4_missed(caplog):
    with caplog.at_level(logging.WARNING):
        await _instrument_m4(DOC_REF, 2, success=False, pending_lines="20")
    assert "M4.missed" in caplog.text
    assert "pending_lines=20" in caplog.text


@pytest.mark.asyncio
async def test_m5_no_duplicate(caplog):
    with caplog.at_level(logging.INFO):
        await _instrument_m5_no_duplicate(DOC_REF, "10001234-PO-001")
    assert "M5.achieved" in caplog.text
    assert "no duplicate detected" in caplog.text
    assert "customerPoKey=10001234-PO-001" in caplog.text


@pytest.mark.asyncio
async def test_m5_duplicate_blocked(caplog):
    with caplog.at_level(logging.INFO):
        await _instrument_m5_duplicate_blocked(
            DOC_REF, "0000000087",
            "https://my440965.s4hana.cloud.sap/ui#SalesOrder=0000000087"
        )
    assert "M5.achieved" in caplog.text
    assert "duplicate SO detected and blocked" in caplog.text
    assert "existingSoNumber=0000000087" in caplog.text


@pytest.mark.asyncio
async def test_m5_missed(caplog):
    with caplog.at_level(logging.WARNING):
        await _instrument_m5_missed(DOC_REF, "duplicate check API error")
    assert "M5.missed" in caplog.text
    assert "duplicate check or context retrieval failed" in caplog.text


@pytest.mark.asyncio
async def test_m6_achieved(caplog):
    with caplog.at_level(logging.INFO):
        await _instrument_m6(DOC_REF, "10001234", success=True)
    assert "M6.achieved" in caplog.text
    assert "user approval received" in caplog.text
    assert "customerId=10001234" in caplog.text


@pytest.mark.asyncio
async def test_m6_missed(caplog):
    with caplog.at_level(logging.WARNING):
        await _instrument_m6(DOC_REF, "10001234", success=False)
    assert "M6.missed" in caplog.text
    assert "user did not confirm" in caplog.text


@pytest.mark.asyncio
async def test_m7_achieved(caplog):
    with caplog.at_level(logging.INFO):
        await _instrument_m7(
            DOC_REF, so_number="0000000099",
            so_link="https://my440965.s4hana.cloud.sap/ui#SalesOrder=0000000099",
            principal="user@example.com", success=True
        )
    assert "M7.achieved" in caplog.text
    assert "Sales Order created" in caplog.text
    assert "soNumber=0000000099" in caplog.text


@pytest.mark.asyncio
async def test_m7_missed(caplog):
    with caplog.at_level(logging.WARNING):
        await _instrument_m7(DOC_REF, success=False,
                             s4hana_error="Sold-to party missing distribution channel")
    assert "M7.missed" in caplog.text
    assert "Sales Order creation failed" in caplog.text
    assert "Sold-to party missing distribution channel" in caplog.text


def test_all_milestones_in_agent_py():
    """Verify all 7 milestone achieved entries exist in agent.py source."""
    import os
    agent_src = open(
        os.path.join(os.path.dirname(__file__), "../app/agent.py")
    ).read()
    for m in ["M1.achieved", "M2.achieved", "M3.achieved", "M4.achieved",
              "M5.achieved", "M6.achieved", "M7.achieved"]:
        assert m in agent_src, f"Milestone {m} not found in agent.py"


def test_duplicate_block_rule_in_system_prompt():
    """Verify DUPLICATE_HARD_BLOCK rule is in the system prompt."""
    sp = get_system_prompt()
    assert "DUPLICATE_HARD_BLOCK" in sp
    assert "duplicate" in sp.lower()
    assert "override" in sp.lower()


def test_no_fabrication_rule_in_system_prompt():
    """Verify NO_FABRICATION rule is in the system prompt."""
    sp = get_system_prompt()
    assert "NO_FABRICATION" in sp
    assert "fabricate" in sp.lower() or "invent" in sp.lower()


def test_approval_required_rule_in_system_prompt():
    """Verify APPROVAL_REQUIRED rule is in the system prompt."""
    sp = get_system_prompt()
    assert "APPROVAL_REQUIRED" in sp


def test_principal_propagation_in_system_prompt():
    """Verify Principal Propagation is documented in the system prompt."""
    sp = get_system_prompt()
    assert "Principal Propagation" in sp or "OAuth2UserTokenExchange" in sp
    assert "SALES_ORDER_CREATION_FOR_PP" in sp


def test_no_direct_http_imports():
    """Verify no forbidden direct HTTP client imports in agent.py."""
    import os
    agent_src = open(
        os.path.join(os.path.dirname(__file__), "../app/agent.py")
    ).read()
    assert "import requests" not in agent_src
    assert "import httpx" not in agent_src
    assert "import urllib" not in agent_src
