# .NET and Java (ASP.NET Core, Spring Boot)

Read when: inventory lists .NET or Java.

.NET
- Blocking async: `.Result`, `.Wait()`, `Task.Run` wrapping sync I/O in handlers cause thread-pool starvation.
- EF Core: lazy loading proxies, missing `Include`, tracking queries on read paths (`AsNoTracking`), `ToList()` before filtering, no pagination.
- `HttpClient` created per request instead of `IHttpClientFactory`; add Polly policies for retry/timeout/breaker.
- `IMemoryCache` is per instance: use Redis (`IDistributedCache`) when scaled out. Session state in memory is a state problem.
- Background work: hosted services inside the web process vs separate worker; Service Bus/Hangfire with idempotent handlers.
- Rate limiting middleware (built in since .NET 7) and output caching.

Java / Spring
- JPA: `FetchType.EAGER` everywhere or lazy loading in loops (N+1), missing `@EntityGraph`/join fetch, `findAll()` without `Pageable`.
- Connection pool: HikariCP `maximumPoolSize` x instances vs DB limit.
- Blocking calls in reactive (WebFlux) pipelines; thread pool sizing for MVC.
- `@Scheduled` jobs running on every instance (duplicate work): use a lock (ShedLock) or a managed scheduler.
- Resilience4j for timeout/retry/circuit breaker/rate limiter.
- `spring.jpa.open-in-view` defaults to true: a DB connection is held for the whole request. Set it to false unless views lazy-load.
- `@Transactional` on a whole service class makes reads read-write; use `readOnly = true` on read methods.
- `ddl-auto: update/create` in main config lets every instance change the schema at boot; use Flyway/Liquibase and `validate`.
- Actuator without `management.*` config exposes only health and exports no metrics; add Micrometer/Application Insights.
- HTTP session in memory: use Spring Session with Redis, or go stateless.
