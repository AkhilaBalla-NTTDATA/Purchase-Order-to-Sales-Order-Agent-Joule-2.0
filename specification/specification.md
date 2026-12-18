# Specification

> **Guidelines**: Read [guidelines.md](./guidelines.md) before executing ANY tasks below.

This specification implements the **Purchase Order Conversion Agent** — a standalone Pro-Code Python A2A agent that automates the conversion of customer Purchase Orders into Sales Orders in SAP S/4HANA Cloud Public Edition. It reuses all five existing CAP services deployed in the SAP BTP NDBS CPG DEV subaccount and enforces the complete PO-to-SO business workflow from document identification through Sales Order creation.

Check off items as completed.

---

## Pre-Flight Checks (Run Before Any Implementation)

- [ ] Confirm MCP tool integration mechanism for standalone `type: agent` assets — verify whether `enable_agent_extension_mcp_server` applies or whether a different registration path is used (Blocker B1) **PENDING**
- [ ] Confirm CPG Search API BTP destination name from existing Joule Classic deployment (Blocker B3) **PENDING**
- [ ] Verify OAuth2UserTokenExchange / Principal Propagation support in Joule 2.0 MCP layer (Blocker B4) **PENDING**
- [ ] Confirm SAP AI Core LLM model availability in NDBS CPG DEV subaccount (Blocker B5) **PENDING**
- [ ] Retrieve OpenAPI specs from all 5 deployed CAP services (Blocker B2 — see `specification/po-conversion-agent/specification.md` Step A1) **PENDING**
  - `file-upload-srv` → `specification/po-conversion-agent/api-specs/file-upload-srv.json`
  - `document-ai-wrapper` → `specification/po-conversion-agent/api-specs/document-ai-wrapper.json`
  - `po-upload` (Database Check) → `specification/po-conversion-agent/api-specs/po-upload.json`
  - CPG Search API → `specification/po-conversion-agent/api-specs/cpg-search-api.json`
  - `sales-order-creation-wrapper-srv` → `specification/po-conversion-agent/api-specs/so-creation-wrapper.json`

> If any of Blockers B1–B5 cannot be resolved, proceed with the implementation up to the blocked step, document the blocker in code comments, and continue with mock-data testing. Do not halt the entire implementation.

---

## Solution Setup

- [x] Invoke `setup-solution` skill to create `solution.yaml` and `assets/po-conversion-agent/asset.yaml`
  - Solution name: `po-conversion-agent-solution`
  - Asset name: `po-conversion-agent`
  - Asset type: `agent`
  - Provides: `apis` with `kind: a2a`, health probe on `/.well-known/agent.json`
- [x] Validate `solution.yaml` exists and references the `po-conversion-agent` asset
- [x] Validate `assets/po-conversion-agent/asset.yaml` exists, is well-formed, and has `type: agent`

---

## MCP Server Assets (Path A — Custom CAP Services)

> These steps depend on Blockers B1 and B2 being resolved. If blocked, skip to Agent Implementation and return here when unblocked.

- [ ] For each of the 5 custom CAP service API specs retrieved in Pre-Flight Checks, invoke the `mcp-translation-file` skill:
  - `file-upload-srv.json` → generates `specification/po-conversion-agent/mcps/file-upload-srv/translation.json`
  - `document-ai-wrapper.json` → generates `specification/po-conversion-agent/mcps/document-ai-wrapper/translation.json`
  - `po-upload.json` → generates `specification/po-conversion-agent/mcps/po-upload/translation.json`
  - `cpg-search-api.json` → generates `specification/po-conversion-agent/mcps/cpg-search-api/translation.json`
  - `so-creation-wrapper.json` → generates `specification/po-conversion-agent/mcps/so-creation-wrapper/translation.json`
- [ ] Invoke `setup-solution` skill to create/register one MCP server asset per translation file (5 total):
  - `assets/file-upload-mcp-server/`
  - `assets/document-ai-mcp-server/`
  - `assets/database-check-mcp-server/`
  - `assets/cpg-search-mcp-server/`
  - `assets/so-creation-mcp-server/`
- [ ] Verify each MCP server asset has a valid `asset.yaml` with a confirmed ORD ID
- [ ] Copy the ORD IDs from each generated `asset.yaml` into `assets/po-conversion-agent/asset.yaml` `requires` entries (do not invent or infer ORD IDs)

---

## Agent Implementation

- [x] Execute `specification/po-conversion-agent/specification.md` (all items in order)

---

## Mock Data and Preview

- [ ] Invoke `mcp-mock-config` skill to generate `assets/po-conversion-agent/mcp-mock.json`
- [ ] Verify mock covers all 14 tools across 5 MCP servers
- [ ] Verify happy-path mock data: 3 uploaded documents, 2-line PO (Acme Corporation), 3 customer candidates, material matches with confidence/source/rationale, no duplicate, SO `0000000099`, Fiori link
- [ ] Verify alternate scenario mocks are present: duplicate detected, invalid Customer ID, invalid Material ID, S/4HANA error
- [ ] Validate Preview with Mock Data starts and the full 9-step conversational workflow can be exercised end-to-end without live backend connectivity

---

## Cross-Asset Compatibility Check

- [ ] Verify `solution.yaml` references all assets: `po-conversion-agent` + 5 MCP server assets
- [ ] Verify each MCP server `asset.yaml` has the correct BTP destination binding:
  - `file-upload-mcp-server` → `file-upload-oauth`
  - `document-ai-mcp-server` → `CAP_PO_EXTRACTION_WRAPPER`
  - `database-check-mcp-server` → `Database-check-dest` / `MY_PO_UPLOAD_SERVICE`
  - `cpg-search-mcp-server` → (destination name from Blocker B3)
  - `so-creation-mcp-server` → `SALES_ORDER_CREATION_FOR_PP` (OAuth2UserTokenExchange)
- [ ] Verify `so-creation-mcp-server` is documented as requiring Principal Propagation — not a technical-user fallback
- [ ] Verify agent `asset.yaml` `requires` entries match the ORD IDs in each MCP server `provides.apis[]`
- [ ] Verify no asset contains direct HTTP client calls to SAP APIs (forbidden pattern)

---

## Testing

- [x] Run `pytest` from `assets/po-conversion-agent/` (no args) — 206 tests pass, 75% coverage ✅
- [x] Verify `assets/po-conversion-agent/test_report.json` exists
- [x] Verify all 7 milestone log entries (`M1.achieved` through `M7.achieved`) appear in test output
- [x] Verify duplicate block test: when mock returns a duplicate SO, the workflow stops at M5 and M6/M7 are never emitted
- [x] Verify error handling test: when mock returns an S/4HANA error, the error is displayed verbatim and `M7.missed` is logged

---

## Unresolved Blockers Reference

| ID | Blocker | Status |
|----|---------|--------|
| B1 | MCP tool integration mechanism for standalone `type: agent` assets | Pending — confirm with platform team |
| B2 | OpenAPI specs for 5 custom CAP services | Pending — requires CF access to NDBS CPG DEV |
| B3 | CPG Search API BTP destination name | Pending — confirm from Joule Classic config |
| B4 | Principal Propagation / OAuth2UserTokenExchange in Joule 2.0 MCP layer | Pending — confirm with platform team |
| B5 | SAP AI Core LLM model availability in target subaccount | Pending — confirm with AI Core admin |
