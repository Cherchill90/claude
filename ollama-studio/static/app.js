"use strict";
const TOKEN = document.querySelector('meta[name="api-token"]').content;
const $ = (s) => document.querySelector(s);
const STORE_KEY = "ollamaStudio.v1";

const DEFAULT_SYSTEM =
  "Du bist ein hilfreicher Assistent auf dem Rechner des Nutzers. Antworte auf Deutsch, sofern nicht anders gewünscht.\n" +
  "Du hast Werkzeuge für Dateien und Programme. Nutze sie, wenn die Aufgabe es erfordert, statt zu raten. " +
  "Lies Dateien, bevor du Aussagen über ihren Inhalt machst. Erkläre kurz, was du tust. " +
  "Schreib- und Ausführungsaktionen muss der Nutzer bestätigen.";

let state = loadState();
let serverConfig = null;
let systemInfo = "";
let abortCtrl = null;
let busy = false;
let pendingAttachments = [];
const chatAllowed = new Set(); // pro Chat dauerhaft erlaubte Werkzeuge (nur Sitzung)

// ------------------------------------------------------------------ state
function loadState() {
  try {
    const s = JSON.parse(localStorage.getItem(STORE_KEY));
    if (s && Array.isArray(s.chats)) return s;
  } catch (_) {}
  return { chats: [], currentId: null, model: "", settings: { system: DEFAULT_SYSTEM, temperature: 0.7, num_ctx: "", maxSteps: 10, tools: true, think: false } };
}
function saveState() {
  try { localStorage.setItem(STORE_KEY, JSON.stringify(state)); }
  catch (_) {
    // Speicher voll: Bilder aus alten Nachrichten entfernen
    for (const c of state.chats) for (const m of c.messages) delete m.images;
    try { localStorage.setItem(STORE_KEY, JSON.stringify(state)); } catch (_) {}
  }
}
const current = () => state.chats.find((c) => c.id === state.currentId);
function newChat() {
  const c = { id: Date.now().toString(36) + Math.random().toString(36).slice(2, 6), title: "Neuer Chat", messages: [], created: Date.now() };
  state.chats.unshift(c); state.currentId = c.id; chatAllowed.clear();
  saveState(); renderSidebar(); renderMessages();
}

// ------------------------------------------------------------------ api
async function api(path, opts = {}) {
  const res = await fetch(path, { ...opts, headers: { "Content-Type": "application/json", "X-Token": TOKEN, ...(opts.headers || {}) } });
  return res;
}
async function apiJson(path, body) {
  const res = await api(path, body === undefined ? {} : { method: "POST", body: JSON.stringify(body) });
  const data = await res.json().catch(() => ({ error: `HTTP ${res.status}` }));
  if (!res.ok && !data.error) data.error = `HTTP ${res.status}`;
  return data;
}
function setStatus(text, isError = false) { const s = $("#status"); s.textContent = text; s.className = isError ? "error" : ""; }

async function loadModels() {
  const data = await apiJson("/api/models");
  const sel = $("#modelSelect");
  sel.innerHTML = "";
  if (data.error) { setStatus(data.error, true); sel.innerHTML = "<option>– kein Modell –</option>"; return; }
  const models = (data.models || []).map((m) => m.name).sort();
  if (!models.length) { setStatus("Keine Modelle installiert – z.B. „ollama pull llama3.1“", true); return; }
  for (const m of models) sel.add(new Option(m, m));
  sel.value = models.includes(state.model) ? state.model : models[0];
  state.model = sel.value; saveState();
  setStatus(`${models.length} Modelle verfügbar`);
}

// ------------------------------------------------------------------ markdown (klein, sicher: erst escapen)
function esc(s) { return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;"); }
function inline(s) {
  return s
    .replace(/`([^`]+)`/g, (_, c) => `<code>${c}</code>`)
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
}
function md(src) {
  const parts = src.split(/```/);
  let html = "";
  parts.forEach((part, i) => {
    if (i % 2 === 1) {
      const nl = part.indexOf("\n");
      const code = nl >= 0 ? part.slice(nl + 1) : part;
      html += `<pre><button class="copy" type="button">Kopieren</button><code>${esc(code.replace(/\n$/, ""))}</code></pre>`;
      return;
    }
    const lines = esc(part).split("\n");
    let list = null, para = [], table = [];
    const flushPara = () => { if (para.length) { html += `<p>${inline(para.join("<br>"))}</p>`; para = []; } };
    const flushList = () => { if (list) { html += `<${list.t}>${list.items.map((x) => `<li>${inline(x)}</li>`).join("")}</${list.t}>`; list = null; } };
    const flushTable = () => {
      if (table.length) {
        const rows = table.filter((r) => !/^\|?\s*:?-{2,}/.test(r)).map((r) => r.replace(/^\||\|$/g, "").split("|"));
        html += "<table>" + rows.map((r, j) => "<tr>" + r.map((c) => `<${j ? "td" : "th"}>${inline(c.trim())}</${j ? "td" : "th"}>`).join("") + "</tr>").join("") + "</table>";
        table = [];
      }
    };
    for (const line of lines) {
      let m;
      if (/^\s*\|.*\|\s*$/.test(line)) { flushPara(); flushList(); table.push(line.trim()); continue; }
      flushTable();
      if ((m = line.match(/^(#{1,4})\s+(.*)/))) { flushPara(); flushList(); html += `<h${m[1].length + 2}>${inline(m[2])}</h${m[1].length + 2}>`; }
      else if ((m = line.match(/^\s*[-*]\s+(.*)/))) { flushPara(); if (!list || list.t !== "ul") { flushList(); list = { t: "ul", items: [] }; } list.items.push(m[1]); }
      else if ((m = line.match(/^\s*\d+[.)]\s+(.*)/))) { flushPara(); if (!list || list.t !== "ol") { flushList(); list = { t: "ol", items: [] }; } list.items.push(m[1]); }
      else if (!line.trim()) { flushPara(); flushList(); }
      else { flushList(); para.push(line); }
    }
    flushPara(); flushList(); flushTable();
  });
  return html;
}

// ------------------------------------------------------------------ rendering
function renderSidebar() {
  const ul = $("#chatList"); ul.innerHTML = "";
  for (const c of state.chats) {
    const li = document.createElement("li");
    if (c.id === state.currentId) li.className = "active";
    li.innerHTML = `<span></span><button title="Löschen" aria-label="Chat löschen">✕</button>`;
    li.querySelector("span").textContent = c.title;
    li.onclick = () => { if (busy) return; state.currentId = c.id; chatAllowed.clear(); saveState(); renderSidebar(); renderMessages(); };
    li.querySelector("button").onclick = (e) => {
      e.stopPropagation();
      if (busy || !confirm(`Chat „${c.title}“ löschen?`)) return;
      state.chats = state.chats.filter((x) => x.id !== c.id);
      if (state.currentId === c.id) state.currentId = state.chats[0]?.id || null;
      if (!state.currentId) return newChat();
      saveState(); renderSidebar(); renderMessages();
    };
    ul.appendChild(li);
  }
}

function toolResultFor(chat, idx) {
  // Ordnet die Tool-Antworten den Aufrufen der Assistenten-Nachricht idx zu
  const out = [];
  for (let j = idx + 1; j < chat.messages.length && chat.messages[j].role === "tool"; j++) out.push(chat.messages[j]);
  return out;
}

function renderMessage(chat, m, idx, streaming = false) {
  const div = document.createElement("div");
  div.className = `msg ${m.role}`;
  if (m.role === "user") {
    div.innerHTML = `<div class="meta">Du</div><div class="bubble"></div>`;
    const b = div.querySelector(".bubble");
    b.innerHTML = md(m.display ?? m.content);
    for (const f of m.files || []) b.insertAdjacentHTML("beforeend", `<span class="chip">📄 ${esc(f)}</span>`);
    for (const img of m.images || []) b.insertAdjacentHTML("beforeend", `<img class="att" src="data:image/*;base64,${img}" alt="Anhang">`);
    return div;
  }
  div.innerHTML = `<div class="meta">${esc(m.model || "Assistent")}</div><div class="bubble"></div>`;
  const b = div.querySelector(".bubble");
  if (m.thinking) b.insertAdjacentHTML("beforeend", `<details class="think"${streaming && !m.content ? " open" : ""}><summary>Denkprozess</summary><pre>${esc(m.thinking)}</pre></details>`);
  if (m.content) b.insertAdjacentHTML("beforeend", md(m.content));
  const results = toolResultFor(chat, idx);
  (m.tool_calls || []).forEach((tc, k) => {
    const r = results[k];
    const args = JSON.stringify(tc.function.arguments, null, 1);
    const isErr = r && (r.error || /^Fehler|^Abgelehnt/.test(r.content));
    const label = r ? (isErr ? "⚠" : "✓") : "…";
    b.insertAdjacentHTML("beforeend",
      `<details class="tool${isErr ? " err" : ""}"><summary>${label} Werkzeug: <b>${esc(tc.function.name)}</b> <code>${esc(args.length > 90 ? args.slice(0, 90) + "…" : args)}</code></summary>` +
      `<pre>Argumente:\n${esc(args)}\n\nErgebnis:\n${r ? esc(r.content) : "(läuft…)"}</pre></details>`);
  });
  if (m.error) b.insertAdjacentHTML("beforeend", `<p style="color:var(--danger)">${esc(m.error)}</p>`);
  if (streaming) b.classList.add("cursor");
  return div;
}

function renderMessages() {
  const box = $("#messages"); box.innerHTML = "";
  const chat = current();
  if (!chat || !chat.messages.length) {
    box.innerHTML = `<div class="empty"><h2>Ollama Studio</h2><p>Chatte mit deinen lokalen Modellen.<br>Mit „Werkzeuge“ kann das Modell Dateien lesen und durchsuchen sowie – nach deiner Bestätigung – schreiben, Befehle ausführen und Programme starten.</p></div>`;
    return;
  }
  chat.messages.forEach((m, i) => { if (m.role !== "tool") box.appendChild(renderMessage(chat, m, i)); });
  wireCopyButtons(box);
  box.scrollTop = box.scrollHeight;
}
function updateLive(chat, idx) {
  const box = $("#messages");
  const nearBottom = box.scrollHeight - box.scrollTop - box.clientHeight < 80;
  const nodes = box.querySelectorAll(".msg.assistant");
  const node = renderMessage(chat, chat.messages[idx], idx, true);
  if (nodes.length && nodes[nodes.length - 1].dataset.idx == idx) nodes[nodes.length - 1].replaceWith(node);
  else { box.querySelector(".empty")?.remove(); box.appendChild(node); }
  node.dataset.idx = idx;
  if (nearBottom) box.scrollTop = box.scrollHeight;
}
function wireCopyButtons(root) {
  root.querySelectorAll("pre .copy").forEach((btn) => {
    btn.onclick = () => { navigator.clipboard.writeText(btn.nextElementSibling.textContent); btn.textContent = "Kopiert"; setTimeout(() => (btn.textContent = "Kopieren"), 1200); };
  });
}

// ------------------------------------------------------------------ approval
function askApproval(name, description) {
  return new Promise((resolve) => {
    const dlg = $("#approvalDialog");
    $("#approvalText").textContent = description;
    const done = (v) => { dlg.close(); resolve(v); };
    $("#allowBtn").onclick = () => done("allow");
    $("#alwaysBtn").onclick = () => done("always");
    $("#denyBtn").onclick = () => done("deny");
    dlg.oncancel = (e) => { e.preventDefault(); done("deny"); };
    dlg.showModal();
    $("#denyBtn").focus();
  });
}

async function runTool(tc) {
  const name = tc.function.name;
  let args = tc.function.arguments || {};
  if (typeof args === "string") { try { args = JSON.parse(args); } catch (_) { args = {}; } }
  let res = await apiJson("/api/tool", { name, arguments: args, approved: chatAllowed.has(name) });
  if (res.needs_approval) {
    const choice = await askApproval(name, res.description);
    if (choice === "deny") return { content: "Abgelehnt: Der Nutzer hat diese Aktion nicht erlaubt.", error: true };
    if (choice === "always") chatAllowed.add(name);
    res = await apiJson("/api/tool", { name, arguments: args, approved: true });
  }
  if (res.error) return { content: `Fehler: ${res.error}`, error: true };
  return { content: String(res.result ?? ""), error: !res.ok };
}

// ------------------------------------------------------------------ chat loop
function buildSystem() {
  let s = state.settings.system || "";
  if (state.settings.tools && systemInfo) s += `\n\nSysteminformationen:\n${systemInfo}`;
  return s;
}
function apiMessages(chat, upto = chat.messages.length) {
  const msgs = [];
  const sys = buildSystem();
  if (sys) msgs.push({ role: "system", content: sys });
  for (const m of chat.messages.slice(0, upto)) {
    const o = { role: m.role, content: m.content || "" };
    if (m.images?.length) o.images = m.images;
    if (m.tool_calls?.length) o.tool_calls = m.tool_calls;
    if (m.role === "tool") o.tool_name = m.tool_name;
    msgs.push(o);
  }
  return msgs;
}

async function streamOnce(chat, idx, opts) {
  const s = state.settings;
  const options = { temperature: Number(s.temperature) };
  if (Number(s.num_ctx) > 0) options.num_ctx = Number(s.num_ctx);
  const res = await api("/api/chat", {
    method: "POST", signal: abortCtrl.signal,
    body: JSON.stringify({ model: state.model, messages: apiMessages(chat, idx), use_tools: opts.tools, think: opts.think, options }),
  });
  if (!res.ok) { const d = await res.json().catch(() => ({})); throw new Error(d.error || `HTTP ${res.status}`); }
  const msg = chat.messages[idx];
  const reader = res.body.getReader(); const dec = new TextDecoder(); let buf = "";
  let last = 0;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let nl;
    while ((nl = buf.indexOf("\n")) >= 0) {
      const line = buf.slice(0, nl).trim(); buf = buf.slice(nl + 1);
      if (!line) continue;
      const ev = JSON.parse(line);
      if (ev.error) throw new Error(ev.error);
      const m = ev.message || {};
      if (m.content) msg.content += m.content;
      if (m.thinking) msg.thinking = (msg.thinking || "") + m.thinking;
      if (m.tool_calls?.length) msg.tool_calls = [...(msg.tool_calls || []), ...m.tool_calls];
      if (ev.done && ev.eval_count) setStatus(`${ev.eval_count} Tokens · ${(ev.eval_count / (ev.eval_duration / 1e9)).toFixed(1)} Tok/s` + (state.settings.tools && !opts.tools ? " · ohne Werkzeuge (Modell unterstützt sie nicht)" : ""));
    }
    if (performance.now() - last > 50) { updateLive(chat, idx); last = performance.now(); }
  }
}

async function runTurn(chat) {
  busy = true; $("#sendBtn").hidden = true; $("#stopBtn").hidden = false;
  abortCtrl = new AbortController();
  let useTools = state.settings.tools, think = state.settings.think;
  try {
    for (let step = 0; step < Number(state.settings.maxSteps || 10); step++) {
      chat.messages.push({ role: "assistant", content: "", model: state.model });
      const idx = chat.messages.length - 1;
      updateLive(chat, idx);
      setStatus("Generiere…");
      for (let attempt = 0; ; attempt++) {
        try { await streamOnce(chat, idx, { tools: useTools, think }); break; }
        catch (e) {
          const msg = String(e.message || e);
          if (e.name !== "AbortError" && attempt < 2 && useTools && /does not support tools/i.test(msg)) {
            useTools = false; setStatus("Dieses Modell unterstützt keine Werkzeuge – antworte ohne.", true); continue;
          }
          if (e.name !== "AbortError" && attempt < 2 && think && /does not support thinking/i.test(msg)) {
            think = false; continue;
          }
          throw e;
        }
      }
      const msg = chat.messages[idx];
      updateLive(chat, idx);
      if (!msg.tool_calls?.length) break;
      for (const tc of msg.tool_calls) {
        setStatus(`Werkzeug: ${tc.function.name}…`);
        const r = await runTool(tc);
        chat.messages.push({ role: "tool", tool_name: tc.function.name, content: r.content, error: r.error });
        updateLive(chat, idx);
        saveState();
      }
      if (step === Number(state.settings.maxSteps || 10) - 1) setStatus("Maximale Werkzeug-Schritte erreicht.", true);
    }
    if (!/Tok\/s|Werkzeuge|Maximale/.test($("#status").textContent)) setStatus("Fertig");
  } catch (e) {
    const last = chat.messages[chat.messages.length - 1];
    if (e.name === "AbortError") { setStatus("Abgebrochen"); if (last.role === "assistant" && !last.content && !last.tool_calls) last.content = "_(abgebrochen)_"; }
    else { setStatus("Fehler", true); if (last.role === "assistant") last.error = String(e.message || e); }
  } finally {
    // Leere, unvollständige Werkzeugaufrufe am Ende bereinigen, damit der Verlauf gültig bleibt
    const last = chat.messages[chat.messages.length - 1];
    if (last?.role === "assistant" && last.tool_calls?.length && toolResultFor(chat, chat.messages.length - 1).length === 0) delete last.tool_calls;
    busy = false; $("#sendBtn").hidden = false; $("#stopBtn").hidden = true;
    saveState(); renderMessages();
  }
}

async function send() {
  if (busy) return;
  const text = $("#input").value.trim();
  if (!text && !pendingAttachments.length) return;
  if (!state.model) { setStatus("Kein Modell ausgewählt", true); return; }
  if (pendingAttachments.some((a) => a.kind === "image")) {
    await loadCaps(state.model);
    if (modelHasVision() === false) { setStatus(`⚠ „${state.model}“ kann keine Bilder sehen. Wähle ein Vision-Modell (z. B. gemma3, qwen2.5vl, llava) oder entferne das Bild.`, true); return; }
  }
  let chat = current(); if (!chat) { newChat(); chat = current(); }
  const textFiles = pendingAttachments.filter((a) => a.kind === "text");
  const images = pendingAttachments.filter((a) => a.kind === "image").map((a) => a.data);
  let content = text;
  for (const f of textFiles) content += `\n\n--- Anhang: ${f.name} ---\n${f.data}`;
  chat.messages.push({ role: "user", content, display: text, files: textFiles.map((f) => f.name), images: images.length ? images : undefined });
  if (chat.title === "Neuer Chat") chat.title = (text || textFiles[0]?.name || "Bild").slice(0, 48);
  $("#input").value = ""; autoGrow(); pendingAttachments = []; renderAttachments();
  saveState(); renderSidebar(); renderMessages();
  await runTurn(chat);
}

// ------------------------------------------------------------------ attachments
function renderAttachments() {
  const box = $("#attachments"); box.innerHTML = "";
  pendingAttachments.forEach((a, i) => {
    const chip = document.createElement("span"); chip.className = "chip";
    chip.textContent = (a.kind === "image" ? "🖼 " : "📄 ") + a.name;
    const x = document.createElement("button"); x.type = "button"; x.textContent = "✕"; x.setAttribute("aria-label", "Entfernen");
    x.onclick = () => { pendingAttachments.splice(i, 1); renderAttachments(); };
    chip.appendChild(x); box.appendChild(chip);
  });
}
const IMG_EXT = /\.(jpe?g|png|gif|webp|bmp|tiff?|heic|heif|avif)$/i;
const isImage = (f) => f.type.startsWith("image/") || IMG_EXT.test(f.name);

// Bild laden, auf max. 1568 px verkleinern und als JPEG kodieren (kleiner, schneller, HEIC wird mitgewandelt)
async function prepareImage(file) {
  const url = URL.createObjectURL(file);
  try {
    const img = await new Promise((resolve, reject) => {
      const i = new Image(); i.onload = () => resolve(i); i.onerror = () => reject(new Error("Bild konnte nicht gelesen werden")); i.src = url;
    });
    const max = 1568, scale = Math.min(1, max / Math.max(img.naturalWidth, img.naturalHeight));
    const c = document.createElement("canvas");
    c.width = Math.max(1, Math.round(img.naturalWidth * scale)); c.height = Math.max(1, Math.round(img.naturalHeight * scale));
    const g = c.getContext("2d"); g.fillStyle = "#fff"; g.fillRect(0, 0, c.width, c.height); g.drawImage(img, 0, 0, c.width, c.height);
    return c.toDataURL("image/jpeg", 0.88).split(",")[1];
  } finally { URL.revokeObjectURL(url); }
}

function addFiles(files) {
  for (const f of files) {
    if (isImage(f)) {
      prepareImage(f).then((data) => {
        pendingAttachments.push({ kind: "image", name: f.name, data }); renderAttachments(); checkVision();
      }).catch((e) => setStatus(`${f.name}: ${e.message}. Tipp: Foto als JPEG/PNG exportieren.`, true));
      continue;
    }
    if (f.size > 2_000_000) { setStatus(`${f.name} ist zu groß (max. 2 MB). Tipp: Lass das Modell die Datei mit read_file lesen.`, true); continue; }
    const r = new FileReader();
    r.onload = () => {
      if (/\u0000/.test(r.result.slice(0, 4096))) { setStatus(`${f.name} ist keine Textdatei und kann nicht angehängt werden.`, true); return; }
      pendingAttachments.push({ kind: "text", name: f.name, data: r.result }); renderAttachments();
    };
    r.readAsText(f);
  }
}

// ------------------------------------------------------------------ Bild-Fähigkeit des Modells
const caps = {};
async function loadCaps(model) {
  if (!model || model in caps) return;
  const r = await apiJson("/api/show", { model });
  caps[model] = Array.isArray(r.capabilities) ? r.capabilities : null;
}
function modelHasVision() { const c = caps[state.model]; return c ? c.includes("vision") : null; }
async function checkVision() {
  await loadCaps(state.model);
  const hasImg = pendingAttachments.some((a) => a.kind === "image");
  if (hasImg && modelHasVision() === false) setStatus(`⚠ „${state.model}“ kann keine Bilder sehen. Wähle ein Vision-Modell (z. B. gemma3, qwen2.5vl, llava).`, true);
}

// ------------------------------------------------------------------ settings
async function openSettings() {
  serverConfig = await apiJson("/api/config");
  const s = state.settings;
  $("#setUrl").value = serverConfig.ollama_url || "";
  $("#setRoots").value = (serverConfig.allowed_roots || []).join("\n");
  $("#setAuto").innerHTML = "";
  for (const t of serverConfig.tools || []) {
    const l = document.createElement("label");
    l.innerHTML = `<input type="checkbox" value="${esc(t)}"${serverConfig.auto_approve.includes(t) ? " checked" : ""}> ${esc(t)}`;
    $("#setAuto").appendChild(l);
  }
  $("#setSystem").value = s.system; $("#setTemp").value = s.temperature; $("#setCtx").value = s.num_ctx; $("#setSteps").value = s.maxSteps;
  $("#settingsDialog").showModal();
}
async function saveSettings() {
  const auto = [...$("#setAuto").querySelectorAll("input:checked")].map((i) => i.value);
  const risky = auto.filter((t) => ["run_command", "write_file", "start_program", "open_path"].includes(t));
  if (risky.length && !confirm(`Achtung: ${risky.join(", ")} würden ohne Rückfrage ausgeführt. Das Modell könnte dann Dateien verändern oder Programme starten. Trotzdem speichern?`)) return;
  const roots = $("#setRoots").value.split("\n").map((x) => x.trim()).filter(Boolean);
  const r = await apiJson("/api/config", { ollama_url: $("#setUrl").value.trim(), allowed_roots: roots, auto_approve: auto });
  if (r.error) { alert(r.error); return; }
  Object.assign(state.settings, { system: $("#setSystem").value, temperature: $("#setTemp").value, num_ctx: $("#setCtx").value, maxSteps: $("#setSteps").value || 10 });
  saveState();
  $("#settingsDialog").close();
  await refreshInfo(); await loadModels();
}
async function refreshInfo() { const i = await apiJson("/api/info"); systemInfo = i.system_info || ""; }

// ------------------------------------------------------------------ init
function autoGrow() { const t = $("#input"); t.style.height = "auto"; t.style.height = Math.min(t.scrollHeight, 220) + "px"; }
$("#composer").onsubmit = (e) => { e.preventDefault(); send(); };
$("#input").addEventListener("keydown", (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); } });
$("#input").addEventListener("input", autoGrow);
$("#stopBtn").onclick = () => abortCtrl?.abort();
$("#newChat").onclick = () => { if (!busy) newChat(); };
$("#modelSelect").onchange = (e) => { state.model = e.target.value; saveState(); checkVision(); };
$("#toolsToggle").checked = state.settings.tools;
$("#thinkToggle").checked = state.settings.think;
$("#toolsToggle").onchange = (e) => { state.settings.tools = e.target.checked; saveState(); };
$("#thinkToggle").onchange = (e) => { state.settings.think = e.target.checked; saveState(); };
$("#fileInput").onchange = (e) => { addFiles(e.target.files); e.target.value = ""; };
$("#openSettings").onclick = openSettings;
$("#saveSettings").onclick = saveSettings;
$("#cancelSettings").onclick = () => $("#settingsDialog").close();
$("#input").addEventListener("paste", (e) => { const fs = [...(e.clipboardData?.files || [])]; if (fs.length) { e.preventDefault(); addFiles(fs); } });
document.addEventListener("dragover", (e) => e.preventDefault());
document.addEventListener("drop", (e) => { e.preventDefault(); addFiles(e.dataTransfer.files); });

(async function init() {
  if (!state.currentId || !current()) { if (state.chats.length) state.currentId = state.chats[0].id; else newChat(); }
  renderSidebar(); renderMessages();
  await Promise.all([loadModels(), refreshInfo()]);
})();
