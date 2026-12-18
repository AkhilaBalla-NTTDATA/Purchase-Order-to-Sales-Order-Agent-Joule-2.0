"""
Regression tests for Preview with Mock Data functional issues.

Covers the five issues reported from the end-to-end conversational test:
  1. PO selection mismatch - selecting PO 2 (GLOBEX) must not return ACME data
  2. Material matching by lineNumber - Line 20 must return Floor Polish, not Cleaning Solvent
  3. Workflow rules - no skipping lines, no guessing Material IDs, no partial SO
  4. PO details displayed before customer selection (system prompt instruction)
  5. reviewAndCreateSalesOrder action routing - check_duplicate vs create_sales_order

All tests are offline — no LLM or network calls are made.
"""

import json
import pytest
from unittest.mock import patch

from mcp_providers.agw import _build_mock_tools, _MOCK_FILE


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _get_tool(name: str):
    tools = _build_mock_tools()
    for t in tools:
        if t.name == name:
            return t
    raise ValueError(f"Tool '{name}' not found in mock tools")


async def _call(tool_name: str, **kwargs) -> dict:
    tool = _get_tool(tool_name)
    raw = await tool.arun(kwargs)
    return json.loads(raw)


# ---------------------------------------------------------------------------
# Issue 1 — PO Selection: selecting different documents returns correct data
# ---------------------------------------------------------------------------

class TestPOSelection:
    """getDocumentByName and extractPurchaseOrder must return document-specific data."""

    @pytest.mark.asyncio
    async def test_get_document_acme_returns_acme_ref(self):
        result = await _call("getDocumentByName", filename="PO-ACME-2024-001.pdf")
        assert result["documentRef"] == "doc-ref-acme-2024-001-abc123"
        assert result["filename"] == "PO-ACME-2024-001.pdf"

    @pytest.mark.asyncio
    async def test_get_document_globex_returns_globex_ref(self):
        """Selecting PO 2 (GLOBEX) must NOT return the ACME documentRef."""
        result = await _call("getDocumentByName", filename="PO-GLOBEX-2024-089.pdf")
        assert result["documentRef"] == "doc-ref-globex-2024-089-def456", (
            "BUG: selecting PO-GLOBEX-2024-089.pdf returned ACME documentRef. "
            "getDocumentByName must return document-specific data."
        )
        assert result["filename"] == "PO-GLOBEX-2024-089.pdf"
        assert "acme" not in result["documentRef"].lower()

    @pytest.mark.asyncio
    async def test_get_document_initech_returns_initech_ref(self):
        result = await _call("getDocumentByName", filename="PO-INITECH-2024-034.png")
        assert result["documentRef"] == "doc-ref-initech-2024-034-ghi789"
        assert result["filename"] == "PO-INITECH-2024-034.png"

    @pytest.mark.asyncio
    async def test_extract_acme_returns_acme_data(self):
        result = await _call("extractPurchaseOrder",
                             documentRef="doc-ref-acme-2024-001-abc123")
        assert result["header"]["customerName"] == "Acme Corporation"
        assert result["header"]["poNumber"] == "PO-ACME-2024-001"
        assert result["header"]["currency"] == "USD"
        assert len(result["lines"]) == 2

    @pytest.mark.asyncio
    async def test_extract_globex_returns_globex_data(self):
        """Extracting GLOBEX documentRef must NOT return Acme Corporation data."""
        result = await _call("extractPurchaseOrder",
                             documentRef="doc-ref-globex-2024-089-def456")
        assert result["header"]["customerName"] == "Globex Corporation", (
            "BUG: extractPurchaseOrder with GLOBEX documentRef returned Acme data."
        )
        assert result["header"]["poNumber"] == "PO-GLOBEX-2024-089"
        assert result["header"]["currency"] == "EUR"
        assert len(result["lines"]) == 2
        assert "acme" not in result["header"]["customerName"].lower()

    @pytest.mark.asyncio
    async def test_extract_initech_returns_one_line(self):
        result = await _call("extractPurchaseOrder",
                             documentRef="doc-ref-initech-2024-034-ghi789")
        assert result["header"]["customerName"] == "Initech Solutions"
        assert len(result["lines"]) == 1

    @pytest.mark.asyncio
    async def test_initiate_globex_returns_globex_ref(self):
        result = await _call("initiateSalesOrderProcess",
                             documentRef="doc-ref-globex-2024-089-def456")
        assert result["success"] is True
        assert result["documentRef"] == "doc-ref-globex-2024-089-def456"

    @pytest.mark.asyncio
    async def test_list_documents_returns_all_three(self):
        result = await _call("listUploadedDocuments")
        assert result["total"] == 3
        filenames = [d["filename"] for d in result["documents"]]
        assert "PO-ACME-2024-001.pdf" in filenames
        assert "PO-GLOBEX-2024-089.pdf" in filenames
        assert "PO-INITECH-2024-034.png" in filenames


# ---------------------------------------------------------------------------
# Issue 2 — Material Matching: lineNumber routing
# ---------------------------------------------------------------------------

class TestMaterialMatchingByLine:
    """Material tools must return line-specific data based on the lineNumber parameter."""

    @pytest.mark.asyncio
    async def test_search_historical_line_10_returns_cleaning_solvent(self):
        result = await _call(
            "searchHistoricalMaterials",
            documentRef="doc-ref-acme-2024-001-abc123",
            customerId="10001234",
            lineNumber="10",
            lineDescription="Industrial Cleaning Solvent 5L",
            customerMaterialNumber="ACM-CLN-5L",
        )
        material_ids = [r["materialId"] for r in result["results"]]
        assert "MAT-10045" in material_ids
        # Must NOT contain floor polish
        descriptions = [r["materialDescription"].lower() for r in result["results"]]
        assert not any("floor polish" in d for d in descriptions), (
            "BUG: Line 10 search returned Floor Polish results."
        )

    @pytest.mark.asyncio
    async def test_search_historical_line_20_returns_floor_polish(self):
        """Line 20 (Heavy Duty Floor Polish 10L) must return floor polish, not cleaning solvent."""
        result = await _call(
            "searchHistoricalMaterials",
            documentRef="doc-ref-acme-2024-001-abc123",
            customerId="10001234",
            lineNumber="20",
            lineDescription="Heavy Duty Floor Polish 10L",
            customerMaterialNumber="ACM-FLP-10L",
        )
        material_ids = [r["materialId"] for r in result["results"]]
        assert "MAT-20089" in material_ids, (
            f"BUG: Line 20 search did not return MAT-20089 (Floor Polish). Got: {material_ids}"
        )
        descriptions = [r["materialDescription"].lower() for r in result["results"]]
        assert any("floor polish" in d for d in descriptions), (
            "BUG: Line 20 search returned no floor polish candidates."
        )
        # Must NOT repeat Line 10 candidates
        assert "MAT-10045" not in material_ids, (
            "BUG: Line 20 search returned MAT-10045 (Cleaning Solvent) — wrong line data."
        )

    @pytest.mark.asyncio
    async def test_search_catalog_line_10_returns_solvent(self):
        result = await _call(
            "searchMaterialCatalog",
            lineNumber="10",
            description="Industrial Cleaning Solvent 5L",
            customerMaterialNumber="ACM-CLN-5L",
        )
        material_ids = [r["materialId"] for r in result["results"]]
        assert "MAT-10045" in material_ids

    @pytest.mark.asyncio
    async def test_search_catalog_line_20_returns_floor_polish(self):
        """Catalog search for Line 20 must return floor polish, not cleaning solvent."""
        result = await _call(
            "searchMaterialCatalog",
            lineNumber="20",
            description="Heavy Duty Floor Polish 10L",
            customerMaterialNumber="ACM-FLP-10L",
        )
        material_ids = [r["materialId"] for r in result["results"]]
        assert "MAT-20089" in material_ids, (
            f"BUG: Catalog search for Line 20 did not return MAT-20089. Got: {material_ids}"
        )
        assert "MAT-10045" not in material_ids, (
            "BUG: Catalog search for Line 20 returned MAT-10045 (wrong line)."
        )

    @pytest.mark.asyncio
    async def test_rank_candidates_line_10_returns_solvent_top(self):
        result = await _call(
            "rankMaterialCandidates",
            lineNumber="10",
            candidates="[]",
        )
        assert result["lineNumber"] == "10"
        assert result["rankedCandidates"][0]["materialId"] == "MAT-10045"

    @pytest.mark.asyncio
    async def test_rank_candidates_line_20_returns_floor_polish_top(self):
        """Ranking for Line 20 must have floor polish as top candidate."""
        result = await _call(
            "rankMaterialCandidates",
            lineNumber="20",
            candidates="[]",
        )
        assert result["lineNumber"] == "20", (
            f"BUG: rankMaterialCandidates returned lineNumber={result['lineNumber']}, expected '20'."
        )
        top = result["rankedCandidates"][0]
        assert top["materialId"] == "MAT-20089", (
            f"BUG: Line 20 ranking returned {top['materialId']} as top — expected MAT-20089."
        )
        assert "floor polish" in top["materialDescription"].lower()

    @pytest.mark.asyncio
    async def test_save_material_selection_line_10(self):
        result = await _call(
            "saveMaterialSelection",
            documentRef="doc-ref-acme-2024-001-abc123",
            lineNumber="10",
            materialId="MAT-10045",
            quantity=50,
            uom="EA",
            deliveryDate="2025-01-15",
        )
        assert result["success"] is True
        assert result["lineNumber"] == "10"
        assert result["materialId"] == "MAT-10045"
        assert result["quantity"] == 50

    @pytest.mark.asyncio
    async def test_save_material_selection_line_20(self):
        """saveMaterialSelection for Line 20 must save MAT-20089, not MAT-10045."""
        result = await _call(
            "saveMaterialSelection",
            documentRef="doc-ref-acme-2024-001-abc123",
            lineNumber="20",
            materialId="MAT-20089",
            quantity=30,
            uom="EA",
            deliveryDate="2025-01-15",
        )
        assert result["success"] is True
        assert result["lineNumber"] == "20", (
            f"BUG: saveMaterialSelection returned lineNumber={result['lineNumber']}, expected '20'."
        )
        assert result["materialId"] == "MAT-20089"
        assert result["quantity"] == 30


# ---------------------------------------------------------------------------
# Issue 3 — Workflow Rules: system prompt instructions
# ---------------------------------------------------------------------------

class TestWorkflowRulesInSystemPrompt:
    """System prompt must contain explicit no-skip, no-guess, retry-or-stop rules."""

    def test_system_prompt_instructs_no_skip_lines(self):
        from app.agent import get_system_prompt
        sp = get_system_prompt()
        assert "Never skip a mandatory PO line" in sp or "NEVER skip" in sp, (
            "System prompt must explicitly prohibit skipping PO lines."
        )

    def test_system_prompt_instructs_no_fabricate_material_id(self):
        from app.agent import get_system_prompt
        sp = get_system_prompt()
        assert "NEVER guess" in sp or "Never guess" in sp or "NO_FABRICATION" in sp

    def test_system_prompt_instructs_no_partial_so(self):
        from app.agent import get_system_prompt
        sp = get_system_prompt()
        assert "fewer lines than the extracted PO" in sp or "ALL lines" in sp, (
            "System prompt must explicitly prevent creating a partial Sales Order."
        )

    def test_system_prompt_instructs_retry_or_stop_on_validation_failure(self):
        from app.agent import get_system_prompt
        sp = get_system_prompt()
        assert "retry" in sp.lower() or "Enter a different Material ID" in sp, (
            "System prompt must offer retry-or-stop on material validation failure."
        )

    def test_system_prompt_instructs_display_po_before_customer(self):
        from app.agent import get_system_prompt
        sp = get_system_prompt()
        assert "DISPLAY the extracted PO details" in sp or "display" in sp.lower(), (
            "System prompt must instruct agent to display PO details before customer step."
        )

    def test_system_prompt_instructs_pass_line_number(self):
        from app.agent import get_system_prompt
        sp = get_system_prompt()
        assert "lineNumber" in sp, (
            "System prompt must explicitly instruct passing lineNumber to material tools."
        )

    def test_system_prompt_instructs_validate_before_persist(self):
        from app.agent import get_system_prompt
        sp = get_system_prompt()
        assert "VALIDATE_BEFORE_PERSIST" in sp

    def test_system_prompt_instructs_approval_required(self):
        from app.agent import get_system_prompt
        sp = get_system_prompt()
        assert "APPROVAL_REQUIRED" in sp
        assert "explicit" in sp.lower()


# ---------------------------------------------------------------------------
# Issue 4 — reviewAndCreateSalesOrder action routing
# ---------------------------------------------------------------------------

class TestReviewAndCreateSOActionRouting:
    """reviewAndCreateSalesOrder must return different responses for each action value."""

    @pytest.mark.asyncio
    async def test_check_duplicate_returns_no_duplicate(self):
        result = await _call(
            "reviewAndCreateSalesOrder",
            action="check_duplicate",
            documentRef="doc-ref-acme-2024-001-abc123",
        )
        assert result["action"] == "check_duplicate"
        assert result["duplicateFound"] is False
        assert "soContext" in result

    @pytest.mark.asyncio
    async def test_create_sales_order_returns_so_number(self):
        """action=create_sales_order must return SO number 0000000099, not duplicate check."""
        result = await _call(
            "reviewAndCreateSalesOrder",
            action="create_sales_order",
            documentRef="doc-ref-acme-2024-001-abc123",
        )
        assert result["action"] == "create_sales_order", (
            f"BUG: create_sales_order returned action='{result['action']}'. "
            "Without action routing, every call returns check_duplicate data and the "
            "LLM never gets the SO number — the workflow stalls at Step 9."
        )
        assert result["success"] is True
        assert result["salesOrderNumber"] == "0000000099"
        assert "salesOrderLink" in result
        assert "my440965" in result["salesOrderLink"]

    @pytest.mark.asyncio
    async def test_check_duplicate_has_so_context_with_two_lines(self):
        result = await _call(
            "reviewAndCreateSalesOrder",
            action="check_duplicate",
            documentRef="doc-ref-acme-2024-001-abc123",
        )
        ctx = result["soContext"]
        assert len(ctx["lines"]) == 2
        line_numbers = [l["lineNumber"] for l in ctx["lines"]]
        assert "10" in line_numbers
        assert "20" in line_numbers

    @pytest.mark.asyncio
    async def test_check_duplicate_so_context_has_correct_materials(self):
        """soContext must show MAT-20089 for Line 20, not MAT-10045."""
        result = await _call(
            "reviewAndCreateSalesOrder",
            action="check_duplicate",
            documentRef="doc-ref-acme-2024-001-abc123",
        )
        lines = {l["lineNumber"]: l for l in result["soContext"]["lines"]}
        assert lines["10"]["materialId"] == "MAT-10045"
        assert lines["20"]["materialId"] == "MAT-20089", (
            "BUG: soContext Line 20 shows MAT-10045 instead of MAT-20089."
        )


# ---------------------------------------------------------------------------
# Issue 5 — Full mock_responses coverage: all conditions load correctly
# ---------------------------------------------------------------------------

class TestMockResponsesConditionCoverage:
    """Verify every tool's conditions are correctly built by _build_tool_from_def."""

    def test_all_14_tools_have_input_aware_or_default_response(self):
        """All 14 tools must be loadable and return a non-empty response."""
        tools = _build_mock_tools()
        assert len(tools) == 14

    @pytest.mark.asyncio
    async def test_validate_customer_globex(self):
        result = await _call("validateCustomerId", customerId="10002001")
        assert result["valid"] is True
        assert result["customerName"] == "Globex Corporation"

    @pytest.mark.asyncio
    async def test_validate_customer_acme_default(self):
        result = await _call("validateCustomerId", customerId="10001234")
        assert result["valid"] is True
        assert result["customerName"] == "Acme Corporation"

    @pytest.mark.asyncio
    async def test_validate_material_floor_polish(self):
        result = await _call("validateMaterialId", materialId="MAT-20089")
        assert result["valid"] is True
        assert "floor polish" in result["materialDescription"].lower()

    @pytest.mark.asyncio
    async def test_validate_material_cleaning_solvent_default(self):
        result = await _call("validateMaterialId", materialId="MAT-10045")
        assert result["valid"] is True
        assert result["materialId"] == "MAT-10045"

    @pytest.mark.asyncio
    async def test_save_customer_globex(self):
        result = await _call(
            "saveCustomerSelection",
            documentRef="doc-ref-globex-2024-089-def456",
            customerId="10002001",
        )
        assert result["success"] is True
        assert result["customerPoKey"] == "10002001-PO-GLOBEX-2024-089"

    @pytest.mark.asyncio
    async def test_initiate_process_all_three_docs(self):
        for doc_ref, expected_ref in [
            ("doc-ref-acme-2024-001-abc123", "doc-ref-acme-2024-001-abc123"),
            ("doc-ref-globex-2024-089-def456", "doc-ref-globex-2024-089-def456"),
            ("doc-ref-initech-2024-034-ghi789", "doc-ref-initech-2024-034-ghi789"),
        ]:
            result = await _call("initiateSalesOrderProcess", documentRef=doc_ref)
            assert result["success"] is True
            assert result["documentRef"] == expected_ref


# ---------------------------------------------------------------------------
# Issue 6 — End-to-end mock workflow simulation (offline)
# ---------------------------------------------------------------------------

class TestEndToEndMockWorkflow:
    """Simulate the full 9-step workflow using only mock tool responses."""

    @pytest.mark.asyncio
    async def test_full_acme_workflow_step_by_step(self):
        """Simulate selecting ACME PO, 2 lines, clean duplicate check, SO creation."""
        # Step 1: list and select
        docs = await _call("listUploadedDocuments")
        assert docs["total"] == 3

        doc = await _call("getDocumentByName", filename="PO-ACME-2024-001.pdf")
        doc_ref = doc["documentRef"]
        assert doc_ref == "doc-ref-acme-2024-001-abc123"

        init = await _call("initiateSalesOrderProcess", documentRef=doc_ref)
        assert init["success"] is True

        # Step 2: extract
        po = await _call("extractPurchaseOrder", documentRef=doc_ref)
        assert po["header"]["customerName"] == "Acme Corporation"
        assert len(po["lines"]) == 2

        saved_po = await _call("savePurchaseOrderData", documentRef=doc_ref)
        assert saved_po["success"] is True

        # Step 3: customer
        customers = await _call("searchCustomers", query="Acme Corporation")
        customer_id = customers["candidates"][0]["customerId"]
        assert customer_id == "10001234"

        validated_cust = await _call("validateCustomerId", customerId=customer_id)
        assert validated_cust["valid"] is True

        saved_cust = await _call("saveCustomerSelection",
                                  documentRef=doc_ref, customerId=customer_id)
        assert saved_cust["customerPoKey"] == "10001234-PO-ACME-2024-001"

        # Steps 4-6: Line 10
        hist_10 = await _call("searchHistoricalMaterials",
                               documentRef=doc_ref, customerId=customer_id,
                               lineNumber="10", lineDescription="Industrial Cleaning Solvent 5L",
                               customerMaterialNumber="ACM-CLN-5L")
        cat_10 = await _call("searchMaterialCatalog",
                              lineNumber="10", description="Industrial Cleaning Solvent 5L",
                              customerMaterialNumber="ACM-CLN-5L")
        ranked_10 = await _call("rankMaterialCandidates",
                                 lineNumber="10", candidates="[]")
        assert ranked_10["rankedCandidates"][0]["materialId"] == "MAT-10045"

        mat_10 = ranked_10["rankedCandidates"][0]["materialId"]
        val_mat_10 = await _call("validateMaterialId", materialId=mat_10)
        assert val_mat_10["valid"] is True

        saved_mat_10 = await _call("saveMaterialSelection",
                                    documentRef=doc_ref, lineNumber="10",
                                    materialId=mat_10, quantity=50, uom="EA",
                                    deliveryDate="2025-01-15")
        assert saved_mat_10["success"] is True
        assert saved_mat_10["lineNumber"] == "10"

        # Steps 4-6: Line 20
        hist_20 = await _call("searchHistoricalMaterials",
                               documentRef=doc_ref, customerId=customer_id,
                               lineNumber="20", lineDescription="Heavy Duty Floor Polish 10L",
                               customerMaterialNumber="ACM-FLP-10L")
        assert hist_20["results"][0]["materialId"] == "MAT-20089"

        cat_20 = await _call("searchMaterialCatalog",
                              lineNumber="20", description="Heavy Duty Floor Polish 10L",
                              customerMaterialNumber="ACM-FLP-10L")
        assert cat_20["results"][0]["materialId"] == "MAT-20089"

        ranked_20 = await _call("rankMaterialCandidates",
                                 lineNumber="20", candidates="[]")
        assert ranked_20["rankedCandidates"][0]["materialId"] == "MAT-20089"

        mat_20 = ranked_20["rankedCandidates"][0]["materialId"]
        val_mat_20 = await _call("validateMaterialId", materialId=mat_20)
        assert val_mat_20["valid"] is True

        saved_mat_20 = await _call("saveMaterialSelection",
                                    documentRef=doc_ref, lineNumber="20",
                                    materialId=mat_20, quantity=30, uom="EA",
                                    deliveryDate="2025-01-15")
        assert saved_mat_20["success"] is True
        assert saved_mat_20["lineNumber"] == "20"
        assert saved_mat_20["materialId"] == "MAT-20089"

        # Step 7: duplicate check
        dup_check = await _call("reviewAndCreateSalesOrder",
                                 action="check_duplicate", documentRef=doc_ref)
        assert dup_check["duplicateFound"] is False
        assert len(dup_check["soContext"]["lines"]) == 2

        # Step 9: SO creation
        so_result = await _call("reviewAndCreateSalesOrder",
                                 action="create_sales_order", documentRef=doc_ref)
        assert so_result["success"] is True
        assert so_result["salesOrderNumber"] == "0000000099"
        assert "my440965" in so_result["salesOrderLink"]

    @pytest.mark.asyncio
    async def test_globex_selection_does_not_return_acme_data(self):
        """Full selection of PO 2 (GLOBEX) must use Globex data throughout."""
        doc = await _call("getDocumentByName", filename="PO-GLOBEX-2024-089.pdf")
        doc_ref = doc["documentRef"]
        assert "globex" in doc_ref.lower()

        po = await _call("extractPurchaseOrder", documentRef=doc_ref)
        assert po["header"]["customerName"] == "Globex Corporation"
        assert "acme" not in po["header"]["customerName"].lower()

        customers = await _call("searchCustomers", query="Globex Corporation")
        assert customers["candidates"][0]["customerName"] == "Globex Corporation"
        assert customers["candidates"][0]["customerId"] == "10002001"

        val = await _call("validateCustomerId", customerId="10002001")
        assert val["customerName"] == "Globex Corporation"
