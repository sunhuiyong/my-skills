# Concise Project Document + Linked Implementation Detail

Use this pattern when a project or technical proposal has become too detailed for decision-makers.

## Target structure

### Main project document
Keep only what a reviewer needs to understand and approve:

1. **Project background** — current system/context followed by the concrete problems that exist now.
2. **Technical direction** — the selected decisions and non-negotiable boundaries, not implementation mechanics.
3. **Rollout plan** — major stages, dependencies between stages, and each stage's high-level progression to full rollout.
4. **Detail link** — a visible document reference near the beginning and again where implementation detail is mentioned.

The background must explicitly name the current problems. Do not make the reader infer them from a system description.

### Implementation detail document
Move material needed by implementers but not by project reviewers:

- alternative comparisons and rationale tables;
- exact data structures, version formats, and compatibility parsing;
- pseudocode and rollout predicates;
- field-level signature/token layouts;
- validation order and downgrade prevention;
- monitoring metrics, test matrices, and rollback mechanics.

Cross-link both documents so navigation works in either direction.

## Editing workflow for an existing rich document

1. Read the whole document once and classify every block as **decision-level** or **implementation-level**.
2. Create the detail document first and write the implementation-level material there.
3. Read the detail document back and capture its stable URL/document ID.
4. Insert a compact replacement body into the main document, preserving its existing title and adding a native document reference to the detail document.
5. Delete only the superseded top-level blocks rather than overwriting the whole document; this avoids unnecessarily replacing the title and unrelated resources.
6. Read back both documents and verify:
   - the main document is short and self-contained;
   - current problems are explicit in the background;
   - major stages and full-rollout paths remain visible;
   - detailed content was not lost;
   - links resolve in both directions.

## Compression test

A paragraph belongs in the main document only if removing it would make the proposal's problem, decision, stage boundary, or approval scope unclear. Everything else belongs in the detail document.

## Pitfalls

- Merely shortening sentences while retaining every table and implementation branch; this does not make a project document concise.
- Moving details out but leaving the background as neutral system description with no explicit problem statement.
- Hiding the detail link only at the end; reviewers and implementers should find it immediately.
- Mixing two independently rolled-out changes into one combined gray-release procedure. Keep stage switches, allowlists, bucket thresholds, metrics, and rollback boundaries independent when the changes have different risk surfaces.
