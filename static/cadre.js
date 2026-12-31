// Une création (page ou appli) dans un cadre isolé de Jarvis. Ses données sont confiées au serveur : les mêmes sur le PC et le téléphone.
window.cadre = (ou, c, jeton) => {
  const f = document.createElement("iframe"), chemin = encodeURIComponent(c.dossier) + "/" + encodeURIComponent(c.nom);
  if (c.genre === "appli" || c.page) f.style.background = "#0e141b";      // pas de bande blanche pendant que la scène s'ouvre
  let envois = 0, vue = null;
  f.style.visibility = "hidden"; f.addEventListener("load", () => { f.style.visibility = ""; }, { once: true }); setTimeout(() => { f.style.visibility = ""; }, 4000);      // pas de bande blanche avant l'affichage
  f.setAttribute("sandbox", "allow-scripts allow-forms allow-modals allow-popups allow-downloads allow-pointer-lock");
  f.title = c.titre || c.nom;
  f.src = "/api/doc/" + chemin + (jeton ? "?t=" + encodeURIComponent(jeton) : "");
  addEventListener("message", (e) => {
    if (e.source === f.contentWindow && Array.isArray(e.data?.trace) && e.data.trace.length < 400 && f.isConnected) return window.FX3D?.trace?.(e.data.trace);      // une carte est ouverte : l'orbe dessine son tracé
    if (e.source !== f.contentWindow || typeof e.data?.memo !== "string" || e.data.memo.length > 4e6) return;
    envois++;
    fetch("/api/memo/" + chemin, { method: "POST", headers: { "X-Jarvis-Token": jeton || "", "Content-Type": "application/json" }, body: e.data.memo, keepalive: e.data.memo.length < 6e4 }).then((r) => r.json()).then((r) => { if (r.v) vue = r.v; }).catch(() => {}).finally(() => { envois--; });
  });
  ou.replaceChildren(f);
  // Une note ajoutée à la voix, ou depuis le téléphone : la page ouverte la montre, au lieu de l'écraser à la prochaine saisie
  const verifie = async () => {
    if (!f.isConnected) return clearInterval(suivi);
    if (vue !== null && document.hidden || envois) return;
    try { const r = await fetch("/api/memo/" + chemin, { headers: { "X-Jarvis-Token": jeton || "" } }); if (!r.ok) return; const { v } = await r.json(); if (envois) return; if (vue !== null && v !== vue) f.src = f.src; vue = v; } catch {}
  }, suivi = setInterval(verifie, 4000); verifie();
  fetch(f.src, { headers: { "X-Jarvis-Token": jeton || "" } }).then((r) => { r.body?.cancel(); if (r.status !== 404) return; const p = document.createElement("p"); p.className = "absent"; p.style.cssText = "padding:28px 24px;line-height:1.5"; p.textContent = "Cette page n'existe plus sur le PC. Redemandez-la à Jarvis : elle sera recréée."; ou.replaceChildren(p); }).catch(() => {});      // avant : {"detail":"introuvable"}
  return f;
};
