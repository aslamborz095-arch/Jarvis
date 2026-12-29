// Une création (page ou appli) dans un cadre isolé de Jarvis. Ses données sont confiées au serveur : les mêmes sur le PC et le téléphone.
window.cadre = (ou, c, jeton) => {
  const f = document.createElement("iframe"), chemin = encodeURIComponent(c.dossier) + "/" + encodeURIComponent(c.nom);
  if (c.genre === "appli" || c.page) f.style.background = "#0e141b";      // pas de bande blanche pendant que la scène s'ouvre
  f.style.visibility = "hidden"; f.addEventListener("load", () => { f.style.visibility = ""; }, { once: true }); setTimeout(() => { f.style.visibility = ""; }, 4000);      // pas de bande blanche avant l'affichage
  f.setAttribute("sandbox", "allow-scripts allow-forms allow-modals allow-popups allow-downloads allow-pointer-lock");
  f.title = c.titre || c.nom;
  f.src = "/api/doc/" + chemin + (jeton ? "?t=" + encodeURIComponent(jeton) : "");
  addEventListener("message", (e) => {
    if (e.source !== f.contentWindow || typeof e.data?.memo !== "string" || e.data.memo.length > 4e6) return;
    fetch("/api/memo/" + chemin, { method: "POST", headers: { "X-Jarvis-Token": jeton || "", "Content-Type": "application/json" }, body: e.data.memo, keepalive: e.data.memo.length < 6e4 }).catch(() => {});
  });
  ou.replaceChildren(f);
  fetch(f.src, { headers: { "X-Jarvis-Token": jeton || "" } }).then((r) => { r.body?.cancel(); if (r.status !== 404) return; const p = document.createElement("p"); p.className = "absent"; p.style.cssText = "padding:28px 24px;line-height:1.5"; p.textContent = "Cette page n'existe plus sur le PC. Redemandez-la à Jarvis : elle sera recréée."; ou.replaceChildren(p); }).catch(() => {});      // avant : {"detail":"introuvable"}
  return f;
};
