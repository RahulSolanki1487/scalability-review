// Dummy Express API for scalability-review tests. See tests/dummies/README.md for the PLANTED marker format.
const express = require('express');
const session = require('express-session');
const multer = require('multer');
const { execSync } = require('child_process');
const mysql = require('mysql2/promise');
const axios = require('axios');

const app = express();

// PLANTED:APP-STATE sessions live in this process's memory, so a second instance loses them
app.use(session({ store: new session.MemoryStore(), secret: 'dev', resave: false }));

// PLANTED:APP-STATE uploads are written to the local disk, which other instances cannot see
const upload = multer({ dest: './uploads' });

// PLANTED:GAP unbounded in-memory cache: entries are never evicted, so memory grows with traffic
const priceCache = {};

app.get('/version', (req, res) => {
  // PLANTED:APP-BLOCK a process is spawned synchronously on the request path
  const sha = execSync('git rev-parse HEAD').toString();
  res.send(sha);
});

app.get('/orders', async (req, res) => {
  // PLANTED:OBS-LOGS unstructured console logging on every request
  console.log('GET /orders', req.query);
  // PLANTED:DATA-POOL a new database connection is opened per request instead of using a pool
  const conn = await mysql.createConnection({ host: 'db', user: 'app', database: 'shop' });
  // PLANTED:DATA-UNBOUNDED every order is returned with no LIMIT
  const [orders] = await conn.query('SELECT * FROM orders');
  for (const order of orders) {
    // PLANTED:APP-LOOPAWAIT PLANTED:DATA-N1 one sequential query per order: one round trip each
    order.items = await conn.query('SELECT id, sku FROM items WHERE order_id = ' + order.id);
  }
  // PLANTED:RES-TIMEOUT a remote call without a timeout, so a slow dependency holds the request open
  const rate = await axios.get('https://rates.example.com/usd');
  priceCache[req.query.sku] = rate.data;
  res.json({ orders, rate: rate.data });
});

app.post('/upload', upload.single('file'), (req, res) => res.sendStatus(201));

app.listen(3000);
