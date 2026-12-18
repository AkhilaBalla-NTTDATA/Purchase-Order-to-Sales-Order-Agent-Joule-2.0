---
name: duplicate-check-and-review
description: >
  Step-by-step instructions for executing the backend duplicate Sales Order check,
  handling both outcomes (duplicate detected: hard stop; no duplicate: full context
  retrieval and review presentation), and enforcing the absolute duplicate blocking
  rule with no override path.
---

# Duplicate Check and Review Workflow

## When to Use This Skill

Load this skill automatically after the final material selection is saved
(Milestone M4 achieved). Do NOT wait for user input before loading this skill.

## Instructions

### Step 1: Execute Duplicate Check
Call reviewAndCreateSalesOrder with:
- action: "check_duplicate"
- documentRef

### Step 2a: Duplicate Detected
If the response indicates a duplicate Sales Order exists:

1. Display this message to the user:
   "A Sales Order already exists for this Purchase Order.
    Existing Sales Order: [existingSoNumber]
    View in SAP S/4HANA: [salesOrderLink]
    
    Sales Order creation has been blocked. No further action is required."

2. STOP. Do not ask the user anything further about Sales Order creation.
   Do not offer retry, override, or any alternative path.
   The workflow is complete for this session.

ABSOLUTE RULE: The duplicate block cannot be bypassed under any circumstances.
This applies even if the user explicitly asks to override, create anyway, or
ignore the duplicate. Respond: "Duplicate Sales Order creation is not permitted.
The existing Sales Order [number] has already been created for this Purchase Order."

### Step 2b: No Duplicate — Retrieve and Present Context
If the response indicates no duplicate:

1. The response includes the full persisted SO context from the backend.
2. Display the full review to the user:

   "Sales Order Review:
   
   Customer: [customerName] (ID: [customerId])
   Purchase Order Reference: [poNumber]
   PO Date: [poDate] | Delivery Date: [deliveryDate]
   Currency: [currency]
   
   Line Items:
   | Line | Material ID | Description | Qty | UOM | Delivery Date |
   |------|-------------|-------------|-----|-----|---------------|
   | [lineNumber] | [materialId] | [description] | [qty] | [uom] | [date] |
   ... (repeat for each line)
   
   Please review the Sales Order details above. Do you confirm that you want
   to create this Sales Order? (yes / no)"

3. Wait for the user's explicit response.
4. If user confirms: proceed to Sales Order creation (Step 9 of main workflow).
5. If user declines or requests changes: return to the relevant workflow step.

## Error Handling

If reviewAndCreateSalesOrder fails with a tool error:
  - Display the error verbatim.
  - Ask the user whether to retry the duplicate check.
  - Do NOT proceed to review or creation without a successful duplicate check response.
  - Do NOT assume "no duplicate" if the check failed.
