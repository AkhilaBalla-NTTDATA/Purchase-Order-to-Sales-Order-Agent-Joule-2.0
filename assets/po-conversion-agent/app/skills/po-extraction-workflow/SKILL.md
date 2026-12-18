---
name: po-extraction-workflow
description: >
  Step-by-step instructions for extracting Purchase Order data via SAP Document AI,
  validating all mandatory header and line-item fields, requesting clarification for
  missing values, and saving the validated data to the backend before proceeding to
  customer identification.
---

# PO Extraction Workflow

## When to Use This Skill

Load this skill immediately after documentRef is resolved and
initiateSalesOrderProcess has succeeded (Milestone M1 achieved).

## Mandatory Fields Reference

### Header Fields (all required before saving)

| Field | Description |
|-------|-------------|
| poNumber | Purchase Order number |
| customerName | Customer name as stated on PO |
| poDate | Purchase Order date |
| deliveryDate | Requested delivery date |
| currency | Order currency (e.g. USD, EUR) |
| paymentTerms | Payment terms (optional — request if present on PO) |

### Line-Item Fields (required per line)

| Field | Description |
|-------|-------------|
| lineNumber | Original PO line number (used as lineNumber for all subsequent saves) |
| description | Material description from PO |
| customerMaterialNumber | Customer's own material/part number (if present) |
| quantity | Line quantity |
| uom | Unit of measure (e.g. EA, KG, L) |
| unitPrice | Unit price (if present on PO) |
| amount | Line total amount (if present on PO) |
| lineDeliveryDate | Line-specific delivery date (if different from header) |

## Instructions

### Step 1: Extract PO Data
Call the extractPurchaseOrder tool with documentRef.

### Step 2: Validate Mandatory Header Fields
Check each header field in the Mandatory Fields table above.
If any mandatory header field is missing or unclear:
  - List ALL missing header fields in a single message.
  - Ask the user to provide the missing values.
  - Wait for user response before proceeding.
  - Do NOT call savePurchaseOrderData until all header fields are present.

### Step 3: Validate Line Items
For each extracted line item, check that lineNumber, description, quantity,
and uom are present.
If any line is missing these fields:
  - List the specific line number(s) and missing fields.
  - Ask the user to provide the missing values.
  - Do NOT proceed until all lines have the required fields.

### Step 4: Confirm and Save
Once ALL mandatory header and line fields are present:
  - Display a brief summary of extracted PO data for user awareness
    (do not ask for confirmation — proceed automatically).
  - Call savePurchaseOrderData with documentRef and all field values.
  - On success: proceed to customer identification.
  - On tool error: display the error verbatim and allow the user to retry.

## Error Handling

If extractPurchaseOrder fails:
  - Display the error message verbatim.
  - Ask the user whether to retry or cancel the conversion.
  - Do NOT proceed to customer identification without successful extraction and save.

If savePurchaseOrderData fails:
  - Display the error verbatim.
  - Do NOT proceed. Allow retry.
