# Application layer checks

Read when: step 4. Each row: what to look for, why it matters, typical fix. Scanner ids in brackets.

| Check | Signal | Fix |
| --- | --- | --- |
| Server-side state [APP-STATE] | In-memory sessions, module-level dict/Map caches, local file uploads, mutable static fields, sticky-session config | Redis or DB for state, object storage for files, so instances are interchangeable |
| Blocking work in request path [APP-BLOCK] | Sync I/O in async handlers (`readFileSync`, `requests.get` in FastAPI, `.Result`/`.Wait()` in .NET), email/PDF/image work inside the route | Non-blocking I/O; move to queue + worker |
| No background processing [APP-NOQUEUE] | No queue/worker dependency; cron logic inside web process | Add a queue (Service Bus, SQS, RabbitMQ, BullMQ, Celery) with idempotent consumers |
| Unbounded concurrency [APP-LOOPAWAIT] | `await` per item in loops, no timeouts on outbound calls, no pool limits | Batch, concurrency limits, timeouts, pagination |
| CPU-heavy work on main thread | Image, crypto, report code in a Node handler | Worker threads or separate service |
| Non-idempotent writes [APP-IDEMP] | POST handlers that duplicate on retry, no idempotency key | Idempotency keys, upserts |
| Chatty internal calls | Many sequential calls to other services per request | Batch, parallelize, cache |

Judge each against the target load: where does it break (RPS) and does that fall below the target?
