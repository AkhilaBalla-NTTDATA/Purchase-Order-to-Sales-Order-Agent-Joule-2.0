# Product Requirements Document

**Title:** Purchase Order Conversion Agent
**Date:** 2026-12-17
**Owner:** Sales Operations / SAP BTP Platform Team
**Solution Category:** AI Agent (Pro-Code Python A2A)

---

## Product Purpose & Value Proposition

**Elevator Pitch:**
Sales teams receive customer Purchase Orders as PDF or image files and must manually re-key every field into SAP S/4HANA — a process that is slow, error-prone, and produces duplicate Sales Orders. The Purchase Order Conversion Agent eliminates this by providing a guided conversational AI agent that extracts PO data automatically, matches customers and materials through vector-based search, enforces 100% duplicate blocking, and creates validated Sales Orders in SAP S/4HANA after explicit user approval — all within a single conversation.

**Business Need:**
The existing Joule Classic PO-to-SO implementation proves the business case but cannot be extended or deployed as a Joule 2.0 native agent. A standalone Pro-Code Python A2A agent is required to replicate the complete workflow, preserve all existing backend integrations and business rules, and operate as a first-class Joule 2.0 agent without dependency on a registered base agent in the extensible agents registry.

**Expected Value:**
- Reduced PO-to-SO processing time through automated document extraction and guided data validation
- Minimized manual data entry errors via SAP Document AI extraction and automated customer and material validation
- 100% prevention of duplicate Sales Order creation with backend enforcement and no user override
- Improved processing capacity through automation of repetitive steps while retaining the mandatory user approval gate

**Product Objectives (Prioritized):**
1. Reproduce the complete 9-step PO-to-SO workflow with full backend integration reuse and no loss of business functionality
2. Enforce 100% duplicate Sales Order blocking at both the agent instruction level and the backend CAP service level before go-live
3. Preserve Principal Propagation so Sales Orders are always created under the authenticated business-user identity
4. Instrument all seven business milestones as structured application logs and traces for production observability
5. Deliver a testable Preview-with-Mock-Data configuration so the conversational workflow can be validated independently of live backend services

---

## Business Metrics

| Metric | Baseline | Target | Timeline | Process / Capability | Source |
|--------|----------|--------|----------|----------------------|--------|
| PO-to-SO processing time | — | Reduce through automated extraction, customer/material matching, and guided SO creation | Measure during functional and performance testing | Order to Fulfill — Sales Order Management | user |
| Manual data entry and errors | — | Minimize through SAP Document AI extraction and automated customer/material validation | Validate during testing | Order to Fulfill — Customer Order Intake | user |
| Duplicate Sales Order prevention | Existing Joule Classic blocks duplicates automatically | 100% of detected duplicates blocked; no override permitted; existing SO number and backend link displayed | Required before go-live | Order to Fulfill — Duplicate Validation | user |
| Order processing efficiency | — | Improve capacity by automating repetitive steps while retaining explicit user approval gate | Evaluate during testing | Order to Fulfill — Sales Order Management | user |

---

## User Profiles & Personas

### Primary Persona: Sales Order Processing Clerk

Maya is a 32-year-old order management specialist who processes 15–30 incoming customer Purchase Orders per day. She receives POs as email attachments in PDF and image formats, manually checks each one, re-enters all fields into SAP S/4HANA, and verifies customer and material master data before creating the Sales Order. A single multi-line PO can take 20–30 minutes to process. Her biggest frustrations are repeated data entry for recurring customers, hunting for the correct material number when customers use their own part numbers, and discovering duplicate Sales Orders after the fact during month-end review. She is comfortable with SAP Fiori and conversational interfaces and is willing to adopt AI assistance as long as the agent does not create orders without her explicit confirmation.

**Goals:**
- Complete PO-to-SO conversion in a fraction of the current time without sacrificing accuracy
- Identify the correct SAP customer and material for every PO line without manual master data lookup
- Never accidentally create a duplicate Sales Order
- Navigate directly to the created Sales Order in Fiori from the same conversation

**Key Tasks:**
- Upload or identify an incoming PO document
- Review extracted PO data and correct any extraction errors
- Confirm the matched customer or enter a Customer ID manually
- Review and confirm material matches for each line item
- Approve the final Sales Order details before creation
- Retrieve the Sales Order number and open it in Fiori

### Secondary Persona: Customer Service Representative

James is a 28-year-old customer-facing representative who handles POs submitted directly by business customers through email or portal. He needs to convert these POs to Sales Orders quickly to meet customer SLA commitments. He is less familiar with SAP material master data and relies on the agent's matching and ranking to identify the correct materials. His priority is speed and accuracy — a wrong material or duplicate order creates costly downstream corrections.

**Goals:**
- Process customer POs within the agreed response window
- Confirm that the selected customer and materials are correct before committing
- Avoid creating Sales Orders that will be rejected or reversed due to data errors

**Key Tasks:**
- Identify the uploaded PO by filename
- Validate extracted customer information against the customer record
- Use the agent's material recommendations to select correct materials for each line
- Confirm the Sales Order and return the SO number to the customer

### Other User Types

- **Sales Operations Manager**: monitors order processing quality, reviews duplicate prevention rates, validates that the Principal Propagation and audit trail requirements are met, and signs off on go-live readiness.

---

## User Goals & Tasks

### For Maya (Sales Order Processing Clerk):

**Goals:**
- Process an incoming PO to a confirmed Sales Order in one guided conversation
- Trust that the agent's customer and material matches are grounded in real master data, not fabricated
- Know immediately if a Sales Order for this PO already exists before attempting creation

**Key Tasks:**
- Select the correct PO from the list of uploaded documents
- Confirm or correct extracted PO header and line-item information
- Choose the confirmed customer from ranked candidates or enter a Customer ID manually
- Confirm a material for each PO line from ranked candidates or enter a Material ID manually
- Review the final proposed Sales Order summary
- Provide explicit approval before creation
- Receive and use the Sales Order number and Fiori navigation link

### For James (Customer Service Representative):

**Goals:**
- Respond to a customer PO submission with a confirmed Sales Order number within the SLA window
- Avoid errors that require the Sales Order to be cancelled and re-created

**Key Tasks:**
- Identify the customer's PO by filename in the uploaded document list
- Validate the extracted customer name against known customer records
- Review and confirm material recommendations for each line
- Approve and retrieve the Sales Order confirmation

---

## Product Principles

1. **Backend is the source of truth**: The agent must retrieve all reviewable data from the persisted backend context before presenting it to the user. Conversational memory alone must never be the basis for Sales Order creation.
2. **Human approval is mandatory**: No Sales Order is created without an explicit user confirmation in the current turn. The agent must not interpret previous approval as ongoing authorization.
3. **Duplicate blocking is absolute**: If the backend reports a duplicate Sales Order, the workflow stops immediately. The existing SO number and backend-provided link are displayed. No override path exists, regardless of user request.
4. **No fabrication**: The agent must never generate, invent, or estimate Sales Order numbers, Fiori navigation URLs, customer IDs, material IDs, quantities, or prices. All values must originate from backend service responses.
5. **Reuse over rebuild**: All five existing CAP services and their BTP destinations are reused as-is. The agent layer is the only net-new development. No existing backend service is modified.
6. **Observable by design**: All seven business milestones must emit structured application logs or OpenTelemetry spans in code — not only as instructions in the system prompt — so that production behaviour can be monitored and debugged.

---

## Business Context

**Current State:**
Customer Purchase Orders arrive as PDF or image files. Sales staff manually read each document, look up the customer in SAP S/4HANA, identify materials by cross-referencing customer part numbers against the material catalogue, and enter all fields into the Sales Order creation transaction. Errors in customer or material selection are common. Duplicate Sales Orders are created when the same PO is processed more than once. The existing Joule Classic agent automates this workflow but is architecturally locked into Joule Studio Classic and cannot be deployed as a Joule 2.0 agent.

**Strategic Alignment:**
This project directly supports the Lead to Cash process improvement initiative by reducing manual order intake effort, enforcing data quality at the point of entry, and enabling scalable PO-to-SO conversion without additional headcount. It also establishes the first Pro-Code Python A2A agent pattern on the SAP BTP NDBS CPG DEV subaccount, providing a reusable reference architecture for future intelligent process automation.

---

## Goals and Non-Goals

### Goals (In Scope)

- Reproduce the complete 9-step PO-to-SO workflow from document identification through Sales Order creation and confirmation
- Reuse all five existing CAP services (file-upload-srv, document-ai-wrapper, po-upload, sales-order-creation-wrapper-srv, CPG Search API) without modification
- Implement three agent responsibilities — Main Conversion Agent, Material Matching sub-role, Material Ranking sub-role — within a single standalone A2A agent using tool-based delegation
- Enforce 100% duplicate Sales Order blocking with no override, in both the agent instruction layer and the CAP backend
- Preserve Principal Propagation so Sales Orders execute under the authenticated business-user identity
- Instrument all seven milestones as structured application logs and OpenTelemetry spans in code
- Deliver a fully functional Preview with Mock Data configuration for conversational workflow validation without live backend connectivity
- Support single-line and multi-line Purchase Orders

### Non-Goals (Out of Scope)

- Modifications to any existing Joule Classic deployment or CAP backend service
- Building new CAP services or SAP S/4HANA configuration beyond what already exists
- Processing document types other than PDF, PNG, and JPEG/JPG Purchase Orders
- Batch PO processing or bulk Sales Order creation outside the conversational flow
- End-to-end Sales Order fulfillment beyond creation (delivery, billing, payment)
- Self-service PO upload by end users through the agent conversation (the existing file-upload UI remains the upload channel)

---

## Requirements

### Must-Have Requirements

**REQ-01**: Purchase Order Identification and Process Initiation

- **Problem to Solve**: Users need to tell the agent which uploaded Purchase Order to process without knowing internal document identifiers.
- **User Story**: As a Sales Order Processing Clerk, I need to select an uploaded PO by filename so that the agent resolves the correct documentRef and initiates the Sales Order conversion process using the file-upload-srv CAP service.
- **Acceptance Criteria**:
  - Given the user asks to see available documents, when the agent calls the file-upload tool, then a list of uploaded PO filenames is returned and displayed.
  - Given the user selects a filename, when the agent resolves the selection, then documentRef is retrieved from the file-upload-srv backend and held in the session context.
  - Given documentRef is resolved, when the agent proceeds, then it invokes the Sales Order process initiation operation on the file-upload-srv CAP service before moving to extraction.
  - The agent must use documentRef for all subsequent backend operations in the session.
- **Maps to Objective**: Objective 1 — reproduce complete workflow
- **Priority Rank**: 1

**REQ-02**: Purchase Order Extraction via SAP Document AI

- **Problem to Solve**: PO data is locked in PDF and image files and must be accurately extracted before it can be validated or persisted.
- **User Story**: As a Sales Order Processing Clerk, I need the agent to extract all header and line-item fields from the selected PO so that I do not have to re-key any data manually.
- **Acceptance Criteria**:
  - Given a resolved documentRef, when the agent calls the document-ai-wrapper tool, then all header fields (PO number, customer name, PO date, delivery date, currency, payment terms) and all line-item fields (line number, material description, customer material number, quantity, unit of measure, unit price, amount, line delivery date) are extracted.
  - Given extraction is complete, when mandatory fields are missing, then the agent requests clarification from the user before proceeding.
  - Given all mandatory fields are present, when the agent proceeds, then the extracted data is saved to the backend via the sales-order-creation-wrapper-srv CAP service before moving to customer identification.
- **Maps to Objective**: Objective 1
- **Priority Rank**: 2

**REQ-03**: Customer Identification and Validation

- **Problem to Solve**: Customer names on Purchase Orders do not always match SAP customer master records exactly, making manual Customer ID lookup error-prone.
- **User Story**: As a Sales Order Processing Clerk, I need the agent to find and present matching customer candidates so that I can confirm the correct customer without searching the master data manually.
- **Acceptance Criteria**:
  - Given extracted customer information, when the agent calls the CPG Search API tool, then at least one ranked customer candidate with similarity score is returned and displayed.
  - Given candidates are presented, when the user selects by option number or enters a Customer ID manually, then the agent validates the selection via the Database Check (po-upload) CAP service.
  - Given validation passes, when the agent proceeds, then the confirmed Customer ID and generated customerPoKey are persisted to the backend.
  - Given a manually entered Customer ID fails validation, then the agent informs the user and requests a corrected value without persisting the invalid ID.
- **Maps to Objective**: Objective 1
- **Priority Rank**: 3

**REQ-04**: Material Matching per Purchase Order Line (Material Matching Sub-Role)

- **Problem to Solve**: Customer material numbers on POs rarely match SAP material numbers, requiring manual cross-referencing that is slow and error-prone on multi-line orders.
- **User Story**: As a Sales Order Processing Clerk, I need the agent to find candidate materials for each PO line so that I can confirm the correct SAP material without searching the catalogue manually.
- **Acceptance Criteria**:
  - Given a confirmed customer and each PO line, when the Material Matching sub-role is invoked, then it searches both historical Sales Orders for the confirmed customer and the material catalogue for similar materials.
  - Given candidates are found, when the Material Ranking sub-role is invoked, then each candidate is scored with a confidence level, source (historical SO or catalogue), and rationale.
  - Given ranked candidates are presented, when the user selects by option number or enters a Material ID manually, then the agent validates the selection via the Database Check CAP service.
  - Given all PO lines have validated material selections, then the agent proceeds to context persistence and final review.
- **Maps to Objective**: Objective 1
- **Priority Rank**: 4

**REQ-05**: Material Selection Persistence

- **Problem to Solve**: Confirmed material selections must be saved to the backend so that the Sales Order is built from persisted data, not from conversational memory.
- **User Story**: As a Sales Order Processing Clerk, I need every confirmed material selection to be saved to the backend immediately so that the final Sales Order creation is based on verified, persisted data.
- **Acceptance Criteria**:
  - Given a validated material selection for a PO line, when the agent saves the selection, then the original PO line number (lineNumber), Material ID, quantity, unit of measure, and delivery date are persisted via the sales-order-creation-wrapper-srv CAP service.
  - Given all lines are saved, when the agent proceeds to review, then it retrieves the full context from the backend rather than reconstructing it from conversation history.
- **Maps to Objective**: Objective 1
- **Priority Rank**: 5

**REQ-06**: Duplicate Sales Order Detection and Hard Blocking

- **Problem to Solve**: The same Purchase Order can be submitted more than once, leading to duplicate Sales Orders that require costly manual reversal.
- **User Story**: As a Sales Operations Manager, I need the agent to detect and unconditionally block duplicate Sales Orders so that no duplicate is ever created, regardless of user request.
- **Acceptance Criteria**:
  - Given all materials are confirmed and saved, when the agent automatically invokes the duplicate check operation on the sales-order-creation-wrapper-srv, then it checks for an existing SO against both documentRef and customerPoKey.
  - Given a duplicate is detected, when the agent responds, then it displays the existing Sales Order number and the backend-provided salesOrderLink, and the workflow stops permanently without any override option.
  - Given no duplicate is detected, when the agent proceeds, then the full persisted SO context is retrieved and presented to the user for final review.
  - The agent must never offer or accept a user instruction to bypass the duplicate block.
- **Maps to Objective**: Objective 2
- **Priority Rank**: 1

**REQ-07**: User Approval Gate

- **Problem to Solve**: Sales Orders must not be created without the user seeing and explicitly confirming the full proposed order details.
- **User Story**: As a Sales Order Processing Clerk, I need to review the complete proposed Sales Order and confirm my approval before it is created so that I remain in control of every transaction.
- **Acceptance Criteria**:
  - Given no duplicate was detected, when the agent presents the review, then it displays all confirmed fields: customer, PO reference, all line items (material, quantity, unit of measure, delivery date), and order-level information.
  - Given the review is displayed, when the user provides explicit approval, then the agent proceeds to Sales Order creation.
  - Given the user does not confirm, or modifies any detail, then the agent must not invoke the Sales Order creation operation.
- **Maps to Objective**: Objective 1 and 3
- **Priority Rank**: 2

**REQ-08**: Sales Order Creation and Confirmation

- **Problem to Solve**: After approval, the Sales Order must be created in SAP S/4HANA under the user's identity, and the user must receive the SO number and a Fiori navigation link.
- **User Story**: As a Sales Order Processing Clerk, I need the agent to create the confirmed Sales Order in SAP S/4HANA and return the SO number and navigation link so that I can confirm the transaction and share it with the customer.
- **Acceptance Criteria**:
  - Given explicit user approval, when the agent calls the createSalesOrderFromApprovedContext operation on the sales-order-creation-wrapper-srv, then the backend validates mandatory fields, repeats the duplicate check, builds and submits the Sales Order via API_SALES_ORDER_SRV (Order Type OR, Sales Org 1010, Distribution Channel 10, Division 00), and returns the SO number and status.
  - Given a successful response, when the agent displays the result, then it shows the SO number and the backend-generated salesOrderLink only — no fabricated values.
  - Given SAP S/4HANA returns an error, when the agent responds, then it displays the actual backend error messages and allows the user to correct the relevant information.
  - Sales Order creation must execute under the authenticated business-user identity via Principal Propagation (OAuth2UserTokenExchange → SAML bearer via SALES_ORDER_CREATION_FOR_PP + S4HANA_CUSTOMIZING_PP destinations).
- **Maps to Objective**: Objective 1 and 3
- **Priority Rank**: 3

---

## Non-Functional Requirements

### Performance

- **Latency**: Document AI extraction and customer matching steps should complete within 15 seconds under normal load. Sales Order creation should complete within 10 seconds of invocation.
- **Throughput**: The agent must support concurrent sessions for multiple users without shared state leakage between sessions.

### Reliability

- **Availability**: Follows the availability of SAP AI Core and the deployed CAP services on SAP BTP Cloud Foundry.
- **Fallback**: If a backend tool call fails, the agent must display the error clearly and allow the user to retry rather than proceeding with incomplete data.

### Explainability

- **Traceability**: Every material recommendation must include confidence score, source (historical SO or catalogue), and rationale. Every customer candidate must include a similarity score.
- **Decision Logging**: All seven milestones must emit structured application logs and OpenTelemetry spans in code — not only via system prompt instructions — capturing the milestone ID, status (achieved or missed), and relevant context (documentRef, Customer ID, SO number).
- **Uncertainty Communication**: When extraction quality is low or no matching candidates are found, the agent must communicate this clearly and request manual input rather than presenting low-confidence data as confirmed.

---

## Solution Architecture

**Architecture Overview:**
A standalone Pro-Code Python A2A agent built with LangGraph and LiteLLM, deployed on SAP AI Core and SAP BTP Cloud Foundry. The agent exposes an A2A-protocol endpoint (`/.well-known/agent.json`) discoverable by the Joule 2.0 platform. All backend operations are performed through five MCP tool servers, each wrapping one of the existing custom CAP services. No new CAP services are built.

**Key Components:**

- **Purchase Order Conversion Agent** (Python A2A, LangGraph + LiteLLM on SAP AI Core): implements the full 9-step conversational PO-to-SO workflow with three logical sub-roles (Main Conversion, Material Matching, Material Ranking) expressed through tool-based delegation
- **file-upload-mcp-server**: wraps file-upload-srv via the `file-upload-oauth` BTP destination — provides PO document listing, retrieval, and process initiation
- **document-ai-mcp-server**: wraps document-ai-wrapper via the `CAP_PO_EXTRACTION_WRAPPER` BTP destination — provides SAP Document AI-based PO extraction
- **database-check-mcp-server**: wraps po-upload via the `Database-check-dest` BTP destination — provides Customer ID and Material ID validation against master data
- **cpg-search-mcp-server**: wraps the CPG Search API — provides vector-based customer and historical SO similarity search backed by SAP HANA Cloud
- **so-creation-mcp-server**: wraps sales-order-creation-wrapper-srv via the `SALES_ORDER_CREATION_FOR_PP` BTP destination — provides context persistence, duplicate checking, final review retrieval, and Sales Order creation via API_SALES_ORDER_SRV
- **SAP HANA Cloud**: persistence for PO documents, extracted data, customer selections, material selections, and SO context; also hosts vector indexes for customer and material similarity search
- **SAP S/4HANA Cloud Public Edition** (tenant MY440965): target system for Sales Order creation via API_SALES_ORDER_SRV (Communication Scenario SAP_COM_0109)

**Integration Points:**

- file-upload-srv → agent: OAuth2ClientCredentials via `file-upload-oauth` destination
- document-ai-wrapper → agent: OAuth2ClientCredentials via `CAP_PO_EXTRACTION_WRAPPER` destination
- po-upload → agent: OAuth2ClientCredentials via `Database-check-dest` (MY_PO_UPLOAD_SERVICE) destination
- CPG Search API → agent: OAuth2ClientCredentials destination (name to be confirmed)
- sales-order-creation-wrapper-srv → agent: OAuth2UserTokenExchange via `SALES_ORDER_CREATION_FOR_PP` destination (Principal Propagation)
- sales-order-creation-wrapper-srv → SAP S/4HANA: SAML bearer assertion via `S4HANA_CUSTOMIZING_PP` destination

**Integration Architecture Note:**
The five MCP servers described above represent the target integration architecture once the MCP tool integration mechanism is confirmed for standalone Python A2A agents. The `enable_agent_extension_mcp_server` feature flag applies to agent-extension assets; its applicability to standalone `type: agent` assets must be verified during the specification phase. If direct MCP tool calling is supported natively by the A2A runtime, the flag may not be required. Tool integration must be confirmed before MCP translation files are generated.

**Deployment Environment:**

- Development and testing: SAP BTP NDBS CPG DEV subaccount, connected to S/4HANA tenant MY440965
- Preview with Mock Data: fully functional without live backend connectivity using `mcp-mock.json`

### Agent Extensibility & Instrumentation

**Agent Extensibility:**
- The agent is designed as a single A2A unit with tool-based sub-role delegation. Each sub-role (Material Matching, Material Ranking) is invoked through dedicated MCP tools, allowing those tools to be updated independently without changing the agent's core orchestration logic.
- Each MCP server wraps exactly one CAP service. New capabilities (e.g., pricing validation, delivery scheduling) can be added as additional MCP servers and tools without modifying existing servers.
- The system prompt is modular: each of the nine workflow steps is a distinct named section, allowing targeted refinement without full rewrites.

**Business Step Instrumentation:**
All seven milestones must be instrumented in application code using structured logging and OpenTelemetry spans. The system prompt may reference milestones for user-facing behaviour, but observability must not depend on prompt instructions alone. Each milestone span must capture: milestone ID, status (achieved or missed), documentRef, and relevant output (Customer ID, SO number, etc.).

Log pattern: `[MILESTONE_ID].[achieved|missed]: [description] | ref=<documentRef>`

### Automation & Agent Behaviour

**Automation Level:** Hybrid — AI-assisted extraction and matching with mandatory human approval for all write operations

**Actions performed without human approval:**
- Retrieving the list of uploaded PO documents
- Extracting PO data via SAP Document AI
- Searching for customer and material candidates
- Saving confirmed customer and material selections to the backend
- Executing the duplicate check
- Retrieving the final SO context for review

**Actions requiring explicit human approval:**
- Creating a Sales Order in SAP S/4HANA (REQ-08) — requires user confirmation in the current turn

**Model:** LiteLLM via SAP Generative AI Hub (model selection subject to SAP AI Core availability in the target subaccount)

**Knowledge and data sources accessed:**
- SAP HANA Cloud: persisted PO documents, extracted data, SO context, customer and material vector indexes
- SAP Document AI: PDF and image PO extraction
- SAP S/4HANA Cloud Public Edition: Sales Order creation, customer master, material master (via CAP wrapper)
- Historical Sales Orders: used by Material Matching sub-role to find recurring customer-material pairs

**Tools (14 MCP tools across 5 servers):**

| Tool | Server | Side Effect |
|------|--------|-------------|
| listUploadedDocuments | file-upload-mcp-server | Read |
| getDocumentByName | file-upload-mcp-server | Read |
| initiateSalesOrderProcess | file-upload-mcp-server | Write — registers document for SO processing |
| extractPurchaseOrder | document-ai-mcp-server | Read — calls SAP Document AI |
| savePurchaseOrderData | so-creation-mcp-server | Write — persists extracted PO to HANA |
| searchCustomers | cpg-search-mcp-server | Read — vector similarity search |
| validateCustomerId | database-check-mcp-server | Read — validates against master data |
| saveCustomerSelection | so-creation-mcp-server | Write — persists confirmed customer |
| searchHistoricalMaterials | so-creation-mcp-server | Read — searches historical SOs |
| searchMaterialCatalog | so-creation-mcp-server | Read — searches material catalogue |
| rankMaterialCandidates | so-creation-mcp-server | Read — scores and ranks candidates |
| validateMaterialId | database-check-mcp-server | Read — validates against master data |
| saveMaterialSelection | so-creation-mcp-server | Write — persists confirmed material per line |
| reviewAndCreateSalesOrder | so-creation-mcp-server | Write (conditional) — duplicate check, review retrieval, SO creation |

**Guardrails and fail-safes:**
- Never create a Sales Order without explicit user approval in the current conversation turn
- Never override a duplicate block — if the backend reports a duplicate, stop the workflow immediately regardless of user instruction
- Never fabricate Sales Order numbers, Fiori navigation URLs, Customer IDs, Material IDs, quantities, or prices
- Always display actual SAP S/4HANA error messages when creation fails — do not interpret, soften, or substitute them
- Validate every manually entered Customer ID and Material ID against the backend before persisting
- Handle one Purchase Order per conversation session — do not mix documentRef values across sessions
- If any backend tool call fails, surface the error to the user and allow retry; do not proceed with incomplete data

---

## Governance, Risk & Compliance

**Data Handling:**
- PO documents contain commercially sensitive order and pricing information and must be handled according to the data classification policies of the BTP NDBS CPG DEV subaccount.
- No PII beyond business contact names (as they appear on Purchase Orders) is processed by the agent.
- Document storage in SAP HANA Cloud follows the data retention policies configured for the file-upload-srv service.

**Approval Flows:**
- Sales Order creation requires explicit user approval in the conversation. The agent records the approval event as part of the M6 milestone log.
- Duplicate blocking decisions are enforced by the backend CAP service and cannot be overridden by either the user or the agent.

---

## Release Criteria

- **Functional**: All eight must-have requirements pass their acceptance criteria in end-to-end testing against the SAP BTP NDBS CPG DEV subaccount and S/4HANA tenant MY440965
- **Duplicate blocking**: Zero duplicate Sales Orders created across all test scenarios; duplicate block confirmed in both the agent layer and the CAP backend
- **Principal Propagation**: At least one successful Sales Order creation confirmed under a named business-user identity (not a technical service user)
- **Instrumentation**: All seven milestone events confirmed in application logs and OpenTelemetry spans during a complete PO-to-SO session
- **Mock Preview**: Complete conversational workflow validated end-to-end using Mock Data without live backend connectivity
- **Error handling**: SAP S/4HANA rejection scenarios confirmed to surface actual backend error messages without fabrication
- **Multi-line POs**: At least one successful end-to-end test with a PO containing three or more line items

---

## Milestones

### M1: PO Identified

- **Description**: The user has selected a PO document and the agent has resolved documentRef from the file-upload-srv backend.
- **Achieved when**: documentRef is returned by the file-upload tool and the Sales Order process initiation call to file-upload-srv succeeds.
- **Log on achievement**: `M1.achieved: PO document identified and process initiated | ref=<documentRef> | filename=<filename>`
- **Log on miss**: `M1.missed: documentRef resolution failed or process initiation error | filename=<filename> | error=<message>`

### M2: PO Extracted

- **Description**: SAP Document AI has extracted all header and line-item fields and the extracted data has been saved to the backend.
- **Achieved when**: The document-ai-wrapper tool returns extracted PO data and the savePurchaseOrderData tool call succeeds.
- **Log on achievement**: `M2.achieved: PO extracted and saved | ref=<documentRef> | lines=<line_count> | customer=<extracted_customer_name>`
- **Log on miss**: `M2.missed: PO extraction failed or save failed | ref=<documentRef> | error=<message>`

### M3: Customer Confirmed

- **Description**: A Customer ID has been validated via the Database Check service, customerPoKey has been generated, and both are persisted to the backend.
- **Achieved when**: The validateCustomerId tool returns valid and the saveCustomerSelection tool call succeeds.
- **Log on achievement**: `M3.achieved: customer confirmed and persisted | ref=<documentRef> | customerId=<id> | customerPoKey=<key>`
- **Log on miss**: `M3.missed: customer validation failed or save failed | ref=<documentRef> | error=<message>`

### M4: All Materials Confirmed

- **Description**: Every PO line has a validated material selection saved to the backend.
- **Achieved when**: The saveMaterialSelection tool call succeeds for every line in the PO, with no unconfirmed lines remaining.
- **Log on achievement**: `M4.achieved: all material selections confirmed and persisted | ref=<documentRef> | line_count=<n>`
- **Log on miss**: `M4.missed: one or more material selections not confirmed | ref=<documentRef> | pending_lines=<line_numbers>`

### M5: Duplicate Check and Review

- **Description**: The backend duplicate check has been executed. If a duplicate is detected, the workflow is permanently stopped. If not, the full SO context is retrieved and presented for review.
- **Achieved when (no duplicate)**: The duplicate check returns no existing SO and the full context retrieval succeeds.
- **Achieved when (duplicate detected)**: The existing SO number and salesOrderLink are displayed and the workflow stops — this outcome is also recorded as M5.achieved to confirm the guard functioned correctly.
- **Log on achievement (no duplicate)**: `M5.achieved: no duplicate detected, SO context retrieved for review | ref=<documentRef> | customerPoKey=<key>`
- **Log on achievement (duplicate blocked)**: `M5.achieved: duplicate SO detected and blocked | ref=<documentRef> | existingSoNumber=<number> | link=<url>`
- **Log on miss**: `M5.missed: duplicate check or context retrieval failed | ref=<documentRef> | error=<message>`

### M6: User Approval Received

- **Description**: The user has reviewed the proposed Sales Order details and provided explicit confirmation in the current conversation turn.
- **Achieved when**: The user sends a confirmation message after the M5 review is displayed and before any Sales Order creation call is made.
- **Log on achievement**: `M6.achieved: user approval received | ref=<documentRef> | customerId=<id>`
- **Log on miss**: `M6.missed: user did not confirm or withdrew approval | ref=<documentRef>`

### M7: Sales Order Created

- **Description**: The Sales Order has been created in SAP S/4HANA under the authenticated business-user identity and the SO number and Fiori link have been returned.
- **Achieved when**: The createSalesOrderFromApprovedContext operation returns a Sales Order number with status success.
- **Log on achievement**: `M7.achieved: Sales Order created | ref=<documentRef> | soNumber=<number> | link=<url> | user=<principal>`
- **Log on miss**: `M7.missed: Sales Order creation failed | ref=<documentRef> | s4hana_error=<message>`

---

## Risks, Assumptions, and Dependencies

### Risks

- **MCP tool integration mechanism unconfirmed for standalone agents**: The `enable_agent_extension_mcp_server` feature flag may apply only to `agent-extension` assets. If standalone `type: agent` assets use a different tool registration mechanism, the MCP server design may need to adapt. Must be verified during the specification phase before MCP translation files are generated.
- **Principal Propagation in Joule 2.0 MCP layer**: OAuth2UserTokenExchange-based Principal Propagation must be verified as supported in the Joule 2.0 MCP tool authentication layer. If not supported, Sales Order creation would fall back to technical user access — a business-critical compliance failure.
- **Custom CAP API specs not available via SAP API Hub**: OpenAPI specs for the five custom CAP services must be retrieved from the deployed services in NDBS CPG DEV. If the services are down or inaccessible, MCP translation file generation is blocked.
- **SAP Document AI extraction quality**: Extraction accuracy depends on PO document format and quality. Low-quality scans or non-standard PO layouts may require manual correction steps, increasing processing time.

### Assumptions (Validate These)

- All five existing CAP services are deployed and operational in the SAP BTP NDBS CPG DEV subaccount.
- All existing BTP destinations (file-upload-oauth, CAP_PO_EXTRACTION_WRAPPER, MY_PO_UPLOAD_SERVICE, Database-check-dest, SALES_ORDER_CREATION_FOR_PP, S4HANA_CUSTOMIZING_PP) are configured and accessible.
- The SAP AI Core instance in the target subaccount supports LiteLLM and the required LLM model.
- The reference S/4HANA configuration (Order Type OR, Sales Org 1010, Distribution Channel 10, Division 00) is valid and active in tenant MY440965.
- The CPG Search API destination name can be confirmed from the existing Joule Classic deployment.

### Dependencies

- SAP BTP NDBS CPG DEV subaccount access for deployment and testing
- SAP AI Core service instance with LiteLLM support
- Five existing CAP services operational and accessible via their BTP destinations
- OpenAPI specs retrievable from deployed CAP services for MCP translation file generation
- Confirmation of MCP tool integration mechanism for standalone A2A agents in Joule 2.0
- Principal Propagation verification in the Joule 2.0 MCP authentication layer

---

## Open Questions

1. Does the `enable_agent_extension_mcp_server` feature flag apply to standalone `type: agent` assets, or only to `type: agent-extension` assets? If standalone agents have a different tool registration path, the MCP server design must be adapted accordingly.
2. What is the exact destination name for the CPG Search API in the NDBS CPG DEV subaccount?
3. Is OAuth2UserTokenExchange-based Principal Propagation supported in the Joule 2.0 MCP tool call authentication layer for standalone agents?
4. Are the OpenAPI specs for all five custom CAP services retrievable from their deployed Cloud Foundry routes, and what are those routes?
5. Are there any changes to the S/4HANA reference configuration values (Order Type, Sales Org, Distribution Channel, Division) required for the Joule 2.0 deployment versus the Joule Classic deployment?

---

## Appendix

### Glossary

- **A2A**: Agent-to-Agent protocol — the communication standard used by Joule 2.0 to discover and interact with custom agents via `/.well-known/agent.json`
- **CAP**: SAP Cloud Application Programming Model — the Node.js framework used by all five existing backend services
- **customerPoKey**: A composite key generated from the customer ID and PO reference, used by the backend to detect duplicate Sales Orders
- **documentRef**: The internal identifier assigned to an uploaded PO document by the file-upload-srv service; used as the session key for all backend operations
- **MCP**: Model Context Protocol — the standard by which the agent calls tools exposed by backend services
- **Principal Propagation**: The mechanism by which the authenticated business-user identity is passed through the CAP wrapper to SAP S/4HANA, ensuring Sales Orders are created under the user's authorization rather than a technical service user
- **salesOrderLink**: The Fiori Launchpad deep-link URL returned by the CAP backend after successful Sales Order creation; must never be generated by the agent itself

### References

- SAP S/4HANA Sales Order API: `sap.s4:apiResource:API_SALES_ORDER_SRV:v1`
- SAP S/4HANA Communication Scenario: SAP_COM_0109
- RBA Sub-process: BPS-361 — Manage customer orders and contracts (generic)
- Reference landscape: SAP BTP NDBS CPG DEV subaccount, S/4HANA tenant MY440965
- Existing deployment package: `Purchase Order to Sales Order Agent_1.0.15.mtar`
