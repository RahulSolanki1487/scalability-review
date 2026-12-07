# Node / TypeScript (Express, Fastify, NestJS)

Read when: inventory lists a Node backend.

- Single-threaded event loop: look for sync fs/crypto/JSON on large payloads, CPU loops, `await` in loops.
- Run more than one process: check for cluster, PM2, or container replicas. One process uses one core.
- ORMs: TypeORM/Sequelize/Prisma lazy relations and `find` without `take`/`limit`. Prisma `include` vs N+1.
- Pools: `pg.Pool` / `mysql2` pool sizes; default sizes are small, and every instance has its own pool.
- Queues: BullMQ/Bee-Queue with Redis; check job idempotency and retries.
- Sessions: `express-session` MemoryStore is a state problem; use Redis store or JWT.
- Rate limiting: `express-rate-limit` default memory store is per-instance; use a shared store.
- Streams for large files instead of buffering whole files in memory.
- Frontend SSR (Next/Nuxt): cache rendered pages, avoid per-request data fetch waterfalls.
