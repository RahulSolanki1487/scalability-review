# Self-hosted / cloud-agnostic

Read when: params.cloud = selfhosted.

- Reverse proxy / load balancer: nginx, HAProxy, Traefik; health checks, keep-alive, gzip/brotli, static caching.
- Containers: Docker with limits; Kubernetes (HPA, probes) if the team can run it, otherwise multiple VMs/compose behind a load balancer.
- Database: PostgreSQL/MySQL tuning (max_connections, shared buffers), PgBouncer, streaming replicas, backups and failover (Patroni, managed alternatives).
- Cache/queue: Redis (persistence, memory limits), RabbitMQ/Kafka with clustering only when needed.
- Observability: Prometheus + Grafana + Loki/ELK, OpenTelemetry collector.
- Load testing: k6 or Locust from a separate machine.
- Operations cost: count team time as a cost; prefer fewer moving parts when team_size is small.
