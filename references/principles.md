# Scaling principles

Read when: starting step 4. These are the lens for every finding.

- **Scale up vs out.** Vertical scaling (bigger machine) is simple and fine early, but has a ceiling and a single point of failure. Horizontal scaling (more instances behind a load balancer) needs stateless services but gives growth and fault tolerance.
- **Stateless services.** No session, cache or files held only in one instance's memory or disk. State lives in a database, cache or object storage.
- **Plan for failure.** Redundancy, health checks, timeouts, retries with backoff, graceful degradation.
- **Absorb spikes.** Queues and backpressure for work that can wait. Rate limits at the edge.
- **Idempotent operations.** Retries must be safe (idempotency keys, upserts).
- **Modular design.** Clear module boundaries so a hot part can be scaled or split later. Start with a well-structured monolith scaled out; split only when data shows a hot path needs different scaling.
- **The database is usually the first bottleneck.** Indexes, query shape, pooling, caching and replicas come before sharding.
- **Measure before optimizing.** Metrics, tracing and load tests decide what to fix; code reading finds candidates.
