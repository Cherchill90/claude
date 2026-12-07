// End-to-End-Test: node tests/e2e.js  (erwartet laufende server.py auf :8799 mit Mock-Ollama)
const { chromium } = require("playwright");
const assert = (c, m) => { if (!c) { console.error("FAIL:", m); process.exit(1); } console.log("ok -", m); };

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  page.on("pageerror", (e) => { console.error("PAGE ERROR", e); process.exit(1); });
  await page.goto("http://127.0.0.1:8799/");
  await page.waitForFunction(() => document.querySelectorAll("#modelSelect option").length === 3);
  assert(true, "Modelle geladen");
  await page.selectOption("#modelSelect", "mock-tools:latest");

  // 1) einfache Antwort mit Streaming + Markdown
  await page.fill("#input", "Hallo");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => document.querySelector(".msg.assistant strong") && document.body.innerText.includes("tools=ja") && !document.querySelector(".cursor"));
  assert(true, "Streaming-Antwort mit Markdown und Werkzeugen");

  // 2) lesendes Werkzeug ohne Rückfrage
  await page.fill("#input", "Liste meinen Ordner");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => document.body.innerText.includes("Ergebnis erhalten"));
  const txt = await page.innerText("#messages");
  assert(txt.includes("list_directory") && txt.includes("Inhalt von"), "list_directory automatisch ausgeführt");

  // 3) Befehl mit Bestätigungsdialog - erst ablehnen
  await page.fill("#input", "Führe einen Befehl aus");
  await page.keyboard.press("Enter");
  await page.waitForSelector("#approvalDialog[open]");
  assert((await page.textContent("#approvalText")).includes("echo hallo-aus-shell"), "Bestätigungsdialog zeigt Befehl");
  await page.click("#denyBtn");
  await page.waitForFunction(() => document.body.innerText.includes("Abgelehnt"));
  assert(true, "Ablehnung wird ans Modell zurückgegeben");

  // 4) erlauben
  await page.fill("#input", "Noch ein Befehl bitte");
  await page.keyboard.press("Enter");
  await page.waitForSelector("#approvalDialog[open]");
  await page.click("#allowBtn");
  await page.waitForFunction(() => [...document.querySelectorAll(".msg.assistant")].some((n) => n.innerText.includes("hallo-aus-shell") && n.innerText.includes("Ergebnis erhalten")));
  assert(true, "Befehl nach Erlaubnis ausgeführt");

  // 5) Zugriff außerhalb freigegebener Ordner wird blockiert
  await page.fill("#input", "Lies was von da raus");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => document.body.innerText.includes("Zugriff verweigert"));
  assert(true, "Pfad außerhalb der Freigabe blockiert");

  // 6) Modell ohne Tool-Support -> automatischer Fallback
  await page.click("#newChat");
  await page.selectOption("#modelSelect", "mock-notools:latest");
  await page.fill("#input", "Hallo");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => document.body.innerText.includes("tools=nein") && document.querySelector("#status").textContent.includes("ohne Werkzeuge"));
  assert(true, "Fallback ohne Werkzeuge");

  // 6b) Bilder: großes Foto OHNE Typ-Angabe (wie HEIC im WebView) und Vision-Prüfung
  const big = require("fs").readFileSync(process.env.BIG_IMG);
  await page.click("#newChat");
  await page.selectOption("#modelSelect", "mock-tools:latest");
  await page.setInputFiles("#fileInput", { name: "IMG_0001.png", mimeType: "", buffer: big });
  await page.waitForSelector("#attachments .chip");
  await page.waitForFunction(() => document.querySelector("#status").textContent.includes("kann keine Bilder sehen"));
  assert(true, "Warnung bei Modell ohne Vision");
  await page.fill("#input", "Was ist das?");
  await page.keyboard.press("Enter");
  await page.waitForTimeout(500);
  assert((await page.$$(".msg.user")).length === 0, "Senden mit Bild an Nicht-Vision-Modell blockiert");
  await page.selectOption("#modelSelect", "mock-vision:latest");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => document.body.innerText.includes("Ich sehe 1 Bild"));
  const m = (await page.innerText("#messages")).match(/Größe (\d+) Zeichen/);
  assert(m && +m[1] < 2000000, `Bild verkleinert (${m && m[1]} Zeichen statt ${Math.round(big.length * 1.37)})`);
  assert(await page.$(".msg.user img.att"), "Bild in der Nachricht sichtbar");

  // 7) Verlauf bleibt nach Reload erhalten
  await page.reload();
  await page.waitForSelector("#chatList li");
  assert((await page.$$("#chatList li")).length === 3, "Chats nach Reload gespeichert");

  // 8) API ohne Token abgelehnt
  const status = await page.evaluate(() => fetch("/api/tool", { method: "POST", body: JSON.stringify({ name: "run_command", arguments: { command: "echo x" }, approved: true }) }).then((r) => r.status));
  assert(status === 401, "API ohne Token -> 401");

  await page.reload();
  await page.click("#chatList li:last-child");
  await page.screenshot({ path: process.argv[2] || "screenshot.png", fullPage: false });
  await browser.close();
  console.log("ALLE TESTS BESTANDEN");
})();
