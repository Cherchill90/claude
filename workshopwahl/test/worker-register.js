'use strict';
// Eigener Prozess-Thread mit eigener SQLite-Verbindung (für den Mehrverbindungs-Test).
const { workerData, parentPort } = require('node:worker_threads');
const { openStore } = require('../src/db');

const store = openStore(workerData.file);
while (Date.now() < workerData.startAt) { /* gleichzeitiger Start */ }
const results = workerData.names.map((name) =>
  store.register({ name, klasse: '', workshopId: workerData.workshopId }));
store.close();
parentPort.postMessage(results.map((r) => (r.ok ? 'ok' : r.error)));
