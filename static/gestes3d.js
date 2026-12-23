// JARVIS — gestes à deux mains → manipulation d'un objet 3D (calcul pur, sans caméra ni affichage : testable)
// Entrée : mains = [[21 repères {x,y}], …] en coordonnées caméra 0..1. Sortie : { rx, ry, zoom, roll, mx, my, event, pinches, mode, hold }
const d = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
const FIST_MS = 700, LOST_MS = 180;

export function pose(h, wasPinch) {
  const palm = d(h[0], h[9]) || 1e-3;
  const ext = (t, p) => d(h[t], h[0]) > d(h[p], h[0]) * 1.08;
  const open = [ext(8, 6), ext(12, 10), ext(16, 14), ext(20, 18)].filter(Boolean).length;
  const curled = d(h[8], h[5]) / palm < 0.45;                       // index replié = poing, pas pince
  if (d(h[4], h[8]) / palm < (wasPinch ? 0.5 : 0.32) && !curled) return "pinch";
  if (open === 0) return "fist";
  if (open === 4) return "palm";
  return "other";
}

export class Gestes {
  constructor() { this.reset(); }
  reset() { this.tr = []; this.ref = null; this.trail = []; this.fist = 0; this.fired = false; this.lastFire = -1e9; }

  update(hands, now) {
    // 1. suivi : chaque main garde son identité d'une image à l'autre (la plus proche)
    const free = hands.map((h) => ({ h, p: { x: 1 - h[0].x, y: h[0].y } }));
    for (const t of this.tr) {
      free.sort((a, b) => d(a.p, t.p) - d(b.p, t.p));
      if (free.length && d(free[0].p, t.p) < 0.3) { const f = free.shift(); t.h = f.h; t.p = f.p; t.seen = now; }
    }
    this.tr = this.tr.filter((t) => now - t.seen < LOST_MS);          // courte perte tolérée : l'objet ne saute pas
    for (const f of free) if (this.tr.length < 2) this.tr.push({ id: (this.n = (this.n || 0) + 1), h: f.h, p: f.p, seen: now, g: "other", k: 0 });
    // 2. geste de chaque main (2 images de suite pour changer)
    for (const t of this.tr) {
      const g = pose(t.h, t.g === "pinch");
      if (g === t.next) t.k++; else { t.next = g; t.k = 1; }
      if (t.k >= 2) t.g = g;
      t.c = { x: 1 - (t.h[4].x + t.h[8].x) / 2, y: (t.h[4].y + t.h[8].y) / 2 };
    }
    const out = { rx: 0, ry: 0, zoom: 1, roll: 0, mx: 0, my: 0, event: "", mode: "none", hold: 0, pinches: [] };
    const pin = this.tr.filter((t) => t.g === "pinch").sort((a, b) => a.id - b.id);
    out.pinches = pin.map((t) => ({ ...t.c }));
    const key = pin.map((t) => t.id).join("-");
    if (this.ref && this.ref.key !== key) this.ref = null;            // une main arrive ou part : nouveau point de départ
    if (pin.length === 1) {
      out.mode = "rotate";
      const c = pin[0].c, r = this.ref;
      if (r) { out.ry = (c.x - r.x) * 6.5; out.rx = (c.y - r.y) * 5; }
      this.ref = { key, x: c.x, y: c.y };
    } else if (pin.length === 2) {
      out.mode = "scale";
      const [a, b] = pin.map((t) => t.c), r = this.ref;
      const len = Math.max(0.04, d(a, b)), ang = Math.atan2(b.y - a.y, b.x - a.x), x = (a.x + b.x) / 2, y = (a.y + b.y) / 2;
      if (r) {
        out.zoom = Math.min(1.25, Math.max(0.8, len / r.len));
        let da = ang - r.ang; da = Math.atan2(Math.sin(da), Math.cos(da));
        if (len > 0.1) out.roll = -da;                                // mains trop proches : angle trop instable
        out.mx = x - r.x; out.my = y - r.y;
      }
      this.ref = { key, len, ang, x, y };
    }
    // 3. main ouverte balayée = objet suivant / précédent ; poing tenu = recentrer
    const palm = this.tr.length === 1 && this.tr[0].g === "palm" ? this.tr[0] : null;
    if (palm) {
      out.mode = "palm";
      this.trail.push([now, palm.p.x]); while (now - this.trail[0][0] > 450) this.trail.shift();
      const dx = palm.p.x - this.trail[0][1];
      if (Math.abs(dx) > 0.22 && now - this.lastFire > 1000) { out.event = dx > 0 ? "next" : "prev"; this.lastFire = now; this.trail = []; }
    } else this.trail = [];
    if (this.tr.length === 1 && this.tr[0].g === "fist") {
      out.mode = "fist"; this.fist ||= now;
      out.hold = Math.min(1, (now - this.fist) / FIST_MS);
      if (out.hold >= 1 && !this.fired) { this.fired = true; out.event = "reset"; }
    } else { this.fist = 0; this.fired = false; }
    return out;
  }
}
