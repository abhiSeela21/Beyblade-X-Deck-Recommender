# Recommendation audit — December 16, 2026

Audited the same seventeen-event training cohort and five previously evaluated fresh reports. Detailed inventory-derived findings and a reproducible read-only audit script remain private under ignored `data/local/MISSED-COMBO-AUDIT.md`, `missed-combo-audit.json`, and `audit_misses.py`.

All positive-quantity inventory rows resolved to catalog parts. One integrated configuration is deliberately excluded by the conventional profile. Most distinct conventional holdout combos were unavailable with this inventory. Among buildable holdout combos, all but one had exact training evidence, so missing evidence alone does not explain the selectable misses. Several combos compete for identical parts and cannot coexist in a valid lineup.

Part-level evidence favored a previously unreported exact combination because its individual parts had stronger marginal event counts. That combination did not recur in the fresh reports, while the current ranker's displaced combination did. The current ranker also missed a previously reported substitution that had fewer training supports. This is a generalization issue rather than a demonstrated search error.

A hindsight calculation with the same inventory improved matched-combo count from two to three and combo-event support from five to six. Restricting hindsight to previously reported combinations achieved the same ceiling. All triples of buildable holdout combos were checked with the shared lineup validator. This is diagnostic headroom using known outcomes, not a forecast result.

The current top three alternatives share the same two-combo core and collectively add no fresh matched combination beyond the first lineup. The next proposed experiment is to test more varied alternatives while retaining exact training evidence. Fix overlap constraints before testing on another untouched cohort, and measure additional held-out coverage together with per-lineup quality. Evaluate multiple inventories before making general claims.

Also add inventory-conditioned coverage diagnostics to evaluation output so unavailable parts, unsupported configurations, and scoring misses are reported separately. The current five-event cohort has been inspected and is now suitable for development analysis only. No new scorer was implemented or promoted by this audit.
