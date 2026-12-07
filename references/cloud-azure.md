# Azure

Read when: params.cloud = azure.

- App Service: scale out (instance count, autoscale rules on CPU/requests/queue); plan tier limits; ARR affinity (sticky sessions) off for stateless apps.
- AKS / Container Apps: HPA or KEDA (scale on Service Bus queue depth), requests/limits, readiness probes.
- Azure SQL: check tier/DTU or vCore limits, max connections per tier, read scale-out replicas, indexes (Query Performance Insight), elastic pools; hyperscale for very large data.
- Cosmos DB: partition key choice, RU provisioning vs autoscale.
- Azure Cache for Redis: sessions, hot reads, rate limit counters.
- Service Bus / Storage queues: decoupling; dead-letter queues.
- Front Door / CDN: static assets, caching, WAF, rate limits.
- Application Insights + Azure Monitor: metrics, traces, alerts; Azure Load Testing for the load-test plan.
- Cost watch: premium tiers, zone redundancy and Front Door have fixed costs; check against monthly_budget_usd.
