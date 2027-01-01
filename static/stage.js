// JARVIS — la scène : listes, tableaux, météo et créations montrés au centre, au lieu d'un bloc de texte.
(() => {
  const $ = (id) => document.getElementById(id), el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
  const jeton = () => { try { return window.JarvisAndroid?.kvGet?.("jarvis_token") || localStorage.getItem("jarvis_token") || ""; } catch { return ""; } };
  const svg = (d) => { const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", "0 0 24 24"); s.innerHTML = d; return s; };
  const NUAGE = '<path d="M7 17.500a4 4 0 0 1 .3-8 5.5 5.5 0 0 1 10.5 1.2 3.5 3.5 0 0 1-.3 6.800z"/>';
  const CIEL = [[/orage/, NUAGE + '<path d="M12.5 13l-2 3.500h3L11.5 21"/>'], [/neige/, '<path d="M12 3v18M4.2 7.500l15.6 9M19.8 7.500l-15.6 9"/>'],
    [/pluie|averse|bruine/, '<path d="M7 14a4 4 0 0 1 .3-8 5.5 5.5 0 0 1 10.5 1.200A3.5 3.5 0 0 1 17.5 14z"/><path d="M9 17l-1 3M13 17l-1 3M17 17l-1 3"/>'], [/brouillard/, '<path d="M4 8h16M6 12h12M4 16h16"/>'],
    [/couvert/, NUAGE], [/partiel|plut[oô]t/, '<circle cx="8" cy="8" r="3.2"/><path d="M8 1.800v1.400M1.8 8h1.400M3.6 3.600l1 1M12.4 3.600l-1 1"/><path d="M9 19.500a3.5 3.5 0 0 1 .3-7 4.8 4.8 0 0 1 9 1 3 3 0 0 1-.3 6z"/>'],
    [/./, '<circle cx="12" cy="12" r="4"/><path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.600L7 7M17 17l1.4 1.400M18.4 5.600L17 7M7 17l-1.4 1.4"/>']];
  const GENRES = ["orage", "neige", "pluie", "brume", "nuage", "eclaircie", "soleil"];      // même ordre que CIEL : chaque ciel bouge à sa façon (hud.css)
  const ciel = (t) => { const i = CIEL.findIndex(([r]) => r.test(t.toLowerCase())), s = svg(CIEL[i][1]); s.classList.add("ciel", "c-" + GENRES[i]); return s; };
  // Colonne de nombres de même nature : une barre discrète derrière chaque valeur, pour comparer d'un regard
  function barres(t) {
    const L = [...t.rows].slice(1).filter((r) => !/^\s*(total|moyenne|somme)/i.test(r.cells[0]?.textContent || "")); if (L.length < 3) return;
    for (let k = 1; k < t.rows[0].cells.length; k++) {
      if (/ann[ée]e|date|heure|jour|n°|num[ée]ro|rang|âge|taux/i.test(t.rows[0].cells[k].textContent)) continue;
      const v = L.map((r) => { const m = (r.cells[k]?.textContent || "").trim().match(/^(?:environ |≈ ?)?(\d[\d \u00a0\u202f'’]*(?:[.,]\d+)?) ?([^\d]{0,14})$/); return m && [parseFloat(m[1].replace(/[ \u00a0\u202f'’]/g, "").replace(",", ".")), m[2].trim()]; });
      if (v.some((x) => !x || x[1] !== v[0][1])) continue;
      const max = Math.max(...v.map((x) => x[0])), min = Math.min(...v.map((x) => x[0])); if (!(max > 0) || max === min) continue;
      L.forEach((r, i) => { r.cells[k].classList.add("barre-v"); r.cells[k].style.setProperty("--v", (v[i][0] / max).toFixed(3)); });
    }
  }
  const GENRE = { appli: ["Appli", '<rect x="4" y="4" width="16" height="16" rx="4"/><path d="M9 12h6M12 9v6"/>'], site: ["Page web", '<rect x="3" y="4.5" width="18" height="15" rx="2.5"/><path d="M3 9h18M6 6.800h.01M8.5 6.800h.01"/>'],
    image: ["Image", '<rect x="3.5" y="5" width="17" height="14" rx="2.5"/><path d="M4 16l4.5-4.5 4 4 2.5-2.5 5 4.5"/><circle cx="15.5" cy="9" r="1.2"/>'], video: ["Vidéo", '<rect x="3.5" y="5" width="17" height="14" rx="2.5"/><path d="M10.5 9.500v5l4-2.500z"/>'],
    audio: ["Audio", '<path d="M4 10v4M8 7v10M12 4v16M16 8v8M20 10.500v3"/>'], "3d": ["Objet 3D", '<path d="M12 3l7.8 4.500v9L12 21l-7.8-4.500v-9z"/><path d="M4.2 7.500L12 12l7.8-4.500M12 12v9"/>'], document: ["Document", '<path d="M6.5 3h7.500l4 4v14h-11.500zM14 3v4h4M9.5 12h5M9.5 16h5"/>'] };
  const lien = (c, page) => (page ? "/voir/" : "/api/doc/") + encodeURIComponent(c.dossier) + "/" + encodeURIComponent(c.nom) + (!page && jeton() ? "?t=" + encodeURIComponent(jeton()) : "");

  let part = 0;
  // Une fiche en remplace une autre : l'ancienne rétrécit et file dans l'orbe, la nouvelle se projette
  function aspire() {
    const S = $("stage"); if (CALME || document.hidden || S.classList.contains("tire")) return;
    const r = S.getBoundingClientRect(), o = $("reactor").getBoundingClientRect(); if (r.height < 40) return;
    const g = S.cloneNode(true); g.querySelectorAll("iframe,video,audio,canvas,.trame").forEach((x) => x.remove()); g.querySelectorAll("[id]").forEach((x) => { x.className += " f-" + x.id; x.removeAttribute("id"); }); g.removeAttribute("id"); g.className = "fantome"; g.inert = true; g.setAttribute("aria-hidden", "true");
    Object.assign(g.style, { left: r.left + "px", top: r.top + "px", width: r.width + "px", height: r.height + "px" }); document.body.append(g);
    const dx = o.left + o.width / 2 - (r.left + r.width / 2), dy = o.top + o.height / 2 - (r.top + r.height / 2);
    g.animate([{ transform: "none", opacity: 1 }, { transform: `translate(${dx * 0.35}px,${dy * 0.5}px) scale(.55,.5)`, opacity: 0.75, offset: 0.5 }, { transform: `translate(${dx}px,${dy}px) scale(.05,.04)`, opacity: 0 }], { duration: 430, easing: "cubic-bezier(.5,0,.75,.4)" }).onfinish = () => { g.remove(); window.FX3D?.signal?.("touche"); };
    setTimeout(() => g.remove(), 1200); S.style.animation = "none"; void S.offsetWidth; S.style.animation = "";
  }
  function ouvrir(titre, plein) {
    clearTimeout(part); document.body.classList.remove("range"); if (!$("stage").hidden) aspire(); if (vue) retient(); titreVu = titre;
    window.decode ? window.decode($("s-titre"), titre) : ($("s-titre").textContent = titre); $("s-outils").replaceChildren(); $("s-corps").replaceChildren(); $("s-corps").scrollTop = 0;
    $("stage").classList.toggle("plein", !!plein);
    $("stage").hidden = false; document.body.classList.add("scene");
    window.FX3D?.suivre?.();
    return $("s-corps");
  }
  // ---------- Les dernières réponses tournent autour de l'orbe ----------
  let vue = null; const SOUV = [];
  function retient() {
    const v = vue; vue = null; if (!v || !v.nom || document.body.classList.contains("urgence")) return;
    const i = SOUV.findIndex((x) => x.nom === v.nom); if (i >= 0) SOUV.splice(i, 1); SOUV.unshift(v); SOUV.length = Math.min(5, SOUV.length);
    $("souvenirs").replaceChildren(...SOUV.map((x, n) => {
      const b = el("button"); b.type = "button"; b.style.setProperty("--n", n); b.setAttribute("aria-label", "Revoir : " + x.nom);
      const nom = (on) => { const e = $("souv-nom"), r = b.getBoundingClientRect(); e.textContent = x.nom; e.style.left = Math.min(innerWidth - 276, Math.max(8, r.left + 30)) + "px"; e.style.top = Math.max(8, r.top - 8) + "px"; e.classList.toggle("vu", on); };
      b.onpointerenter = b.onfocus = () => nom(true); b.onpointerleave = b.onblur = () => nom(false); b.onclick = (e) => { e.stopPropagation(); nom(false); x.ouvre(); }; return b;
    })); orbite();
  }
  function orbite() {      // centre et rayon suivent l'orbe
    const r = $("reactor"), z = $("souvenirs"); if (!SOUV.length || document.body.classList.contains("scene")) return;
    z.style.left = r.offsetLeft + r.offsetWidth / 2 + "px"; z.style.top = r.offsetTop + r.offsetHeight / 2 + "px"; z.style.setProperty("--r", r.offsetWidth * 0.5 + "px");
  }
  new ResizeObserver(orbite).observe($("reactor")); addEventListener("resize", orbite);
  const garde = (ouvre) => { vue = { nom: (titreVu || "").slice(0, 90), ouvre }; };
  let titreVu = "";
  function fermer() {
    if ($("stage").hidden) return; retient();
    urgence(false);
    const fin = () => { $("stage").hidden = true; $("s-corps").replaceChildren(); document.body.classList.remove("scene", "range"); window.FX3D?.suivre?.(); orbite(); };
    clearTimeout(part);
    if (CALME || document.hidden) return fin();
    document.body.classList.add("range"); part = setTimeout(fin, 210);      // la scène se replie dans l'orbe avant qu'il ne reprenne sa place
  }
  const outil = (txt, faire) => { const b = el(typeof faire === "string" ? "a" : "button", "", txt); if (typeof faire === "string") { b.href = faire; b.target = "_blank"; b.rel = "noopener"; } else b.onclick = faire; $("s-outils").append(b); return b; };

  // Une création se matérialise : une trame d'hologramme se retire sous un trait de lumière
  function materialise() {
    if (CALME) return; $("stage").querySelector(".trame")?.remove();
    const t = el("i", "trame"); t.append(el("b")); $("stage").append(t); setTimeout(() => t.remove(), 1700);
  }
  function carte(c) {
    if (WALL()) return; setTimeout(materialise, 0);
    window.FX3D?.signal?.("ok");
    const page = c.genre === "appli" || c.genre === "site";
    if (c.genre === "3d") { const k = ouvrir(c.titre); k.append(fiche(c)); return; }
    const k = ouvrir(c.titre, page);
    if (page) { window.cadre(k, c, jeton()); outil("Plein écran", lien(c, true)); return; }
    if (c.page) {      // présentation : les diapos se feuillettent ici, le fichier PowerPoint reste à portée
      const p = ouvrir(c.titre, true); window.cadre(p, { dossier: ".apercus", nom: c.page, titre: c.titre }, jeton()); outil("Ouvrir le fichier", lien(c)); return;
    }
    if (c.genre === "document") return k.append(fiche(c));
    const m = el({ image: "img", video: "video", audio: "audio" }[c.genre]);
    m.src = lien(c); if (c.genre === "image") m.alt = c.titre; else m.controls = true; if (c.genre === "video" && c.apercu) m.poster = lien({ dossier: ".apercus", nom: c.apercu });
    k.append(m); outil("Ouvrir", lien(c));
  }
  function fiche(c) {
    const [nom, d] = GENRE[c.genre] || GENRE.document, a = el("a", "fiche"); a.append(svg(d), el("span", "", c.titre), el("small", "", nom + " · " + c.nom.split(".").pop().toUpperCase()));
    a.href = c.genre === "3d" ? "/atelier" : c.genre === "appli" || c.genre === "site" ? lien(c, true) : lien(c); if (c.genre !== "3d") a.target = "_blank";
    return a;
  }
  // Une marche à suivre se suit : toucher une étape la coche, le fil descend jusqu'à la suivante
  function marche(u) {
    u.classList.add("marche"); const L = [...u.children];
    const vue = () => { const n = L.findIndex((x) => !x.classList.contains("fait")); L.forEach((x, i) => { x.classList.toggle("suit", i === n && n > 0); x.setAttribute("aria-checked", x.classList.contains("fait")); }); return n; };
    L.forEach((li, i) => {
      li.tabIndex = 0; li.setAttribute("role", "checkbox"); const v = svg('<path d="M6 12.500l4 4 8-9"/>'); v.classList.add("v"); li.prepend(v);
      const coche = () => { const f = !li.classList.contains("fait"); L.forEach((x, j) => { if (f ? j <= i : j >= i) x.classList.toggle("fait", f); }); const n = vue(); if (n < 0) window.FX3D?.signal?.("ok"); else if (f) { window.FX3D?.signal?.("touche"); L[n].scrollIntoView({ block: "nearest", behavior: CALME ? "auto" : "smooth" }); } };
      li.onclick = (e) => { if (e.target.closest("a") || String(getSelection())) return; coche(); };
      li.onkeydown = (e) => { if (e.key === " " || e.key === "Enter") { e.preventDefault(); e.stopPropagation(); coche(); } };
    }); vue();
  }
  const CALME = matchMedia("(prefers-reduced-motion:reduce)").matches;
  const WALL = () => document.body.classList.contains("wallpaper");

  // « **gras** » et « Étiquette : détail » sans jamais interpréter de HTML
  function riche(ou, t, etiquette) {
    const m = etiquette && !/\*\*/.test(t) && t.match(/^([^:.!?]{2,42}?) ?: (?=\S)/);
    if (m && !/^https?$/.test(m[1])) { ou.append(el("b", "", m[1]), " : "); t = t.slice(m[0].length); }
    for (const p of t.split(/(\*\*[^*]+\*\*|https?:\/\/[^\s)]+)/)) {
      if (/^\*\*/.test(p)) ou.append(el("b", "", p.slice(2, -2)));
      else if (/^https?:/.test(p)) { const a = el("a", "", hote(p)); a.href = p.replace(/[.,;]$/, ""); a.target = "_blank"; a.rel = "noopener"; a.style.color = "var(--c)"; ou.append(a); }
      else ou.append(p.replace(/`/g, ""));
    }
    return ou;
  }
  const hote = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return u; } };
  const PUCE = /^\s*(?:[-*•–]|(\d{1,2})[.)])\s+/, METEO = /^(?:[-•]\s*)?(?:([^,:]{2,30}), )?([^:]{3,30}) : (.+?), entre (-?\d+) et (-?\d+) °C(?:, (\d+) % de risque de pluie)?(?:, rafales jusqu'à (\d+) km\/h)?/;

  // Renvoie true si la réponse mérite la scène (sinon elle reste en grand sous l'orbe)
  // Premiers secours : l'interface passe en rouge, l'orbe bat, un chronomètre part de la demande
  let chrono = 0;
  function urgence(on) {
    clearInterval(chrono); document.body.classList.toggle("urgence", on); if (window.FX && !!FX.urgence !== on) { FX.urgence = on; window.etat?.(); } $("stage").querySelector(".s-chrono")?.remove(); if (!on) return;
    const d = Date.now(), c = el("span", "s-chrono", "0:00"); c.title = "Temps depuis la demande"; $("s-outils").before(c);
    chrono = setInterval(() => { const s = Math.floor((Date.now() - d) / 1000); c.textContent = Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); }, 500);
  }
  // Des pourcentages à la suite (« Mémoire : 94 % ») se lisent d'un regard : un anneau chacun, qui se remplit ; rouge si c'est une ressource presque épuisée
  const jauge = (l) => l.match(/^\s*(?:[-•] )?([A-ZÀ-Ý][^:|]{1,26}) ?: (\d{1,3}(?:[.,]\d)?) ?%\.?$/);
  function anneau([, nom, x], i) {
    const v = Math.min(100, parseFloat(x.replace(",", "."))), d = el("div"), s = svg('<circle cx="12" cy="12" r="10"/><circle class="a" cx="12" cy="12" r="10" pathLength="100" transform="rotate(-90 12 12)"/>'), b = el("b", "", x + " %");
    const r = /m[ée]moire|processeur|disque|stockage/i.test(nom) ? v : /batterie|autonomie/i.test(nom) ? 100 - v : 0; d.className = r >= 85 ? "haut" : r >= 70 ? "moyen" : ""; d.style.setProperty("--v", v); d.style.setProperty("--i", i); d.append(s, b, el("span", "", nom.trim()));
    if (!CALME && !document.hidden) { const t0 = performance.now() + i * 120, pas = (t) => { const p = Math.min(1, Math.max(0, (t - t0) / 1000)); b.textContent = Math.round(v * (1 - Math.pow(1 - p, 3))) + " %"; if (p < 1 && b.isConnected) requestAnimationFrame(pas); else b.textContent = x + " %"; }; setTimeout(() => requestAnimationFrame(pas), 0); }
    return d;
  }
  function reponse(res, demande) {
    const r = montre(res, demande), u = r && /ne remplacent pas les consignes du 15/.test(res.riche || res.reply || "");
    if (r && !u) garde(() => reponse(res, demande)); if (r) urgence(u); if (u && !res.cartes?.length) outil("Pas à pas", () => window.send?.("Ouvre le guide d'urgence"));
    return r;
  }
  function montre(res, demande) {
    if (WALL() || !res) return false;
    if (res.cartes?.length) {
      if (res.cartes.length === 1) carte(res.cartes[0]);
      else { const g = el("div", "s-cartes"); res.cartes.forEach((c) => g.append(fiche(c))); ouvrir(res.cartes.length + " fichiers créés").append(g); }
      return true;
    }
    const txt = (res.riche || res.reply || "").trim(), ls = txt.split("\n").map((l) => l.replace(/^#+\s*/, "").trimEnd()).filter((l) => l.trim());
    const dit = ls.length === 1 && ls[0].match(/^(.{5,140}?\.) (?=[A-ZÉ][^,:.]{1,30}, [^:.]{3,30} : )/);      // « Plutôt non : pluie probable. Lyon, dimanche… »
    if (dit) ls.splice(0, 1, dit[1], ls[0].slice(dit[0].length));
    const met = ls.map((l) => l.match(METEO)).filter(Boolean), passe = (d) => window.FX3D?.meteo?.(GENRES[CIEL.findIndex(([r]) => r.test(d.toLowerCase().replace(/,? ?\d+ % de risque.*/, "")))], +(d.match(/rafales jusqu'à (\d+)/)?.[1] || 0));      // le temps annoncé tombe dans la scène
    if (!met.length && ls.length === 1 && /^[^.]{3,60} : -?\d+ °C, /.test(ls[0])) passe(ls[0]);
    if (met.length && met.length >= ls.length - 1) {
      const k = ouvrir("Météo" + (met.find((m) => m[1]) ? " à " + met.find((m) => m[1])[1] : "")), g = el("div", "s-met");
      const avis = ls.find((l) => !METEO.test(l));
      if (avis) k.append(el("p", "s-p", avis));
      met.forEach((m, i) => { const d = el("div"); d.style.setProperty("--i", i); d.append(el("em", "", m[2]), ciel(m[3]), el("strong", "", `${m[5]}°`), el("small", "", `${m[3]}, minimum ${m[4]}°` + (m[6] ? `, pluie ${m[6]} %` : "")), ...(m[7] ? [el("small", "rafale", `Rafales ${m[7]} km/h`)] : [])); g.append(d); });
      k.append(g); passe(met[0][3] + met[0][0].slice(met[0][0].indexOf("°C"))); return true;
    }
    if (ls.length < 3) {
      if (txt.length < 240) return false;
      const k = ouvrir(demande || "Jarvis"); ls.forEach((l) => k.append(riche(el("p", "s-p"), l))); return true;      // long paragraphe : lisible en entier
    }
    const src = [], corps = [];
    for (const l of ls) { const u = l.match(/^\s*(?:source|en ligne|comparateur officiel)s?\s*:\s*(.+)$/i); if (u) src.push(u[1].trim()); else corps.push(l); }
    const tete = /[:?]\s*$/.test(corps[0] || "") && corps.length > 1 ? corps.shift().replace(/\s*:\s*$/, "").replace(/\*\*/g, "") : demande || "Réponse";
    const k = ouvrir(tete.length > 110 ? demande || "Réponse" : tete);
    for (let i = 0; i < corps.length; ) {
      if (jauge(corps[i]) && corps[i + 1] && jauge(corps[i + 1])) {
        const g = el("div", "s-jauges"); for (let n = 0; i < corps.length && jauge(corps[i]); i++, n++) g.append(anneau(jauge(corps[i]), n)); k.append(g); continue;
      }
      if (/^\s*\|/.test(corps[i])) {
        const t = el("table"), ligne = (l) => l.trim().replace(/^\||\|$/g, "").split("|").map((x) => x.trim());
        for (let n = 0; i < corps.length && /^\s*\|/.test(corps[i]); i++) { if (/^[\s|:-]+$/.test(corps[i])) continue; const tr = el("tr"); tr.style.setProperty("--i", Math.min(n, 12)); ligne(corps[i]).forEach((x) => { const c = riche(el(n ? "td" : "th"), x); if (n && /^(libre|pris)$/.test(x)) c.className = x; tr.append(c); }); t.append(tr); n++; }
        barres(t); k.append(t); continue;
      }
      const court = (l) => !PUCE.test(l) && !jauge(l) && l.length < 170 && !/^\s*\|/.test(l) && corps.length > 3;
      if (PUCE.test(corps[i]) || (court(corps[i]) && i + 1 < corps.length && court(corps[i + 1]))) {
        const puce = PUCE.test(corps[i]), u = el("ul", "s-l" + (corps[i].match(PUCE)?.[1] ? " num" : ""));
        for (let n = 0; i < corps.length && (puce ? PUCE.test(corps[i]) : court(corps[i])); i++, n++) { const li = riche(el("li"), corps[i].replace(PUCE, ""), true); li.style.setProperty("--i", Math.min(n, 12)); u.append(li); }
        if (u.classList.contains("num") && u.children.length > 2) marche(u);
        k.append(u); continue;
      }
      k.append(riche(el("p", "s-p"), corps[i++]));
    }
    if (src.length) { const d = el("div", "s-src"); src.forEach((s) => { const u = s.match(/https?:\/\/\S+/); const a = el(u ? "a" : "span", "", u ? hote(u[0]) : s); if (u) { a.href = u[0]; a.target = "_blank"; a.rel = "noopener"; } d.append(a); }); k.append(d); }
    outil("Copier", async (e) => { const b = e.currentTarget; try { await navigator.clipboard.writeText(txt.replace(/\*\*/g, "")); b.textContent = "Copié"; } catch { b.textContent = "Copie refusée"; } });
    return true;
  }
  $("s-fermer").onclick = fermer;
  // Téléphone : la fiche suit le doigt et rentre dans l'orbe si on la tire vers le bas
  { const S = $("stage"), T = S.querySelector(".s-tete"); let y0 = null, d = 0, t0 = 0;
    T.addEventListener("pointerdown", (e) => { if (e.pointerType === "mouse" || e.target.closest("button,a")) return; y0 = e.clientY; d = 0; t0 = performance.now(); try { T.setPointerCapture(e.pointerId); } catch {} });
    T.addEventListener("pointermove", (e) => { if (y0 === null) return; d = e.clientY - y0; S.classList.add("tire"); S.style.translate = "0 " + (d > 0 ? d : d / 6) + "px"; S.style.opacity = Math.max(0.35, 1 - Math.max(0, d) / 420); });
    const fin = (e) => { if (y0 === null) return; const v = d / Math.max(1, performance.now() - t0); y0 = null; S.classList.remove("tire"); const f = e.type === "pointerup" && (d > 110 || (d > 30 && v > 0.55)); if (f) fermer(); setTimeout(() => { S.style.translate = S.style.opacity = ""; }, f ? 215 : 0); };
    T.addEventListener("pointerup", fin); T.addEventListener("pointercancel", fin);
    const C = $("s-corps"), bas = () => S.classList.toggle("suite", !S.classList.contains("plein") && C.scrollHeight - C.scrollTop - C.clientHeight > 12);
    C.addEventListener("scroll", bas, { passive: true }); new ResizeObserver(bas).observe(C); new MutationObserver(() => requestAnimationFrame(bas)).observe(C, { childList: true, subtree: true }); }
  addEventListener("keydown", (e) => { if (e.key === "Escape") fermer(); });
  window.Scene = { reponse, carte: (c) => { carte(c); garde(() => window.Scene.carte(c)); }, fermer, fiche, ciel, GENRE, svg, jour: () => jour() };

  // ---------- Minuteur : un anneau se vide autour de l'orbe, le temps restant s'affiche dessous ----------
  let compte = null, tic = 0, vus = "";
  function minuteur(l) {
    const m = l?.[0]; if (!m) { if (compte && compte.fin > performance.now() + 1500) finMinuteur(false); return; }      // annulé
    compte = { nom: m.nom, total: m.total * 1000, fin: performance.now() + m.reste * 1000, autres: l.length - 1 }; clearInterval(tic); tic = setInterval(battre, 200); battre();
  }
  function battre() {
    if (!compte) return; const r = compte.fin - performance.now(); if (r <= 0) return finMinuteur(true);
    const s = Math.ceil(r / 1000), h = Math.floor(s / 3600), n = (h ? h + ":" + String(Math.floor(s / 60) % 60).padStart(2, "0") : Math.floor(s / 60)) + ":" + String(s % 60).padStart(2, "0");
    if (n === vus) return; vus = n; const z = $("compte"); if (z.hidden) { z.hidden = false; window.FX3D?.suivre?.(); } z.classList.toggle("presque", s <= 10); z.replaceChildren(el("b", "", n), ...(compte.autres ? [el("small", "", `et ${compte.autres} autre${compte.autres > 1 ? "s" : ""}`)] : []));
    if (s <= 10) { window.FX3D?.signal?.("touche"); window.FX3D?.ecrit?.(String(s), 1300); } window.FX3D?.minuteur?.(compte.fin, compte.total, compte.nom === "nouvel an");
  }
  function finMinuteur(ok) {
    const an = compte?.nom === "nouvel an"; clearInterval(tic); compte = null; vus = ""; window.FX3D?.minuteur?.(0, 1); const z = $("compte"); z.classList.remove("presque");
    if (ok) { window.FX3D?.signal?.("ok"); z.replaceChildren(el("b", "", an ? "Bonne année" : "Terminé")); } setTimeout(() => { if (!compte) { z.hidden = true; window.FX3D?.suivre?.(); } }, ok ? 8000 : 0); if (ok) setTimeout(jour, 9000);
  }

  // ---------- Panneau « Aujourd'hui » ----------
  async function jour() {
    try {
      const r = await fetch("/api/jour", { headers: { "X-Jarvis-Token": jeton() } }); if (!r.ok) return;
      const d = await r.json(), m = (d.meteo || "").match(/: (-?\d+) °C, (.+?), entre (-?\d+) et (-?\d+) °C, (\d+) %/), z = $("meteo");
      z.hidden = !m; if (m) document.body.dataset.temps = GENRES[CIEL.findIndex(([r]) => r.test(m[2].toLowerCase()))]; else delete document.body.dataset.temps;      // pluie, neige, brume… passent aussi derrière l'orbe
      if (m) { const t = el("div"); t.append(el("b", "", m[1] + "°"), el("div", "", /pluie|averse|bruine/.test(m[2]) ? `${m[2]}, ${m[5]} %` : `${m[2]}, pluie ${m[5]} %`)); { const v = d.meteo.match(/rafales jusqu'à (\d+)/); if (v) t.append(el("small", "rafale", `Rafales ${v[1]} km/h`)); } z.replaceChildren(ciel(m[2]), t); }
      { const b = $("coupe-g"), non = !!d.google; if (b && b.hidden === non) { b.hidden = !non; window.FX3D?.suivre?.(); } window.FX3D?.manque?.(non); }
      window.FX3D?.journee?.(d.soleil, d.auj); minuteur(d.minuteurs); if (d.couleur && window.Couleur && d.couleur !== window.Couleur.nom && !(window._teinte > Date.now() - 4000)) window.Couleur.mets(d.couleur, true);
      const a = $("agenda"); a.replaceChildren();
      const bloc = (nom, l, f) => { if (l?.length) { a.append(el("h3", "", nom)); l.forEach((x) => a.append(f(x))); } };
      bloc("Rappels", d.rappels, (x) => { const g = x.match(/^(\d{4})-(\d\d)-(\d\d) (\d\d):(\d\d) — (.+)$/), p = el("p"); if (g) { const j = new Date(+g[1], g[2] - 1, +g[3]), auj = j.toDateString() === new Date().toDateString(); p.append(el("i", "", (auj ? "" : `${g[3]}/${g[2]} `) + `${+g[4]} h ${g[5]}`), g[6]); } else p.append(x); return p; });
      bloc("À faire", d.taches, (x) => el("p", "", x));
    } catch {}
  }
  if ($("coupe-g")) $("coupe-g").onclick = () => {
    if (!/^(127\.0\.0\.1|localhost)$/.test(location.hostname)) { $("coupe-g").lastChild.textContent = "À faire sur le PC"; return; }
    window.open("/api/google/auth", "_blank"); const t = setInterval(jour, 4000); setTimeout(() => clearInterval(t), 180000);
  };
  // La fiche a du relief : elle se penche vers la souris ou avec le téléphone. Immobile, elle redevient plate et le texte reste net.
  if (!CALME) {
    const S = $("stage"), F = $("s-ref"), T = $("s-titre"); let bx = 0, by = 0, x = 0, y = 0, f = 0, fx = 0, fy = 0, va = 0, fin = 0, g0 = null, b0 = null;
    const pas = () => {
      if (performance.now() > fin) bx = by = 0;
      x += (bx - x) * 0.14; y += (by - y) * 0.14; const on = Math.abs(bx) + Math.abs(by) > 0.001; f += ((on ? 1 : 0) - f) * 0.14;
      if (S.hidden || S.classList.contains("plein") || (!on && Math.abs(x) + Math.abs(y) < 0.01 && f < 0.02)) { va = x = y = f = 0; S.style.transform = T.style.transform = ""; F.style.opacity = 0; S.classList.remove("penche"); return; }
      S.style.transform = `perspective(1100px) rotateX(${(-y * 3.2).toFixed(2)}deg) rotateY(${(x * 4.2).toFixed(2)}deg)`; T.style.transform = `translate(${(x * 5).toFixed(1)}px,${(y * 3).toFixed(1)}px)`;
      F.style.opacity = f.toFixed(2); F.style.transform = `translate(${fx.toFixed(0)}px,${fy.toFixed(0)}px)`; va = requestAnimationFrame(pas);
    };
    const pousse = (a, b, ms) => { if (S.hidden || document.hidden || S.classList.contains("plein") || S.classList.contains("tire")) return; bx = Math.max(-1, Math.min(1, a)); by = Math.max(-1, Math.min(1, b)); fin = performance.now() + ms; if (!va) { S.classList.add("penche"); va = requestAnimationFrame(pas); } };
    addEventListener("pointermove", (e) => {
      if (e.pointerType !== "mouse" || S.hidden || e.buttons) return; const r = S.getBoundingClientRect(), a = (e.clientX - r.left) / r.width * 2 - 1, b = (e.clientY - r.top) / r.height * 2 - 1;
      if (Math.abs(a) > 1.15 || Math.abs(b) > 1.15) return; fx = a * r.width / 2; fy = b * r.height / 2; pousse(a, b, 900);
    }, { passive: true });
    addEventListener("deviceorientation", (e) => {      // écart avec la tenue habituelle du téléphone, qui se recale toute seule
      if (e.gamma == null || S.hidden) { g0 = null; return; } if (g0 === null) { g0 = e.gamma; b0 = e.beta; } const a = (e.gamma - g0) / 16, b = (e.beta - b0) / 16; g0 += (e.gamma - g0) * 0.02; b0 += (e.beta - b0) * 0.02;
      if (Math.abs(a) + Math.abs(b) < 0.12) return; fx = a * S.offsetWidth * 0.4; fy = b * S.offsetHeight * 0.4; pousse(a, b, 400);
    });
  }
  if (location.host !== "appassets.androidplatform.net") { setTimeout(jour, 600); setInterval(jour, 60000); }
})();
