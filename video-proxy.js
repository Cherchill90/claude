// Lokaler Helfer für video-downloader.html:  node video-proxy.js [port]
// Liefert die HTML-Seite aus und leitet Abrufe mit CORS-Freigabe sowie optionalem Referer/Cookie/User-Agent weiter.
const http = require('http'), fs = require('fs'), path = require('path');
const port = +process.argv[2] || 8787;
http.createServer(async (q, r) => {
  const u = new URL(q.url, 'http://x');
  r.setHeader('Access-Control-Allow-Origin', '*');
  if (u.pathname === '/') { r.setHeader('content-type', 'text/html; charset=utf-8'); return r.end(fs.readFileSync(path.join(__dirname, 'video-downloader.html'))); }
  if (u.pathname !== '/proxy') { r.statusCode = 404; return r.end(); }
  try {
    const t = new URL(u.searchParams.get('url'));
    if (!/^https?:$/.test(t.protocol)) throw new Error('nur http(s)');
    const h = { 'user-agent': u.searchParams.get('ua') || 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36' };
    if (u.searchParams.get('referer')) { h.referer = u.searchParams.get('referer'); h.origin = new URL(h.referer).origin; }
    if (u.searchParams.get('cookie')) h.cookie = u.searchParams.get('cookie');
    if (q.headers.range) h.range = q.headers.range;
    const up = await fetch(t, { headers: h, redirect: 'follow' });
    r.statusCode = up.status;
    for (const k of ['content-type', 'content-length', 'content-range', 'accept-ranges']) if (up.headers.get(k)) r.setHeader(k, up.headers.get(k));
    if (!up.body) return r.end();
    for await (const c of up.body) if (!r.write(c)) await new Promise(ok => r.once('drain', ok));
    r.end();
  } catch (e) { r.statusCode = 502; r.end(String(e.message)); }
}).listen(port, '127.0.0.1', () => console.log('Öffne http://127.0.0.1:' + port));
