#!/usr/bin/env node
'use strict';
// Erzeugt einen Passwort-Hash für ADMIN_PASSWORD_HASH:  npm run hash-password -- 'MeinPasswort'
const { hashPassword } = require('../src/security');
const pw = process.argv[2];
if (!pw || pw.length < 8) {
  console.error("Aufruf: npm run hash-password -- 'Passwort (mind. 8 Zeichen)'");
  process.exit(1);
}
hashPassword(pw).then((h) => console.log(h));
