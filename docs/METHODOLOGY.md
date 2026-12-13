# Interpreting the pilot

The application uses simulated cases, observations, deliveries and follow-ups. The CENU extract is aggregate background information. The separate Pereira service supplies historical geographic evidence. None of these sources alone establishes eligibility, disaster damage or misuse of assistance.

## Coverage and priority

- The application groups distinct economic units by H3 cell and sector. Area names help locate illustrative survey cells. They are separate from administrative boundaries.
- `app.policy.estimate` uses two lists of sizes `n1` and `n2` with overlap `m`. The Chapman estimate is `(n1 + 1)(n2 + 1) / (m + 1) − 1`. Below two matches the estimate is unavailable. The lower bound, centre and upper bound are each floored at the observed registration count. The interval uses a rough 95% normal approximation.
- An inference requires reliable matching, a sufficiently closed population and defensible assumptions on capture independence and probabilities. Displacement, unequal outreach or shared lists can bias results. Treat gaps as prompts for field verification.
- The illustrative priority score is `0.30 × damage + 0.30 × vulnerability + 0.25 × criticality + 0.15 × unmet`. Inputs range from 0 to 100. Scores round half up to one decimal place. Evidence completeness and review signals remain separate.
- The portfolio simulator maximizes the sum of priorities of eligible cases within a budget. A recommendation reserves no funds and gives no estimate of causal economic benefit.

## Integrity and follow-up

Matching uses a scoped token on a synthetic subject. A matching unit, episode and loss can trigger cross-institutional review. A different loss can be complementary. Demo payment references are checked for reuse. An audit chain records transitions. Never interpret a match or sparse evidence as proof of fraud.

The summary counts distinct served units with verified receipts. Follow-up uses the latest observation per unit for each of days 30, 60 and 90. Report the number served, responses and known sales observations alongside rates. Missing responses are unknown. Reopening, reported jobs, sales bands and unmet needs are descriptive. Attributing a change to assistance requires an independent comparison design.

## Geographic evidence

Use a single source vintage and snapshot. Preserve full string identifiers. Verify geographic class and disclosure flags against the source dictionary before aggregating or publishing census results. A barrio, a census block, a population centre and a synthetic survey cell are different units.

For a census block, the API uses `TP27_PERSO` for population and `TP9_2_USO` for mixed-use units. Internet exclusion uses `100 × TP19_INTE2 / (TP19_INTE1 + TP19_INTE2)` among dwellings with known yes/no responses. Missing or negative counts, or a zero denominator, yield a null percentage. Where aggregation is appropriate, sum valid counts before division and review the sample SQL's filters. Household access and CRC mobile signal measure different conditions.

Keep municipal, metropolitan and departmental statistics at their published resolution. Damage, assessment extent and recovery remain separate concepts. Assets outside a satellite assessment extent cannot be assumed undamaged.
