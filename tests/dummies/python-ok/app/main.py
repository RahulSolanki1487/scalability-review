"""Dummy FastAPI service built to scale."""
import logging

import httpx
import redis
from fastapi import FastAPI
from psycopg_pool import ConnectionPool

log = logging.getLogger("orders")
app = FastAPI()
pool = ConnectionPool("dbname=shop user=app", min_size=2, max_size=10)
cache = redis.Redis()


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/orders")
async def list_orders(limit: int = 50, after: int = 0):
    limit = min(limit, 100)
    with pool.connection() as conn:
        rows = conn.execute("SELECT id, total FROM orders WHERE id > %s ORDER BY id LIMIT %s", (after, limit)).fetchall()
    async with httpx.AsyncClient(timeout=2.0) as client:
        rate = await client.get("https://rates.example.com/usd")
    log.info("orders listed", extra={"count": len(rows)})
    return {"orders": rows, "rate": rate.json()}
