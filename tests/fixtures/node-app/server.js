const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { DatabaseSync } = require('node:sqlite');
const dir = process.env.DATA_DIR;
fs.mkdirSync(dir, { recursive: true });
const db = new DatabaseSync(path.join(dir, 'test.sqlite'));
db.exec('CREATE TABLE IF NOT EXISTS visits (id INTEGER PRIMARY KEY)');
const password = process.env.TEST_PASSWORD || 'fixture-only';
const session = crypto.randomBytes(24).toString('hex');
http.createServer((req, res) => {
  if (req.url === '/health') return res.end('ok');
  if (req.method === 'POST' && req.url === '/login') {
    let body = ''; req.on('data', x => body += x); req.on('end', () => {
      if (body !== password) { res.writeHead(403); return res.end(); }
      res.setHeader('Set-Cookie', `session=${session}; HttpOnly; SameSite=Strict`); res.end('ok');
    }); return;
  }
  if (req.headers.cookie !== `session=${session}`) { res.writeHead(403); return res.end(); }
  if (req.method === 'POST' && req.url === '/upload') {
    const chunks = []; req.on('data', x => chunks.push(x)); req.on('end', () => {
      fs.writeFileSync(path.join(dir, 'upload.bin'), Buffer.concat(chunks)); res.end('saved');
    }); return;
  }
  if (req.url === '/api/visits') {
    db.prepare('INSERT INTO visits DEFAULT VALUES').run();
    return res.end(String(db.prepare('SELECT count(*) AS n FROM visits').get().n));
  }
  if (req.url === '/upload') return res.end(fs.readFileSync(path.join(dir, 'upload.bin')));
  res.writeHead(404); res.end();
}).listen(Number(process.env.PORT), '127.0.0.1');
