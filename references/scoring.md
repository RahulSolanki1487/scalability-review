# Scoring rubric (version 0.1)

Read when: scoring findings in step 5.

## Fields

| Field | Values | How to decide |
| --- | --- | --- |
| impact | 1-5 | 5 = fails or degrades badly below the target load; 3 = noticeable slowdown or cost at target; 1 = small efficiency loss |
| effort | 1-5 | 1 = under a day; 2 = a few days; 3 = 1-2 weeks; 4 = a month; 5 = multi-month or new infrastructure |
| urgency | now, before_3x, before_target | where it breaks: below today's peak = now; below 3x = before_3x; otherwise before_target |
| confidence | high, medium, low | high = confirmed in code and numbers are known; low = depends on unmeasured behaviour |
| fits_constraints | true, false | checked against team_size and budget from params |

## Ranking

Sort by bucket first (fix_now, plan_next, watch), then impact / effort (higher first), then urgency (now first), then confidence. A watch item never outranks a fix_now item, so the top five are the most actionable findings.

## Buckets

1. **fix_now**: high impact and effort <= 2, or urgency = now.
2. **plan_next**: impact >= 4 and effort >= 3, needed before the target. Give an order: some fixes unlock others (pooling before adding instances, a queue before workers).
3. **watch**: confidence = low or impact <= 2. Each needs the metric or test that would settle it.

## Threshold rules of thumb (tune with measurements)

| Flag | Rule |
| --- | --- |
| needs_read_replica | target_rps > 1000 and workload is read_heavy |
| needs_partitioning | any table projected above 50,000,000 rows |
| needs_queue | target_rps > 500 and the repo has deferrable work (email, reports, image or file processing, webhooks) |
| needs_cache | repeated identical reads on hot endpoints and target_rps > 200 |
| needs_autoscaling | traffic_shape = spiky or growth_multiplier >= 3 |
| needs_cdn | frontend assets served by the app, or users spread across regions |

These are heuristics. Label them as such in the report.

`capacity.json` reports each flag as `{status, reason}`: `not_needed` (threshold not met), `candidate` (threshold met, but the code or the constraints must confirm it: a queue needs deferrable work, a cache needs repeated identical reads, a read replica should come after paging and caching and must fit team_size and budget) or `recommended`. Only recommend a candidate in a finding after you confirm it in code.

Headroom is a multiplier on top of growth. Defaults: 50% for spiky traffic, 30% for steady. Ask the user and show the value in the report.

## Guardrails

- Do not recommend microservices, sharding or a distributed database unless the numbers demand it.
- Do not recommend what team size or budget cannot support without naming a cheaper alternative.
