"""
Tests for mcp_providers/agw.py — mock tool loading path.
IBD_TESTING=1 is set by conftest.py so production paths are not invoked.
"""

import json
import os
import pytest
from unittest.mock import patch, MagicMock
from pathlib import Path

import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent / "app"))
from mcp_providers.agw import (
    get_mcp_tools,
    set_user_token,
    get_user_token,
    reset_user_token,
    get_user_sub,
    _build_mock_tools,
    _MOCK_FILE,
)


def test_mock_file_path_exists():
    """mcp-mock.json should be present at the asset root."""
    assert _MOCK_FILE.exists(), f"mcp-mock.json not found at {_MOCK_FILE}"


def test_build_mock_tools_loads_all_14_tools():
    """_build_mock_tools must load all 14 tools from the mock_servers list format."""
    tools = _build_mock_tools()
    assert len(tools) == 14, (
        f"Expected 14 tools, got {len(tools)}. "
        "This is the primary cause of JSON-RPC -32603: if 0 tools are returned, "
        "the LLM cannot call any tool and raises an exception."
    )
    tool_names = {t.name for t in tools}
    expected = {
        "listUploadedDocuments", "getDocumentByName", "initiateSalesOrderProcess",
        "extractPurchaseOrder", "searchCustomers", "validateCustomerId",
        "validateMaterialId", "savePurchaseOrderData", "saveCustomerSelection",
        "searchHistoricalMaterials", "searchMaterialCatalog", "rankMaterialCandidates",
        "saveMaterialSelection", "reviewAndCreateSalesOrder",
    }
    assert tool_names == expected, f"Tool name mismatch. Missing: {expected - tool_names}"


@pytest.mark.asyncio
async def test_list_uploaded_documents_returns_three_docs():
    """listUploadedDocuments mock must return exactly 3 documents for Preview."""
    import json
    tools = _build_mock_tools()
    tool = next(t for t in tools if t.name == "listUploadedDocuments")
    result = await tool.arun({})
    data = json.loads(result)
    assert len(data["documents"]) == 3
    assert data["documents"][0]["filename"] == "PO-ACME-2024-001.pdf"


@pytest.mark.asyncio
async def test_get_mcp_tools_in_test_mode_returns_list():
    """In IBD_TESTING=1 mode, get_mcp_tools returns a list (may be empty if schema differs)."""
    assert os.environ.get("IBD_TESTING") == "1", "Test must run with IBD_TESTING=1"
    tools = await get_mcp_tools()
    assert isinstance(tools, list)


def test_set_and_get_user_token():
    """set_user_token / get_user_token round-trip."""
    token_ctx = set_user_token("test-jwt-token")
    assert get_user_token() == "test-jwt-token"
    reset_user_token(token_ctx)


def test_reset_user_token_restores_previous_value():
    """reset_user_token restores the previous context value."""
    token_ctx1 = set_user_token("first-token")
    token_ctx2 = set_user_token("second-token")
    assert get_user_token() == "second-token"
    reset_user_token(token_ctx2)
    assert get_user_token() == "first-token"
    reset_user_token(token_ctx1)


def test_get_user_sub_in_test_mode():
    """get_user_sub returns 'unknown' when IBD_TESTING=1 and no token."""
    # Ensure no token is set
    token_ctx = set_user_token(None)
    result = get_user_sub()
    assert result == "unknown"
    reset_user_token(token_ctx)


def test_get_user_sub_decodes_jwt():
    """get_user_sub extracts 'sub' from a valid JWT payload."""
    import base64
    payload = {"sub": "user-123", "email": "test@example.com"}
    payload_b64 = base64.urlsafe_b64encode(
        json.dumps(payload).encode()
    ).rstrip(b"=").decode()
    fake_jwt = f"header.{payload_b64}.signature"

    token_ctx = set_user_token(fake_jwt)
    result = get_user_sub()
    assert result == "user-123"
    reset_user_token(token_ctx)


def test_get_user_sub_raises_without_token_in_production():
    """get_user_sub raises ValueError when no token and not in test mode."""
    token_ctx = set_user_token(None)
    with patch.dict(os.environ, {}, clear=True):
        # Remove IBD_TESTING to simulate production
        env_without_testing = {k: v for k, v in os.environ.items()
                                if k != "IBD_TESTING"}
        with patch.dict(os.environ, env_without_testing, clear=True):
            with pytest.raises(ValueError, match="No user token"):
                get_user_sub()
    reset_user_token(token_ctx)


def test_build_mock_tools_with_missing_file(tmp_path):
    """_build_mock_tools returns empty list when mcp-mock.json is absent."""
    missing_path = tmp_path / "nonexistent.json"
    with patch("mcp_providers.agw._MOCK_FILE", missing_path):
        tools = _build_mock_tools()
    assert tools == []


def test_build_mock_tools_with_invalid_json(tmp_path):
    """_build_mock_tools returns empty list on invalid JSON."""
    bad_file = tmp_path / "mcp-mock.json"
    bad_file.write_text("{invalid json}")
    with patch("mcp_providers.agw._MOCK_FILE", bad_file):
        tools = _build_mock_tools()
    assert tools == []


def test_build_mock_tools_with_servers_format(tmp_path):
    """_build_mock_tools with legacy 'servers' dict format returns tools."""
    mock_data = {
        "servers": {
            "my-server": {
                "tools": {
                    "myTool": {
                        "description": "A test tool",
                        "mock_response": {"result": "ok"},
                        "input_schema": {
                            "properties": {
                                "param1": {"type": "string", "description": "A param"}
                            },
                            "required": ["param1"]
                        }
                    }
                }
            }
        }
    }
    mock_file = tmp_path / "mcp-mock.json"
    mock_file.write_text(json.dumps(mock_data))
    with patch("mcp_providers.agw._MOCK_FILE", mock_file):
        tools = _build_mock_tools()
    assert len(tools) == 1
    assert tools[0].name == "myTool"


def test_build_mock_tools_empty_servers(tmp_path):
    """_build_mock_tools with empty mock_servers list returns empty list."""
    mock_data = {"mock_servers": []}
    mock_file = tmp_path / "mcp-mock.json"
    mock_file.write_text(json.dumps(mock_data))
    with patch("mcp_providers.agw._MOCK_FILE", mock_file):
        tools = _build_mock_tools()
    assert tools == []
