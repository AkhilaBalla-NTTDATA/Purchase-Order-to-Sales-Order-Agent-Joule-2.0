---
name: customer-matching-workflow
description: >
  Step-by-step instructions for searching customer candidates via the CPG Search API
  vector similarity search, presenting ranked candidates, validating the selected or
  manually entered Customer ID against master data, and persisting the confirmed
  customer selection including customerPoKey generation.
---

# Customer Matching Workflow

## When to Use This Skill

Load this skill after savePurchaseOrderData succeeds (Milestone M2 achieved).

## Instructions

### Step 1: Search for Customer Candidates
Call searchCustomers with the extracted customerName from the PO data.
Include documentRef and any other available customer identifiers.

### Step 2: Present Candidates
Display ranked candidates as a numbered list, including:
  - Option number
  - Customer name
  - Customer ID (if visible)
  - Similarity score

Example format:
  1. Acme Corporation (ID: 10001234) — similarity: 0.94
  2. Acme Corp Ltd (ID: 10001235) — similarity: 0.87
  3. ACME International (ID: 10001299) — similarity: 0.72
  Or enter a Customer ID manually.

### Step 3: Accept Selection
Accept either:
  a) A number (1, 2, 3...) corresponding to a listed candidate.
  b) A Customer ID entered directly by the user.

### Step 4: Validate Customer ID
Call validateCustomerId with the selected or entered Customer ID.

If validation FAILS:
  - Display the validation error verbatim.
  - Ask the user to try a different Customer ID.
  - Do NOT call saveCustomerSelection.
  - Return to Step 3.

If validation SUCCEEDS:
  - Proceed to Step 5.

### Step 5: Save Customer Selection
Call saveCustomerSelection with documentRef and the validated Customer ID.
The backend generates and returns customerPoKey.

On success:
  - Confirm the selected customer to the user.
  - Proceed to material matching for the first PO line.

On tool error:
  - Display the error verbatim. Allow retry.

## Error Handling

If searchCustomers returns no results:
  - Inform the user that no matching customers were found.
  - Ask the user to enter a Customer ID manually.
  - Proceed with manual entry directly to validation (Step 4).
