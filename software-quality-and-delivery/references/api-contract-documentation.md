# Migrated skill package: api-contract-documentation

This reference preserves the former `api-contract-documentation` skill after consolidation into `software-quality-and-delivery`. Support files, if any, were copied under `references/api-contract-documentation/...`; relative links in the original text were rewritten on a best-effort basis.

---

---
name: api-contract-documentation
description: Document API / Proto / schema contracts precisely, especially when multiple fields jointly determine a business state. Use for interface comments, field semantics, Feishu docs, and review/fix passes after a user corrects meaning.
---

# API Contract Documentation

## When to use
- Editing or reviewing API / Proto / IDL / schema documentation
- Explaining field semantics in comments or external docs
- Documenting state derived from multiple fields
- User says the previous wording misrepresented field meaning

## Core rule
Document **raw field semantics first**, then document any **derived business state mapping**.

Do **not** collapse one field into a business label if its meaning depends on another field.

## Recommended workflow
1. Identify whether each field is:
   - a raw signal / flag
   - a derived status
   - one input of a multi-field state machine
2. If multiple fields jointly determine state, write a compact truth table or explicit mapping.
3. Preserve the literal meaning of each field in comments.
4. Add an explicit note for invalid / anomalous combinations if the contract implies one field constrains another.
5. Keep all related comments aligned:
   - field comments
   - enum / bitmask comments
   - higher-level endpoint or message summaries
6. Re-read the final text and check that a reader could reconstruct the state mapping without guessing.

## Boolean-pair pattern
For paired booleans like `is_live` and `is_video_live`:
- Describe `is_live` as the **base live/open flag** if it covers multiple submodes
- Describe `is_video_live` as the **submode flag**
- State the normal implication explicitly when relevant, e.g.:
  - `is_video_live=true` normally implies `is_live=true`
- Mark impossible or anomalous combinations explicitly instead of silently redefining them

## Preferred wording pattern
Use this shape when documenting combined state:
- `flag_a=false` => state X
- `flag_a=true && flag_b=false` => state Y
- `flag_a=true && flag_b=true` => state Z
- `flag_b=true && flag_a=false` => anomalous / invalid data

Then keep individual field comments at the raw-signal level, e.g.:
- `is_live`: opened/live flag; true means active in any live mode
- `is_video_live`: loop/rotation flag; true means active in the loop submode

## Pitfalls
- Wrong: documenting `is_live=true` as only “normal live” when it also covers loop/rotation
- Wrong: documenting `is_video_live=true` without noting its dependency on the base live flag
- Wrong: updating only one field comment but leaving bitmask / summary comments inconsistent
- Wrong: replacing field semantics with product terminology only, so engineers cannot infer raw values

## Verification checklist
- Can a reader map every input combination to one business state?
- Are raw field comments still literally true?
- Are invalid combinations called out where needed?
- Do summary text, field comments, and bitmask/enum comments agree?

## References
- `references/api-contract-documentation/references/api-contract-documentation/references/boolean-state-truth-table.md` — pattern for documenting business states derived from multiple flags, including anomaly cases
