# Scalability review

## Targets

- Target RPS: **1500.0** (peak 100.0 x 10.0 growth, 50% headroom (default, confirm with the user))
- Requests in flight: 300.0
- Instances needed: 15 (unverified, measure per-instance RPS)
- DB connections: 150 (unverified)
- Rows at horizon: 7000000

- Note: headroom not given: default 50% for spiky traffic (ask the user; it multiplies the target)
- Note: rps_per_instance not given: assumed 100 (unverified, measure with a load test)

Capacity flags (advisory rules of thumb):

- needs_read_replica: candidate. Target above 1,000 RPS on a read-heavy workload. Try paging, indexes and caching first; a replica adds cost and operational work (small team).
- needs_cache: candidate. Target above 200 RPS. Recommend only if hot endpoints repeat identical reads; confirm in code.
- needs_autoscaling: recommended. Spiky traffic or growth of 3x or more.

## Top findings

DATA-01. **GET /v1/items returns the whole table with no paging** (impact 5, effort 2): Change the endpoint to accept page and size (Pageable, enforce a max size of e.g. 100) and return a page plus a total or next-page cursor. Prefer keyset paging (WHERE id > :last ORDER BY id LIMIT :n) over OFFSET at this data size. Update ItemList.js to request one page at a time. This is a breaking API change: keep /v1 behaviour behind a default page size or add /v2.
DATA-05. **open-in-view left at its default (true): a DB connection is held for the whole request** (impact 3, effort 1): Set spring.jpa.open-in-view: false. The code maps entities to DTOs inside the transactional service and has no lazy associations, so nothing should depend on it; run the component tests to confirm.
OBS-01. **No metrics, tracing or load tests; actuator not configured** (impact 3, effort 2): Expose health, metrics and prometheus via management.endpoints, attach Azure Monitor / Application Insights (Java agent, no code change), and add a k6 script for the list and get-by-id routes.
APP-02. **Hot reads have no HTTP or application cache** (impact 3, effort 2): After paging is in place, add Cache-Control/ETag for GET /v1/items/{id} and the first list pages (free, handled by browser, CDN or Front Door). Add Azure Cache for Redis only if measurements show the DB is still the bottleneck; it adds a monthly cost and a failure mode for a one-person team.
INFRA-01. **No deployment definition, autoscaling or health probes for Azure** (impact 4, effort 3): Deploy to Azure Container Apps or App Service (cheapest fit for 1 person and $1000/mo) with at least 2 instances, scale rules on concurrent requests/CPU, and readiness/liveness probes on /actuator/health. Move to a maintained base image (eclipse-temurin 17 or 21) and set -XX:MaxRAMPercentage. Describe it in Bicep so it is repeatable. Use Azure Database for PostgreSQL Flexible Server rather than a container.

## Fix now

### DATA-01: GET /v1/items returns the whole table with no paging

- Layer: data | Impact 5 | Effort 2 | Urgency now | Confidence medium
- Evidence: src/main/java/demo/service/ItemService.java:82-92 (itemRepository.findAll() then maps every row); src/main/java/demo/controller/ItemController.java:79-84 (no Pageable or limit parameter); frontend/src/ItemList.js:14-18 (UI fetches and renders every item on mount)
- Why it matters: The list endpoint is the only collection route and the landing view of the UI. At 1M rows today (7M at 12 months, assuming the item table is the table that grows) each call loads every row into the JVM, serialises it and renders it in the browser. Memory and response time grow linearly with data, so it degrades at today's size, not only at 10x.
- Breaks at: unknown, measure; likely already slow at 1M rows
- Recommendation: Change the endpoint to accept page and size (Pageable, enforce a max size of e.g. 100) and return a page plus a total or next-page cursor. Prefer keyset paging (WHERE id > :last ORDER BY id LIMIT :n) over OFFSET at this data size. Update ItemList.js to request one page at a time. This is a breaking API change: keep /v1 behaviour behind a default page size or add /v2.
- Verify: Seed 1M rows, load test GET /v1/items?size=50 at 100 RPS then 1000 RPS; target p95 under 200 ms and flat heap.

## Plan next

### DATA-05: open-in-view left at its default (true): a DB connection is held for the whole request

- Layer: data | Impact 3 | Effort 1 | Urgency before_3x | Confidence medium
- Evidence: src/main/resources/application.yml:1-24 (spring.jpa.open-in-view is not set; Spring Boot defaults it to true)
- Why it matters: With the default 10-connection pool (DATA-02), each in-flight request keeps its connection until the response is written, including JSON serialisation of the unpaged list (DATA-01). Pool exhaustion arrives at a lower request rate than the query time alone would suggest.
- Breaks at: unknown, measure (Hikari pending connections)
- Recommendation: Set spring.jpa.open-in-view: false. The code maps entities to DTOs inside the transactional service and has no lazy associations, so nothing should depend on it; run the component tests to confirm.
- Verify: Hikari active-connection time drops under load; tests still pass.

### OBS-01: No metrics, tracing or load tests; actuator not configured

- Layer: observability | Impact 3 | Effort 2 | Urgency before_3x | Confidence high
- Evidence: pom.xml:33-36 (actuator is a dependency, but no micrometer registry, no management.* settings in application.yml, no Application Insights or OpenTelemetry)
- Why it matters: Every number in this review (RPS per instance, pool pressure, p95) is unverified. Without metrics and a load test you cannot decide when to scale or tell which fix worked.
- Breaks at: not applicable; blocks verification of all other findings
- Recommendation: Expose health, metrics and prometheus via management.endpoints, attach Azure Monitor / Application Insights (Java agent, no code change), and add a k6 script for the list and get-by-id routes.
- Verify: Dashboard shows request rate, p95, error rate, Hikari pool and JVM heap; a k6 run is in the repo and in CI.

### APP-02: Hot reads have no HTTP or application cache

- Layer: app | Impact 3 | Effort 2 | Urgency before_target | Confidence medium
- Evidence: src/main/java/demo/controller/ItemController.java:68-84 (GET item and GET list return no Cache-Control or ETag; no cache library in pom.xml)
- Why it matters: The workload is read-heavy and the stated target is above the 200 RPS cache threshold in scoring.md (a heuristic). Every read hits PostgreSQL.
- Breaks at: unknown, measure
- Recommendation: After paging is in place, add Cache-Control/ETag for GET /v1/items/{id} and the first list pages (free, handled by browser, CDN or Front Door). Add Azure Cache for Redis only if measurements show the DB is still the bottleneck; it adds a monthly cost and a failure mode for a one-person team.
- Verify: Measure DB queries per second and p95 at target RPS with and without caching headers.

### INFRA-01: No deployment definition, autoscaling or health probes for Azure

- Layer: infra | Impact 4 | Effort 3 | Urgency before_3x | Confidence medium
- Evidence: Dockerfile:1-4 (image only; FROM openjdk is a deprecated image (Docker Hub stopped updating it in 2022) and the tag is pinned to 17.0.2; no JVM memory flags set (JAVA_OPTS empty)); docker-compose.yml:1-12 (local Postgres only; data volume commented out)
- Why it matters: The target is spiky traffic at about 1,500 RPS (100 x 10 growth x 1.5 default headroom, unverified). With nothing defining instance count, scale rules or probes, the app runs as one instance by default: no redundancy and no scale-out when a spike arrives.
- Breaks at: unknown, measure; single instance is a single point of failure now
- Recommendation: Deploy to Azure Container Apps or App Service (cheapest fit for 1 person and $1000/mo) with at least 2 instances, scale rules on concurrent requests/CPU, and readiness/liveness probes on /actuator/health. Move to a maintained base image (eclipse-temurin 17 or 21) and set -XX:MaxRAMPercentage. Describe it in Bicep so it is repeatable. Use Azure Database for PostgreSQL Flexible Server rather than a container.
- Verify: Run two instances, kill one during a load test, confirm no errors beyond in-flight requests; trigger a spike and measure scale-out time.

## Watch and measure

### DATA-02: Connection pool left at defaults and not sized against the database

- Layer: data | Impact 3 | Effort 1 | Urgency before_3x | Confidence low
- Evidence: src/main/resources/application.yml:4-8 (datasource has no spring.datasource.hikari.* settings (Hikari default maximum-pool-size is 10))
- Why it matters: Tomcat accepts up to 200 request threads per instance but only 10 can hold a DB connection, so under load requests queue on the pool. When scaling out, instances x pool size must stay under the Azure Database for PostgreSQL connection limit of your chosen SKU. The capacity script estimates 150 connections at 15 instances, but that instance count rests on an unmeasured 100 RPS per instance.
- Breaks at: unknown, measure (pool wait time and DB connection count)
- Recommendation: Set maximum-pool-size and connection-timeout explicitly in config, size it from measured query time (not larger than needed), check your PostgreSQL SKU connection limit, and use PgBouncer (built into Azure Flexible Server) if many instances are needed.
- Verify: Expose hikaricp.connections.pending and active metrics; under load test confirm pending stays near 0 and total connections stay below 80% of the SKU limit.

### OBS-02: Per-request INFO logging with string concatenation, stack traces dropped

- Layer: observability | Impact 2 | Effort 1 | Urgency before_target | Confidence medium
- Evidence: src/main/java/demo/controller/ItemController.java:38,70,81 (log.info on every request, some concatenate strings); src/main/java/demo/controller/ItemController.java:43-47 (log.error(e.getMessage()) loses the stack trace); src/main/resources/logback.xml:29-31 (root level DEBUG, console only, plain text)
- Why it matters: At 1,000-2,000 RPS this writes thousands of lines per second to the console, costing CPU and log-ingestion money, while real errors lack the stack trace needed to diagnose them. Also logs user-supplied names.
- Breaks at: unknown, measure
- Recommendation: Log request lines at DEBUG or rely on access metrics; use log.error("msg", e) for exceptions; set root to INFO; use JSON logging (Spring Boot 3.4+ structured logging or logstash encoder) for Azure Monitor.
- Verify: Log volume per 1,000 requests drops; an induced 500 shows a stack trace in the logs.

### INFRA-02: Framework and base image past community support

- Layer: infra | Impact 2 | Effort 2 | Urgency before_target | Confidence medium
- Evidence: pom.xml:5-9 (spring-boot-starter-parent 3.3.1); Dockerfile:1 (openjdk:17.0.2-jdk-slim, a deprecated image)
- Why it matters: Spring's blog marks Spring Boot 3.3.13 as the end of open-source support for 3.3.x (June 2025), so security fixes need a newer line. Java 17 itself is still supported by Temurin through at least October 2027, but the pinned image tag gets no patches. Not a capacity limit; it matters for running at 10x safely.
- Breaks at: not applicable
- Recommendation: Move to a supported Spring Boot line (check spring.io for the current OSS dates; sources disagreed on the 4.0 date) and switch the image to eclipse-temurin:17-jre (or a newer LTS) with a patch-level pin.
- Verify: Dependency and image scan shows no unpatched critical issues; build and component tests pass.

### DATA-03: Random UUID primary key and class-wide @Transactional on read paths

- Layer: data | Impact 2 | Effort 2 | Urgency before_target | Confidence low
- Evidence: src/main/java/demo/domain/Item.java:21-23 (UUID v4 generated by Hibernate (uuid2)); src/main/java/demo/service/ItemService.java:21 (@Transactional on the class, so reads open read-write transactions)
- Why it matters: Random UUID keys scatter inserts across the primary-key index; at +500k rows per month this raises index size and write cost slowly. Read-write transactions on reads prevent routing reads to a replica later.
- Breaks at: unknown, measure
- Recommendation: Mark read methods @Transactional(readOnly = true). Only consider time-ordered ids (UUIDv7) if insert latency grows; do not change the key now.
- Verify: Watch index size and insert p95 as the table passes 5M rows.

## Load-test plan

1. Pick the 3-5 busiest or riskiest endpoints.
2. Ramp to today's peak, then to the target RPS; hold 10+ minutes.
3. Record p50/p95/p99, error rate, CPU, memory, DB connections, queue depth.
4. Stress past target to find what breaks first.
5. Put the measured per-instance RPS in params.json and re-run capacity.py.

## Coverage and caveats

**Read in full:** pom.xml, Dockerfile, docker-compose.yml, README.md (build/run sections), src/main (all 13 Java files, application.yml, logback.xml, Flyway migration V1.0.0), frontend/src/ItemList.js, ItemEdit.js, package.json.

**Skipped:** src/test (scanned by script only: its hits are test code, ignored), frontend/package-lock.json, other frontend components (App, Home, AppNavbar: no data calls), images, git history.

**Inputs:** peak 100 RPS (about 1,000 concurrent users), 10x over 12 months, 1M rows +500k/month, Azure PaaS, team of 1, $1,000/month. Traffic shape (spiky) and workload (read_heavy) are SKILL.md defaults, not user answers. rps_per_instance was not given, so instance and connection counts are unverified.

**Assumption:** the 1M row figure applies to the item table, the only table.

**Not assessed:** authentication and authorization (none exist; a security concern, not scored here), cost of Azure SKUs (no prices checked).


**Re-run with the improved skill (0.1.5):** scan now skips 10 test files and finds the logging (12), `@Transactional` (1), root-DEBUG logback and deprecated-image hits itself; inventory flags the missing pool, open-in-view and management settings.

**Changes to inputs:** headroom was not given, so the 50% default for spiky traffic is used (target 1,500 RPS); please confirm or give a value. has_deferrable_work = false after reading the code (CRUD only), so no queue is recommended. data_rows_table = item (assumed, the only table). Capacity flags: autoscaling recommended; read replica and cache are candidates only (paging and HTTP caching come first).

**Lifecycle checked by web search:** Spring Boot 3.3 OSS support ended June 2025 (Spring blog for 3.3.13); Java 17 is supported by Temurin through at least October 2027 (Adoptium); the Docker Hub openjdk image is deprecated. Dates for newer Spring Boot lines were inconsistent between sources and were not relied on.


Thresholds and capacity figures are rules of thumb, not measurements.
