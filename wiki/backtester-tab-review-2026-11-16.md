---
source: schwab_skill/.tab_agent_reviews (tab-agent review request)
created: 2026-11-16
updated: 2026-11-16
tags: [backtester, tab-agent-review, verdict]
---
# Tab-agent review: system-21fcfa1ea666 (2026-11-16)

**Hypothesis:** the shadow confidence_wording prompt beats live df4f3a8b0f35 on the Sortino of the 20-day scale-out book.

**Setup:** review request in .tab_agent_reviews. Quant had already written a reject verdict, so I added backtester-notes.md. I cross-checked .tab_agent_attributions.jsonl.

**Result:**
- The shadow scores are identical to live: n=359, Sortino -0.197, avg -1.59%.
- The shadow made 0 long decisions.
- The attributions file has 0 rows for either version and 0 rows for the system tab.
- The scorer gives -1.59% to an all-cash book, which should score 0%. That points to a scorer bug.
- The diff is a reword. The thresholds are unchanged, and the change drops the "don't invent a probability" guardrail.

**Verdict:** reject, insufficient evidence. This is the second tab-agent request in a row with no real shadow sample. Compare [[backtester-tab-review-2026-11-09]]. See [[index]].