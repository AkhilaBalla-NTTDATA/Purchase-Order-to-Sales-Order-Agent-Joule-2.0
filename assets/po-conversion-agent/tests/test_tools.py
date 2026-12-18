"""
Unit tests for each of the 14 MCP tools — one per tool.
All tests use mock responses from mcp-mock.json.
Tests run offline (IBD_TESTING=true set by conftest.py).
"""

import json
import os
import pytest

# Load mock data once
MOCK_PATH = os.path.join(os.path.dirname(__file__), "../mcp-mock.json")
with open(MOCK_PATH) as f:
    MOCK_CONFIG = json.load(f)


def get_tool_mock(server_name: str, tool_name: str) -> dict:
    for server in MOCK_CONFIG["mock_servers"]:
        if server["server_name"] == server_name:
            for tool in server["tools"]:
                if tool["tool_name"] == tool_name:
                    return tool["mock_response"]
    raise ValueError(f"Tool {server_name}/{tool_name} not found in mcp-mock.json")


# --- file-upload-mcp-server ---

def test_list_uploaded_documents_returns_three_files():
    mock = get_tool_mock("file-upload-mcp-server", "listUploadedDocuments")
    assert "documents" in mock
    assert len(mock["documents"]) == 3
    filenames = [d["filename"] for d in mock["documents"]]
    assert "PO-ACME-2024-001.pdf" in filenames


def test_get_document_by_name_returns_document_ref():
    mock = get_tool_mock("file-upload-mcp-server", "getDocumentByName")
    assert "documentRef" in mock
    assert mock["documentRef"] == "doc-ref-acme-2024-001-abc123"
    assert mock["filename"] == "PO-ACME-2024-001.pdf"


def test_initiate_so_process_returns_success():
    mock = get_tool_mock("file-upload-mcp-server", "initiateSalesOrderProcess")
    assert mock["success"] is True
    assert "processId" in mock
    assert mock["documentRef"] == "doc-ref-acme-2024-001-abc123"


# --- document-ai-mcp-server ---

def test_extract_purchase_order_returns_header_and_lines():
    mock = get_tool_mock("document-ai-mcp-server", "extractPurchaseOrder")
    assert "header" in mock
    assert "lines" in mock
    header = mock["header"]
    assert header["poNumber"] == "PO-ACME-2024-001"
    assert header["customerName"] == "Acme Corporation"
    assert header["currency"] == "USD"
    # Two lines
    assert len(mock["lines"]) == 2
    line1 = mock["lines"][0]
    assert line1["lineNumber"] == "10"
    assert line1["quantity"] == 50
    assert line1["uom"] == "EA"


def test_extract_po_all_mandatory_header_fields_present():
    mock = get_tool_mock("document-ai-mcp-server", "extractPurchaseOrder")
    header = mock["header"]
    for field in ["poNumber", "customerName", "poDate", "deliveryDate", "currency"]:
        assert field in header, f"Mandatory header field '{field}' missing"


def test_extract_po_all_line_mandatory_fields_present():
    mock = get_tool_mock("document-ai-mcp-server", "extractPurchaseOrder")
    for line in mock["lines"]:
        for field in ["lineNumber", "description", "quantity", "uom"]:
            assert field in line, f"Mandatory line field '{field}' missing in line {line.get('lineNumber')}"


# --- cpg-search-mcp-server ---

def test_search_customers_returns_ranked_candidates():
    mock = get_tool_mock("cpg-search-mcp-server", "searchCustomers")
    assert "candidates" in mock
    assert len(mock["candidates"]) == 3
    # Verify sorted by rank
    ranks = [c["rank"] for c in mock["candidates"]]
    assert ranks == [1, 2, 3]
    # Top candidate
    top = mock["candidates"][0]
    assert top["customerId"] == "10001234"
    assert top["similarityScore"] > 0.9


def test_search_customers_has_similarity_scores():
    mock = get_tool_mock("cpg-search-mcp-server", "searchCustomers")
    for c in mock["candidates"]:
        assert "similarityScore" in c
        assert 0.0 <= c["similarityScore"] <= 1.0


# --- database-check-mcp-server ---

def test_validate_customer_id_valid():
    mock = get_tool_mock("database-check-mcp-server", "validateCustomerId")
    assert mock["valid"] is True
    assert mock["customerId"] == "10001234"
    assert "customerName" in mock


def test_validate_material_id_valid():
    mock = get_tool_mock("database-check-mcp-server", "validateMaterialId")
    assert mock["valid"] is True
    assert mock["materialId"] == "MAT-10045"
    assert "materialDescription" in mock
    assert "baseUom" in mock


def test_invalid_customer_scenario():
    """Verify the invalid customer scenario mock is correctly configured."""
    scenario = MOCK_CONFIG["mock_scenarios"]["invalid_customer_id"]
    assert scenario["override_tool"] == "validateCustomerId"
    mock = scenario["mock_response"]
    assert mock["valid"] is False
    assert "error" in mock
    assert "CUST_NOT_FOUND" in mock["errorCode"]


def test_invalid_material_scenario():
    """Verify the invalid material scenario mock is correctly configured."""
    scenario = MOCK_CONFIG["mock_scenarios"]["invalid_material_id"]
    assert scenario["override_tool"] == "validateMaterialId"
    mock = scenario["mock_response"]
    assert mock["valid"] is False
    assert "MAT_NOT_FOUND" in mock["errorCode"]


# --- so-creation-mcp-server ---

def test_save_po_data_returns_success():
    mock = get_tool_mock("so-creation-mcp-server", "savePurchaseOrderData")
    assert mock["success"] is True
    assert mock["documentRef"] == "doc-ref-acme-2024-001-abc123"


def test_save_customer_selection_returns_customer_po_key():
    mock = get_tool_mock("so-creation-mcp-server", "saveCustomerSelection")
    assert mock["success"] is True
    assert "customerPoKey" in mock
    assert mock["customerPoKey"] == "10001234-PO-ACME-2024-001"
    assert mock["customerId"] == "10001234"


def test_search_historical_materials_returns_results():
    mock = get_tool_mock("so-creation-mcp-server", "searchHistoricalMaterials")
    assert "results" in mock
    assert len(mock["results"]) >= 1
    r = mock["results"][0]
    assert r["materialId"] == "MAT-10045"
    assert r["source"] == "historical_so"
    assert "lastOrderedDate" in r


def test_search_material_catalog_returns_results():
    mock = get_tool_mock("so-creation-mcp-server", "searchMaterialCatalog")
    assert "results" in mock
    assert len(mock["results"]) >= 1
    r = mock["results"][0]
    assert "materialId" in r
    assert "materialDescription" in r


def test_rank_material_candidates_has_confidence_source_rationale():
    mock = get_tool_mock("so-creation-mcp-server", "rankMaterialCandidates")
    assert "rankedCandidates" in mock
    assert len(mock["rankedCandidates"]) >= 1
    top = mock["rankedCandidates"][0]
    assert "confidenceScore" in top
    assert "source" in top
    assert "rationale" in top
    assert 0.0 <= top["confidenceScore"] <= 1.0


def test_rank_material_candidates_sorted_by_rank():
    mock = get_tool_mock("so-creation-mcp-server", "rankMaterialCandidates")
    ranks = [c["rank"] for c in mock["rankedCandidates"]]
    assert ranks == sorted(ranks)


def test_save_material_selection_returns_success():
    mock = get_tool_mock("so-creation-mcp-server", "saveMaterialSelection")
    assert mock["success"] is True
    assert "lineNumber" in mock
    assert mock["materialId"] == "MAT-10045"
    assert mock["quantity"] == 50


def test_review_and_create_so_no_duplicate():
    mock = get_tool_mock("so-creation-mcp-server", "reviewAndCreateSalesOrder")
    # Default mock_response is check_duplicate (action routing tested separately via mock_responses)
    assert mock["action"] == "check_duplicate"
    assert mock["duplicateFound"] is False
    assert "soContext" in mock
    ctx = mock["soContext"]
    assert ctx["customerId"] == "10001234"
    assert len(ctx["lines"]) == 2
    # Line 20 must use MAT-20089 (Floor Polish), not MAT-10045 (Cleaning Solvent)
    lines = {l["lineNumber"]: l for l in ctx["lines"]}
    assert lines["10"]["materialId"] == "MAT-10045"
    assert lines["20"]["materialId"] == "MAT-20089"


def test_duplicate_scenario_has_so_number_and_link():
    """Verify duplicate scenario mock has the data the agent needs to display."""
    scenario = MOCK_CONFIG["mock_scenarios"]["duplicate_detected"]
    mock = scenario["mock_response"]
    assert mock["duplicateFound"] is True
    assert "existingSalesOrderNumber" in mock
    assert "salesOrderLink" in mock
    assert "0000000087" in mock["existingSalesOrderNumber"]


def test_happy_path_so_creation():
    """Verify happy-path scenario has SO number 0000000099 and Fiori link."""
    scenario = MOCK_CONFIG["mock_scenarios"]["happy_path"]
    resp = scenario["so_creation_response"]
    assert resp["success"] is True
    assert resp["salesOrderNumber"] == "0000000099"
    assert "salesOrderLink" in resp
    assert "my440965" in resp["salesOrderLink"]


def test_s4hana_error_scenario_has_verbatim_error():
    """Verify S/4HANA error scenario has actual error message (not generic)."""
    scenario = MOCK_CONFIG["mock_scenarios"]["s4hana_creation_error"]
    mock = scenario["mock_response"]
    assert mock["success"] is False
    assert "s4hanaError" in mock
    assert len(mock["s4hanaError"]) > 20
    assert mock["salesOrderNumber"] is None
    assert mock["salesOrderLink"] is None


def test_all_14_tools_defined():
    """Verify all 14 tools are defined across the 5 MCP servers."""
    expected = {
        "file-upload-mcp-server": ["listUploadedDocuments", "getDocumentByName",
                                    "initiateSalesOrderProcess"],
        "document-ai-mcp-server": ["extractPurchaseOrder"],
        "cpg-search-mcp-server": ["searchCustomers"],
        "database-check-mcp-server": ["validateCustomerId", "validateMaterialId"],
        "so-creation-mcp-server": ["savePurchaseOrderData", "saveCustomerSelection",
                                    "searchHistoricalMaterials", "searchMaterialCatalog",
                                    "rankMaterialCandidates", "saveMaterialSelection",
                                    "reviewAndCreateSalesOrder"],
    }
    for server_name, tool_names in expected.items():
        server_match = next(
            (s for s in MOCK_CONFIG["mock_servers"] if s["server_name"] == server_name),
            None
        )
        assert server_match is not None, f"Server {server_name} not in mcp-mock.json"
        actual_tools = {t["tool_name"] for t in server_match["tools"]}
        for tool_name in tool_names:
            assert tool_name in actual_tools, (
                f"Tool {tool_name} missing from {server_name}"
            )


def test_so_creation_uses_correct_s4hana_config():
    """Verify reviewAndCreateSalesOrder tool description references correct S/4HANA config."""
    mock_tool = None
    for server in MOCK_CONFIG["mock_servers"]:
        for tool in server["tools"]:
            if tool["tool_name"] == "reviewAndCreateSalesOrder":
                mock_tool = tool
    assert mock_tool is not None
    desc = mock_tool["description"]
    assert "OR" in desc       # Order Type
    assert "1010" in desc     # Sales Org
    assert "10" in desc       # Distribution Channel
    assert "00" in desc       # Division


def test_principal_propagation_documented_in_mock():
    """Verify so-creation-mcp-server documents Principal Propagation."""
    so_server = next(
        s for s in MOCK_CONFIG["mock_servers"]
        if s["server_name"] == "so-creation-mcp-server"
    )
    assert so_server.get("principal_propagation") is True
    assert so_server.get("authentication") == "OAuth2UserTokenExchange"
    assert "SALES_ORDER_CREATION_FOR_PP" in so_server.get("destination", "")
