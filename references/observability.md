# Observability and load testing

Read when: step 4 and when writing the load-test plan.

| Check | Signal | Fix |
| --- | --- | --- |
| No metrics | No Prometheus/OpenTelemetry/App Insights/CloudWatch setup | Request rate, error rate, latency percentiles, saturation (CPU, memory, pool, queue depth) |
| No tracing | No trace IDs propagated | Distributed tracing (OpenTelemetry) |
| Unstructured logs [OBS-LOGS] | Plain-text logs, no request id | Structured logs with correlation ids |
| No alerts | Dashboards only | Alerts on p95 latency, error rate, queue depth, DB connections |
| No load tests [OBS-LOADTEST] | No k6, Locust, JMeter, Gatling, Artillery, NBomber config | Add load test at target RPS and a stress test to find the breaking point |

## Load-test plan (always include in the report)

1. Pick 3-5 endpoints that carry most traffic or the riskiest queries.
2. Ramp to today's peak, then to target_rps from capacity.json; hold 10+ minutes.
3. Record p50/p95/p99 latency, error rate, CPU, memory, DB connections, queue depth.
4. Stress past target until something breaks; note what broke first.
5. Replace the unverified per-instance RPS in params.json with the measured value and re-run capacity.py.
