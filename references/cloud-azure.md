# Azure

Read when: params.cloud = azure.

- App Service: scale out (instance count, autoscale rules on CPU/requests/queue); plan tier limits; ARR affinity (sticky sessions) off for stateless apps.
- AKS / Container Apps: HPA or KEDA (scale on Service Bus queue depth), requests/limits, readiness probes.
- Azure SQL: check tier/DTU or vCore limits, max connections per tier, read scale-out replicas, indexes (Query Performance Insight), elastic pools; hyperscale for very large data.
- Cosmos DB: partition key choice, RU provisioning vs autoscale.
- Azure Managed Redis (replaces Azure Cache for Redis, which is being retired): sessions, hot reads, rate limit counters.
- Service Bus / Storage queues: decoupling; dead-letter queues.
- Front Door Standard or Premium (classic Front Door and classic Azure CDN are retiring): static assets, caching, WAF, rate limits.
- Application Insights + Azure Monitor: metrics, traces, alerts; Azure Load Testing (now part of Azure App Testing; JMeter or Locust scripts) for the load-test plan.
- Team of 1-2 or a small budget: start here and move up only when a measurement says so.
  - Compute: App Service (Linux) or Container Apps with at least 2 instances and an autoscale rule. Avoid AKS: cluster upgrades, node pools and ingress are ongoing work for one person.
  - Database: managed Azure Database for PostgreSQL Flexible Server (or Azure SQL). Scale the SKU up before adding replicas; use its built-in PgBouncer before adding instances that exhaust connections.
  - Cache: HTTP caching headers first (free, browser and CDN). Add Azure Managed Redis only when the DB is still the bottleneck after paging and indexes. It adds a monthly cost and a failure mode.
  - Queue: Service Bus or Storage queues only once deferrable work is confirmed in code.
  - Observability: Application Insights auto-instrumentation (Java agent, no code change) and Azure Load Testing instead of a self-run stack.
  - Infrastructure as code: one small Bicep file for the app, database and monitoring.
  - Avoid until numbers demand it: AKS, Cosmos DB, multi-region, Front Door Premium, microservices.
  - Never quote a price from memory: name the cost driver (SKU, instance count, tier) and tell the user to check current Azure pricing against monthly_budget_usd.
- Cost watch: premium tiers, zone redundancy and Front Door have fixed costs; check against monthly_budget_usd.
