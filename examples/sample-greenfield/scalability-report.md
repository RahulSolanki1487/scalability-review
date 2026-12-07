# Scalability review

## Targets

- Target RPS: **600.0** (peak 20.0 x 20.0 growth, 50% headroom (default, confirm with the user))
- Requests in flight: 120.0
- Instances needed: 6 (unverified, measure per-instance RPS)
- DB connections: 60 (unverified)
- Rows at horizon: 1200000

- Note: headroom not given: default 50% for spiky traffic (ask the user; it multiplies the target)
- Note: rps_per_instance not given: assumed 100 (unverified, measure with a load test)

Capacity flags (advisory rules of thumb):

- needs_queue: recommended. Target above 500 RPS and deferrable work (email, reports, file processing, webhooks) is confirmed.
- needs_cache: candidate. Target above 200 RPS. Recommend only if hot endpoints repeat identical reads; confirm in code.
- needs_autoscaling: recommended. Spiky traffic or growth of 3x or more.

## Top findings

DATA-01. **Order list returns every row** (impact 4, effort 1): Add keyset paging (WHERE id > :last ORDER BY id LIMIT :n, maximum 100) and an index on the filter columns.
DATA-02. **Database connections are not pooled or capped** (impact 4, effort 1): Use one pg Pool per instance with an explicit max, and keep instances x max below the limit of the database tier you choose.
APP-01. **Sessions and uploads stored on the local machine** (impact 5, effort 2): Store sessions in the database or a signed cookie (no Redis needed at launch) and put uploads in object storage (Blob Storage, S3 or a bucket on your CDN origin).
INFRA-01. **No health endpoint, so the platform cannot tell when an instance is ready** (impact 3, effort 1): Add /health (process up) and /ready (database reachable) and configure them as the platform probes.
OBS-01. **No metrics, alerts or load test** (impact 3, effort 2): Enable the chosen provider's application monitoring, alert on error rate and p95, and add a k6 script for the top three routes. Put the measured RPS per instance in params.json.

## Fix now

### DATA-01: Order list returns every row

- Layer: data | Impact 4 | Effort 1 | Urgency before_3x | Confidence high
- Evidence: src/routes/orders.ts:30-41 (SELECT * FROM orders with no LIMIT)
- Why it matters: Rows grow by 100,000 a month, so the list gets slower every week and each call loads the whole table into memory.
- Breaks at: unknown, measure; slow within the first months
- Recommendation: Add keyset paging (WHERE id > :last ORDER BY id LIMIT :n, maximum 100) and an index on the filter columns.
- Verify: Seed 1M rows and load test GET /orders at the Growth stage RPS; p95 stays under 200 ms.

### DATA-02: Database connections are not pooled or capped

- Layer: data | Impact 4 | Effort 1 | Urgency before_3x | Confidence medium
- Evidence: src/db.ts:3-9 (a new pg Client per request)
- Why it matters: At the Target stage the plan runs 6 instances; one connection per request would exhaust a small managed database tier.
- Breaks at: unknown, measure against the chosen database tier's connection limit
- Recommendation: Use one pg Pool per instance with an explicit max, and keep instances x max below the limit of the database tier you choose.
- Verify: Load test and watch active connections stay under the tier limit.

### APP-01: Sessions and uploads stored on the local machine

- Layer: app | Impact 5 | Effort 2 | Urgency now | Confidence high
- Evidence: src/server.ts:14-22 (express-session with the default in-memory store); src/routes/uploads.ts:8-20 (multer writes files to ./uploads)
- Why it matters: The plan needs at least 2 instances from launch. With in-memory sessions users are logged out when a request lands on the other instance, and uploaded files exist on only one of them.
- Breaks at: as soon as a second instance runs
- Recommendation: Store sessions in the database or a signed cookie (no Redis needed at launch) and put uploads in object storage (Blob Storage, S3 or a bucket on your CDN origin).
- Verify: Run two instances behind the platform load balancer; log in, upload a file, and confirm both survive requests hitting either instance.

## Plan next

### INFRA-01: No health endpoint, so the platform cannot tell when an instance is ready

- Layer: infra | Impact 3 | Effort 1 | Urgency before_3x | Confidence high
- Evidence: src/server.ts:40-55 (routes defined, no /health or readiness route)
- Why it matters: Rolling deploys and autoscaling on every platform in the plan depend on health probes; without one a restart can send traffic to an instance that is still starting.
- Recommendation: Add /health (process up) and /ready (database reachable) and configure them as the platform probes.
- Verify: Restart an instance during a load test and see no failed requests.

### OBS-01: No metrics, alerts or load test

- Layer: observability | Impact 3 | Effort 2 | Urgency before_3x | Confidence high
- Evidence: package.json:1-40 (no OpenTelemetry, metrics library or k6 script)
- Why it matters: Every instance and connection figure in the hosting plan is unverified until RPS per instance is measured.
- Recommendation: Enable the chosen provider's application monitoring, alert on error rate and p95, and add a k6 script for the top three routes. Put the measured RPS per instance in params.json.
- Verify: A load test report exists and capacity.json shows verified figures.

## Watch and measure

None.

## Hosting plan (new app, no hosting yet)

Operations capacity: **low** (given). Vendor preference: none. Region: Western Europe. Compliance: GDPR.

### Stages

| Stage | Growth | Target RPS | Instances | DB connections | Move up when |
| --- | --- | --- | --- | --- | --- |
| Launch | x1 | 30.0 | 2 (unverified) | 20 (unverified) | Load test on the current setup shows p95 above your goal (0.2s) or errors rising at 30.0 RPS. |
| Growth | x3 | 90.0 | 2 (unverified) | 20 (unverified) | Load test on the current setup shows p95 above your goal (0.2s) or errors rising at 90.0 RPS. |
| Target | x20 | 600.0 | 6 (unverified) | 60 (unverified) | This is the planned end state; keep re-measuring as traffic grows. |

### Components by stage

**Launch:** compute include; database include; observability include; cache not yet; queue not yet; cdn consider; database replica not yet

**Growth:** compute include; database include; observability include; cache not yet; queue not yet; cdn include; database replica not yet

**Target:** compute include; database include; observability include; cache consider; queue include; cdn include; database replica not yet

### Options by provider (no prices; check cost drivers against current pricing)

| Component | Azure | AWS | Self-hosted |
| --- | --- | --- | --- |
| App hosting | Azure App Service (Linux) (ops low) | AWS Elastic Beanstalk (ops low) | Single VPS with Docker Compose (ops low) |
| Database | Azure Database for PostgreSQL Flexible Server (ops low) | Amazon RDS (ops low) | nothing fits your operations capacity; closest: PostgreSQL or MySQL you run yourself on a VM (ops high) |
| Shared cache | Azure Managed Redis (ops low) | Amazon ElastiCache (Valkey or Redis OSS) (ops low) | nothing fits your operations capacity; closest: Redis or Valkey on a separate VM or container (ops medium) |
| Queue or job broker | Azure Service Bus (ops low) | Amazon SQS (ops low) | nothing fits your operations capacity; closest: RabbitMQ or a Redis-based job queue (ops medium) |
| CDN or edge for static assets | Azure Front Door Standard or Premium (CDN and WAF) (ops low) | Amazon CloudFront with S3 for static files (ops low) | Third-party CDN in front of your servers (ops low) |
| Monitoring and load testing | Application Insights with Azure Monitor, load tests with Azure Load Testing (now part of Azure App Testing) (ops low) | Amazon CloudWatch with OpenTelemetry (AWS Distro for OpenTelemetry) or CloudWatch Application Signals, load tests with k6 (ops low) | nothing fits your operations capacity; closest: Prometheus, Grafana and Loki (or an OpenTelemetry collector), load tests with k6 (ops medium) |

- App hosting, Azure: Deploy code or a container; scale out by instance count with autoscale rules; deployment slots for safe releases. Cost drivers: plan SKU, instance count. Also: Azure Container Apps. Avoid at your capacity: Azure Kubernetes Service (AKS) (needs high operations capacity; yours is low).
- App hosting, AWS: Upload the app; it provisions instances, load balancer and autoscaling, which you can still inspect. Cost drivers: instance type, instance count, load balancer. Also: Amazon ECS Express Mode (container image as a web service). Avoid at your capacity: Amazon ECS on AWS Fargate (needs medium operations capacity; yours is low); Amazon EKS (needs high operations capacity; yours is low).
- App hosting, Self-hosted / VPS: Cheapest start but one machine is a single point of failure; acceptable only before availability matters. Cost drivers: VPS size. Avoid at your capacity: Two or more VMs behind a load balancer or reverse proxy (Docker Compose per VM) (needs medium operations capacity; yours is low); Kubernetes you run yourself (for example k3s) (needs high operations capacity; yours is low).
- Database, Azure: Managed backups and patching; built-in connection pooling option; scale the tier up before adding replicas. Cost drivers: compute tier, storage, high availability, backup retention. Avoid at your capacity: Azure Database for MySQL Flexible Server (does not support postgres); Azure SQL Database (does not support postgres); Azure Cosmos DB (does not support postgres).
- Database, AWS: Managed backups and patching; RDS Proxy can pool connections; read replicas when measured. Cost drivers: instance class, storage, Multi-AZ, backup retention. Avoid at your capacity: Amazon Aurora (needs medium operations capacity; yours is low); Amazon DynamoDB (does not support postgres).
- Database, Self-hosted / VPS: You own patching, backups, restore tests and failover. For a team of one this is usually the largest hidden cost; a managed database from any provider is safer even if the rest is self-hosted. Cost drivers: VM size and disk, backup storage, your time. Avoid at your capacity: PostgreSQL or MySQL you run yourself on a VM (needs high operations capacity; yours is low).
- Shared cache, Azure: Microsoft's replacement for Azure Cache for Redis, which is being retired; do not start new work on the old service. Add only after HTTP caching and paging, when the database is still the bottleneck. Cost drivers: tier and memory, replication.
- Shared cache, AWS: Valkey is priced lower than Redis OSS on ElastiCache according to AWS; check the pricing page. Add only when measurements show repeated reads hitting the database. Cost drivers: node type, node count, replication, engine choice.
- Shared cache, Self-hosted / VPS: Set memory limits and persistence deliberately. Cost drivers: memory, your time. Avoid at your capacity: Redis or Valkey on a separate VM or container (needs medium operations capacity; yours is low).
- Queue or job broker, Azure: Dead-letter queues built in; scale workers on queue length. Cost drivers: tier, operations. Also: Azure Queue Storage.
- Queue or job broker, AWS: Use a dead-letter queue; scale workers on queue depth. Cost drivers: requests.
- Queue or job broker, Self-hosted / VPS: Back up or accept loss of in-flight jobs; monitor queue depth. Cost drivers: VM size, your time. Avoid at your capacity: RabbitMQ or a Redis-based job queue (needs medium operations capacity; yours is low).
- CDN or edge for static assets, Azure: Use the Standard or Premium tiers: the classic Front Door and classic Azure CDN tiers are retiring and no longer accept new profiles. Has fixed monthly costs; check them against the budget. Cost drivers: base fee, data transfer, requests.
- CDN or edge for static assets, AWS: Also caches cacheable API responses. Cost drivers: data transfer, requests.
- CDN or edge for static assets, Self-hosted / VPS: Works with any host. Cost drivers: plan, data transfer. Avoid at your capacity: Reverse-proxy caching (nginx, Caddy, Varnish) (needs medium operations capacity; yours is low).
- Monitoring and load testing, Azure: Auto-instrumentation for many runtimes; set a daily data cap. Load tests use JMeter or Locust scripts, not k6. Cost drivers: data ingested, retention, test minutes.
- Monitoring and load testing, AWS: The X-Ray SDKs and daemon are in maintenance mode and end support in February 2027; instrument with OpenTelemetry instead. Set alarms on error rate and p95; run k6 from a separate machine. Cost drivers: metrics and logs ingested, retention.
- Monitoring and load testing, Self-hosted / VPS: Monitor from a different machine than the one being monitored. Cost drivers: VM size, storage, your time. Avoid at your capacity: Prometheus, Grafana and Loki (or an OpenTelemetry collector), load tests with k6 (needs medium operations capacity; yours is low).

### Providers at a glance

- **Azure**: Strong fit for .NET, Microsoft identity and enterprise customers; managed PaaS keeps operations low. Watch: Several services have been renamed or replaced over time (check current names); premium tiers and Front Door carry fixed monthly costs.
- **AWS**: Broadest range of services and regions; mature managed databases, queues and CDN. Watch: More choices and a steeper learning curve for one person; data transfer, NAT gateways and cross-zone traffic often surprise the bill.
- **Self-hosted / VPS**: Lowest cash cost at small scale and no vendor lock-in. Watch: You own patching, backups, failover and security. Count the team's time as a cost; a single machine is a single point of failure.

### Left out on purpose (retired, retiring or closed to new customers)

- AWS App Runner: Closed to new customers from 2026-04-30 (AWS availability notice); AWS suggests ECS Express Mode. (checked 2026-12-07)
- Azure Cache for Redis: Being retired: Enterprise tiers on 2027-03-31, Basic, Standard and Premium on 2028-09-30; Azure Managed Redis replaces it. (checked 2026-12-07)
- Azure Front Door (classic) and Azure CDN Standard from Microsoft (classic): Retiring on 2027-03-31 and 2027-09-30; new profiles are no longer created. Use Front Door Standard or Premium. (checked 2026-12-07)
- Azure Database for PostgreSQL Single Server: Retired on 2025-03-28; use Flexible Server. (checked 2026-12-07)
- AWS X-Ray SDKs and daemon: In maintenance mode since 2026-02-25 and end of support 2027-02-25; use OpenTelemetry. (checked 2026-12-07)

### First-deploy checklist

- [ ] Health and readiness endpoints exist and the platform probes them.
- [ ] At least two app instances, and no local state (sessions, uploads, in-memory cache) that breaks when an instance restarts.
- [ ] Connection pool size is set explicitly so instances x pool stays under the database connection limit.
- [ ] Configuration and secrets come from environment settings or a vault, never from the repository.
- [ ] Database backups are on and one restore has been tested.
- [ ] Logs are structured and sent to one place; alerts exist for error rate and p95 latency.
- [ ] The top endpoints were load tested at the target RPS before the launch spike.
- [ ] A rollback path exists (previous image or version kept and a documented way to redeploy it).
- [ ] A budget alert is set on the account.

### Notes

- Rules of thumb, not measurements. Confirm with a load test before committing to a tier.
- No prices are given. Check each option's cost drivers against current provider pricing and monthly_budget_usd.
- Confirm every service named here is currently offered and not in maintenance or retirement on the provider's site; names and products change.
- Budget $300 per month: compare it with the cost drivers of the chosen options at each stage.
- Self-hosted / VPS: the lowest-operations compute option is a single machine, so the 2-instance minimum is not met; raise ops capacity or choose a managed platform for anything availability matters for.

## Load-test plan

1. Pick the 3-5 busiest or riskiest endpoints.
2. Ramp to today's peak, then to the target RPS; hold 10+ minutes.
3. Record p50/p95/p99, error rate, CPU, memory, DB connections, queue depth.
4. Stress past target to find what breaks first.
5. Put the measured per-instance RPS in params.json and re-run capacity.py.

## Coverage and caveats

**Illustrative sample.** This is a hypothetical new app (an orders API with a small web frontend); the file paths and line numbers are made up to show the format. Nothing is deployed yet, so this is greenfield mode.

**Inputs:** 20 RPS expected at launch (about 200 concurrent users), 20x growth over 12 months, no data yet and about 100,000 new rows a month, a team of one, a $300 monthly budget, GDPR, users in Western Europe. Traffic shape (spiky), workload (read heavy) and headroom (50%) are the skill's defaults and should be confirmed with the user. Operations capacity was given as low. Postgres is the database engine. Instance counts and DB connections are unverified because RPS per instance was never measured.

**Not assessed:** pricing (the plan lists cost drivers only; check current provider pricing against the budget), and whether each named service is currently offered; the reviewer must confirm that before presenting a plan.


Thresholds and capacity figures are rules of thumb, not measurements.
