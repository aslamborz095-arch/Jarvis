// JARVIS — interface : démarrage, état, conversation, voix, validations, téléphone
const $ = (id) => document.getElementById(id);
// Appli Android : stockage natif partagé entre l'interface du PC et l'interface embarquée (hors ligne)
const KV = window.JarvisAndroid?.kvGet ? { getItem: (k) => JarvisAndroid.kvGet(k) || (() => { try { return localStorage.getItem(k); } catch { return null; } })(), setItem: (k, v) => JarvisAndroid.kvSet(k, String(v)) } : null;
const ST = () => KV || localStorage;
const EMBED = location.host === "appassets.androidplatform.net";   // interface embarquée dans l'appli = pas de PC
const store = {
  get(k) { try { return ST().getItem(k) || ""; } catch { return ""; } },
  set(k, v) { try { ST().setItem(k, v); } catch {} },
};
let TOKEN = store.get("jarvis_token");
const LS = {
  get(k, d) { try { return JSON.parse(ST().getItem(k)) ?? d; } catch { return d; } },
  set(k, v) { try { ST().setItem(k, JSON.stringify(v)); } catch {} },
};
let SOLO = false;   // true = PC injoignable, le téléphone fonctionne seul

async function api(path, opts = {}) {
  if (EMBED) throw new TypeError("hors ligne");
  const json = opts.body && !(opts.body instanceof FormData);
  const r = await fetch(path, { ...opts, headers: { "X-Jarvis-Token": TOKEN, ...(json ? { "Content-Type": "application/json" } : {}) } });
  if (r.status === 401) { askToken(); throw new Error("auth"); }
  return r.json();
}
function askToken() { $("login").hidden = false; setTimeout(() => $("token").focus(), 50); }
$("t-ok").onclick = () => { TOKEN = $("token").value.trim().toUpperCase(); store.set("jarvis_token", TOKEN); $("login").hidden = true; poll(); };
$("token").onkeydown = (e) => { if (e.key === "Enter") $("t-ok").click(); };

// ---------- Mode fond d'écran : ?mode=fond (toucher l'écran = parler) ----------
const WALL = /[?&]mode=(fond|wallpaper)/.test(location.search);
if (WALL) {
  document.body.classList.add("wallpaper");
  document.addEventListener("click", (e) => { if (!e.target.closest(".modal,#reactor")) { CONV = true; startListen(); } });
}

// ---------- Mise en route : à l'ouverture, les icônes se tracent, les panneaux prennent place, la barre s'ouvre ----------
function miseEnRoute() {
  if (matchMedia("(prefers-reduced-motion:reduce)").matches || document.documentElement.classList.contains("passage") || document.referrer.startsWith(location.origin)) return;
  const T = document.querySelectorAll(".rail svg *"); T.forEach((e) => e.setAttribute("pathLength", 1));
  document.body.classList.add("arrive"); setTimeout(() => { document.body.classList.remove("arrive"); T.forEach((e) => e.removeAttribute("pathLength")); }, 2100);
}
// ---------- Démarrage ----------
(function boot() {
  if (WALL) return document.body.classList.remove("booting");
  let vu = 0; try { vu = +localStorage.jarvis_demarre || 0; localStorage.jarvis_demarre = Date.now(); } catch {}
  if (Date.now() - vu < 6 * 3600e3) { $("boot").remove(); miseEnRoute(); return document.body.classList.remove("booting"); }      // rouvert dans la journée : prêt tout de suite
  const lines = ["NOYAU NEURONAL", "MODULE VOCAL", "VISION & GESTES", "LIAISON MOBILE", "PROTOCOLES DE SÉCURITÉ"];
  const box = $("boot-lines");
  lines.forEach((l, i) => setTimeout(() => {
    const d = document.createElement("div"); d.innerHTML = `${l}<span class="okk">OK</span>`; box.appendChild(d);
  }, 160 + i * 220));
  setTimeout(() => { miseEnRoute(); document.body.classList.remove("booting"); }, 1800);
})();

// ---------- Micro : couper et remettre d'un geste ----------
$("st-wake").onclick = async () => {
  if (window._coupe === undefined) return;
  const c = $("st-wake");
  try { const r = await api("/api/ecoute", { method: "POST", body: JSON.stringify({ on: window._coupe }) }); window._coupe = r.coupe; chip("st-wake", r.coupe ? "MICRO COUPÉ" : "MICRO…", "warn"); line(r.coupe ? "Micro coupé. Jarvis n'écoute plus rien, même après un redémarrage." : "Micro remis. Dites « Hey Jarvis » dans quelques secondes.", "log"); }
  catch { c.textContent = "MICRO ?"; }
};

// ---------- Mémoire commune PC ⇄ téléphone ----------
async function sync() {
  const pend = LS.get("jarvis_pending", { notes: [], history: [] });
  if (pend.notes.length || pend.history.length) {
    await api("/api/sync", { method: "POST", body: JSON.stringify(pend) });
    LS.set("jarvis_pending", { notes: [], history: [] });
    line("Mémoire synchronisée avec le PC.", "log");
  }
  const d = await api("/api/sync");
  LS.set("jarvis_notes", d.notes || []); if (d.de) LS.set("jarvis_de", d.de); LS.set("jarvis_hist", d.history || []); LS.set("jarvis_brains", d.brains || []);
  if (d.groq_key) store.set("jarvis_groq", d.groq_key);
}
// PC éteint, redémarrage après une mise à jour, réseau coupé : cela se voit sur l'orbe, pas seulement sur une pastille
let coupe = 0;
function perdu(on) {
  if (window.FX) FX.perdu = on; if (on === !!coupe) return;
  document.body.classList.toggle("perdu", on);
  if (on) { coupe = Date.now(); reveille(); setState(""); typeOut("Je ne joins plus le PC. Je me reforme dès qu'il répond."); }
  else { const s = Math.round((Date.now() - coupe) / 1000); coupe = 0; window.FX3D?.signal?.("ok"); setState(""); typeOut(`Liaison rétablie, monsieur, après ${s < 90 ? s + " secondes" : Math.round(s / 60) + " minutes"}.`); }
}
function setSolo(on) {
  if (SOLO === on) return;
  SOLO = on; perdu(on && !window.JarvisAndroid);
  if (on) {
    chip("st-net", "AUTONOME", "warn");
    const nb = LS.get("jarvis_brains", []).length || (store.get("jarvis_groq") ? 1 : 0);
    const loc = window.JarvisAndroid?.brainStatus?.() || "";
    chip("st-brain", !netOk() && loc === "ready" ? "IA LOCALE" : nb ? nb + " IA DIRECT" : loc === "ready" ? "IA LOCALE" : "AUCUN CERVEAU", nb || loc === "ready" ? "ok" : "bad");
    if (loc.startsWith("download")) line("Cerveau hors ligne en téléchargement : " + loc.split(":")[1] + " %.", "log");
    chip("st-wake", "MICRO TEL.", "ok"); chip("st-phone", "PC HORS LIGNE", "warn");
    line("PC injoignable : mode autonome. Ce que vous dites sera ajouté à la mémoire commune au retour du PC.", "log");
  } else sync().catch(() => {});
}
function netOk() { return window.JarvisAndroid?.online ? JarvisAndroid.online() : navigator.onLine; }
// Cerveau embarqué dans le téléphone (sans réseau)
let localSeq = 0;
function localAsk(text, notes, hist) {
  if (!window.JarvisAndroid?.localAsk) return Promise.resolve({ reply: "Aucune connexion et pas de cerveau embarqué sur cet appareil, monsieur." });
  return new Promise((ok) => {
    const id = "q" + ++localSeq;
    const prev = window.onLocalReply;
    window.onLocalReply = (rid, r) => { if (rid !== id) return prev?.(rid, r); window.onLocalReply = prev;
      const add = [{ role: "user", content: text }, { role: "assistant", content: r }];
      LS.set("jarvis_hist", [...hist, ...add].slice(-30));
      const pend = LS.get("jarvis_pending", { notes: [], history: [] }); pend.history.push(...add); LS.set("jarvis_pending", pend);
      ok({ reply: r, log: ["cerveau hors ligne (téléphone)"] }); };
    JarvisAndroid.localAsk(id, "Tu es JARVIS, l'assistant personnel " + LS.get("jarvis_de", "de l'utilisateur") + ", en mode hors ligne sur son téléphone. Réponds en français, en 1 à 3 phrases, ton vif et légèrement britannique, sans markdown.\nCe que tu sais de lui :\n" +
      (notes.slice(-25).map((n) => "- " + n.note).join("\n") || "(rien)"), JSON.stringify(hist.slice(-8)), text);
  });
}
async function soloAsk(text) {
  if (!netOk()) return localAsk(text, LS.get("jarvis_notes", []), LS.get("jarvis_hist", []));
  const brains = LS.get("jarvis_brains", []);
  if (!brains.length && store.get("jarvis_groq")) brains.push({ id: "groq", base: "https://api.groq.com/openai/v1", model: "openai/gpt-oss-120b", key: store.get("jarvis_groq") });
  if (!brains.length && window.JarvisAndroid?.brainStatus?.() === "ready") return localAsk(text, LS.get("jarvis_notes", []), LS.get("jarvis_hist", []));
  if (!brains.length) return { reply: "Mode autonome impossible : ouvrez Jarvis une fois avec le PC allumé pour récupérer vos IA." };
  let bi = 0;
  const notes = LS.get("jarvis_notes", []), hist = LS.get("jarvis_hist", []);
  const d = new Date(), stamp = d.toLocaleString("fr-FR", { weekday: "long", day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
  const msgs = [{ role: "system", content: "Tu es JARVIS, l'assistant personnel " + LS.get("jarvis_de", "de l'utilisateur") + ". Le PC est éteint : tu réponds depuis son téléphone, sans accès au PC. Français, court, ton calme et légèrement britannique, pas de markdown (réponse lue à voix haute). Utilise remember pour retenir une info durable.\nCe que tu sais de lui :\n" + (notes.slice(-50).map((n) => "- " + n.note).join("\n") || "(rien)") },
    ...hist.slice(-12), { role: "user", content: `[${stamp}] ${text}` }];
  const tools = [{ type: "function", function: { name: "remember", description: "Mémorise durablement une info sur l'utilisateur.", parameters: { type: "object", properties: { note: { type: "string" } }, required: ["note"] } } }];
  const pend = LS.get("jarvis_pending", { notes: [], history: [] }), log = [];
  for (let step = 0; step < 4; step++) {
    let r = null;
    for (; bi < brains.length; bi++) {           // cascade : IA suivante si quota/crédit épuisé
      const b = brains[bi];
      try {
        r = await fetch(b.base.replace(/\/$/, "") + "/chat/completions", { method: "POST",
          headers: { Authorization: "Bearer " + b.key, "Content-Type": "application/json" },
          body: JSON.stringify({ model: b.model, messages: msgs, tools, max_tokens: 900 }) });
        if (r.ok) break;
        log.push(b.id + " indisponible (" + r.status + ") → IA suivante");
      } catch { log.push(b.id + " injoignable → IA suivante"); }
      r = null;
    }
    if (!r) return window.JarvisAndroid?.brainStatus?.() === "ready" ? localAsk(text, notes, hist) : { reply: "Aucune IA en ligne ne répond pour le moment, monsieur.", log };
    const m = (await r.json()).choices[0].message;
    msgs.push({ role: "assistant", content: m.content || "", ...(m.tool_calls ? { tool_calls: m.tool_calls } : {}) });
    if (!m.tool_calls?.length) {
      const reply = (m.content || "").trim();
      const add = [{ role: "user", content: `[${stamp}] ${text}` }, { role: "assistant", content: reply }];
      LS.set("jarvis_hist", [...hist, ...add].slice(-30));
      pend.history.push(...add); LS.set("jarvis_pending", pend);
      return { reply, log };
    }
    for (const c of m.tool_calls) {
      let note = ""; try { note = JSON.parse(c.function.arguments || "{}").note || ""; } catch {}
      if (note) { const n = { date: new Date().toISOString().slice(0, 10), note }; pend.notes.push(n); LS.set("jarvis_notes", [...notes, n]); }
      log.push("remember → " + note);
      msgs.push({ role: "tool", tool_call_id: c.id, content: "Mémorisé." });
    }
  }
  LS.set("jarvis_pending", pend);
  return { reply: "C'est noté, monsieur.", log };
}

// ---------- Horloge ----------
// Le chiffre qui change sort par le haut, le nouveau monte
function roule(e, t) {
  const C = [...t], S = [...e.children]; if (S.length !== C.length) return e.replaceChildren(...C.map((c) => { const s = document.createElement("span"); s.className = "ch"; s.textContent = c; return s; }));
  S.forEach((s, i) => { if (s.textContent === C[i]) return; s.dataset.av = s.textContent; s.dataset.ne = s.textContent = C[i]; s.classList.remove("tour"); void s.offsetWidth; s.classList.add("tour"); });
}
let sonne = -1;
function tick() {
  const d = new Date();
  roule($("clock"), d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }));
  $("sec").textContent = String(d.getSeconds()).padStart(2, "0");
  if (!d.getMinutes() && d.getSeconds() < 3 && sonne !== d.getHours()) { sonne = d.getHours(); if ((window.FX?.state || "idle") === "idle" && !document.body.matches(".scene,.booting,.urgence") && !(d.getMonth() === 0 && d.getDate() === 1 && !sonne)) { window.FX3D?.signal?.("recu"); window.FX3D?.ecrit?.(sonne ? sonne + " h" : "minuit", 3600); } }      // à chaque heure pile, l'orbe l'écrit
  $("date").textContent = d.toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" }).toUpperCase();
}
setInterval(tick, 1000); tick();

// ---------- État ----------
function bar(id, v, hot = 85) {
  const b = $("bar-" + id); if (!b) return;
  b.style.width = (v ?? 0) + "%"; b.classList.toggle("hot", v != null && v >= hot);
  $("v-" + id).textContent = v == null ? "--" : Math.round(v) + "%";
}
function chip(id, text, cls) { const c = $(id); c.textContent = text; c.className = "chip " + cls; }
async function poll() {
  try {
    const s = await api("/api/status"); lastStatus = s; setSolo(false);
    // Veille de l'animation : sur le PC lui-même, écran verrouillé ou inactif > 3 min → 4 images/s (processeur libéré)
    const f = s.focus || {}, local = /^(127\.0\.0\.1|localhost)$/.test(location.hostname);
    window.FX_SLEEP = local && (f.app === "Écran verrouillé" || (f.idle || 0) > 180);
    // Nouvelle version installée : l'interface se recharge seule (si personne n'est en train de parler/écrire)
    if (s.version) {
      if (window.__ver && window.__ver !== s.version && (window.FX?.state || "idle") === "idle" && !document.activeElement?.value) location.reload();
      window.__ver = s.version;
    }
    bar("cpu", s.cpu); bar("ram", s.ram); bar("bat", s.battery, 101);
    window.FX && FX.pushCpu(s.cpu);
    chip("st-net", s.online ? "EN LIGNE" : "HORS LIGNE", s.online ? "ok" : "warn");
    const live = (s.brains || []).filter((b) => b.status === "ok");
    chip("st-brain", s.claude ? "CLAUDE" : live.length ? live[0].name.toUpperCase() + (live.length > 1 ? " +" + (live.length - 1) : "") : s.local ? "LOCAL" : "AUCUN CERVEAU", s.claude || live.length ? "ok" : s.local ? "warn" : "bad");
    window._coupe = !!s.wake_off; $("st-wake").title = s.wake_off ? "Micro coupé. Toucher pour écouter de nouveau." : "Toucher pour couper le micro."; $("st-wake").setAttribute("aria-label", $("st-wake").title);
    chip("st-wake", s.wake_off ? "MICRO COUPÉ" : s.wake_dead ? "MICRO MUET" : s.wake ? "HEY JARVIS" : "MICRO OFF", s.wake && !s.wake_dead ? "ok" : "warn");
    if (s.wake_dead && !window._deadSaid) { window._deadSaid = 1; line("Le micro du PC ne capte rien : branchez un micro ou un casque (je bascule dessus automatiquement).", "log"); }
    $("ver").textContent = (s.version ? "Version " + s.version : "") + "  ·  " + (s.update || "").toUpperCase();
  } catch (e) { if (e.message !== "auth") setSolo(true); }
}
setInterval(poll, 5000); poll();
["pointermove", "keydown", "touchstart"].forEach((e) => addEventListener(e, () => { window.FX_SLEEP = false; }, { passive: true }));

async function pollPhone() {
  if (SOLO) return {};
  try {
    const p = await api("/api/phone");
    chip("st-phone", p.connected ? "MOBILE" : "MOBILE OFF", p.connected ? "ok" : "warn");
    bar("pbat", p.connected ? p.battery : null, 101);
    $("ph-status").textContent = p.connected ? `Connecté : ${p.model || p.device} — batterie ${p.battery ?? "?"} %` : "Aucun téléphone associé.";
    return p;
  } catch { return {}; }
}
setInterval(pollPhone, 20000); pollPhone();

// ---------- Fil de conversation ----------
function line(text, cls = "") {
  const el = document.createElement("div");
  el.className = "line " + cls; el.textContent = text;
  el.dataset.who = cls === "user" ? "VOUS" : "JARVIS";
  $("feed").appendChild(el);
  while ($("feed").children.length > 40) $("feed").firstChild.remove();
  $("feed").scrollTop = 1e9;
}
function choix(titre, texte, detail, boutons, envoyer) {      // proposition avec deux boutons : texte, raison, action
  const el = document.createElement("div"), p = (t, c) => { const n = document.createElement("p"); n.textContent = t; n.className = c; el.appendChild(n); return n; };
  el.className = "line choix"; el.dataset.who = titre;
  p(titre, "quoi"); p(texte, "texte"); if (detail) p(detail, "detail");
  const bas = document.createElement("div"); bas.className = "actions"; el.appendChild(bas);
  boutons.forEach(([lab, ok]) => {
    const b = document.createElement("button"); b.textContent = lab; b.className = ok ? "oui" : "non";
    b.onclick = async () => {
      if (!ok) { el.remove(); envoyer(false).catch(() => {}); return; }
      bas.textContent = "En cours…";
      try { bas.textContent = (await envoyer(true)).reply; } catch { bas.textContent = "Échec. Réessayez plus tard."; }
    };
    bas.appendChild(b);
  });
  $("feed").appendChild(el); $("feed").scrollTop = 1e9;
}
function suggestCard(e) {
  choix("Proposition", e.text, e.why, [["Lancer", true], ["Ignorer", false]], (ok) => api("/api/suggest", { method: "POST", body: JSON.stringify({ key: e.key, approve: ok }) }));
}
function evolveCard(e) {
  choix("Amélioration testée", e.text, "", [["Activer", true], ["Écarter", false]], (ok) => api("/api/evolution/apply", { method: "POST", body: JSON.stringify({ name: e.name, approve: ok }) }));
}
const LABELS = { listening: "J'ÉCOUTE", thinking: "ANALYSE", speaking: "RÉPONSE", "": "EN VEILLE" };
// Un texte se décode : les lettres défilent puis se fixent de gauche à droite (état, titre d'une fiche)
const CHIFFRE = "ABCDEFGHJKLMNPRSTUVXYZ0123456789+/<>";
window.decode = (el, t) => {
  clearInterval(el._d); el.setAttribute("aria-label", t);
  if (document.hidden || t.length > 70 || matchMedia("(prefers-reduced-motion:reduce)").matches) { el.textContent = t; return; }
  const min = el.id !== "state", n = t.length, pas = Math.max(1, n / 11); let k = 0;
  const image = () => { k += pas; el.textContent = k >= n ? t : t.slice(0, Math.floor(k)) + [...t.slice(Math.floor(k), Math.floor(k + 5))].map((c) => c === " " ? c : (min ? CHIFFRE[Math.random() * CHIFFRE.length | 0].toLowerCase() : CHIFFRE[Math.random() * CHIFFRE.length | 0])).join(""); if (k >= n) clearInterval(el._d); };
  image(); el._d = setInterval(image, 34);
};
function setState(s, label) {
  document.body.classList.remove("listening", "thinking", "speaking");
  if (s) { document.body.classList.add(s); reveille(); }
  if (window.FX) FX.state = s || "idle";
  const t = label || (!s && coupe ? "LIAISON PERDUE" : !s && window.FX?.urgence ? "URGENCE" : LABELS[s]) || "EN VEILLE";
  const change = $("state").dataset.text !== t; if (change) { $("state").classList.remove("neuf"); void $("state").offsetWidth; $("state").classList.add("neuf"); }
  $("state").dataset.text = t; if (change) decode($("state"), t);
}

// ---------- Écriture animée des réponses (écran d'accueil) ----------
let typer = null;
function typeOut(text, userText) {
  const el = $("say"); clearInterval(typer);
  el.innerHTML = ""; el.classList.add("typing");
  if (userText) { const u = document.createElement("span"); u.className = "u"; u.textContent = "« " + userText + " »"; el.appendChild(u); }
  const t = document.createTextNode(""); el.appendChild(t);
  if (CALME || document.hidden) { t.data = text; return el.classList.remove("typing"); }
  const M = text.match(/\s*\S+/g) || [text], pas = Math.max(1, Math.round(M.length / 45)); let i = 0;      // deux secondes au plus, même pour un long texte
  const mot = () => { i += pas; encre(t, M.slice(0, i).join("")); if (i >= M.length) { clearInterval(typer); el.classList.remove("typing"); } };
  mot(); typer = setInterval(mot, 44);
}
// Chaque mot arrive en lumière, puis rejoint le texte : un seul nœud reste, celui que la voix éclaire phrase par phrase
function encre(n, texte) {
  const S = []; for (let e = n.nextSibling; e?.className === "mot"; e = e.nextSibling) S.push(e);
  const vu = n.data + S.map((e) => e.textContent).join(""), vide = n.data === "…" || !vu;
  if (CALME || document.hidden || (!vide && !texte.startsWith(vu)) || texte === "…") { S.forEach((e) => e.remove()); n.data = texte; return; }
  if (vide) n.data = "";
  let ici = S.at(-1) || n; const neufs = texte.slice(vide ? 0 : vu.length).match(/\s*\S+\s*?|\s+$/g) || [];
  neufs.forEach((m, i) => {
    const e = document.createElement("span"); e.className = "mot"; e.textContent = m; e.style.animationDelay = Math.min(i, 14) * 24 + "ms"; ici.after(e); ici = e;
    e.onanimationend = () => { e.fini = 1; for (let p = n.nextSibling; p?.className === "mot" && p.fini; p = n.nextSibling) { n.data += p.textContent; p.remove(); } };
  });
}
let lastAsked = "", lastWake = "";

// ---------- Idées sous l'orbe : une selon l'heure, deux au hasard ----------
(() => {
  const h = new Date().getHours(), T = h >= 5 && h < 12 ? [["Le point du jour", "Fais-moi le point"], ["Mes rappels", "Quels sont mes rappels ?"]] : h < 18 && h >= 12 ? [["Météo de demain", "Quel temps fera-t-il demain ?"], ["À faire", "Qu'est-ce que j'ai à faire ?"]] : [["À faire demain", "Qu'ai-je à faire demain ?"], ["Ce soir à la télé", "Qu'y a-t-il ce soir à la télé ?"]];
  const P = [["Une carte d'anniversaire", "Fais une carte d'anniversaire"], ["Rapport d'incident", "Fais un rapport d'incident"], ["Réviser le SSIAP", "Fais-moi des fiches de révision SSIAP"], ["Offres en Valais", "Cherche des offres d'emploi de sécurité en Valais"], ["Essence la moins chère", "Où est l'essence la moins chère ?"],
    ["Lancer un tabata", "Lance un tabata"], ["Mes projets", "Où en sont mes projets ?"], ["Préparer mon départ", "Prépare mon départ en Suisse"], ["Choisir entre deux offres", "Fais-moi un tableau pour comparer deux offres d'emploi"], ["Un circuit de 20 min", "Donne-moi un circuit training de 20 minutes"], ["Dernières nouvelles", "Quelles sont les actualités ?"], ["Un studio à Sion", "Cherche un studio à Sion"]];
  const tire = (l) => l.splice(Math.floor(Math.random() * l.length), 1)[0], z = document.createElement("div"); z.className = "idees";
  [tire(T), tire(P), tire(P)].forEach(([nom, q]) => { const b = document.createElement("button"); b.type = "button"; b.textContent = nom; b.title = q; b.onclick = () => send(q); z.appendChild(b); });
  $("hint").appendChild(z);
})();

// ---------- Un fil de lumière part de ce que l'on vise, et l'orbe en dessine le sujet ----------
(() => {
  const F = $("fil"); if (!F || matchMedia("(prefers-reduced-motion:reduce)").matches) return; let att = 0, ou = null;
  const SUJET = { "Créations": "dessine", "Aujourd'hui": "agenda", "Atelier 3D": "3d", "Téléphone": "telephone" };
  const lie = (b) => {
    const r = b.getBoundingClientRect(), o = $("reactor").getBoundingClientRect(), x = o.left + o.width / 2, y = o.top + o.height / 2, R = o.width * 0.44; if (!r.width || R < 30) return;
    const cote = !!b.closest(".rail"), ax = cote ? r.right : r.left + r.width / 2, ay = cote ? r.top + r.height / 2 : r.top, n = Math.hypot(ax - x, ay - y) || 1;
    let dx = (ax - x) / n, dy = (ay - y) / n; if (!cote) { dx *= 1.5; dy = Math.sqrt(Math.max(0, 1 - Math.min(0.94, dx * dx))); dx = Math.max(-0.97, Math.min(0.97, dx)); }      // arrive par le flanc, sans traverser le texte sous l'orbe
    const bx = x + dx * R, by = y + dy * R, c = cote ? `C${ax + (bx - ax) * 0.6} ${ay} ${bx - R * 0.5} ${by} ${bx} ${by}` : `C${ax} ${ay - (ay - by) * 0.45} ${bx + dx * (ay - by) * 0.55} ${by + (ay - by) * 0.42} ${bx} ${by}`;
    for (const p of F.children) p.setAttribute("d", `M${ax} ${ay}${c}`); F.classList.remove("vu"); void F.getBoundingClientRect(); F.classList.add("vu");
    if (!document.body.matches(".thinking,.speaking,.listening,.scene")) window.FX3D?.sujet?.(SUJET[b.dataset.nom] || b.title || b.dataset.nom || b.textContent); window.FX3D?.signal?.("touche");
  };
  const cible = (e) => e.target.closest?.(".idees button,.rail .tool"), fin = () => { clearTimeout(att); ou = null; F.classList.remove("vu"); };
  for (const ev of ["pointerover", "focusin"]) addEventListener(ev, (e) => { const b = cible(e); if (b === ou) return; fin(); if (!b || e.type === "focusin" && !b.matches(":focus-visible")) return; ou = b; att = setTimeout(() => lie(b), 110); });
  addEventListener("pointerdown", (e) => { const b = cible(e); if (b && e.pointerType === "touch") { ou = b; lie(b); setTimeout(fin, 900); } }); addEventListener("focusout", fin); document.addEventListener("pointerleave", fin);
  addEventListener("click", (e) => { if (cible(e)) setTimeout(fin, 350); }); addEventListener("resize", fin);
})();

// ---------- Mode ambiant : trois minutes sans geste, l'interface s'efface, l'orbe reste avec l'heure et l'essentiel ----------
let geste = Date.now(), heureV = 0;
function reveille() {
  geste = Date.now(); if (!document.body.classList.contains("repos")) return;
  document.body.classList.remove("repos"); clearInterval(heureV); clearInterval(reveV); window.FX3D?.suivre?.(); window.FX3D?.signal?.("recu");
}
function endort() {
  if (document.body.matches(".repos,.scene,.wallpaper,.booting,.listening,.thinking,.speaking") || CONV || $("input").value || document.querySelector(".modal:not([hidden])") || (rec || srec)) return;
  const v = $("veille"), n = (e) => (e?.textContent || "").replace(/\s+/g, " ").trim(), m = $("meteo"), r = document.querySelector("#agenda p");
  const h = () => { const d = new Date(); v.children[0].textContent = d.toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }); v.children[1].textContent = d.toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" }); };
  h(); clearInterval(heureV); heureV = setInterval(h, 5000);
  v.children[2].textContent = [m.hidden ? "" : [m.querySelector("b"), m.querySelector("b + div")].map(n).filter(Boolean).join(", "), r ? "Prochain rappel : " + [n(r.querySelector("i")), n(r).slice(n(r.querySelector("i")).length)].filter(Boolean).join(" ") : ""].filter(Boolean).join("   ·   ");
  document.body.classList.add("repos"); window.FX3D?.suivre?.(); clearInterval(reveV); reveV = setInterval(() => window.FX3D?.reve?.(), 40000);
}
var reveV = 0;
for (const e of ["pointermove", "pointerdown", "keydown", "wheel", "touchstart"]) addEventListener(e, reveille, { passive: true });
setInterval(() => { if (Date.now() - geste > 180000 && !document.hidden) endort(); }, 5000);

// Chaque toucher laisse un anneau de lumière ; dans le vide, le sol ondule aussi
addEventListener("pointerdown", (e) => {
  if (e.button || matchMedia("(prefers-reduced-motion:reduce)").matches || e.target.closest?.("iframe,input,textarea,select,.modal,#stage")) return;
  const b = e.target.closest?.("button,a"), o = document.createElement("i"); o.className = "onde" + (b ? " petit" : ""); o.style.transform = `translate(${e.clientX}px,${e.clientY}px)`; document.body.append(o); setTimeout(() => o.remove(), 700);
  if (!b) window.FX3D?.vague?.();
}, { passive: true });

// Le ciel du fond suit l'heure : aube, jour, crépuscule, nuit
(function ciel() { const h = new Date().getHours(); document.body.dataset.ciel = h >= 6 && h < 9 ? "aube" : h >= 9 && h < 17 ? "jour" : h >= 17 && h < 21 ? "soir" : "nuit"; setTimeout(ciel, 600000); })();

// ---------- Conversation mains libres ----------
let CONV = false;
$("btn-talk").onclick = () => {
  CONV = !CONV; $("btn-talk").classList.toggle("on", CONV);
  if (CONV) { typeOut("Je vous écoute, monsieur."); startListen(); } else stopListen();
};
window.jarvisAssist = () => { CONV = true; $("btn-talk").classList.add("on"); if (!rec && !srec) startListen(); };
function nextTurn() { if (CONV && !rec && !srec) setTimeout(() => CONV && startListen(), 350); }

// ---------- L'orbe bat avec la vraie voix, et la phrase dite s'éclaire ----------
// Le son n'est jamais détourné : on lit une copie du fichier audio, calée sur l'avancement de la lecture.
let suivi = 0;
const CALME = matchMedia("(prefers-reduced-motion:reduce)").matches, nu = (t) => t.toLowerCase().normalize("NFD").replace(/[^a-z0-9]/g, "");
function finLecture() {
  clearInterval(suivi); suivi = 0; FX.voix = null; document.body.classList.remove("suit"); window.CSS?.highlights?.delete("dit");
  document.querySelectorAll("#s-corps .dit").forEach((e) => e.classList.remove("dit"));
}
function eclaire(phrase) {
  const p = phrase.trim(); if (p.length < 6) return;
  const n = [...$("say").childNodes].findLast((x) => x.nodeType === 3), i = n ? n.data.indexOf(p) : -1;
  if (i >= 0 && window.Highlight && CSS.highlights) { const r = new Range(); r.setStart(n, i); r.setEnd(n, i + p.length); CSS.highlights.set("dit", new Highlight(r)); document.body.classList.add("suit"); }
  if ($("stage").hidden) return;
  const cle = nu(p).slice(0, 26), e = [...document.querySelectorAll("#s-corps li,#s-corps .s-p")].find((x) => nu(x.textContent).includes(cle));
  if (!e || e.classList.contains("dit")) return;
  document.querySelectorAll("#s-corps .dit").forEach((x) => x.classList.remove("dit"));
  e.classList.add("dit"); e.scrollIntoView({ block: "nearest", behavior: CALME ? "auto" : "smooth" });
}
function suivreVoix(son, blob, texte) {
  finLecture(); if (!window.FX) return;
  const L = []; let c = 0, dite = -1, env = null; for (const [p] of texte.matchAll(/[^.!?\n]+[.!?]*\s*|\n/g)) { L.push([c, p]); c += p.length; }
  blob.arrayBuffer().then((b) => new OfflineAudioContext(1, 1, 22050).decodeAudioData(b)).then((b) => {      // volume de la voix, 30 fois par seconde
    const d = b.getChannelData(0), pas = Math.floor(b.sampleRate / 30), e = new Float32Array(Math.ceil(d.length / pas)); let m = 0.01;
    for (let i = 0; i < e.length; i++) { let s = 0, n = 0; for (let k = i * pas; k < Math.min(d.length, (i + 1) * pas); k += 4) { s += d[k] * d[k]; n++; } e[i] = Math.sqrt(s / (n || 1)); if (e[i] > m) m = e[i]; }
    for (let i = 0; i < e.length; i++) e[i] = Math.pow(e[i] / m, 0.7); env = e;
  }).catch(() => {});
  let tours = 0;
  suivi = setInterval(() => {
    if (son.ended || (son.paused && ++tours > 90)) return finLecture();      // 3 s de grâce : la lecture peut tarder à partir
    if (son.paused) { FX.voix = null; return; }
    const t = son.currentTime; if (env) FX.voix = env[Math.floor(t * 30)] || 0;
    if (!(son.duration > 0) || !c) return;
    const o = (t / son.duration) * c; let i = L.length - 1; while (i > 0 && L[i][0] > o) i--;
    if (i !== dite && L[i][1].trim().length >= 6) { dite = i; eclaire(L[i][1]); }
  }, 33);
}

// ---------- Voix (sortie) : voix neuronale du serveur, secours voix du navigateur ----------
let player = null;
function speakBrowser(text) {
  if (window.JarvisAndroid?.speak) {            // appli Android : voix native du téléphone (marche hors ligne)
    setState("speaking");
    window.onAndroidSpoken = () => { setState(""); nextTurn(); };
    return JarvisAndroid.speak(text);
  }
  if (!("speechSynthesis" in window)) return setState("");
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance(text);
  u.lang = "fr-FR"; u.rate = 1.02; u.pitch = 0.85;
  const v = speechSynthesis.getVoices().filter((v) => v.lang.startsWith("fr"));
  u.voice = v.find((x) => /Henri|Paul|Thomas|Male|Homme|Claude/i.test(x.name)) || v[0] || null;
  u.onstart = () => setState("speaking");
  u.onend = () => { setState(""); nextTurn(); };
  speechSynthesis.speak(u);
}
async function speak(text) {
  if (!text) return setState("");
  window.speechSynthesis?.cancel(); player?.pause(); window.JarvisAndroid?.stopSpeak?.();
  setState("");      // le travail est fini ; « réponse » s'affiche quand la voix part vraiment (sinon l'orbe restait en « écriture »)
  if (SOLO) return speakBrowser(text);
  try {
    const r = await fetch("/api/tts?t=" + encodeURIComponent(text.slice(0, 1500)), { headers: { "X-Jarvis-Token": TOKEN } });
    if (!r.ok) throw 0;
    const son = await r.blob(); player = new Audio(URL.createObjectURL(son));
    player.onplay = () => { setState("speaking"); suivreVoix(player, son, text.slice(0, 1500)); };
    player.onended = () => { finLecture(); setState(""); nextTurn(); };
    await player.play();
  } catch { speakBrowser(text); }
}
window.speechSynthesis?.getVoices();

// ---------- Ordres ----------
const ACTIONS = { duplicates_clean: "Mettre à la corbeille les copies en trop : celles de Téléchargements, du Bureau, ou nommées « (1) ». Un exemplaire de chaque fichier est gardé, et la corbeille permet de revenir en arrière", close_app: "Fermer un programme, sans le forcer", pdf_sign: "Poser votre signature sur une copie de ce PDF", screen_task: "Piloter l'écran du PC (souris et clavier)", run_command: "Exécuter une commande sur le PC", write_file: "Écrire un fichier", gmail_send: "Envoyer un mail", calendar_delete: "Supprimer un rendez-vous",
  phone_sms: "Préparer un SMS", call_phone: "Appeler", pc_power: "Éteindre, redémarrer ou mettre en veille le PC", organize_folder: "Ranger un dossier", mcp_add: "Brancher un connecteur", evolution_apply: "Activer une amélioration" };
// Une réponse qui tient en un nombre s'écrit dans l'orbe
function enOrbe(t) {
  if (/^Bonne année 20\d\d/.test(t)) return window.FX3D?.fete?.(t.match(/20\d\d/)[0]);
  if (t.length > 95 || /minut|rappel|erreur|\n/i.test(t)) return;
  const n = t.match(/-?\d[\d\u202f\u00a0 ]*(?:,\d+)?(?: ?(?:€|%|°C|km|kg|h(?: ?\d\d)?)(?![a-zà-ÿ]))?/gi) || [];
  if (n.length === 1 && !/ arrive dans /.test(t)) window.FX3D?.ecrit?.(n[0].trim().replace("°C", "°"));
}
// Premier janvier : un feu d'artifice, une seule fois par an et par appareil
function nouvelAn() {
  const d = new Date(), a = String(d.getFullYear()); if (d.getMonth() || d.getDate() !== 1 || document.hidden || live.on || document.body.classList.contains("scene") || !$("stage").hidden) return;
  try { if (localStorage.jarvis_fete === a) return; localStorage.jarvis_fete = a; } catch { return; }
  window.FX3D?.fete?.(a); if (!document.body.classList.contains("repos")) typeOut(`Bonne année ${a}, monsieur.`);
}
setTimeout(nouvelAn, 9000); setInterval(nouvelAn, 5000);
function handle(res, voice = true) {
  if (/minut(?:eur|erie)|rappel|^Interface en /i.test(res.reply || "")) setTimeout(() => window.Scene?.jour?.(), 150);      // l'anneau du minuteur apparaît tout de suite
  (res.log || []).forEach((l) => line("› " + l.replace(/(?:[A-Za-z]:)?[\\\/][^\n]*[\\\/](?=[^\\\/\n]+\.\w{2,5}\b)/g, ""), "log"));
  if (res.confirm) {
    live.on = false;
    const c = res.confirm;
    const a = c.args || {};
    $("cbody").textContent = c.tool === "create_skill"
      ? `NOUVELLE COMPÉTENCE : ${a.name}\n${a.description || ""}\n\n${(a.code || "").slice(0, 4000)}`
      : `${ACTIONS[c.tool] || c.tool.replace(/_/g, " ")}\n\n` + (a.command || a.goal || a.path || a.to || a.event_id || a.name || Object.entries(a).map(([k, v]) => `${k} : ${typeof v === "string" ? v : JSON.stringify(v)}`).join("\n").slice(0, 900)) +
        (a.subject ? "\nObjet : " + a.subject : "") + (a.content || a.body ? "\n\n" + (a.content || a.body).slice(0, 1500) : "");
    $("confirm").hidden = false;
    $("c-yes").onclick = () => decide(c.id, true);
    $("c-no").onclick = () => decide(c.id, false);
    setState("", "EN ATTENTE");
    if (voice) speak("J'ai besoin de votre autorisation.");
    return;
  }
  line(res.reply || "…");
  if (live.on) liveEnd(res.reply || "…"); else typeOut(res.reply || "…", lastAsked);
  window.Scene?.reponse(res, lastAsked); enOrbe(res.reply || "");
  if (voice === "streamed") return sayDone(res.reply || "");
  if (voice) speak(res.reply || ""); else { setState(""); nextTurn(); }
}

// ---------- Réponse en direct : texte affiché au fur et à mesure + voix phrase par phrase ----------
const live = { on: false, node: null, buf: "", said: 0, q: [], busy: false, done: false, failed: false, gen: 0 };
const clean = (t) => t.replace(/\*\*|__|`+/g, "").replace(/^#+\s*/gm, "").replace(/^\s*[-*•]\s+/gm, "");
function liveStart(userText) {
  const el = $("say"); clearInterval(typer);
  el.innerHTML = ""; el.classList.add("typing");
  if (userText) { const u = document.createElement("span"); u.className = "u"; u.textContent = "« " + userText + " »"; el.appendChild(u); }
  live.node = document.createTextNode("…"); el.appendChild(live.node);
  Object.assign(live, { on: true, buf: "", said: 0, q: [], busy: false, done: false, failed: false, gen: live.gen + 1 });
  player?.pause(); window.speechSynthesis?.cancel();
}
function liveAdd(piece) {
  live.buf += piece; encre(live.node, clean(live.buf).trimEnd());
  $("say").scrollTop = 1e9;
  for (let m; (m = live.buf.slice(live.said).match(/^[\s\S]*?[.!?…:](?=\s)|^[\s\S]*?\n/)); ) {   // phrase complète → voix tout de suite
    live.said += m[0].length;
    if (clean(m[0]).trim().length > 1) sayQueue(clean(m[0]).trim());
  }
}
function liveReset() {
  live.buf = ""; live.said = 0; live.q = []; live.gen++; live.busy = false;
  if (live.node) encre(live.node, "…");
  player?.pause();
}
function liveEnd(text) {
  live.on = false; if (live.node) encre(live.node, text);
  $("say").classList.remove("typing");
}
function sayQueue(sentence) { if (!live.failed) { live.q.push(sentence); sayNext(); } }
function sayDone(full) {   // fin du flux : dernière phrase, puis retour à l'écoute quand tout est dit
  const rest = clean(live.buf.slice(live.said)).trim();
  if (!live.buf.trim()) return speak(full);   // rien reçu en direct (réponse instantanée…) : voix classique
  live.done = true;
  if (live.failed) return speakBrowser(full);
  if (rest) sayQueue(rest); else sayNext();
}
async function sayNext() {
  if (live.busy) return;
  if (!live.q.length) { finLecture(); if (live.done) { live.done = false; setState(""); nextTurn(); } return; }
  live.busy = true; const g = live.gen;
  const text = live.q.shift();
  const next = live.q[0];
  try {
    const blob = await ttsBlob(text);
    if (next) ttsBlob(next).catch(() => {});   // préchargement de la phrase suivante
    if (g !== live.gen) return;
    await new Promise((ok) => {
      player = new Audio(URL.createObjectURL(blob));
      player.onplay = () => { setState("speaking"); suivreVoix(player, blob, text); };
      player.onended = player.onpause = player.onerror = ok;
      player.play().catch(ok);
    });
  } catch {   // voix du serveur indisponible : voix du navigateur à la fin
    live.failed = true; live.q = []; live.busy = false;
    if (live.done) speakBrowser(clean(live.buf));
    return;
  }
  if (g !== live.gen) return;
  live.busy = false; sayNext();
}
const ttsCache = new Map();
function ttsBlob(text) {
  if (!ttsCache.has(text)) {
    ttsCache.set(text, fetch("/api/tts?t=" + encodeURIComponent(text.slice(0, 1500)), { headers: { "X-Jarvis-Token": TOKEN } })
      .then((r) => { if (!r.ok) throw 0; return r.blob(); }));
    while (ttsCache.size > 12) ttsCache.delete(ttsCache.keys().next().value);
  }
  return ttsCache.get(text);
}
const TOOL_FR = { attente_ia: "ATTENTE QUOTA", web_search: "RECHERCHE WEB", fetch_url: "LECTURE PAGE", deep_research: "RECHERCHE", read_file: "LECTURE FICHIER",
  python_run: "CALCUL", create_document: "DOCUMENT", create_decision: "COMPARATEUR", departure_page: "DÉPART", posts_page: "PUBLICATIONS", name_ideas: "NOMS ET ADRESSES", pc_slow: "ÉTAT DU PC", photo_collage: "COLLAGE", create_calendar: "CALENDRIER", create_letter: "LETTRE", create_planner: "PLANNER", exercise_show: "EXERCICE", poster_course: "AFFICHE", playlist_page: "PLAYLIST", challenge_page: "DÉFI", ride_page: "BALADE", income_plan: "REVENUS", characters_page: "PERSONNAGES", room_plan: "PLAN", wrestling_scoreboard: "TABLEAU DE MARQUE", create_book_cover: "COUVERTURE", planner_photos: "IMAGES DE VENTE", planner_listing: "ANNONCE ETSY", sleep_plan: "SOMMEIL", job_offer_check: "ANALYSE DE L'OFFRE", year_review: "BILAN DE L'ANNÉE", pc_security: "SÉCURITÉ DU PC", duplicates_report: "DOUBLONS", duplicates_clean: "NETTOYAGE", close_app: "FERMETURE", pdf_sign: "SIGNATURE", signature_page: "SIGNATURE", video_edit: "MONTAGE VIDÉO", interface_color: "COULEUR", print_cost: "PRIX DE LA PIÈCE", compare_documents: "COMPARAISON", teleprompter_show: "PROMPTEUR", psycho_tests: "TESTS", emergency_guide: "URGENCE", phrases_show: "PHRASES UTILES", profit_page: "RENTABILITÉ", handover_page: "RELÈVE", handover_add: "RELÈVE", cpr_show: "MASSAGE CARDIAQUE", fire_drill: "EXERCICE INCENDIE", swiss_budget: "BUDGET SUISSE", interview_practice: "ENTRETIEN ORAL", session_show: "SÉANCE GUIDÉE", mechanism_show: "ANIMATION", visit_page: "FICHE DE VISITE", menu_page: "MENUS", menu_shopping: "COURSES", posts_plan: "PLAN DE PUBLICATION", document_edit: "RETOUCHE", create_chart: "GRAPHIQUE", create_quiz: "QUIZ", create_mindmap: "CARTE MENTALE", create_timeline: "FRISE", create_cv: "CV", create_incident_report: "RAPPORT", create_receipt: "REÇU", create_label: "ÉTIQUETTE", create_budget: "BUDGET", create_program: "PROGRAMME", create_sign: "PANNEAU", goals_page: "OBJECTIFS", goals_add: "OBJECTIFS", clients_page: "CLIENTS", client_log: "CLIENTS", writing_page: "ÉCRITURE", writing_log: "ÉCRITURE", hours_page: "HEURES", hours_log: "HEURES", shopping_page: "COURSES", shopping_add: "COURSES", training_page: "ENTRAÎNEMENT", training_log: "ENTRAÎNEMENT", maintenance_page: "ENTRETIEN", maintenance_log: "ENTRETIEN", applications_page: "CANDIDATURES", application_add: "CANDIDATURE", create_card: "CARTE", create_flashcards: "FICHES", create_goal: "OBJECTIF", create_week_plan: "PLANNING", create_checklist: "LISTE", create_flowchart: "SCHÉMA", facture_create: "FACTURE", generate_image: "IMAGE", create_webpage: "SITE", create_app: "APPLI", create_visual: "VISUEL", create_presentation: "PRÉSENTATION", creation_edit: "MODIFICATION", create_video: "VIDÉO", create_3d_model: "MODÈLE 3D", memory_search: "MÉMOIRE", skill_get_weather: "MÉTÉO" };
async function askLive(text, form) {   // form : photo (FormData) ; sinon message texte
  if (EMBED) throw new TypeError("hors ligne");
  if (form) form.append("live", "1");
  const r = await fetch(form ? "/api/image" : "/api/chat_stream", { method: "POST",
    headers: { "X-Jarvis-Token": TOKEN, ...(form ? {} : { "Content-Type": "application/json" }) },
    body: form || JSON.stringify({ message: text }) });
  if (r.status === 401) { askToken(); throw new Error("auth"); }
  const ct = r.headers.get("content-type") || "";
  if (!form && (r.status === 404 || !r.body)) return { res: await api("/api/chat", { method: "POST", body: JSON.stringify({ message: text }) }) };   // ancien serveur
  if (!ct.includes("ndjson") || !r.body) return { res: await r.json() };
  liveStart(text);
  const rd = r.body.getReader(), dec = new TextDecoder();
  let pend = "", res = null;
  while (!res) {
    const { value, done } = await rd.read();
    if (done) break;
    pend += dec.decode(value, { stream: true });
    let i;
    while ((i = pend.indexOf("\n")) >= 0) {
      const l = pend.slice(0, i); pend = pend.slice(i + 1);
      if (!l.trim()) continue;
      let e; try { e = JSON.parse(l); } catch { continue; }
      if (e.t === "delta") { if (!live.buf) setState("thinking", "RÉPONSE"); liveAdd(e.text); }
      else if (e.t === "reset") liveReset();
      else if (e.t === "tool") { window.FX3D?.outil?.(); setState("thinking", TOOL_FR[e.name] || e.name.replace(/_/g, " ").toUpperCase()); }
      else if (e.t === "stage") setState("thinking", e.label);
      else if (e.t === "carte") window.Scene?.carte(e.carte);
      else if (e.t === "done") res = e.res;
    }
  }
  if (!res) throw new Error("réponse interrompue");
  return { res, streamed: true };
}
async function decide(id, approve) {
  $("confirm").hidden = true; setState("thinking", "EXÉCUTION");
  try { handle(await api("/api/confirm", { method: "POST", body: JSON.stringify({ id, approve }) })); }
  catch (e) { line("Erreur : " + e.message); window.FX3D?.signal?.("ko"); setState(""); }
}
// La question part de la barre et entre dans l'orbe, qui la reçoit : une étincelle et sa traîne
function envol() {
  const a = document.querySelector(".barre")?.getBoundingClientRect(), b = $("reactor").getBoundingClientRect();
  if (!a?.width || document.hidden || !document.body.animate || matchMedia("(prefers-reduced-motion:reduce)").matches) return;
  const x0 = a.left + a.width * .3, y0 = a.top + a.height / 2, x1 = b.left + b.width / 2, y1 = b.top + b.height / 2, cx = x0 + (x1 - x0) * .1 - 60, cy = y0 + (y1 - y0) * .55;
  const pos = [...Array(13)].map((_, i) => { const t = i / 12, u = 1 - t; return [u * u * x0 + 2 * u * t * cx + t * t * x1, u * u * y0 + 2 * u * t * cy + t * t * y1, t]; });
  for (let k = 0; k < 10; k++) {
    const e = document.createElement("i"); e.className = "envol"; document.body.append(e);
    e.animate(pos.map(([x, y, t]) => ({ transform: `translate(${x}px,${y}px) scale(${(1 - k * .08) * (1 - t * .35)})`, opacity: t > .97 ? 0 : t < .04 ? 0 : 1 - k * .095 })), { duration: 620, delay: k * 13, easing: "cubic-bezier(.45,.05,.35,1)", fill: "both" }).onfinish = () => e.remove();
  }
  setTimeout(() => window.FX3D?.signal?.("recu"), 560);
}
// La réponse précédente n'est pas effacée : ses mots se détachent et rentrent dans l'orbe
function rentre() {
  const e = $("say"), b = $("reactor").getBoundingClientRect(), n = [...e.childNodes].find((x) => x.nodeType === 3 && x.data.trim());
  if (!n || CALME || document.hidden || !b.width || document.body.classList.contains("scene") || !e.getClientRects().length) return;
  const M = [...n.data.matchAll(/\S+/g)], pas = Math.ceil(M.length / 22), r = document.createRange(), cx = b.left + b.width / 2, cy = b.top + b.height / 2, st = getComputedStyle(e), f = document.createDocumentFragment(), L = [];
  for (let i = 0; i < M.length; i += pas) {
    const q = M[Math.min(M.length - 1, i + pas - 1)]; r.setStart(n, M[i].index); r.setEnd(n, q.index + q[0].length); const p = r.getClientRects()[0]; if (!p?.width) continue;
    const s = document.createElement("i"); s.className = "retour-mot"; s.textContent = M[i][0]; s.style.cssText = `left:${p.left}px;top:${p.top}px;font:${st.font};color:${st.color}`; f.append(s); L.push([s, p]);
  }
  document.body.append(f);
  L.forEach(([s, p], i) => { const dx = cx - p.left - p.width / 2, dy = cy - p.top - p.height / 2, c = (i % 2 ? 1 : -1) * (18 + i * 2);
    s.animate([{ transform: "none", opacity: .9 }, { transform: `translate(${dx * .45 + c}px,${dy * .4}px) scale(.8)`, opacity: .75, offset: .55 }, { transform: `translate(${dx}px,${dy}px) scale(.08)`, opacity: 0 }], { duration: 560, delay: i * 11, easing: "cubic-bezier(.5,0,.7,.4)", fill: "both" }).onfinish = () => s.remove(); });
}
async function send(text) {
  text = text.trim(); if (!text) return;
  if (CONV && /^(stop|arr[eê]te|merci jarvis|c'est tout|fin de la conversation)\b/i.test(text)) {
    CONV = false; $("btn-talk").classList.remove("on"); typeOut("Très bien, monsieur."); return speak("Très bien, monsieur.");
  }
  lastAsked = text; line(text, "user"); rentre(); window.Scene?.fermer(); envol(); setState("thinking"); typeOut("…", text); setTimeout(() => window.FX3D?.sujet?.(text), 480);      // l'orbe dessine ce qu'il a compris
  try {
    if (SOLO) return handle(await soloAsk(text));
    const { res, streamed } = await askLive(text);
    handle(res, streamed && !res.confirm ? "streamed" : true);
  } catch (e) {
    live.on = false;
    if (e.message === "auth") return setState("");
    if (!SOLO && e instanceof TypeError) { setSolo(true); return handle(await soloAsk(text)); }   // PC coupé en pleine demande
    line("Erreur : " + e.message); window.FX3D?.signal?.("ko"); setState("");
  }
}
window.send = send; window.etat = () => { if ((window.FX?.state || "idle") === "idle") setState(""); };
$("input").addEventListener("input", () => window.FX3D?.signal?.("touche"));
$("form").onsubmit = (e) => { e.preventDefault(); send($("input").value); $("input").value = ""; };

// ---------- Photo : 📎 → choisir / prendre une photo ; la question tapée (facultative) l'accompagne ----------
$("btn-img").onclick = () => $("img-file").click();
$("img-file").onchange = async () => {
  const f = $("img-file").files[0]; $("img-file").value = "";
  if (!f) return;
  const q = $("input").value.trim(); $("input").value = "";
  const el = document.createElement("div"); el.className = "line user";
  const doc = !/^image\//.test(f.type) && !/\.(jpe?g|png|webp|heic)$/i.test(f.name || "");
  el.append(q || (doc ? "Document envoyé" : "Photo envoyée"));
  if (doc) el.append(" — " + f.name);
  else { const im = document.createElement("img"); im.src = URL.createObjectURL(f); im.style.cssText = "max-width:160px;max-height:160px;border-radius:6px;display:block;margin-top:4px"; el.appendChild(im); }
   $("feed").appendChild(el); $("feed").scrollTop = 1e9;
  lastAsked = q || (doc ? f.name : "Photo"); setState("thinking", "ANALYSE"); typeOut("…", lastAsked);
  const fd = new FormData(); fd.append("file", f, f.name || "photo.jpg"); fd.append("question", q);
  try { const { res, streamed } = await askLive(lastAsked, fd); handle(res, streamed && !res.confirm ? "streamed" : true); }
  catch (e) { live.on = false; line("Erreur : " + e.message); window.FX3D?.signal?.("ko"); setState(""); }
};

// ---------- Voix (entrée) : arrêt automatique quand vous vous taisez ----------
let rec = null, chunks = [], meter = null, srec = null;
function soloListen() {
  if (window.JarvisAndroid) {             // appli Android : reconnaissance vocale native du téléphone
    srec = { stop() {} }; $("btn-mic").classList.add("on"); setState("listening");
    window.onAndroidSpeech = (t) => { srec = null; $("btn-mic").classList.remove("on"); if (t) send(t); else { setState(""); nextTurn(); } };
    return JarvisAndroid.listen();
  }
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) return line("Reconnaissance vocale indisponible sur ce navigateur.");
  srec = new SR(); srec.lang = "fr-FR"; srec.interimResults = false;
  srec.onstart = () => { $("btn-mic").classList.add("on"); setState("listening"); };
  srec.onresult = (e) => send(e.results[0][0].transcript);
  srec.onerror = (e) => line("Micro : " + e.error);
  srec.onend = () => { srec = null; $("btn-mic").classList.remove("on"); if (document.body.classList.contains("listening")) { setState(""); nextTurn(); } };
  srec.start();
}
async function startListen() {
  if (srec) return srec.stop();
  if (rec) return stopListen();
  window.speechSynthesis?.cancel(); player?.pause();
  if (SOLO || window.JarvisAndroid?.available?.()) return soloListen();   // appli Android : reconnaissance Google native
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } });
    const ac = new (window.AudioContext || window.webkitAudioContext)();
    const an = ac.createAnalyser(); an.fftSize = 1024; ac.createMediaStreamSource(stream).connect(an);
    const buf = new Uint8Array(an.fftSize);
    let spoke = false, quiet = 0, t0 = Date.now(), noise = 0, peak = 0, samples = [];
    meter = setInterval(() => {
      an.getByteTimeDomainData(buf); let s = 0; for (const v of buf) s += ((v - 128) / 128) ** 2;
      const lvl = Math.sqrt(s / buf.length); peak = Math.max(peak, lvl);
      if (window.FX) FX.level = Math.min(1, lvl * 18);            // anneau visible même avec un micro faible
      if (Date.now() - t0 < 350) { samples.push(lvl); return; }      // bruit de fond (médiane)
      if (!noise) noise = samples.sort((a, b) => a - b)[samples.length >> 1] || 0.003;
      const loud = lvl > Math.max(0.008, noise * 1.8);
      if (loud) { spoke = true; quiet = 0; } else if (spoke) quiet += 50;
      if ((spoke && quiet > 1400) || Date.now() - t0 > 15000) stopListen();
    }, 50);
    const mime = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"].find((m) => window.MediaRecorder?.isTypeSupported?.(m)) || "";
    rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined); chunks = [];
    rec.ondataavailable = (e) => chunks.push(e.data);
    rec.onstop = async () => {
      clearInterval(meter); if (window.FX) FX.level = 0; ac.close();
      stream.getTracks().forEach((t) => t.stop());
      rec = null; $("btn-mic").classList.remove("on");
      if (peak < 0.003) { line("Le micro ne capte aucun son : vérifiez le micro sélectionné (Windows : Paramètres → Son → Entrée) et son volume."); CONV = false; $("btn-talk").classList.remove("on"); return setState(""); }
      if (!spoke && CONV) { setState(""); return nextTurn(); }
      const type = chunks[0]?.type || mime || "audio/webm";
      const ext = type.includes("ogg") ? "ogg" : type.includes("mp4") ? "m4a" : "webm";
      const fd = new FormData(); fd.append("audio", new Blob(chunks, { type }), "voice." + ext);
      setState("thinking", "TRANSCRIPTION");
      try {
        const r = await api("/api/transcribe", { method: "POST", body: fd });
        if (r.text) send(r.text); else if (CONV) { setState(""); nextTurn(); } else { line(`Je n'ai pas compris, pouvez-vous répéter ? (niveau micro : ${Math.round(peak * 1000)})`); setState(""); }
      } catch { line("Reconnaissance vocale indisponible."); setState(""); }
    };
    rec.start(250); $("btn-mic").classList.add("on"); setState("listening");
  } catch (err) {
    const n = err && err.name;
    line(!window.isSecureContext ? "Micro bloqué : ouvrez Jarvis en https (adresse …ts.net) sur le téléphone."
      : n === "NotAllowedError" ? "Micro refusé : autorisez le micro pour ce site (icône 🔒 de la barre d'adresse), ou ouvrez Jarvis dans Chrome/Edge — le navigateur intégré de l'app Claude bloque le micro."
      : n === "NotFoundError" ? "Aucun micro détecté sur cet appareil."
      : n === "NotReadableError" ? "Micro déjà utilisé par une autre application."
      : "Micro indisponible : " + (err && err.message || n));
  }
}
function stopListen() { rec && rec.state === "recording" && rec.stop(); }
$("btn-mic").onclick = startListen;
$("reactor").onclick = startListen;
document.addEventListener("keydown", (e) => {
  if (e.code === "Space" && !/INPUT|TEXTAREA/.test(document.activeElement?.tagName || "") && !e.repeat) { e.preventDefault(); startListen(); }
});

// ---------- Téléphone ----------
$("btn-phone").onclick = () => { $("phone").hidden = false; pollPhone(); };
$("ph-close").onclick = () => { $("phone").hidden = true; };
$("ph-usb").onclick = () => { $("ph-host").value = "usb"; $("ph-code").value = ""; $("ph-go").click(); $("ph-host").value = ""; };
$("ph-go").onclick = async () => {
  const host = $("ph-host").value.trim(), code = $("ph-code").value.trim();
  if (!host) return;
  $("ph-out").textContent = "Liaison en cours…";
  try {
    const r = await api("/api/phone", { method: "POST", body: JSON.stringify({ host, code }) });
    $("ph-out").textContent = r.output || "";
    if (!r.connected && code) $("ph-out").textContent += "\n\nAssocié. Saisissez maintenant l'adresse affichée sous « Adresse IP et port » de l'écran Débogage sans fil (sans code), puis ASSOCIER.";
    $("ph-code").value = "";
    pollPhone();
  } catch (e) { $("ph-out").textContent = "Erreur : " + e.message; }
};

// ---------- Réglages : clé Claude ----------
let lastStatus = {};
$("btn-cfg").onclick = () => {
  $("cfg").hidden = false; $("cfg-out").textContent = "";
  $("cfg-status").textContent = lastStatus.claude ? "Cerveau actif : Claude." : lastStatus.groq ? "Cerveau actif : Groq (gratuit)." : "Aucune clé : Jarvis utilise le cerveau local (lent).";
};
document.querySelector(".r-nav").onclick = (e) => {
  const n = e.target.dataset?.va; if (!n) return;
  document.querySelectorAll(".r-nav button").forEach((b) => b.classList.toggle("on", b.dataset.va === n));
  document.querySelectorAll(".reglages section").forEach((x) => { x.hidden = x.dataset.nom !== n; });
  document.querySelector(".reglages").scrollTop = 0;
};
addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("cfg").hidden) $("cfg").hidden = true; });
$("cfg").addEventListener("pointerdown", (e) => { if (e.target.id === "cfg") $("cfg").hidden = true; });
$("cfg-close").onclick = () => { $("cfg").hidden = true; };
// ---------- Réglages : jeton des mises à jour ----------
$("depot-ok").onclick = async () => {
  const o = $("depot-out"); o.textContent = "Vérification auprès de GitHub…";
  try { const r = await api("/api/depot", { method: "POST", body: JSON.stringify({ jeton: $("depot-jeton").value.trim() }) }); o.textContent = r.ok ? "Jeton enregistré. Votre PC se met à jour tout seul." : r.why; if (r.ok) $("depot-jeton").value = ""; }
  catch (e) { o.textContent = "Erreur : " + e.message; }
};
// ---------- Réglages : couleur ----------
(() => {
  const z = document.querySelector(".teintes"), K = window.Couleur; if (!z || !K) return;
  const montre = () => { for (const b of z.children) b.setAttribute("aria-checked", b.dataset.k === window.Couleur.nom); };
  for (const [k, p] of Object.entries(K.P)) {
    const b = document.createElement("button"); b.type = "button"; b.dataset.k = k; b.setAttribute("role", "radio"); b.style.setProperty("--t", p[1]); b.append(document.createElement("i"), p[0]);
    b.onclick = () => { window._teinte = Date.now(); window.Couleur.mets(k, true); montre(); api("/api/couleur", { method: "POST", body: JSON.stringify({ nom: k }) }).catch(() => {}); }; z.append(b);
  }
  montre(); document.querySelector('[data-va="Couleur"]').addEventListener("click", montre);
})();
// ---------- Réglages : moi (nom, ville, véhicules), gardé sur le PC ----------
function ligneV(v = {}) {
  const d = document.createElement("div"); d.className = "v";
  [["nom", "Véhicule", "ex. : Clio, ou Moto 700", ""], ["reservoir", "Réservoir", "litres", "decimal"], ["conso", "Aux 100 km", "litres", "decimal"]].forEach(([k, nom, ph, mode]) => {
    const l = document.createElement("label"), i = document.createElement("input"); l.textContent = nom; i.dataset.k = k; i.placeholder = ph; i.autocomplete = "off"; if (mode) i.inputMode = mode;
    i.value = String(v[k] ?? "").replace(".", k === "nom" ? "." : ","); l.appendChild(i); d.appendChild(l); });
  const x = document.createElement("button"); x.type = "button"; x.className = "ghost"; x.textContent = "Retirer"; x.onclick = () => d.remove(); d.appendChild(x);
  $("moi-v").appendChild(d); return d;
}
async function loadMoi() {
  try {
    const f = await api("/api/perso"); ["prenom", "nom", "poste", "ville"].forEach((k) => { $("moi-" + k).value = f[k] || ""; });
    $("moi-v").innerHTML = ""; f.vehicules.forEach(ligneV); $("moi-out").textContent = "";
  } catch { $("moi-out").textContent = "Le PC ne répond pas : ces réglages se changent quand il est allumé."; }
}
$("btn-cfg").addEventListener("click", loadMoi);
$("moi-plus").onclick = () => ligneV().querySelector("input").focus();
$("moi-ok").onclick = async () => {
  const f = {}; ["prenom", "nom", "poste", "ville"].forEach((k) => { f[k] = $("moi-" + k).value; });
  f.vehicules = [...document.querySelectorAll("#moi-v .v")].map((d) => Object.fromEntries([...d.querySelectorAll("input")].map((i) => [i.dataset.k, i.value])));
  $("moi-ok").disabled = true; $("moi-out").textContent = "Vérification…";
  try { const r = await api("/api/perso", { method: "POST", body: JSON.stringify({ fiche: f }) });
    $("moi-out").textContent = !r.ok ? r.why : r.change ? "Enregistré. Jarvis redémarre, il revient dans une minute." : "Rien à changer.";
  } catch (e) { $("moi-out").textContent = "Pas enregistré : " + e.message; }
  $("moi-ok").disabled = false;
};
async function gStatus() {
  try {
    const g = await api("/api/google");
    $("g-status").textContent = g.connected && g.ok === false ? "⚠ " + g.why : g.connected ? "✔ Google connecté (Gmail + Agenda)." : g.client ? "Fichier enregistré. Cliquez CONNECTER GOOGLE (sur le PC)." : "Pas encore configuré.";
  } catch {}
}
$("btn-cfg").addEventListener("click", gStatus);
let PRESETS = {};
async function loadBrains() {
  try {
    const r = await api("/api/providers"); PRESETS = r.presets || {};
    $("brains").innerHTML = "";
    r.active.forEach((b, i) => {
      const d = document.createElement("div"); d.className = "brain";
      const name = document.createElement("b"); name.textContent = `${i + 1}. ${b.name}`;
      const m = document.createElement("small"); m.textContent = b.model;
      const st = document.createElement("span"); st.className = "st " + (b.status === "ok" ? "ok" : "wait"); st.textContent = b.status === "ok" ? "Prêt" : b.status;
      const del = document.createElement("button"); del.textContent = "✕"; del.title = "Retirer";
      del.onclick = async () => { await api("/api/providers/" + b.id, { method: "DELETE" }); loadBrains(); };
      d.append(name, m, st, del); $("brains").appendChild(d);
    });
    if (!r.active.length) $("brains").innerHTML = '<p class="muted">Aucune IA en ligne : Jarvis utilise le cerveau local.</p>';
    const have = new Set(r.active.map((b) => b.id));
    $("br-id").innerHTML = Object.entries(PRESETS).filter(([id]) => !have.has(id)).sort(([, a], [, b]) => (b.free - a.free) || (a.rank - b.rank))
      .map(([id, p]) => `<option value="${id}">${p.name}${p.free ? " — gratuit" : " — payant"}</option>`).join("");
    showPreset();
  } catch {}
}
function showPreset() {
  const p = PRESETS[$("br-id").value]; if (!p) { $("br-info").textContent = "Toutes les IA connues sont ajoutées."; return; }
  $("br-info").innerHTML = "";
  const a = document.createElement("a"); a.href = p.signup; a.target = "_blank"; a.rel = "noopener"; a.textContent = "Créer la clé : " + p.signup.replace(/^https?:\/\//, "");
  const t = document.createElement("div"); t.textContent = p.note || "";
  $("br-info").append(a, t);
}
$("br-id").onchange = showPreset;
$("btn-cfg").addEventListener("click", loadBrains);
async function loadVoices() {
  try {
    const r = await api("/api/voices");
    $("vx").innerHTML = Object.entries(r.voices).map(([id, n]) => `<option value="${id}"${id === r.current ? " selected" : ""}>${n}</option>`).join("");
    $("vx-pitch").value = r.pitch; $("vx-rate").value = r.rate;
    $("vx-key").placeholder = r.eleven ? "Clé ElevenLabs enregistrée ✔ (coller pour la remplacer)" : "Clé ElevenLabs pour les voix ★ (gratuit : elevenlabs.io → API Keys)";
  } catch {}
}
async function saveVoice() {
  const body = { voice: $("vx").value, pitch: +$("vx-pitch").value, rate: +$("vx-rate").value };
  if ($("vx-key").value.trim()) body.eleven_key = $("vx-key").value.trim();
  await api("/api/voices", { method: "POST", body: JSON.stringify(body) });
  $("vx-key").value = ""; loadVoices();
}
$("vx-save").onclick = saveVoice;
$("vx-pitch").onchange = $("vx-rate").onchange = saveVoice;
$("btn-cfg").addEventListener("click", loadVoices);
$("vx").onchange = () => saveVoice().then(() => $("vx-test").click());
$("vx-test").onclick = () => speak("Bonsoir monsieur. Tous les systèmes sont opérationnels. Je reste à votre disposition.");
$("br-add").onclick = async () => {
  const id = $("br-id").value, key = $("br-key").value.trim(); if (!id || !key) return;
  $("cfg-out").textContent = "Test de la clé…";
  const r = await api("/api/providers", { method: "POST", body: JSON.stringify({ id, key }) });
  $("cfg-out").textContent = r.ok ? "✔ " + PRESETS[id].name + " ajoutée à la cascade." : "✖ " + r.error;
  if (r.ok) { $("br-key").value = ""; loadBrains(); poll(); }
};
async function loadMcp() {
  try {
    const r = await api("/api/mcp"); $("mcps").innerHTML = "";
    r.connecteurs.forEach((c) => {
      const d = document.createElement("div"); d.className = "brain";
      const n = document.createElement("b"); n.textContent = c.name;
      const m = document.createElement("small"); m.textContent = c.ok ? `${c.tools} outils` : c.error || "connexion en cours";
      const st = document.createElement("span"); st.className = "st " + (c.ok ? "ok" : "wait"); st.textContent = c.ok ? "BRANCHÉ" : "HORS SERVICE";
      const del = document.createElement("button"); del.textContent = "✕"; del.title = "Retirer";
      del.onclick = async () => { await api("/api/mcp/" + encodeURIComponent(c.name), { method: "DELETE" }); loadMcp(); };
      d.append(n, m, st, del); $("mcps").appendChild(d);
    });
  } catch {}
}
$("btn-cfg").addEventListener("click", loadMcp);
$("mcp-add").onclick = async () => {
  const b = { name: $("mcp-name").value.trim(), target: $("mcp-target").value.trim(), token: $("mcp-token").value.trim(), read_free: $("mcp-free").checked };
  if (!b.name || !b.target) { $("mcp-out").textContent = "Nom et adresse obligatoires."; return; }
  $("mcp-out").textContent = "Connexion… (jusqu'à 90 s la première fois)"; $("mcp-add").disabled = true;
  try {
    const r = await api("/api/mcp", { method: "POST", body: JSON.stringify(b) });
    $("mcp-out").textContent = r.reply || "Erreur.";
    if (r.ok) { $("mcp-name").value = $("mcp-target").value = $("mcp-token").value = ""; loadMcp(); }
  } catch { $("mcp-out").textContent = "Jarvis ne répond pas."; }
  $("mcp-add").disabled = false;
};
$("g-save").onclick = async () => {
  const r = await api("/api/google", { method: "POST", body: JSON.stringify({ json: $("g-json").value.trim() }) });
  $("g-status").textContent = r.ok ? "✔ Fichier enregistré. Cliquez CONNECTER GOOGLE." : "✖ " + r.error;
  if (r.ok) $("g-json").value = "";
};
$("g-ics-ok").onclick = async () => {
  $("g-ics-ok").disabled = true; $("g-ics-out").textContent = "Essai en cours…";
  try { const r = await api("/api/google/agenda", { method: "POST", body: JSON.stringify({ json: $("g-ics").value.trim() }) }); $("g-ics-out").textContent = r.ok ? r.texte : r.error; if (r.ok) $("g-ics").value = ""; } catch { $("g-ics-out").textContent = "Jarvis ne répond pas."; }
  $("g-ics-ok").disabled = false;
};
$("g-connect").onclick = () => {
  if (!/^(127\.0\.0\.1|localhost)$/.test(location.hostname)) { $("g-status").textContent = "La connexion Google se fait depuis le PC (http://127.0.0.1:8765)."; return; }
  window.open("/api/google/auth", "_blank");
  const t = setInterval(async () => { await gStatus(); if ($("g-status").textContent.startsWith("✔ Google")) clearInterval(t); }, 3000);
};
$("cfg-save").onclick = async () => {
  $("cfg-out").textContent = "Vérification de la clé…";
  try {
    const r = await api("/api/config", { method: "POST", body: JSON.stringify({ anthropic_key: $("cfg-key").value.trim(), claude_model: $("cfg-model").value }) });
    $("cfg-out").textContent = r.ok ? (r.has_key ? "✔ Claude activé (" + r.model + ")." : r.has_groq ? "✔ Clé Groq valide, cerveau gratuit activé." : "Enregistré.") : "✖ Clé refusée : " + r.error;
    if (r.ok) { $("cfg-key").value = ""; poll(); }
  } catch (e) { $("cfg-out").textContent = "Erreur : " + e.message; }
};

// ---------- Conversations vocales lancées sur le PC (« Hey Jarvis ») ----------
const VUS = new Set(["state", "live", "user", "reply", "confirm", "reminder", "evolve", "suggest", "health", "bilan", "mission", "idea"]);
let lastEvt = -1;
async function pollEvents() {
  if (SOLO) return;
  try {
    const r = await api("/api/events?after=" + Math.max(lastEvt, 0));
    if (lastEvt < 0) { lastEvt = r.last; return; }
    for (const e of r.events) {
      lastEvt = e.id;
      if (e.type === "state") setState(e.state === "idle" ? "" : e.state, e.label);
      if (e.type === "live") {   // « Hey Jarvis » : texte en direct (la voix sort des haut-parleurs du PC)
        if (!live.on) { liveStart(lastWake); live.failed = true; }   // pas de voix navigateur en double
        live.buf = e.text; live.node.data = clean(e.text);
      }
      if (e.type === "user") { line(e.text, "user"); lastWake = lastAsked = e.text; window.Scene?.fermer(); }
      if (e.type === "reply" || e.type === "confirm") handle(e.res, false);
      if (e.type === "reminder") { line("Rappel : " + e.text); typeOut("" + e.text); }
      if (e.type === "evolve") evolveCard(e);
      if (e.type === "suggest") suggestCard(e);
      if (e.type === "health") line("" + e.text, "log");
      if (e.type === "bilan") { line("Bilan du jour : " + e.text, "log"); typeOut("" + e.text); }
      if (e.type === "mission") { line("" + e.text, "log"); typeOut("" + e.text); }
      if (e.text && !VUS.has(e.type)) {      // colis, annonces, échéances, image prête… : ces alertes n'arrivaient jamais à l'écran
        line(e.text, "avis"); typeOut(e.text);
        if (e.carte) window.Scene?.carte(e.carte);
      }
      if (e.type === "idea") line("Idée de compétence : " + e.text + ". Dites « crée cette compétence ».", "log");
    }
  } catch {}
}
setInterval(pollEvents, 1500); pollEvents();

function hush() {
  window.speechSynthesis?.cancel(); player?.pause(); window.JarvisAndroid?.stopSpeak?.();
  setState("");
}
window.jarvis = { send, line, api, speak, hush };

// ---------- Briefing à la première ouverture de la journée ----------
setTimeout(async () => {
  const today = new Date().toDateString();
  if (SOLO || store.get("jarvis_brief") === today) return;
  try {
    setState("thinking", "BRIEFING");
    const r = await api("/api/briefing");
    store.set("jarvis_brief", today);
    lastAsked = ""; handle({ reply: r.reply, log: [] });
  } catch { setState(""); }
}, WALL ? 1500 : 4000);

// ---------- Appli installable + fonctionnement sans le PC ----------
if ("serviceWorker" in navigator && window.isSecureContext) navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {});
