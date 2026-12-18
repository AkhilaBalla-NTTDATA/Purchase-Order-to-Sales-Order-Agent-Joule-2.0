# Purchase Order Conversion Agent — Intent

Purchase Order to Sales Order Conversion Agent in SAP Joule 2.0

## Business challenge

Automate the conversion of customer Purchase Orders (POs) into Sales Orders (SOs) in SAP S/4HANA Cloud Public Edition through a guided, conversational AI agent. The objective is to recreate and migrate the existing Joule Classic PO-to-SO implementation into Joule 2.0 as a standalone Pro-Code Python A2A agent — reusing existing CAP services, SAP BTP destinations, SAP Document AI, SAP HANA Cloud, and the SAP S/4HANA Sales Order API — while preserving the complete end-to-end business workflow, duplicate blocking, Principal Propagation, and explicit user approval before Sales Order creation.

## Business Goals & Success Criteria

| Metric | Baseline | Target | Timeline | Process / Capability | Source |
|--------|----------|--------|----------|----------------------|--------|
| PO-to-SO processing time | — | Reduce via automated extraction, customer/material matching, and guided SO creation | Measure during functional and performance testing | Order to Fulfill — Sales Order Management | user |
| Manual data entry and errors | — | Minimize through SAP Document AI extraction and automated customer/material validation | Validate during testing | Order to Fulfill — Customer Order Intake | user |
| Duplicate Sales Order prevention | Existing Joule Classic blocks duplicates automatically | 100% of detected duplicates blocked; no override permitted; existing SO number and backend link displayed | Required before go-live | Order to Fulfill — Duplicate Validation | user |
| Order processing efficiency | — | Improve capacity by automating repetitive steps while retaining explicit user approval gate | Evaluate during testing | Order to Fulfill — Sales Order Management | user |

## Key Milestones

| Milestone | Condition |
|-----------|-----------|
| M1 — PO Identified | User selects a PO document; documentRef is resolved from the file-upload-srv backend |
| M2 — PO Extracted | SAP Document AI extracts all header and line-item fields; extracted data is saved via the sales-order-creation-wrapper-srv CAP service |
| M3 — Customer Confirmed | Customer is validated via Database Check; customerPoKey is generated and persisted |
| M4 — All Materials Confirmed | Every PO line has a validated material selection saved to the backend |
| M5 — Duplicate Check and Review | Backend duplicate check is executed. If a duplicate SO exists: creation is blocked, the existing SO number and backend salesOrderLink are displayed, and the workflow stops without override. If no duplicate: full SO context is retrieved and presented for user review |
| M6 — User Approval Received | User explicitly confirms the proposed Sales Order details |
| M7 — Sales Order Created | SO is created in SAP S/4HANA via API_SALES_ORDER_SRV through the CAP wrapper; SO number and Fiori navigation link are returned |

## Business Architecture (RBA)

### End-to-End Process

Lead to Cash

### Process Hierarchy

```
Lead to Cash
└── Order to Fulfill (generic)
    └── Manage customer orders and contracts (BPS-361)
        └── Manage customer orders (BA-2803)
        └── Customer and material matching (BA-2808_001)
```

### Summary

AI-driven PO-to-SO automation maps to Lead to Cash → Order to Fulfill, covering customer order intake, customer and material matching, duplicate SO detection, human-in-the-loop approval, and Sales Order creation via API_SALES_ORDER_SRV through the existing CAP wrapper services.

## Fit Gap Analysis

| Requirement (business) | Standard asset(s) found | API ORD ID | MCP Server ORD ID | MCP Server Version | Webhook API ORD ID | Gap? | Notes / assumptions |
|------------------------|------------------------|------------|-------------------|--------------------|--------------------|------|---------------------|
| Sales Order creation in S/4HANA | SAP S/4HANA Cloud Public Edition — Sales Order Management (SC1001) | `sap.s4:apiResource:API_SALES_ORDER_SRV:v1` | — | — | — | No | Primary SO creation API; accessed via existing sales-order-creation-wrapper-srv CAP service |
| Sales Order read/monitor | SAP S/4HANA Cloud Public Edition — Customer Order Monitoring (SC1052) | `sap.s4:apiResource:CE_SALESORDER_0001:v1` | — | — | — | No | Optional; subject to availability verification |
| Customer/Business Partner lookup | SAP S/4HANA Cloud Public Edition | `sap.s4:apiResource:API_BUSINESS_PARTNER:v1` | — | — | — | Maybe | Optional; reuse existing CPG Search API and Database Check CAP service preferred |
| Material/Product master lookup | SAP S/4HANA Cloud Public Edition | `sap.s4:apiResource:API_PRODUCT_SRV:v1` | — | — | — | Maybe | Optional; reuse existing material catalogue and Database Check CAP service preferred |
| Customer-material cross-reference | SAP S/4HANA Cloud Public Edition | `sap.s4:apiResource:API_CUSTOMER_MATERIAL_SRV:v1` | — | — | — | Maybe | Optional; subject to availability verification |
| PO document extraction | No standard SAP product covers AI-based PDF/image PO extraction | — | — | — | — | Yes | Custom: SAP Document AI via document-ai-wrapper CAP service |
| Vector-based customer matching | No standard coverage | — | — | — | — | Yes | Custom: CPG Search API with SAP HANA Cloud vector search via existing CAP service |
| Vector-based material matching and ranking | No standard coverage | — | — | — | — | Yes | Custom: Material Matching Agent + Material Ranking Agent via sales-order-creation-wrapper-srv |
| Duplicate SO detection and blocking | No standard conversational duplicate guard | — | — | — | — | Yes | Custom: backend duplicate check in sales-order-creation-wrapper-srv; 100% block, no override |
| PO upload and document persistence | No standard coverage | — | — | — | — | Yes | Custom: file-upload-srv CAP service with SAP HANA Cloud persistence |
| Conversational orchestration with approval gate | No standard coverage | — | — | — | — | Yes | Custom: Pro-Code Python A2A agent (Main agent + Material Matching + Material Ranking sub-roles) |

> **Unavailable APIs (excluded):** `OP_API_BUSINESS_PARTNER_SRV:v1` and `OP_API_PRODUCT_SRV_0001:v1` are not available in the target landscape and must not be used.

### Key findings

- SAP S/4HANA Cloud Public Edition covers Sales Order Management natively; `API_SALES_ORDER_SRV` is the confirmed creation API, accessed through the existing CAP wrapper to preserve Principal Propagation.
- No MCP servers exist for any of the discovered S/4HANA APIs; all S/4HANA calls are routed through the existing custom CAP services.
- The five custom CAP services (file-upload-srv, document-ai-wrapper, po-upload, sales-order-creation-wrapper-srv, CPG Search API) cover all extraction, validation, persistence, duplicate checking, and SO creation operations — these are the primary integration layer.
- Three agent roles are required: Main Conversion Agent (orchestration), Material Matching Agent (candidate search), and Material Ranking Agent (candidate ranking) — implemented as a single A2A agent with tool-based sub-role delegation.
- The mandatory 100% duplicate block at M5 is a business-critical rule with no standard SAP equivalent; it must be enforced in both the agent instruction and the backend CAP service.
- Principal Propagation via SALES_ORDER_CREATION_FOR_PP → S4HANA_CUSTOMIZING_PP must be preserved; the agent must never replace user-level authorization with technical-user access.

## Recommendations

### Purchase Order Conversion Agent — Standalone Pro-Code Python A2A Agent

#### Executive Summary

Standalone Python A2A agent reusing existing CAP services and S/4HANA APIs

#### Recommended Solution

Build a standalone Pro-Code Python A2A agent using LangGraph and LiteLLM on SAP AI Core. The agent implements the complete 9-step PO-to-SO workflow — PO identification, Document AI extraction, customer matching and validation, material matching and ranking (via sub-role tool delegation), context persistence, duplicate checking, user approval, and Sales Order creation. All backend operations reuse the five existing CAP services deployed in the SAP BTP NDBS CPG DEV subaccount. Sales Order creation uses `API_SALES_ORDER_SRV` through the `sales-order-creation-wrapper-srv` CAP wrapper with Principal Propagation.

#### Problem Statement

Sales teams receive customer Purchase Orders in PDF or image format and must manually re-enter order data into SAP S/4HANA — a process prone to keying errors, duplicate Sales Orders, and high processing time. The existing Joule Classic agent automates this process but cannot be extended or deployed as a Joule 2.0 native agent without being recreated as a standalone A2A agent.

#### Affected User Roles

- Sales Order Processing Clerk
- Customer Service Representative
- Sales Operations Manager

#### Important factors

##### Reuse of existing backend services
All five CAP applications and their BTP destinations are reused directly. No backend rebuild is required. The agent layer is the only net-new development.

##### Principal Propagation preservation
The Sales Order creation flow must execute under the authenticated business-user identity via OAuth2UserTokenExchange and SAML bearer assertion. Technical-user access must not replace user-level authorization.

##### Three-role agent architecture
The Main Conversion Agent orchestrates the full workflow. Material Matching and Material Ranking responsibilities are implemented as dedicated tool-calling sub-roles within the same A2A agent, preserving the logical separation from the Joule Classic design.

##### Duplicate blocking as a hard business rule
The 100% duplicate SO block (M5) must be enforced at both the agent instruction level and the CAP backend level. No user override is permitted under any circumstance.

#### Potential risks

##### MCP feature flag currently disabled
`enable_agent_extension_mcp_server=false` in this environment. MCP tool wiring to the CAP services requires this flag to be enabled before full backend integration can be deployed and tested.

##### Custom CAP API specs not available via SAP API Hub
OpenAPI specs for the five custom CAP services must be retrieved directly from the deployed services in the NDBS CPG DEV subaccount before MCP translation files can be generated.

##### Principal Propagation compatibility in Joule 2.0
OAuth2UserTokenExchange-based Principal Propagation must be verified as supported in the Joule 2.0 MCP tool authentication layer before go-live.

#### Recommended solution category

AI Agent

#### Intent fit

88%
