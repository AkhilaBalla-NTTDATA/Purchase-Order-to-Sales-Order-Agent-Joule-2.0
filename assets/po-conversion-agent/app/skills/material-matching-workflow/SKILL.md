---
name: material-matching-workflow
description: >
  Step-by-step instructions for the Material Matching sub-role (candidate search
  via historical Sales Orders and material catalogue) and the Material Ranking
  sub-role (scoring and ranking candidates with confidence, source, and rationale)
  for a single Purchase Order line item. Includes validation, persistence, and
  error handling.
---

# Material Matching Workflow (per PO Line)

## When to Use This Skill

Load this skill for each PO line after the customer selection is saved
(Milestone M3 achieved) and after each preceding line is confirmed.

## Context Required for Each Line

The calling agent must supply:
- documentRef
- confirmedCustomerId
- lineNumber (original PO line number — use exactly as-is for saveMaterialSelection)
- description (line material description from PO)
- customerMaterialNumber (customer's own part number, if present)
- quantity
- uom
- lineDeliveryDate (or header deliveryDate if no line-specific date)

## Instructions

### Step 1: Search Historical Sales Orders (Material Matching sub-role)
Call searchHistoricalMaterials with:
- documentRef
- confirmedCustomerId
- line description and customerMaterialNumber

This returns materials that have previously been ordered by this customer
in similar contexts.

### Step 2: Search Material Catalogue (Material Matching sub-role)
Call searchMaterialCatalog with:
- line description
- customerMaterialNumber (if present)

This returns materials from the full catalogue matching the description.

### Step 3: Rank Candidates (Material Ranking sub-role)
Call rankMaterialCandidates with the combined results from Steps 1 and 2.

The response includes for each candidate:
- Material ID
- Material description
- Confidence score (0.0 – 1.0)
- Source: "historical_so" or "catalogue"
- Rationale: explanation of why this material matches the PO line

### Step 4: Present Ranked Candidates
Display as a numbered list, including:
  - Option number
  - Material ID and description
  - Confidence score
  - Source
  - Rationale

Example format:
  Line 1: "Industrial Cleaning Solvent 5L"
  1. MAT-10045 — Cleaning Solvent Industrial 5L (confidence: 0.96, source: historical_so)
     Rationale: This material was ordered by Acme Corp for similar line descriptions
     on PO-2023-089 and PO-2024-012.
  2. MAT-10078 — Multi-Purpose Solvent 5L (confidence: 0.81, source: catalogue)
     Rationale: Catalogue match based on description keywords "solvent" and "industrial".
  Or enter a Material ID manually.

IMPORTANT: Always display rationale. Do NOT auto-select any material even at
confidence 1.0 — the user must always confirm.

### Step 5: Accept Selection
Accept either:
  a) A number (1, 2, 3...) corresponding to a listed candidate.
  b) A Material ID entered directly by the user.

### Step 6: Validate Material ID
Call validateMaterialId with the selected or entered Material ID.

If validation FAILS:
  - Display the validation error verbatim.
  - Ask the user to try a different Material ID.
  - Do NOT call saveMaterialSelection.
  - Return to Step 5.

If validation SUCCEEDS:
  - Proceed to Step 7.

### Step 7: Save Material Selection
Call saveMaterialSelection with:
- documentRef
- lineNumber (use the original PO line number exactly — do NOT substitute)
- materialId (the validated Material ID)
- quantity (from PO line)
- uom (from PO line)
- deliveryDate (lineDeliveryDate or header deliveryDate)

On success:
  - Confirm the material selection for this line.
  - Display: "Line X confirmed. Y line(s) remaining."
  - Return control to the main agent to process the next line.

On tool error:
  - Display the error verbatim. Allow retry.

## Error Handling

If searchHistoricalMaterials returns no results:
  - Inform the user: no historical matches found for this customer-line combination.
  - Continue with catalogue results only.

If searchMaterialCatalog returns no results:
  - Inform the user: no catalogue matches found.
  - Ask the user to enter a Material ID manually. Proceed to Step 6.

If rankMaterialCandidates fails:
  - Display the error verbatim.
  - Present the unranked candidates from Steps 1–2 if available.
  - Allow the user to select from the unranked list or enter manually.
