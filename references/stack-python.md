# Python (Django, FastAPI, Flask)

Read when: inventory lists a Python backend.

- Workers: gunicorn/uvicorn worker count and type; sync workers block on slow I/O.
- FastAPI async routes: sync libraries (`requests`, sync DB drivers, `time.sleep`) block the loop. Use `httpx`/async drivers or plain `def` routes.
- Django ORM: missing `select_related`/`prefetch_related` (N+1), `.all()` without slicing, `count()` on large tables, missing `db_index`.
- Connections: Django `CONN_MAX_AGE` or a pooler (pgbouncer); SQLAlchemy `pool_size`/`max_overflow` per process times worker count.
- Background work: Celery/RQ/Dramatiq; check for work in views that should be a task (email, reports, exports).
- GIL: CPU-bound code needs processes or workers, not threads.
- Caching: Django cache framework configured with Redis/Memcached, not LocMemCache, in multi-instance deployments.
- Static/media served by the app instead of a CDN/object storage.
