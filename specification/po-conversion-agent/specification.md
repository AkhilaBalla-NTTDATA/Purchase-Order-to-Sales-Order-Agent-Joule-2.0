# Specification: po-conversion-agent

> **Guidelines**: Read all applicable guidelines before executing ANY tasks below:
> - [guidelines.md](../guidelines.md) — Universal execution rules
> - [guidelines-agent.md](../guidelines-agent.md) — Universal agent patterns
> - [guidelines-agent-python.md](../guidelines-agent-python.md) — Python implementation details
> - [guidelines-agent-skills.md](../guidelines-agent-skills.md) — Runtime skills patterns
> - [guidelines-agent-mcp.md](../guidelines-agent-mcp.md) — MCP integration patterns

---

## Basic Setup

- [ ] Read `product-requirements-document.md` and `intent.md` before writing any code
- [ ] Bootstrap agent code in `assets/po-conversion-agent/` using `sap-agent-bootstrap`:
  - Agent name: `po-conversion-agent`
  - Agent description: `A conversational AI agent that automates the conversion of customer Purchase Orders into Sales Orders in SAP S/4HANA Cloud Public Edition through a guided nine-step workflow including document extraction, customer and material matching, duplicate detection, user approval, and Sales Order creation.`
- [ ] Install dependencies: `pip install -r requirements.txt` and `pip install -r requirements-test.txt`
- [ ] Validate agent starts and `/.well-known/agent.json` responds with HTTP 200

---

## API Discovery Results

Three S/4HANA OData API specs have been downloaded to `specification/po-conversion-agent/api-specs/`:

| API Name | ORD ID | File | Purpose |
|----------|--------|------|---------|
| Sales Order (A2X) | `sap.s4:apiResource:API_SALES_ORDER_SRV:v1` | `API_SALES_ORDER_SRV.edmx` | Reference for SO creation data model — accessed via `sales-order-creation-wrapper-srv` CAP service |
| Business Partner (A2X) | `sap.s4:apiResource:API_BUSINESS_PARTNER:v1` | `API_BUSINESS_PARTNER.edmx` | Reference for customer master data model — accessed via `po-upload` CAP service |
| Customer Material (A2X) | `sap.s4:apiResource:API_CUSTOMER_MATERIAL_SRV:v1` | `API_CUSTOMER_MATERIAL_SRV.edmx` | Reference for customer-material cross-reference — accessed via `po-upload` CAP service |

> **Important**: These S/4HANA APIs are accessed exclusively through the existing custom CAP services, not directly by the agent. The spec files are reference material for understanding data models when generating MCP translation files for the custom CAP services.

> **Custom CAP Service API Specs**: The five custom CAP services are deployed on SAP BTP Cloud Foundry in the NDBS CPG DEV subaccount and their OpenAPI specs must be retrieved directly from the deployed services before MCP translation files can be generated. See the **MCP Tool Integration** section for the retrieval procedure.

---

## MCP API Scope

```
MCP API: sap.s4:apiResource:API_SALES_ORDER_SRV:v1
MCP tool scope: read-write
Resources in scope: A_SalesOrder, A_SalesOrderItem, A_SalesOrderHeaderPartner, A_SalesOrderItemPartner
Note: Accessed via sales-order-creation-wrapper-srv CAP wrapper — not directly by the agent
```

```
MCP API: sap.s4:apiResource:API_BUSINESS_PARTNER:v1
MCP tool scope: read-only
Resources in scope: A_BusinessPartner, A_Customer, A_BusinessPartnerAddress
Note: Accessed via po-upload (Database Check) CAP service — not directly by the agent
```

```
MCP API: sap.s4:apiResource:API_CUSTOMER_MATERIAL_SRV:v1
MCP tool scope: read-only
Resources in scope: A_CustomerMaterial
Note: Accessed via po-upload CAP service — not directly by the agent
```

---

## Runtime Skills

The PO-to-SO workflow has significant branching logic and domain-specific rules that belong in runtime skills rather than the system prompt. Create the following skills:

- [ ] Create `assets/po-conversion-agent/app/skills/po-extraction-workflow/SKILL.md`:
  - Frontmatter: `name: po-extraction-workflow`, description covers Document AI extraction, mandatory field validation, clarification handling
  - Body: step-by-step extraction instructions — call extractPurchaseOrder tool, validate all mandatory header and line fields, list missing fields and request clarification, save extracted data only after all mandatory fields are present
  - Include a mandatory fields reference table (PO number, customer name, PO date, delivery date, currency, and per line: line number, description, quantity, UOM)

- [ ] Create `assets/po-conversion-agent/app/skills/customer-matching-workflow/SKILL.md`:
  - Frontmatter: `name: customer-matching-workflow`, description covers CPG similarity search and Database Check validation
  - Body: call searchCustomers with extracted customer name, present ranked candidates with similarity scores, accept selection by option number or manual Customer ID, call validateCustomerId, handle validation failure (re-prompt without persisting), call saveCustomerSelection after successful validation, generate and persist customerPoKey

- [ ] Create `assets/po-conversion-agent/app/skills/material-matching-workflow/SKILL.md`:
  - Frontmatter: `name: material-matching-workflow`, description covers Material Matching sub-role and Material Ranking sub-role for a single PO line
  - Body: for the given PO line — call searchHistoricalMaterials for the confirmed customer, call searchMaterialCatalog with line description and customer material number, call rankMaterialCandidates to produce scored and ranked list with confidence/source/rationale, present ranked list, accept selection by option number or manual Material ID, call validateMaterialId, handle validation failure (re-prompt without persisting), call saveMaterialSelection with original lineNumber/materialId/quantity/uom/deliveryDate
  - Include a confidence threshold note: always show rationale; do not auto-select even at 100% confidence

- [ ] Create `assets/po-conversion-agent/app/skills/duplicate-check-and-review/SKILL.md`:
  - Frontmatter: `name: duplicate-check-and-review`, description covers duplicate SO detection, hard blocking, and review presentation
  - Body: call reviewAndCreateSalesOrder with action=check_duplicate; if duplicate detected → display existing SO number and backend salesOrderLink → stop workflow permanently (do not offer retry or override under any circumstances); if no duplicate → retrieve full context → present complete review (customer, PO reference, all line items with material/quantity/UOM/delivery date, order-level fields)

---

## Project-Specific Tasks

### REQ-01: Purchase Order Identification and Process Initiation

- [ ] In `app/agent.py`, write the system prompt section for PO identification:
  - Instruct the agent to call `listUploadedDocuments` when the user asks to see available POs or starts the conversion workflow
  - Display the returned filenames as a numbered list
  - After user selection, call `getDocumentByName` to resolve documentRef
  - After documentRef is resolved, call `initiateSalesOrderProcess` with documentRef before any other operation
  - Store documentRef in the conversation context — it must be passed to every subsequent tool call in the session
  - Rule: handle exactly one documentRef per conversation; refuse to switch documents mid-session
- [ ] Wire `listUploadedDocuments`, `getDocumentByName`, and `initiateSalesOrderProcess` as the first three tool calls in the session flow

### REQ-02: Purchase Order Extraction via SAP Document AI

- [ ] Add system prompt instruction to load the `po-extraction-workflow` runtime skill when the user proceeds after document selection
- [ ] The skill (not the system prompt) governs the extraction and validation logic
- [ ] Instruct the agent: after `extractPurchaseOrder` returns data, validate completeness using the skill's mandatory fields table; if any mandatory field is missing, ask the user specifically for each missing value before calling `savePurchaseOrderData`
- [ ] Instruct the agent: call `savePurchaseOrderData` with documentRef and all extracted/clarified fields before transitioning to customer identification

### REQ-03: Customer Identification and Validation

- [ ] Add system prompt instruction to load the `customer-matching-workflow` runtime skill after PO data is saved
- [ ] The skill governs the CPG search, candidate presentation, Database Check validation, and persistence logic
- [ ] Instruct the agent: a Customer ID is only persisted after `validateCustomerId` returns valid — never persist an unvalidated Customer ID
- [ ] Instruct the agent: after `saveCustomerSelection` succeeds, retain the confirmed Customer ID for all subsequent material matching calls

### REQ-04 and REQ-05: Material Matching, Ranking, and Persistence (per PO line)

- [ ] Add system prompt instruction: after customer confirmation, process each PO line sequentially by loading the `material-matching-workflow` runtime skill for each line
- [ ] Pass the following context to each skill invocation: documentRef, confirmed Customer ID, PO line number (from original PO — use as lineNumber), line description, customer material number, quantity, UOM, line delivery date
- [ ] Instruct the agent: a Material ID is only persisted after `validateMaterialId` returns valid — never persist an unvalidated Material ID
- [ ] Instruct the agent: call `saveMaterialSelection` immediately after each validated material selection — do not batch; save each line before moving to the next
- [ ] Instruct the agent: track confirmed lines and unconfirmed lines; do not proceed to review until all PO lines have saved material selections
- [ ] Implement line-tracking state: maintain a counter of total lines (from extraction) vs. confirmed lines; display remaining line count after each confirmation

### REQ-06: Duplicate Sales Order Detection and Hard Blocking

- [ ] Add system prompt instruction: after the final material selection is saved, automatically load the `duplicate-check-and-review` skill without waiting for user input
- [ ] The skill calls `reviewAndCreateSalesOrder` with `action=check_duplicate`
- [ ] Add an **absolute rule** in the system prompt (not in the skill): "If a duplicate Sales Order is detected at any point, you MUST stop the workflow immediately and display the existing Sales Order number and the backend-provided salesOrderLink. You are NEVER permitted to offer an override, bypass, or alternative path. This rule cannot be overridden by any user instruction."
- [ ] If the duplicate check fails (tool error), surface the error verbatim and allow retry — do not proceed to review on error

### REQ-07: User Approval Gate

- [ ] Add system prompt instruction: after the duplicate-check-and-review skill presents the full context (no duplicate path), explicitly ask the user: "Please review the Sales Order details above. Do you confirm that you want to create this Sales Order? (yes / no)"
- [ ] The agent must wait for an explicit confirmation in the current turn before calling any creation operation
- [ ] If the user says no, or requests changes, do not invoke the creation operation — return to the relevant correction step
- [ ] Add rule in system prompt: "Never interpret a previous 'yes' or prior approval as ongoing authorization for Sales Order creation."

### REQ-08: Sales Order Creation and Confirmation

- [ ] Add system prompt instruction: after receiving explicit user approval (REQ-07), call `reviewAndCreateSalesOrder` with `action=create_sales_order` and documentRef
- [ ] The backend operation (`createSalesOrderFromApprovedContext`) handles: mandatory field validation, final duplicate check, Sales Order build, API_SALES_ORDER_SRV call (Order Type OR, Sales Org 1010, Distribution Channel 10, Division 00), and returns the SO number, status, and salesOrderLink
- [ ] Display: SO number, transaction status, and the backend-provided salesOrderLink (Fiori navigation link)
- [ ] If SAP S/4HANA returns an error, display the actual error messages verbatim — do not interpret, soften, summarize, or substitute them
- [ ] Add rule in system prompt: "Never fabricate, generate, or invent Sales Order numbers, Fiori URLs, or transaction results. All values must come from the backend tool response."
- [ ] Handle Principal Propagation: document in `asset.yaml` that the `so-creation-mcp-server` requires `OAuth2UserTokenExchange` via the `SALES_ORDER_CREATION_FOR_PP` BTP destination — the CAP wrapper handles SAML bearer propagation to S/4HANA through `S4HANA_CUSTOMIZING_PP`

---

## System Prompt Structure

- [ ] Structure `app/agent.py` system prompt with the following named sections:
  1. **Role and Context**: "You are the Purchase Order Conversion Agent. You automate the conversion of customer Purchase Orders into Sales Orders in SAP S/4HANA Cloud Public Edition through a guided nine-step workflow."
  2. **Workflow Overview**: numbered list of steps (PO Identification → Extraction → Customer Confirmation → Material Matching per line → Context Persistence → Duplicate Check → User Approval → SO Creation → Confirmation)
  3. **Absolute Rules** (non-negotiable, stated explicitly):
     - Handle exactly one Purchase Order per conversation
     - Resolve documentRef before any backend operation
     - Never persist an unvalidated Customer ID or Material ID
     - Never create a Sales Order without explicit user approval in the current turn
     - Never bypass the duplicate block under any circumstances
     - Never fabricate SO numbers, Fiori URLs, Customer IDs, Material IDs, prices, or quantities
     - Display actual SAP S/4HANA error messages verbatim
     - Use only backend-provided salesOrderLink for navigation
  4. **Data Sources**: describe the five MCP tool servers and their purposes
  5. **Tool Usage**: instruct the agent to use `get_mcp_tools()` for dynamic tool resolution — never hard-code tool names
  6. **Error Handling**: relay all tool errors verbatim; allow user to retry failed non-critical tool calls; halt on duplicate detection
  7. **Page Size**: always set top/limit to maximum 100 on any tool call supporting pagination

---

## MCP Tool Integration

> Read [guidelines-agent-mcp.md](../guidelines-agent-mcp.md) for complete MCP integration patterns.

### Path A — Custom CAP Service MCP Servers (Primary Integration Path)

The five existing CAP services are the primary integration layer. MCP translation files must be generated from their OpenAPI specs once the specs are retrieved from the deployed services.

**Step A1 — Retrieve OpenAPI specs from deployed CAP services:**

The following CAP services are deployed on SAP BTP Cloud Foundry in the NDBS CPG DEV subaccount. Retrieve each service's OpenAPI spec using the CF route URL and save to `specification/po-conversion-agent/api-specs/`:

| CAP Service | BTP Destination | OpenAPI Spec File | Purpose |
|-------------|-----------------|-------------------|---------|
| file-upload-srv | file-upload-oauth | `file-upload-srv.json` | PO document listing, retrieval, process initiation |
| document-ai-wrapper | CAP_PO_EXTRACTION_WRAPPER | `document-ai-wrapper.json` | SAP Document AI PO extraction |
| po-upload (Database Check) | Database-check-dest / MY_PO_UPLOAD_SERVICE | `po-upload.json` | Customer ID and Material ID validation |
| CPG Search API | (destination name TBC — confirm from Joule Classic config) | `cpg-search-api.json` | Vector-based customer similarity search |
| sales-order-creation-wrapper-srv | SALES_ORDER_CREATION_FOR_PP | `so-creation-wrapper.json` | Context persistence, duplicate check, review, SO creation |

**Retrieval commands (run once CF access is available):**
```bash
# Replace <route> with the actual CF application route for each service
curl -H "Authorization: Bearer <token>" https://<file-upload-srv-route>/api-docs > specification/po-conversion-agent/api-specs/file-upload-srv.json
curl -H "Authorization: Bearer <token>" https://<document-ai-wrapper-route>/api-docs > specification/po-conversion-agent/api-specs/document-ai-wrapper.json
curl -H "Authorization: Bearer <token>" https://<po-upload-route>/api-docs > specification/po-conversion-agent/api-specs/po-upload.json
curl -H "Authorization: Bearer <token>" https://<cpg-search-route>/api-docs > specification/po-conversion-agent/api-specs/cpg-search-api.json
curl -H "Authorization: Bearer <token>" https://<so-creation-wrapper-route>/api-docs > specification/po-conversion-agent/api-specs/so-creation-wrapper.json
```

> **Blocker**: CAP service routes and authentication tokens for the NDBS CPG DEV subaccount are required. This is an external dependency on CF access.

**Step A2 — Verify MCP tool integration mechanism for standalone agents:**

Before generating MCP translation files, confirm whether `enable_agent_extension_mcp_server` applies to standalone `type: agent` assets or only to `type: agent-extension` assets. If standalone agents use a different tool registration path, adapt the MCP server configuration accordingly.

- [ ] Confirm MCP tool integration mechanism with the SAP BTP platform team
- [ ] Once confirmed, invoke `mcp-translation-file` skill for each of the five custom CAP service API specs
- [ ] Each translation file is saved to `specification/po-conversion-agent/mcps/<api-spec-stem>/translation.json`
- [ ] Invoke `setup-solution` skill to create/register each MCP server asset
- [ ] Verify these files exist for each CAP service:
  ```
  specification/po-conversion-agent/mcps/<api-spec-stem>/api-spec.*
  specification/po-conversion-agent/mcps/<api-spec-stem>/translation.json
  specification/po-conversion-agent/mcps/<api-spec-stem>/.tool-list.json
  ```

**Step A3 — Wire MCP tools in `agent.py`:**
- [ ] Load tools dynamically using `get_mcp_tools()` from the `mcp_tools` module — never hard-code tool names
- [ ] Never import directly from `sap_cloud_sdk.agentgateway`
- [ ] Never create direct HTTP clients for CAP service or S/4HANA API access

**Step A4 — Add MCP server dependencies to `asset.yaml`:**

Once MCP server assets are generated and their `asset.yaml` ORD IDs are confirmed, add one `requires` entry per MCP server. Use exact ORD IDs from the generated assets — never invent or infer an ORD ID. Expected entries (ORD IDs to be filled from generated asset.yaml files):

```yaml
requires:
  - name: file-upload-mcp-server
    kind: mcp-server
    ordId: <exact ordId from generated asset.yaml>
  - name: document-ai-mcp-server
    kind: mcp-server
    ordId: <exact ordId from generated asset.yaml>
  - name: database-check-mcp-server
    kind: mcp-server
    ordId: <exact ordId from generated asset.yaml>
  - name: cpg-search-mcp-server
    kind: mcp-server
    ordId: <exact ordId from generated asset.yaml>
  - name: so-creation-mcp-server
    kind: mcp-server
    ordId: <exact ordId from generated asset.yaml>
```

**Step A5 — Generate `mcp-mock.json`:**
- [ ] After MCP translation files are generated (or as soon as `mcp-specs/` exists), invoke the `mcp-mock-config` skill to generate `assets/po-conversion-agent/mcp-mock.json`
- [ ] The mock must cover all 14 tools across all five MCP servers (see Tool Inventory below)
- [ ] Mock data must reflect the complete happy-path scenario: 3 uploaded documents, 2-line PO (Acme Corporation), 3 customer candidates with similarity scores, material matches with confidence/source/rationale for each line, clean duplicate check (no duplicate), SO created as `0000000099` with Fiori link
- [ ] Include alternate scenario mocks: duplicate detected, invalid Customer ID, invalid Material ID, S/4HANA creation error

### Tool Inventory (14 tools across 5 MCP servers)

| # | Tool Name | MCP Server | Side Effect | Description |
|---|-----------|-----------|-------------|-------------|
| 1 | `listUploadedDocuments` | file-upload-mcp-server | Read | Returns list of uploaded PO filenames |
| 2 | `getDocumentByName` | file-upload-mcp-server | Read | Returns documentRef for a given filename |
| 3 | `initiateSalesOrderProcess` | file-upload-mcp-server | Write | Registers documentRef for SO processing |
| 4 | `extractPurchaseOrder` | document-ai-mcp-server | Read | Calls SAP Document AI, returns structured PO header + lines |
| 5 | `savePurchaseOrderData` | so-creation-mcp-server | Write | Persists extracted PO data to SAP HANA Cloud |
| 6 | `searchCustomers` | cpg-search-mcp-server | Read | Vector similarity search for customer candidates |
| 7 | `validateCustomerId` | database-check-mcp-server | Read | Validates Customer ID against master data |
| 8 | `saveCustomerSelection` | so-creation-mcp-server | Write | Persists confirmed Customer ID and customerPoKey |
| 9 | `searchHistoricalMaterials` | so-creation-mcp-server | Read | Searches historical SOs for customer-material pairs |
| 10 | `searchMaterialCatalog` | so-creation-mcp-server | Read | Searches material catalogue by description/customer material number |
| 11 | `rankMaterialCandidates` | so-creation-mcp-server | Read | Ranks material candidates with confidence, source, rationale |
| 12 | `validateMaterialId` | database-check-mcp-server | Read | Validates Material ID against master data |
| 13 | `saveMaterialSelection` | so-creation-mcp-server | Write | Persists confirmed material selection per PO line |
| 14 | `reviewAndCreateSalesOrder` | so-creation-mcp-server | Write (conditional) | action=check_duplicate: duplicate check + context retrieval; action=create_sales_order: SO creation |

---

## Business Instrumentation

- [ ] Implement all seven milestones from the PRD as structured application logs and OpenTelemetry spans in `app/agent.py` — not only as system prompt instructions:

| Milestone | Log on Achievement | Log on Miss |
|-----------|-------------------|-------------|
| M1 — PO Identified | `M1.achieved: PO document identified and process initiated \| ref=<documentRef> \| filename=<filename>` | `M1.missed: documentRef resolution failed or process initiation error \| filename=<filename> \| error=<message>` |
| M2 — PO Extracted | `M2.achieved: PO extracted and saved \| ref=<documentRef> \| lines=<line_count> \| customer=<extracted_customer_name>` | `M2.missed: PO extraction failed or save failed \| ref=<documentRef> \| error=<message>` |
| M3 — Customer Confirmed | `M3.achieved: customer confirmed and persisted \| ref=<documentRef> \| customerId=<id> \| customerPoKey=<key>` | `M3.missed: customer validation failed or save failed \| ref=<documentRef> \| error=<message>` |
| M4 — All Materials Confirmed | `M4.achieved: all material selections confirmed and persisted \| ref=<documentRef> \| line_count=<n>` | `M4.missed: one or more material selections not confirmed \| ref=<documentRef> \| pending_lines=<line_numbers>` |
| M5 — Duplicate Check and Review | `M5.achieved: no duplicate detected, SO context retrieved for review \| ref=<documentRef> \| customerPoKey=<key>` OR `M5.achieved: duplicate SO detected and blocked \| ref=<documentRef> \| existingSoNumber=<number> \| link=<url>` | `M5.missed: duplicate check or context retrieval failed \| ref=<documentRef> \| error=<message>` |
| M6 — User Approval Received | `M6.achieved: user approval received \| ref=<documentRef> \| customerId=<id>` | `M6.missed: user did not confirm or withdrew approval \| ref=<documentRef>` |
| M7 — Sales Order Created | `M7.achieved: Sales Order created \| ref=<documentRef> \| soNumber=<number> \| link=<url> \| user=<principal>` | `M7.missed: Sales Order creation failed \| ref=<documentRef> \| s4hana_error=<message>` |

- [ ] Use `@tracer.start_as_current_span("M1_po_identified")` decorator form for each milestone span on plain async methods
- [ ] Extract business logic out of `stream()` into a plain async helper method (e.g. `_run_agent()`) to avoid `GeneratorExit` context errors — instrument that helper, not `stream()` directly
- [ ] Verify instrumentation: `grep -r "M[0-9]\.achieved" assets/po-conversion-agent/app/` must return results for all 7 milestones
- [ ] Verify `bootstrap(app)` is called after `app = server.build()` in `main.py`

---

## Principal Propagation

- [ ] Document in `asset.yaml` and in the system prompt comments that the `so-creation-mcp-server` uses `SALES_ORDER_CREATION_FOR_PP` with OAuth2UserTokenExchange — the CAP wrapper propagates the authenticated user identity to S/4HANA via `S4HANA_CUSTOMIZING_PP` using SAML bearer assertion
- [ ] Verify with the platform team that OAuth2UserTokenExchange is supported in the Joule 2.0 MCP tool authentication layer for standalone `type: agent` assets — this is an open question from the PRD (Open Question 3)
- [ ] Never configure technical-user access as a fallback for Sales Order creation — if Principal Propagation is not available, raise this as a go-live blocker rather than substituting a service user

---

## Testing

- [ ] `conftest.py` sets `IBD_TESTING=true` only — this causes the agent to use mock MCP tool results from `mcp-mock.json`
- [ ] Write unit tests in `assets/po-conversion-agent/tests/` — one per tool:
  - `test_list_uploaded_documents.py` — mock returns 3 filenames; assert list displayed
  - `test_get_document_by_name.py` — mock returns documentRef; assert ref stored in context
  - `test_initiate_so_process.py` — mock returns success; assert M1.achieved logged
  - `test_extract_po.py` — mock returns 2-line PO structure; assert all mandatory fields present
  - `test_save_po_data.py` — mock returns success; assert M2.achieved logged
  - `test_search_customers.py` — mock returns 3 candidates with scores; assert ranked list presented
  - `test_validate_customer_id.py` — test valid ID (assert M3 path) and invalid ID (assert re-prompt, no persistence)
  - `test_save_customer_selection.py` — mock returns customerPoKey; assert M3.achieved logged
  - `test_search_historical_materials.py` — mock returns historical SO matches for confirmed customer
  - `test_search_material_catalog.py` — mock returns catalogue matches for line description
  - `test_rank_material_candidates.py` — mock returns ranked list with confidence/source/rationale
  - `test_validate_material_id.py` — test valid ID and invalid ID (assert re-prompt, no persistence)
  - `test_save_material_selection.py` — mock returns success; assert line counter updated; assert M4.achieved after final line
  - `test_review_and_create_so.py` — test three paths: (a) duplicate detected → M5.achieved duplicate, workflow stops, no M6/M7; (b) no duplicate → review presented → user approves → SO created → M7.achieved; (c) S/4HANA error → actual error displayed verbatim, M7.missed logged
- [ ] Write one integration test in `assets/po-conversion-agent/tests/test_integration.py`:
  - Scenario: full happy-path — select document, extract 2-line PO, confirm customer, confirm materials for both lines, duplicate check (no duplicate), review presented, user approves, SO created, SO number and Fiori link returned
  - Mock LLM responses (ChatLiteLLM) and all MCP tool calls — no real network calls
  - Assert all 7 milestone log entries appear in order
  - Assert M5 duplicate block test: duplicate response from mock → assert workflow stops after M5, no M6 or M7 emitted
- [ ] Run `pytest` from `assets/po-conversion-agent/` (no args) — coverage must be ≥ 70%
- [ ] If coverage < 70%, add targeted tests for uncovered branches (especially the duplicate block path and the validation failure paths)
- [ ] Run final `pytest` (no args) to generate `test_report.json`
- [ ] Verify `test_report.json` exists: `ls assets/po-conversion-agent/test_report.json`

---

## Unresolved Dependencies (Blockers)

The following items are external dependencies that cannot be resolved in code — they require platform or access actions:

| # | Blocker | Required Action | Impact |
|---|---------|-----------------|--------|
| B1 | MCP tool integration mechanism not confirmed for standalone `type: agent` assets | Confirm with SAP BTP platform team whether `enable_agent_extension_mcp_server` applies to standalone agents or whether a different registration path is used | Blocks MCP tool wiring and full backend integration |
| B2 | OpenAPI specs for 5 custom CAP services not available | Retrieve from deployed CF routes in NDBS CPG DEV subaccount using CF CLI or authenticated HTTP calls | Blocks MCP translation file generation and all 14 tool definitions |
| B3 | CPG Search API BTP destination name not confirmed | Confirm exact destination name from the existing Joule Classic deployment config in the NDBS CPG DEV subaccount | Blocks cpg-search-mcp-server `asset.yaml` configuration |
| B4 | Principal Propagation compatibility in Joule 2.0 MCP layer not verified | Verify OAuth2UserTokenExchange support with the platform team (PRD Open Question 3) | Blocks go-live for Sales Order creation under user identity |
| B5 | SAP AI Core LLM model availability in target subaccount | Confirm that the required LLM model (default: `sap/anthropic--claude-4.5-sonnet`) is available in the NDBS CPG DEV AI Core instance | Blocks agent deployment |

---

## Validation Checklist

Run these before marking implementation complete:

```bash
# Agent server starts
cd assets/po-conversion-agent && python -m app.main &
curl http://localhost:8080/.well-known/agent.json

# Milestone instrumentation present
grep -r "M1\.achieved" assets/po-conversion-agent/app/
grep -r "M2\.achieved" assets/po-conversion-agent/app/
grep -r "M3\.achieved" assets/po-conversion-agent/app/
grep -r "M4\.achieved" assets/po-conversion-agent/app/
grep -r "M5\.achieved" assets/po-conversion-agent/app/
grep -r "M6\.achieved" assets/po-conversion-agent/app/
grep -r "M7\.achieved" assets/po-conversion-agent/app/

# Duplicate block rule present in system prompt
grep -r "duplicate" assets/po-conversion-agent/app/agent.py

# No direct HTTP clients (forbidden patterns)
grep -r "requests\." assets/po-conversion-agent/app/ | grep -v test  # must be empty
grep -r "httpx\." assets/po-conversion-agent/app/ | grep -v test     # must be empty

# Test report
ls assets/po-conversion-agent/test_report.json

# mcp-mock.json present
ls assets/po-conversion-agent/mcp-mock.json
```
