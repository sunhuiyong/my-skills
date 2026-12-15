# Boundary tests for layered threshold logic

Use this when a code path has more than one boundary check at different layers (for example: coarse candidate filtering before an expensive rebuild, then fine-grained item filtering inside the rebuild).

## Pattern

Write separate tests for each boundary:

1. **Candidate-level skip boundary**
   - If the coarse signal is `latest <= effectiveThreshold`, the target should be skipped entirely.
   - Assert the expensive downstream call is **not invoked**.

2. **Strictly-below case**
   - If `latest < effectiveThreshold`, the target should also be skipped.
   - This catches accidental `>` vs `>=` mistakes.

3. **Equality case**
   - If the product rule is 'must be strictly newer than the threshold', add a dedicated equality test.
   - Equality bugs are common and easy to miss when only testing below/above.

4. **Item-level inclusion boundary**
   - If the inner scan keeps `item_time >= threshold`, test that an item exactly on the threshold is still counted.
   - This prevents over-correcting after tightening the outer skip logic.

## Why this matters

A common regression is to fix the outer predicate (`latest <= threshold` should skip) and accidentally change the inner predicate too. The outer and inner boundaries can be intentionally different:

- outer target filter: skip unless `latest > threshold`
- inner item filter: include items with `item_time >= threshold`

That combination is valid when the outer layer decides whether any work is needed, and the inner layer decides which items belong in the final count.

## Minimal verification checklist

- One test for `<`
- One test for `==`
- One test asserting the expensive downstream fetch is not called
- One test proving threshold-equal items are still retained when the inner rule is inclusive
