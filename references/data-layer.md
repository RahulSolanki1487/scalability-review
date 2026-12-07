# Data layer checks

Read when: step 4. The database is usually the first bottleneck.

| Check | Signal | Fix |
| --- | --- | --- |
| N+1 queries [DATA-N1] | Queries inside loops; lazy-loaded relations (EF, Hibernate, Django ORM, Sequelize, TypeORM) with no eager load/join | Eager load or batch; log query counts per request in tests |
| Missing indexes [DATA-INDEX] | Filters, joins, sorts on columns with no index in migrations/schema | Index matching real filters; drop unused indexes |
| Unbounded queries [DATA-UNBOUNDED] | `SELECT *`, no LIMIT/paging, `findAll()`/`.all()` on big tables | Pagination (keyset for big tables), select needed columns |
| Connection handling [DATA-POOL] | New connection per request, no pool config, pool size not tied to instance count | Pool; instances x pool size must stay under DB max connections (use a proxy/pooler if not) |
| One DB for reads and writes | Single connection string, reports on primary | Read replicas, route reads |
| Large growing tables | Event/log/audit/order tables, no retention or partitioning | Partition by date, archive |
| No caching [DATA-NOCACHE] | Repeated identical reads, no Redis/memory cache, no HTTP cache headers | Cache hot reads with TTL + invalidation rules; ETag/Cache-Control |
| Long transactions and hot locks | Transactions spanning network calls; `FOR UPDATE` on hot rows | Short transactions; optimistic concurrency |
| Full-text / analytics in OLTP | LIKE '%x%' searches, heavy aggregates on primary | Search engine, read replica, materialized views |

Use capacity.json: rows projected at the horizon decide which tables matter. Schema changes on large tables get a written plan with rollback, not a diff.
