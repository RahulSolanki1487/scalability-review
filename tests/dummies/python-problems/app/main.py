"""Dummy FastAPI service for scalability-review tests. See tests/dummies/README.md for the PLANTED marker format."""
import time
from functools import lru_cache

import psycopg2
import requests
from fastapi import FastAPI

app = FastAPI()


# PLANTED:APP-STATE a per-process cache: every instance keeps its own copy and the copies drift apart
@lru_cache(maxsize=None)
def exchange_rate(currency):
    return 1.0


@app.get("/orders")
async def list_orders():
    # PLANTED:DATA-POOL a new connection is opened per request instead of using a pool
    conn = psycopg2.connect("dbname=shop user=app")
    cur = conn.cursor()
    # PLANTED:DATA-UNBOUNDED every row is returned with no LIMIT
    cur.execute("SELECT * FROM orders")
    rows = cur.fetchall()
    for row in rows:
        # PLANTED:DATA-N1 one query per row inside a loop
        cur.execute("SELECT id FROM items WHERE order_id = %s", (row[0],))
    # PLANTED:APP-BLOCK a blocking sleep inside an async route stalls the whole event loop
    time.sleep(0.2)
    # PLANTED:RES-TIMEOUT PLANTED:APP-BLOCK an outbound call with no timeout holds the worker if it hangs, and requests is synchronous inside an async route
    rate = requests.get("https://rates.example.com/usd")
    # PLANTED:OBS-LOGS print statements instead of structured logging
    print("served orders", len(rows))
    return {"count": len(rows), "rate": rate.json()}
