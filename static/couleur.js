// JARVIS — la couleur de l'interface, choisie à la voix ou dans Réglages ; lue avant le premier affichage, commune à toutes les pages
(() => {
  const P = {      // accent, son triplet, teinte des traits, couleur 3D de l'orbe ; réflexion et parole changent quand elles se confondraient
    bleu: ["Bleu", "#6fdcff", "111,220,255", "140,205,230", 0x4fcfff],
    or: ["Or", "#ffd27a", "255,210,122", "226,200,150", 0xffb93e, "#7ee0ff", 0x59cfff],
    rouge: ["Rouge", "#ff7d74", "255,125,116", "228,160,154", 0xff2418, "#ffd27a", 0xffc04a],
    violet: ["Violet", "#c9adff", "201,173,255", "192,178,226", 0x9a6cff],
    vert: ["Vert", "#7ff0b8", "127,240,184", "150,214,186", 0x33e08c, "", 0, "#7ee0ff", 0x59cfff],
    rose: ["Rose", "#ffa6d2", "255,166,210", "226,176,202", 0xff66b4],
    blanc: ["Blanc", "#e4f0f7", "228,240,247", "190,206,216", 0xcfe2f0],
  };
  let n = "bleu"; try { n = localStorage.jarvis_couleur || n; } catch {}
  function mets(k, anime) {
    if (!P[k]) return; const change = k !== window.Couleur?.nom, [, c, v, l, d3, chaud, chaud3, dit, dit3] = P[k], s = document.documentElement.style;
    s.setProperty("--c", c, "important"); s.setProperty("--rvb", v); s.setProperty("--rvl", l); s.setProperty("--line", `rgba(${l},.16)`);
    chaud ? s.setProperty("--hot", chaud) : s.removeProperty("--hot"); dit ? s.setProperty("--dit", dit) : s.removeProperty("--dit");
    window.Couleur = { nom: k, P, mets, d3, chaud3: chaud3 || 0xffa24a, dit3: dit3 || 0x5cf0bc };
    try { localStorage.jarvis_couleur = k; } catch {}
    if (change && anime) { window.FX3D?.teinte?.(); window.FX3D?.signal?.("recu"); }
  }
  mets(P[n] ? n : "bleu");
})();
