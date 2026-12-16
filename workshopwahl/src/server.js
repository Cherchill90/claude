'use strict';
process.env.TZ = process.env.TZ || 'Europe/Berlin'; // Zeitfenster/Anzeige in deutscher Zeit, sofern nicht anders gesetzt

const fs = require('node:fs');
const path = require('node:path');
const { openStore } = require('./db');
const { createApp } = require('./app');
const { hashPassword } = require('./security');

function parseTrustProxy(v) {
  if (!v || v === 'false' || v === '0') return false;
  if (v === 'true') return true;
  return /^\d+$/.test(v) ? Number(v) : v; // z. B. "1" oder "loopback"
}

async function main() {
  const env = process.env;
  const port = Number(env.PORT || 3000);
  const host = env.HOST || '0.0.0.0';
  const dbPath = path.resolve(env.DB_PATH || path.join(__dirname, '..', 'data', 'workshopwahl.db'));

  let adminHash = env.ADMIN_PASSWORD_HASH;
  if (!adminHash) {
    if (!env.ADMIN_PASSWORD || env.ADMIN_PASSWORD.length < 8) {
      console.error('Fehler: Bitte ADMIN_PASSWORD (mind. 8 Zeichen) oder ADMIN_PASSWORD_HASH setzen.\n' +
        "Beispiel: ADMIN_PASSWORD='ein-langes-passwort' npm start");
      process.exit(1);
    }
    adminHash = await hashPassword(env.ADMIN_PASSWORD); // nur der Hash bleibt im Speicher
  }

  fs.mkdirSync(path.dirname(dbPath), { recursive: true });
  const store = openStore(dbPath);
  const app = createApp({
    store, adminHash, siteTitle: env.SITE_TITLE || 'Workshopwahl', trustProxy: parseTrustProxy(env.TRUST_PROXY),
  });
  const server = app.listen(port, host, () => {
    console.log(`Workshopwahl läuft auf http://${host}:${port}  (Datenbank: ${dbPath}, Zeitzone: ${process.env.TZ})`);
  });
  const stop = () => server.close(() => { store.close(); process.exit(0); });
  process.on('SIGINT', stop);
  process.on('SIGTERM', stop);
}

main().catch((e) => { console.error(e); process.exit(1); });
