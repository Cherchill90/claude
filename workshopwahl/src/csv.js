'use strict';
/** CSV für Excel (Deutschland): UTF-8 mit BOM, Semikolon, CRLF. */

function cell(v) {
  let s = String(v ?? '');
  // Schutz vor Formel-Injektion in Excel/Calc
  if (/^[=+\-@\t\r]/.test(s)) s = `'${s}`;
  return /[";\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

function toCsv(header, rows) {
  const lines = [header, ...rows].map((r) => r.map(cell).join(';'));
  return '﻿' + lines.join('\r\n') + '\r\n';
}

module.exports = { toCsv };
