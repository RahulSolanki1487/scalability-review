const express = require('express');
const session = require('express-session');
const RedisStore = require('connect-redis').default;
const Redis = require('ioredis');
const mysql = require('mysql2/promise');
const pino = require('pino');
const rateLimit = require('express-rate-limit');
const client = require('prom-client');
const { Queue } = require('bullmq');
const axios = require('axios');
const fs = require('fs').promises;

const log = pino();
const redis = new Redis(process.env.REDIS_URL);
const pool = mysql.createPool({ host: 'db', user: 'app', database: 'shop', connectionLimit: 10 });
const emails = new Queue('emails', { connection: redis });
const app = express();

client.collectDefaultMetrics();
app.use(rateLimit({ windowMs: 60000, limit: 600 }));
app.use(session({ store: new RedisStore({ client: redis }), secret: process.env.SESSION_SECRET, resave: false }));

app.get('/health', (req, res) => res.sendStatus(200));
app.get('/metrics', async (req, res) => res.type('text/plain').send(await client.register.metrics()));

app.get('/orders', async (req, res) => {
  const limit = Math.min(Number(req.query.limit) || 50, 100);
  const after = Number(req.query.after) || 0;
  const [orders] = await pool.query('SELECT id, total FROM orders WHERE id > ? ORDER BY id LIMIT ?', [after, limit]);
  const [rate, motd] = await Promise.all([
    axios.get('https://rates.example.com/usd', { timeout: 2000 }),
    fs.readFile('./motd.txt', 'utf8'),
  ]);
  log.info({ count: orders.length }, 'orders listed');
  res.json({ orders, rate: rate.data, motd });
});

app.post('/signup', async (req, res) => {
  await emails.add('welcome', { to: req.body.email });
  res.sendStatus(202);
});

app.listen(3000);
