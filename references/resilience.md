# Resilience checks

Read when: step 4.

| Check | Signal | Fix |
| --- | --- | --- |
| No rate limiting [RES-RATELIMIT] | No throttling middleware; public endpoints unprotected | Per-client limits at gateway and app |
| No timeouts / retries / breaker [RES-TIMEOUT] | Outbound HTTP with no timeout, retry or circuit breaker library | Timeouts, retries with backoff and jitter, circuit breakers |
| No graceful degradation | Hard failure when a dependency is down | Fallbacks, cached responses, feature flags, load shedding |
| Retry storms | Retries without backoff or limits | Backoff + jitter + retry budget |
| No health endpoints | No liveness/readiness checks | Add and wire to the load balancer |
| Unbounded queues | No max length, no dead-letter queue, no poison-message handling | Limits, DLQ, alerts on depth |
