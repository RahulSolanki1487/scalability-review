const express = require('express');
const session = require('express-session');
const _ = require('lodash');
const fs = require('fs');
const app = express();
// Planted: default in-memory store, sync file read, polling
app.use(session({ secret: 'x', store: new session.MemoryStore() }));
app.get('/orders', async (req, res) => {
  const orders = await db.query('SELECT * FROM orders');
  const result = [];
  for (const o of orders.rows) {
    const items = await db.query('SELECT * FROM order_items WHERE order_id = $1', [o.id]);
    result.push({ ...o, items: items.rows });
  }
  res.json(result);
});
app.get('/report', (req, res) => { res.send(fs.readFileSync('report.html')); });
console.log('started');
app.listen(3000);
