// JARVIS — l'orbe : une peau de points et de filaments qui respire, écoute, réfléchit et parle (three.js, 100 % local).
// Le mouvement est entièrement calculé par la carte graphique (une douzaine de tracés par image). Repli automatique sur le rendu 2D si WebGL est absent.
import * as THREE from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "three/addons/postprocessing/OutputPass.js";

const FX = window.FX || (window.FX = { state: "idle", level: 0 });
const MOBILE = matchMedia("(max-width:820px)").matches;
const LOW = MOBILE || (navigator.hardwareConcurrency || 4) <= 4;
const K = window.Couleur || {}, STATE_COL = { idle: K.d3 || 0x4fcfff, listening: 0xc4f0ff, thinking: K.chaud3 || 0xffa24a, speaking: K.dit3 || 0x5cf0bc }, PERDU = 0x7d929c, ALERTE = 0xff6a55;

let renderer;
try {
  renderer = new THREE.WebGLRenderer({ antialias: false, alpha: false, powerPreference: "high-performance" });
} catch { throw new Error("WebGL indisponible"); }
renderer.setPixelRatio(Math.min(devicePixelRatio, LOW ? 1 : 1.5));
renderer.setClearColor(new THREE.Color().setRGB(0.00007, 0.00019, 0.00033), 1);   // convertie deux fois (ici puis à la sortie) : donne #03080d
renderer.domElement.id = "scene";
document.body.prepend(renderer.domElement);
document.body.classList.add("fx3d");

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 200);
camera.position.set(0, 0, 10);

const accent = new THREE.Color(STATE_COL.idle);
const mats = [];   // matériaux simples qui prennent la couleur de l'état
const add = (m) => (mats.push(m), m);
// Uniformes partagés : tout le mouvement est calculé par la carte graphique, le processeur ne fait presque rien
const U = { t: { value: 0 }, amp: { value: 0.1 }, voix: { value: 0 }, vit: { value: 0 }, col: { value: accent }, px: { value: 1 }, onde: { value: 9 }, etat: { value: new THREE.Vector3() }, eclat: { value: 1 }, naiss: { value: 0 }, forme: { value: 0 }, avant: { value: new THREE.Color(STATE_COL.idle) }, neuf: { value: new THREE.Color(STATE_COL.idle) }, vire: { value: 9 }, bug: { value: 0 }, glisse: { value: 1 }, centre: { value: new THREE.Vector4() } };
const CALME = matchMedia("(prefers-reduced-motion:reduce)").matches;

const reactor = new THREE.Group();   // l'orbe
scene.add(reactor);

// Relief vivant : trois sinus croisés, bien moins cher qu'un vrai bruit et sans répétition visible
const RELIEF = `
uniform float t, amp, voix, vit, onde, eclat, naiss, forme; uniform vec4 centre; uniform vec3 etat, avant, neuf; uniform float vire, bug;      // etat : écoute, réflexion, parole (0 à 1, se fondent l'un dans l'autre)
// Réflexion : la peau se tord en bandes qui tournent les unes contre les autres
vec3 tors(vec3 n){
  float a = etat.y * (sin(n.y*3.4 + t*1.25)*1.15 + sin(n.y*7. - t*.8)*.3), c = cos(a), s = sin(a);
  return vec3(c*n.x + s*n.z, n.y, c*n.z - s*n.x);
}
// Erreur ou refus : l'image se brouille, des tranches sautent de côté ; une sur trois vire au bleu, comme un signal mal reçu
vec2 brouille(float y){ float k = floor(y * 9.), s = floor(t * 17.), a = fract(sin(k * 12.9898 + s * 78.233) * 43758.5453), b = fract(a * 57.31); return vec2(step(.52, a) * (b - .5) * 1.7 * bug, step(.68, b) * step(.52, a) * bug); }
// Changement d'état : la nouvelle couleur descend du sommet, bordée d'un liseré clair
vec4 teint(vec3 n){ float a = acos(clamp(n.y,-1.,1.)) + sin(atan(n.z,n.x)*3. + t)*.16; return vec4(mix(avant, neuf, smoothstep(a, a + .42, vire)), step(vire, 5.) * exp(-pow((a - vire + .1)*6., 2.))); }
float relief(vec3 n){
  float a = sin(n.x*3.1 + vit*1.1 + sin(n.y*2.3 + vit*.7)*1.6) * sin(n.y*2.7 - vit*.9) * cos(n.z*3.3 + vit*.6);
  float b = sin(n.x*7.0 - vit*1.7 + n.y*4.0) * sin(n.z*6.2 + vit*1.3);
  float v = sin(n.y*11.0 + t*9.0) * sin(n.x*9.0 - t*7.0);
  float choc = exp(-pow((acos(clamp(n.y,-1.,1.)) - onde)*4.5, 2.0));
  float calme = 1. - etat.x*.55;                                                               // écoute : la surface se tend, des vagues descendent
  float vague = etat.x * sin(acos(clamp(n.y,-1.,1.))*10. + t*5.5) * (.014 + voix*.075);
  float couronne = etat.z * exp(-n.y*n.y*11.) * (.25 + .75*abs(sin(atan(n.z,n.x)*12. + sin(t*1.7)*2.))) * voix*.55;      // parole : une couronne bat à l'équateur
  return (a*1.5 + b*.5)*amp*calme + v*voix*.2*(1.-etat.z*.75) + choc*.14 + vague + couronne;
}`;

const FIB = (n, f) => { for (let i = 0; i < n; i++) { const y = 1 - (2 * i + 1) / n, r = Math.sqrt(1 - y * y), a = i * 2.399963; f(i, Math.cos(a) * r, y, Math.sin(a) * r); } };
const matPoints = (o) => new THREE.ShaderMaterial({ uniforms: { ...U, rayon: { value: o.rayon }, taille: { value: o.taille }, dessin: { value: o.dessin || 0 }, force: { value: o.force }, blanc: { value: o.blanc || 0 } }, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
  vertexShader: `${RELIEF}
uniform float rayon, taille, px, dessin; attribute float g; attribute vec2 cible, ancien; uniform float glisse; varying float l; varying vec4 te;
void main(){
  vec3 n = tors(position); float h = relief(n); te = teint(normalize(position));
  // Réussite : une partie des points s'envole puis renaît à sa place. Démarrage : l'orbe se forme à partir d'un nuage.
  float part = step(.7, fract(g * 7.31)), e = eclat / .72, vol = part * step(eclat, .72) * (1. - (1. - e) * (1. - e)) * (.7 + g * 1.3);
  float vie = mix(1., eclat < .72 ? (1. - e) * 2.2 : (eclat - .72) / .28, part), ne = smoothstep(g * .55, g * .55 + .45, naiss);
  vec4 m = modelViewMatrix * vec4(n * (rayon + h * rayon + g * .05 + vol + (1. - ne) * (1.2 + g * 3.5)), 1.);
  vec3 f = normalize(normalMatrix * n);
  float bord = 1. - abs(f.z);
  l = (.16 + bord * bord * 1.1 + max(h, 0.) * 2.4) * (f.z < 0. ? .45 : 1.) * (.55 + .45 * sin(g * 40. + t * (1.6 + etat.y * 5.))) * vie * ne;
  // Le sujet compris : quatre points sur cinq quittent la sphère et dessinent un symbole, toujours face à nous
  float gros = 1. + g * .9 + max(h, 0.) * 3., q = smoothstep(g * .4, g * .4 + .6, forme);
  if (dessin > .5 && g < .8) {
    vec4 c = viewMatrix * vec4(centre.xyz + vec3(mix(ancien, cible, smoothstep(g * .3, .7 + g * .3, glisse)) * 1.5 + sin(vec2(t * 1.3 + g * 50., t * 1.1 + g * 90.)) * .014, .5 + sin(q * 3.14159) * (g * 2. - .8)) * centre.w, 1.);
    m = mix(m, c, q); l = mix(l, (.4 + .24 * sin(g * 60. + t * 2.6)) * ne, q); gros = mix(gros, 1.05, q);
  } else l *= 1. - forme * (dessin > .5 ? .55 : .9);
  if (bug > .01) { vec2 z = brouille(m.y - centre.y); m.x += z.x * centre.w; te.rgb = mix(te.rgb, vec3(.35, .85, 1.), z.y * .8); }
  gl_PointSize = taille * px * gros * (10. / -m.z);
  gl_Position = projectionMatrix * m;
}`,
  fragmentShader: `uniform float force, blanc; varying float l; varying vec4 te;
void main(){ float d = length(gl_PointCoord - .5) * 2.; if (d > 1.) discard; float a = (1. - d) * (1. - d); gl_FragColor = vec4(mix(te.rgb, vec3(1.), min(1., blanc + l * .22 + te.a * .55)), a * (l + te.a * .7) * force); }` });
function nuee(n, o) {
  const g = new THREE.BufferGeometry(), p = new Float32Array(n * 3), s = new Float32Array(n);
  FIB(n, (i, x, y, z) => { p[i * 3] = x; p[i * 3 + 1] = y; p[i * 3 + 2] = z; s[i] = Math.random(); });
  g.setAttribute("position", new THREE.BufferAttribute(p, 3)); g.setAttribute("g", new THREE.BufferAttribute(s, 1)); g.setAttribute("cible", new THREE.BufferAttribute(new Float32Array(n * 2), 2)); g.setAttribute("ancien", new THREE.BufferAttribute(new Float32Array(n * 2), 2));
  const m = new THREE.Points(g, matPoints(o)); m.frustumCulled = false; reactor.add(m); return m;
}
const peau = nuee(LOW ? 5200 : 11000, { rayon: 1.95, taille: 3.1, force: 1.15, dessin: 1 });
const noyau = nuee(LOW ? 900 : 1800, { rayon: 0.82, taille: 3.4, force: 0.95, blanc: 0.35 });

// Filaments : grands arcs fermés qui épousent le même relief que la peau
const filaments = (() => {
  const NB = LOW ? 16 : 26, PAS = LOW ? 72 : 110, p = [], g = [], q = new THREE.Quaternion(), v = new THREE.Vector3(), axe = new THREE.Vector3();
  for (let k = 0; k < NB; k++) {
    axe.set(Math.random() - .5, Math.random() - .5, Math.random() - .5).normalize(); q.setFromUnitVectors(new THREE.Vector3(0, 0, 1), axe);
    const haut = (Math.random() - .5) * 1.5, r = Math.sqrt(1 - haut * haut), ouverture = 1.6 + Math.random() * 4.6, dep = Math.random() * 6.3;
    for (let i = 0; i < PAS; i++) for (const j of [i, i + 1]) {
      const a = dep + (j / PAS) * ouverture; v.set(Math.cos(a) * r, Math.sin(a) * r, haut).applyQuaternion(q);
      p.push(v.x, v.y, v.z); g.push(k / NB + j / PAS);
    }
  }
  const geo = new THREE.BufferGeometry(); geo.setAttribute("position", new THREE.Float32BufferAttribute(p, 3)); geo.setAttribute("g", new THREE.Float32BufferAttribute(g, 1));
  const m = new THREE.LineSegments(geo, new THREE.ShaderMaterial({ uniforms: U, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
    vertexShader: `${RELIEF} attribute float g; varying float l; varying vec4 te; void main(){ vec3 n = tors(normalize(position)); float h = relief(n); te = teint(normalize(position)); vec3 f = normalize(normalMatrix * n);
      float train = fract(g - t * .16 - vit * .05); l = naiss * naiss * (.1 + .5 * pow(1. - abs(f.z), 2.) + (.9 + etat.y * .8) * pow(train, 14. - etat.y * 6.)) * (f.z < 0. ? .4 : 1.) * (1. - forme * .93);
      vec4 m = modelViewMatrix * vec4(n * 1.95 * (1. + h), 1.); if (bug > .01) m.x += brouille(m.y - centre.y).x * centre.w; gl_Position = projectionMatrix * m; }`,
    fragmentShader: `varying float l; varying vec4 te; void main(){ gl_FragColor = vec4(mix(te.rgb, vec3(1.), min(1., l * .35 + te.a * .4)), l + te.a * .25); }` }));
  m.frustumCulled = false; reactor.add(m); return m;
})();

// Lueur du cœur
const glowTex = (() => {
  const c = document.createElement("canvas"); c.width = c.height = 128;
  const g = c.getContext("2d"), r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.18, "rgba(255,255,255,.5)"); r.addColorStop(0.5, "rgba(255,255,255,.12)"); r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r; g.fillRect(0, 0, 128, 128);
  return new THREE.CanvasTexture(c);
})();
const lueur = (op) => { const s = new THREE.Sprite(add(new THREE.SpriteMaterial({ map: glowTex, color: accent, transparent: true, opacity: op, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending }))); reactor.add(s); return s; };
const halo = lueur(0.34), coeur = lueur(0.95);

// Instruments : peu d'anneaux, fins et exacts
const cercle = (r, op, de = 0, arc = Math.PI * 2, larg = 0.012) => new THREE.Mesh(new THREE.RingGeometry(r - larg / 2, r + larg / 2, Math.ceil(180 * arc / 6.28), 1, de, arc),
  add(new THREE.MeshBasicMaterial({ color: accent, transparent: true, opacity: op, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending })));
const cadran = new THREE.Group(); reactor.add(cadran);
// Le regard : un iris autour du cœur, qui suit la souris, le doigt, la frappe ou la fiche ouverte ; il s'ouvre pour écouter et se resserre pour réfléchir
const iris = new THREE.Group(); reactor.add(iris); const irisMats = [];
for (const [r, o, de, a, l] of [[1.02, 0.55, 0, Math.PI * 2, 0.014], [0.62, 0.5, 0.5, 2.1, 0.022], [0.62, 0.5, 0.5 + Math.PI, 2.1, 0.022]]) { const m = cercle(r, o, de, a, l); m.userData.op = o; m.material.depthTest = false; irisMats.push([m.material, o]); iris.add(m); }
{ const p = []; for (let i = 0; i < 72; i++) { const a = (i / 72) * Math.PI * 2, l = i % 6 ? 0.055 : 0.12; p.push(Math.cos(a) * 1.07, Math.sin(a) * 1.07, 0, Math.cos(a) * (1.07 + l), Math.sin(a) * (1.07 + l), 0); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(p, 3)); const m = add(new THREE.LineBasicMaterial({ color: accent, transparent: true, opacity: 0.5, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending })); irisMats.push([m, 0.5]); iris.add(new THREE.LineSegments(g, m)); }
const regard = { x: 0, y: 0, bx: 0, by: 0, vu: -1e9, sx: 0, sy: 0, hasard: 0, ouvert: 1, lu: 0 };
addEventListener("pointermove", (e) => { regard.vu = performance.now(); regard.sx = e.clientX; regard.sy = e.clientY; }, { passive: true });
function cible(now, st) {      // relue dix fois par seconde : la mesure de la page coûte plus cher que le mouvement
  const el = document.getElementById("reactor"), b = el?.getBoundingClientRect(); if (!b) return; const vers = (x, y) => { const dx = x - b.left - b.width / 2, dy = -(y - b.top - b.height / 2), d = Math.hypot(dx, dy) || 1, f = Math.min(1, d / (innerHeight * 0.42)); regard.bx = (dx / d) * f; regard.by = (dy / d) * f; };
  const z = document.getElementById("input"), fiche = document.body.classList.contains("scene");
  if (CALME) regard.bx = regard.by = 0;
  else if (st === "thinking") { regard.bx = 0.55 * Math.cos(now * 0.0016); regard.by = 0.45 + 0.25 * Math.sin(now * 0.0023); }      // il cherche, les yeux en l'air
  else if (st === "speaking") regard.bx = regard.by = 0;      // il vous parle : droit devant
  else if (z && document.activeElement === z && z.value) { const r = z.getBoundingClientRect(); vers(r.left + Math.min(r.width, 30 + z.value.length * 8), r.top + r.height / 2); }
  else if (now - regard.vu < 3500) vers(regard.sx, regard.sy);
  else if (fiche) { const r = document.getElementById("stage")?.getBoundingClientRect(); if (r) vers(r.left + r.width / 2, r.top + r.height / 3); }
  else if (now > regard.hasard) { regard.hasard = now + 2200 + Math.random() * 4200; const loin = Math.random() < 0.45 ? 0 : 0.25 + Math.random() * 0.4, a = Math.random() * 6.283; regard.bx = Math.cos(a) * loin; regard.by = Math.sin(a) * loin * 0.6; }
}
function regarde(now, dt, st, fo) {
  if (now - regard.lu > 100) { regard.lu = now; cible(now, st); }
  const k = Math.min(1, dt * 7); regard.x += (regard.bx - regard.x) * k; regard.y += (regard.by - regard.y) * k;
  regard.ouvert += ((st === "listening" ? 1.2 : st === "thinking" ? 0.8 : 1) + U.voix.value * 0.16 - regard.ouvert) * Math.min(1, dt * 8);
  const X = regard.x * 0.5, Y = regard.y * 0.5; iris.position.set(X * 1.12, Y * 1.12, 0.6); iris.rotation.set(-regard.y * 0.42, regard.x * 0.42, iris.rotation.z + dt * (st === "thinking" ? 0.9 : 0.06)); iris.scale.setScalar(regard.ouvert);
  coeur.position.set(X * 1.25, Y * 1.25, 0.5); halo.position.set(X * 0.5, Y * 0.5, 0); noyau.position.set(X, Y, 0); for (const [m, o] of irisMats) m.opacity = o * (1 - fo) * Math.min(1, U.naiss.value * 1.2);
}
cadran.add(cercle(2.72, 0.2));
// Une liaison manque (Google coupé) : un arc orange bat lentement en bas à droite du cadran
const arcManque = new THREE.Mesh(new THREE.RingGeometry(2.94, 2.99, 24, 1, -0.95, 0.42), new THREE.MeshBasicMaterial({ color: 0xffb054, transparent: true, opacity: 0, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending })); arcManque.visible = false; cadran.add(arcManque);
const manque = (oui) => { arcManque.visible = !!oui; };
const grad = (() => {
  const p = []; for (let i = 0; i < 180; i++) { const a = (i / 180) * Math.PI * 2, l = i % 15 ? 0.045 : 0.13; p.push(Math.cos(a) * 2.79, Math.sin(a) * 2.79, 0, Math.cos(a) * (2.79 + l), Math.sin(a) * (2.79 + l), 0); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(p, 3));
  return new THREE.LineSegments(g, add(new THREE.LineBasicMaterial({ color: accent, transparent: true, opacity: 0.42, depthWrite: false })));
})();
cadran.add(grad);
const arcs = new THREE.Group(); for (let k = 0; k < 3; k++) arcs.add(cercle(2.6, 0.9, (k * Math.PI * 2) / 3, 0.5 + k * 0.22, 0.03)); cadran.add(arcs);
const scan = cercle(2.72, 0, 0, 1.1, 0.05); cadran.add(scan);
const orbite1 = cercle(2.35, 0.26, 0, 5.2, 0.01), orbite2 = cercle(2.48, 0.18, 1, 4.6, 0.008);
// Écoute : des anneaux se resserrent vers l'orbe. Réussite : une onde part vers l'extérieur.
const appels = [0, 1, 2].map(() => { const c = cercle(2.72, 0, 0, Math.PI * 2, 0.02); cadran.add(c); return c; }), onde = cercle(2.2, 0, 0, Math.PI * 2, 0.05); cadran.add(onde);
orbite1.rotation.x = 1.2; orbite2.rotation.y = 1.15; reactor.add(orbite1, orbite2);

// Réflexion : chaque outil utilisé devient un satellite sur sa propre orbite ; la réponse prête, tous retombent dans le cœur
const sats = [0, 1, 2, 3, 4].map((i) => {
  const g = new THREE.Group(), s = lueur(0), o = cercle(1, 0, 0, Math.PI * 2, 0.008), q = cercle(1, 0, -0.9, 0.9, 0.03);
  g.add(s, o, q); g.rotation.set(1.05 + i * 0.5, 0.5 - i * 0.62, 0); reactor.add(g); return { g, s, o, q, r: 0, vu: 0, on: 0, a: i * 2.1, v: 1.5 - i * 0.16 };
});
let nSat = 0;
function outil() { touched = performance.now(); const s = sats[nSat++ % sats.length]; s.on = 1; s.r = s.vu > 0.1 ? s.r : 0.5; }
// Temps écoulé : un arc fait le tour du cadran en trente secondes
const attente = cercle(2.98, 0, Math.PI / 2 - Math.PI * 2, Math.PI * 2, 0.035); cadran.add(attente); attente.geometry.setDrawRange(0, 0);

// Minuteur : cent vingt traits autour du cadran, qui s'éteignent un à un dans le sens des aiguilles
const dixieme = (() => {
  const p = []; for (let i = 0; i < 120; i++) { const a = Math.PI / 2 + ((i + 0.5) / 120) * Math.PI * 2, l = i % 10 ? 0.13 : 0.22; p.push(Math.cos(a) * 3.12, Math.sin(a) * 3.12, 0, Math.cos(a) * (3.12 + l), Math.sin(a) * (3.12 + l), 0); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(p, 3)); const m = (o) => add(new THREE.LineBasicMaterial({ color: accent, transparent: true, opacity: o, depthWrite: false, blending: THREE.AdditiveBlending }));
  const vide = new THREE.LineSegments(g.clone(), m(0)), plein = new THREE.LineSegments(g, m(0)), tete = lueur(0); tete.scale.setScalar(0.5); cadran.add(vide, plein, tete); return { vide, plein, tete, fin: 0, total: 1, vu: 0 };
})();
function minuteur(fin, total, an) { dixieme.fin = fin; if (fin) dixieme.total = total; dixieme.an = !!(fin && an); }      // an : les dernières secondes de l'année

// Le sol : une nappe de points sous l'orbe. Chaque question, chaque changement d'état, chaque mot dit y envoie une onde qui s'éloigne
// Le sillage : la poussière et le sol réagissent à la main (souris ou doigt) ; tout se calcule sur la carte graphique
const SILLAGE = { paume: { value: new THREE.Vector2(9, 9) }, file: { value: new THREE.Vector2() }, souffle: { value: 0 }, ratio: { value: 1 } }, geste = { x: 0, y: 0, vx: 0, vy: 0, f: 0, vu: 0 };
if (!CALME) for (const ev of ["pointermove", "pointerdown"]) addEventListener(ev, (e) => {
  const x = e.clientX / innerWidth * 2 - 1, y = 1 - e.clientY / innerHeight * 2, n = performance.now();
  if (n - geste.vu > 400 || ev === "pointerdown") { SILLAGE.paume.value.set(x, y); geste.vx = geste.vy = 0; } else { geste.vx += x - geste.x; geste.vy += y - geste.y; }
  geste.f = Math.min(1, geste.f + (ev === "pointerdown" ? 1 : (Math.abs(x - geste.x) + Math.abs(y - geste.y)) * 3)); geste.x = x; geste.y = y; geste.vu = n;
}, { passive: true });
function sillage(dt) {
  const k = Math.min(1, dt * 9), s = SILLAGE.souffle; SILLAGE.paume.value.x += (geste.x - SILLAGE.paume.value.x) * k; SILLAGE.paume.value.y += (geste.y - SILLAGE.paume.value.y) * k; SILLAGE.ratio.value = innerWidth / innerHeight;
  geste.f *= Math.exp(-dt * 1.1); geste.vx *= Math.exp(-dt * 3.5); geste.vy *= Math.exp(-dt * 3.5); s.value += ((FX.urgence || FX.perdu ? 0 : geste.f) - s.value) * Math.min(1, dt * 6); SILLAGE.file.value.set(Math.max(-1, Math.min(1, geste.vx)), Math.max(-1, Math.min(1, geste.vy)));
}
const sol = (() => {
  const nx = LOW ? 84 : 120, nz = LOW ? 30 : 44, p = new Float32Array(nx * nz * 3); let i = 0;
  for (let z = 0; z < nz; z++) for (let x = 0; x < nx; x++) { p[i++] = (x / (nx - 1) - 0.5) * 22; p[i++] = 0; p[i++] = 2.2 - Math.pow(z / (nz - 1), 1.35) * 15; }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(p, 3));
  const m = new THREE.Points(g, new THREE.ShaderMaterial({ uniforms: { t: U.t, voix: U.voix, col: U.col, px: { value: 1 }, etat: U.etat, onde: { value: 40 }, vie: { value: 0 }, foyer: { value: 0 }, ...SILLAGE }, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
    vertexShader: `uniform float t, voix, px, onde, vie, foyer, souffle, ratio; uniform vec2 paume; uniform vec3 etat; varying float l;
void main(){
  vec3 p = position; float d = length(vec2(p.x - foyer, (p.z + 1.) * 1.15));
  float front = exp(-pow((d - onde) * .95, 2.)) * exp(-onde * .13);                                  // l'onde s'éloigne et s'éteint
  float parle = etat.z * voix * sin(d * 2.6 - t * 7.) * exp(-d * .2);                                // la voix fait des cercles
  float ecoute = etat.x * sin(d * 2.2 + t * 4.) * exp(-d * .22) * (.35 + voix);                      // l'écoute les ramène vers l'orbe
  float houle = sin(p.x * .7 + t * .5) * sin(p.z * .8 - t * .37);
  float h = houle * .09 + front * .85 + parle * .55 + ecoute * .22; p.y += h;
  vec4 m = modelViewMatrix * vec4(p, 1.); float loin = -m.z;
  l = (.6 + .4 * houle + front * 1.9 + max(parle, 0.) * 2.6 + max(ecoute, 0.) * 1.8) * smoothstep(21., 11., loin) * smoothstep(11., 6., abs(p.x)) * smoothstep(0., .9, vie * 14. - d) * (.55 + .45 * exp(-d * .16));
  vec4 q = projectionMatrix * m; vec2 v = (q.xy / q.w - paume) * vec2(ratio, 1.6); float pres = souffle * exp(-dot(v, v) * 9.); q.y += pres * .07 * q.w; l += pres * 1.1;      // le sol se soulève et s'éclaire sous la main
  gl_PointSize = px * (2.6 + front * 2. + pres * 1.6) * 13. / loin; gl_Position = q;
}`,
    fragmentShader: `uniform vec3 col; varying float l; void main(){ float d = length(gl_PointCoord - .5) * 2.; if (d > 1.) discard; gl_FragColor = vec4(mix(col, vec3(1.), clamp(l - .5, 0., .45)), (1. - d) * l); }` }));
  m.frustumCulled = false; m.position.y = -3.35; scene.add(m); return m;
})();
let rond = 40;
const vague = () => { if (!CALME) rond = 0.2; };

// Couronne de voix : 96 barres autour du cadran, poussées par le volume réel de la voix (celle de Jarvis, ou la vôtre quand il écoute)
const couronne = (() => {
  const N = 96, p = [], e = [], n = [];
  for (let i = 0; i < N; i++) { const a = (i / N) * Math.PI * 2, d = 0.0125; for (const [c, h] of [[-1, 0], [1, 0], [1, 1], [-1, 0], [1, 1], [-1, 1]]) { p.push(Math.cos(a + c * d), Math.sin(a + c * d), 0); e.push(h); n.push(i); } }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute(p, 3)); g.setAttribute("bout", new THREE.Float32BufferAttribute(e, 1)); g.setAttribute("n", new THREE.Float32BufferAttribute(n, 1));
  const m = new THREE.Mesh(g, new THREE.ShaderMaterial({ uniforms: { t: U.t, voix: U.voix, col: U.col, vu: { value: 0 }, dedans: { value: 0 } }, transparent: true, depthWrite: false, depthTest: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
    vertexShader: `uniform float t, voix, vu, dedans; attribute float bout, n; varying float l;
void main(){ float k = abs(n - 48.) / 48., s = k * 9.;                                                // symétrique : graves en haut, aigus en bas
  float b = .5 + .5 * sin(s * 2.1 - t * 6.3) * sin(s * 5.3 + t * 9.1) + .28 * sin(s * 11. - t * 15.);
  float h = clamp(voix, 0., 1.2) * max(b, .06) * (1.2 - k * .85), r = 2.93 + bout * (.03 + h * .82) * mix(1., -.55, dedans);
  l = vu * (.32 + h * 1.1) * mix(1., .35, bout); gl_Position = projectionMatrix * modelViewMatrix * vec4(position.xy * r, 0., 1.); }`,
    fragmentShader: `uniform vec3 col; varying float l; void main(){ gl_FragColor = vec4(mix(col, vec3(1.), l * .25), l); }` }));
  m.frustumCulled = false; m.rotation.z = Math.PI * 1.5; m.visible = false; cadran.add(m); return m;
})();

// Mode ambiant : la journée entière en un cadran de 24 heures, minuit en bas, midi en haut. Le jour en doré, la nuit à peine visible, un point pour maintenant, un trait par rappel
const jour24 = new THREE.Group(); cadran.add(jour24); jour24.visible = false;
const J24 = { vu: 0, soleil: [], rappels: [], fait: "", mats: [] }, angle24 = (h) => -Math.PI / 2 - (h / 24) * Math.PI * 2;
const arc24 = (h1, h2, r, larg, col, op) => { const n = Math.max(2, Math.ceil((h2 - h1) * 8)), m = new THREE.Mesh(new THREE.RingGeometry(r - larg / 2, r + larg / 2, n, 1, angle24(h2), ((h2 - h1) / 24) * Math.PI * 2), new THREE.MeshBasicMaterial({ color: col, transparent: true, opacity: 0, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending })); m.userData.op = op; J24.mats.push(m.material); m.material.userData.op = op; jour24.add(m); return m; };
let maintenant = null;
function dessine24() {
  for (const m of [...jour24.children]) { jour24.remove(m); m.geometry.dispose?.(); m.material.dispose(); } J24.mats = [];
  const [a, b] = J24.soleil.length === 2 ? J24.soleil : [0, 0]; arc24(0, 24, 3.2, 0.012, 0x6f93a6, 0.35); if (b > a) arc24(a, b, 3.2, 0.05, 0xffc46b, 0.85);
  for (let h = 0; h < 24; h += 3) arc24(h - 0.035, h + 0.035, h % 6 ? 3.12 : 3.09, h % 6 ? 0.05 : 0.11, 0xbfe0ec, 0.6);
  for (const h of J24.rappels) arc24(h - 0.07, h + 0.07, 3.33, 0.13, 0x8dffc4, 0.95);
  maintenant = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: 0xffffff, transparent: true, opacity: 0, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending })); maintenant.scale.setScalar(0.55); maintenant.material.userData.op = 1; J24.mats.push(maintenant.material); jour24.add(maintenant);
}
function journee(soleil, rappels) {
  const H = (rappels || []).map((x) => +x.slice(0, 2) + +x.slice(3, 5) / 60).filter((x) => x >= 0 && x < 24), k = JSON.stringify([soleil, H]); if (k === J24.fait) return;
  J24.fait = k; J24.soleil = soleil || []; J24.rappels = H; dessine24();
}
dessine24();

// Jours de fête : une poussière de couleur tombe derrière l'orbe (or au réveillon, neige à Noël…) ; rien les autres jours
const FETES = { "12-31": [0xffc861, 0xfff1c9], "1-1": [0xffc861, 0xfff1c9], "12-24": [0xffffff, 0xcfe8ff], "12-25": [0xffffff, 0xcfe8ff], "2-14": [0xff6f9c, 0xffc2d4], "7-14": [0x4d7dff, 0xffffff, 0xff4b4b], "10-31": [0xff8a2b, 0xa066ff] };
const paillettes = (() => {
  const j = window.JOUR_ESSAI || new Date(), C = FETES[j.getMonth() + 1 + "-" + j.getDate()]; if (!C || CALME) return null;
  const n = LOW ? 140 : 240, p = new Float32Array(n * 3), c = new Float32Array(n * 3), k = new THREE.Color(); for (let i = 0; i < n; i++) { p.set([(Math.random() - 0.5) * 19, (Math.random() - 0.5) * 12, -5 + Math.random() * 5], i * 3); k.set(C[i % C.length]); c.set([k.r, k.g, k.b], i * 3); }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(p, 3)); g.setAttribute("teint", new THREE.BufferAttribute(c, 3));
  const m = new THREE.Points(g, new THREE.ShaderMaterial({ uniforms: { t: { value: 0 }, px: { value: 1 } }, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
    vertexShader: `uniform float t, px; attribute vec3 teint; varying vec4 c; void main(){ vec3 p = position; float g = fract(p.x * 7.31 + p.z * 3.17); p.y = mod(p.y - t * (.16 + g * .3) + 6., 12.) - 6.; p.x += sin(t * (.3 + g * .5) + g * 40.) * .35;
  float l = .35 + .65 * pow(.5 + .5 * sin(t * (1.1 + g * 2.) + g * 60.), 3.); c = vec4(teint, l * smoothstep(6., 4.6, abs(p.y))); vec4 m = modelViewMatrix * vec4(p, 1.); gl_PointSize = px * (6.5 + g * 7.) * 10. / -m.z; gl_Position = projectionMatrix * m; }`,
    fragmentShader: `varying vec4 c; void main(){ float d = length(gl_PointCoord - .5) * 2.; if (d > 1.) discard; gl_FragColor = vec4(c.rgb, (1. - d) * (1. - d) * c.a * 1.7); }` }));
  m.frustumCulled = false; scene.add(m); return m;
})();
// Réponse météo : le temps annoncé passe dans la scène, une douzaine de secondes. 0 pluie, 1 neige, 2 soleil (des rayons partent de l'orbe)
const meteo = (() => {
  const n = LOW ? 260 : 460, p = new Float32Array(n * 6), a = new Float32Array(n * 6), b = new Float32Array(n * 2);
  for (let i = 0; i < n; i++) { const x = Math.random(), y = Math.random(), z = Math.random(), h = Math.random(), v = Math.random(), w = Math.random(); for (const k of [0, 1]) { p.set([x, y, z], (i * 2 + k) * 3); a.set([h, v, w], (i * 2 + k) * 3); b[i * 2 + k] = k; } }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(p, 3)); g.setAttribute("a", new THREE.BufferAttribute(a, 3)); g.setAttribute("bout", new THREE.BufferAttribute(b, 1));
  const m = new THREE.LineSegments(g, new THREE.ShaderMaterial({ uniforms: { t: { value: 0 }, force: { value: 0 }, genre: { value: 0 }, vent: { value: 0 }, eclair: { value: 0 }, centre: U.centre }, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
    vertexShader: `uniform float t, force, genre, eclair, vent; uniform vec4 centre; attribute vec3 a; attribute float bout; varying vec4 c;
void main(){ vec3 p; float l;
  if (genre > 2.5) { float x = mod(position.x * 26. + t * (9. + a.y * 9.), 26.) - 13. - bout * (1.1 + a.z * 2.2), z = -5. + position.z * 6.;      // grand vent sec : des filets d'air couchés
    p = vec3(x, (position.y - .5) * 11. + sin(x * .55 + a.x * 30.) * .28 + sin(t * .7 + a.y * 9.) * .15, z); c = vec4(.72, .88, 1., (1. - bout) * .34 * (.4 + .6 * position.z) * step(a.x, .55) * force); }
  else if (genre > 1.5) { float an = position.x * 6.2832 + t * .05, k = fract(a.x + t * (.1 + a.y * .12)), r = (1.35 + k * (3. + position.y * 5.) + bout * (.25 + k * 1.3)) * centre.w * 1.9; p = centre.xyz + vec3(cos(an) * r, sin(an) * r, -.6); l = smoothstep(0., .15, k) * pow(1. - k, 1.4) * (1. - bout * .75) * 1.1; c = vec4(mix(vec3(1., .72, .28), vec3(1., .95, .75), a.z), l * force); }
  else { float nei = step(.5, genre), v = mix(9. + a.y * 5., .8 + a.y * .8, nei), y = mod(position.y * 13. - t * v, 13.) - 6.5, z = -5. + position.z * 6.;
    float pen = .12 + vent * (1.25 + .25 * sin(t * 1.3 + position.z * 2.)); p = vec3((position.x - .5) * (21. + vent * 16.) + mix(y * pen, sin(t * (.5 + a.y) + a.x * 40.) * .5 + y * vent * 1.6, nei), y, z); float lon = mix(.5 + a.z * .55, .045 + a.z * .03, nei); p.xy += bout * mix(vec2(pen, 1.) * lon, vec2(cos(a.x * 40. + t * (a.y + .4)), sin(a.x * 40. + t * (a.y + .4))) * lon, nei);
    l = mix((1. - bout) * .5 + .08, .95, nei) * (.45 + .55 * position.z); c = vec4(mix(vec3(.55, .8, 1.), vec3(1.), max(nei, eclair)), l * force * (1. + eclair * 1.6)); }
  gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.); }`,
    fragmentShader: `varying vec4 c; void main(){ gl_FragColor = c; }` }));
  m.frustumCulled = false; m.visible = false; scene.add(m); return Object.assign(m, { fin: 0, orage: false });
})();
function meteoVue(quoi, kmh = 0) {      // kmh : rafales ; elles couchent la pluie, et se voient seules par temps sec
  const mouille = { pluie: 0, orage: 0, neige: 1 }[quoi], g = mouille ?? (kmh >= 60 ? 3 : { soleil: 2, eclaircie: 2 }[quoi]); if (g === undefined || CALME || level > 2 || FX.perdu || FX.urgence || document.hidden) return false;
  meteo.material.uniforms.genre.value = g; meteo.material.uniforms.vent.value = Math.max(0, Math.min(1, (kmh - 35) / 60)); meteo.orage = quoi === "orage"; meteo.fin = performance.now() + 12000; meteo.visible = true; touched = performance.now(); return true;
}
// Mode ambiant, la nuit : une vraie constellation de la saison se trace à côté de l'orbe, reste un moment et s'efface
const CIELS = {      // étoiles [x, y, éclat] et traits
  "Orion": [[[.25, .85, 1.5], [.7, .8, 1.1], [.42, .48, 1], [.5, .52, 1], [.58, .56, 1], [.35, .12, 1], [.8, .15, 1.6], [.5, .97, .7]], "02 14 23 34 25 46 07 71"],
  "Grande Ourse": [[[.03, .4, 1.1], [.2, .6, 1.1], [.34, .62, 1.1], [.5, .6, .8], [.55, .4, 1], [.85, .4, 1], [.9, .66, 1.2]], "01 12 23 34 45 56 63"],
  "Cassiopée": [[[.03, .7, 1], [.26, .32, 1], [.5, .55, 1.1], [.74, .16, 1.2], [.97, .52, 1.1]], "01 12 23 34"],
  "Lion": [[[.76, .3, 1.5], [.72, .55, 1.1], [.78, .7, .8], [.93, .76, .9], [.03, .36, 1.2], [.26, .62, 1], [.28, .38, .9]], "01 12 23 15 54 46 60 56"],
  "Cygne": [[[.18, .92, 1.5], [.4, .64, 1.1], [.95, .04, 1], [.14, .3, 1], [.72, .9, 1]], "01 12 31 14"],
  "Lyre": [[[.68, .93, 1.7], [.58, .74, .8], [.38, .68, .8], [.24, .12, 1], [.45, .16, 1]], "01 12 23 34 41"] };
const SAISON = (m) => m > 9 || m < 3 ? ["Orion", "Cassiopée", "Grande Ourse"] : m < 5 ? ["Lion", "Grande Ourse"] : ["Cygne", "Lyre", "Cassiopée", "Grande Ourse"];
const astres = (() => {
  const c = document.createElement("canvas"); c.width = c.height = 512; const tex = new THREE.CanvasTexture(c);
  const m = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({ uniforms: { carte: { value: tex }, p: { value: 0 }, force: { value: 0 }, t: { value: 0 }, col: U.col }, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
    vertexShader: "varying vec2 u; void main(){ u = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }",
    fragmentShader: `uniform sampler2D carte; uniform float p, force, t; uniform vec3 col; varying vec2 u;
void main(){ vec4 k = texture2D(carte, u); float etoile = k.r, trait = k.g, nom = k.b, vu = smoothstep(u.x - .12, u.x, p * 1.15), sc = .8 + .2 * sin(t * 2.3 + u.x * 40. + u.y * 23.);
  gl_FragColor = vec4(mix(col, vec3(1.), etoile * .8), (etoile * sc + trait * .34 * vu + nom * .5 * smoothstep(.8, 1., p)) * force); }` }));
  m.visible = false; m.frustumCulled = false; scene.add(m); return Object.assign(m, { c, tex, fin: 0, tour: -1, suite: 0, ne: 0 });
})();
function constelle(now) {
  const L = SAISON((window.JOUR_ESSAI || new Date()).getMonth()), nom = L[++astres.tour % L.length], [E, tr] = CIELS[nom], x = astres.c.getContext("2d"), S = 512, X = (e) => 60 + e[0] * (S - 120), Y = (e) => 40 + (1 - e[1]) * (S - 150);
  x.globalCompositeOperation = "source-over"; x.fillStyle = "#000"; x.fillRect(0, 0, S, S); x.globalCompositeOperation = "lighter"; x.strokeStyle = "#0f0"; x.lineWidth = 2.4;
  for (const q of tr.split(" ")) { const a = E[+q[0]], b = E[+q[1]]; x.beginPath(); x.moveTo(X(a), Y(a)); x.lineTo(X(b), Y(b)); x.stroke(); }
  for (const e of E) { const r = 15 * e[2], g = x.createRadialGradient(X(e), Y(e), 0, X(e), Y(e), r); g.addColorStop(0, "#f00"); g.addColorStop(0.25, "rgba(255,0,0,.75)"); g.addColorStop(1, "rgba(255,0,0,0)"); x.fillStyle = g; x.beginPath(); x.arc(X(e), Y(e), r, 0, 7); x.fill(); }
  x.fillStyle = "#00f"; x.font = "400 25px Saira, system-ui, sans-serif"; x.textAlign = "center"; x.fillText(nom, S / 2, S - 30); astres.tex.needsUpdate = true;
  const h = Math.tan(camera.fov * Math.PI / 360) * 12, w = h * camera.aspect, haut = camera.aspect < 1, c = astres.tour % 2 ? -1 : 1, T = haut ? Math.min(3.2, w * 0.86) : Math.min(4.4, w * 0.5);
  astres.position.set(c * (haut ? w * 0.38 : w * 0.66), haut ? h * 0.77 : h * 0.34, -2); astres.scale.setScalar(T); astres.ne = now; astres.fin = now + 21000; astres.suite = now + 32000; astres.visible = true;
}
function cielNuit(now, dt, t) {
  const h = (window.JOUR_ESSAI || new Date()).getHours(), on = document.body.classList.contains("repos") && (h >= 20 || h < 7) && !CALME && level < 3 && !FX.perdu && !FX.urgence && artifice < 0;
  if (!on && !astres.visible) { astres.suite = now + 9000; return; }
  if (on && !astres.visible && now > astres.suite) constelle(now);
  const u = astres.material.uniforms; u.t.value = t % 1000; u.p.value = Math.min(1, Math.max(0, (now - astres.ne - 900) / 4200)); u.force.value += ((on && now < astres.fin ? 1 : 0) - u.force.value) * Math.min(1, dt * (on ? 0.9 : 5)); if (now > astres.ne + 500 && u.force.value < 0.01) astres.visible = false;
}
// Poussière lointaine
const N = LOW ? 260 : 700, pos = new Float32Array(N * 3);
for (let i = 0; i < N; i++) { pos[i * 3] = (Math.random() - 0.5) * 26; pos[i * 3 + 1] = (Math.random() - 0.5) * 15; pos[i * 3 + 2] = -9 + Math.random() * 11; }
const dust = new THREE.Points(new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(pos, 3)),
  new THREE.ShaderMaterial({ uniforms: { col: U.col, map: { value: glowTex }, haut: { value: 800 }, ...SILLAGE }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending,
    vertexShader: `uniform float haut, souffle, ratio; uniform vec2 paume, file; varying float l;
void main(){ vec4 m = modelViewMatrix * vec4(position, 1.), q = projectionMatrix * m; vec2 n = q.xy / q.w, d = (n - paume) * vec2(ratio, 1.); float r = length(d) + 1e-4, f = souffle * exp(-r * r * 7.);      // près de la main
  vec2 tour = vec2(-d.y, d.x) / r; n += (d / r * .07 + tour * .1 + file * .22) * f / vec2(ratio, 1.); q.xy = n * q.w; l = .5 + f * 1.5;
  gl_PointSize = .05 * haut * projectionMatrix[1][1] * .5 / -m.z * (1. + f * 1.5); gl_Position = q; }`,
    fragmentShader: `uniform vec3 col; uniform sampler2D map; varying float l; void main(){ vec4 c = texture2D(map, gl_PointCoord); gl_FragColor = vec4(c.rgb * mix(col, vec3(1.), clamp(l - .6, 0., .4)), c.a * l); }` }));
dust.frustumCulled = false; scene.add(dust);

// Le flux : des filets de lumière convergent vers l'orbe pendant la réflexion, repartent de lui quand il parle
const flux = (() => {
  const n = LOW ? 230 : 420, p = new Float32Array(n * 6), a = new Float32Array(n * 6), b = new Float32Array(n * 2);
  for (let i = 0; i < n; i++) { const an = Math.random() * 6.2832, z = (Math.random() - 0.5) * 1.5, h = Math.random(), v = 0.55 + Math.random() * 0.9; for (const k of [0, 1]) { p.set([Math.cos(an), Math.sin(an) * 0.86, z], (i * 2 + k) * 3); a.set([h, v, Math.random()], (i * 2 + k) * 3); b[i * 2 + k] = k; } }
  for (let i = 0; i < n; i++) a[(i * 2 + 1) * 3 + 2] = a[i * 6 + 2];
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(p, 3)); g.setAttribute("a", new THREE.BufferAttribute(a, 3)); g.setAttribute("bout", new THREE.BufferAttribute(b, 1));
  const m = new THREE.LineSegments(g, new THREE.ShaderMaterial({ uniforms: { col: U.col, cours: { value: 0 }, force: { value: 0 }, sens: { value: 1 } }, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
    vertexShader: `uniform float cours, force, sens; attribute vec3 a; attribute float bout; varying float l;
void main(){ float k = fract(a.x - cours * a.y * .32), r = 2.75 + pow(k, 1.6) * 6.5, q = (.12 + .75 * k) * (.4 + a.z * .8);      // plus loin, plus vite, plus long
  float tour = (1. - k) * .5 * (a.z - .3); vec2 d = mat2(cos(tour), sin(tour), -sin(tour), cos(tour)) * position.xy;
  l = force * smoothstep(0., .12, k) * smoothstep(1., .72, k) * mix(1., .0, abs(bout - step(sens, 0.))) * (.35 + a.z * .65);
  gl_Position = projectionMatrix * modelViewMatrix * vec4(d * (r + bout * q), position.z * k, 1.); }`,
    fragmentShader: `uniform vec3 col; varying float l; void main(){ gl_FragColor = vec4(mix(col, vec3(1.), .25), l); }` }));
  m.frustumCulled = false; m.visible = false; reactor.add(m); return m;
})();

// ---------- Post-traitement : lueur ----------
const composer = new EffectComposer(renderer);
composer.addPass(new RenderPass(scene, camera));
const bloom = new UnrealBloomPass(new THREE.Vector2(512, 512), LOW ? 0.55 : 0.65, 0.5, 0.3);
composer.addPass(bloom);
composer.addPass(new OutputPass());

// ---------- Qualité : baisse toute seule si les images arrivent en retard ----------
let level = LOW && !MOBILE ? 1 : 0;       // 0 = pleine, 1 = 3D à 75 %, 2 = 60 % sans lueur, 3 = pareil à 20 images/s
const ratio = () => Math.min(devicePixelRatio, LOW ? 1 : 1.5) * [1, 0.75, 0.6, 0.6][level];
let late = 0, seen = 0, span = 0, bad = 0;
function watchLag(gap, goal) {
  if (gap > 2000 || performance.now() - t0 < 12000) return;                 // onglet qui revient au premier plan
  seen++; span += gap; if (gap > goal * 1.6) late++;
  if (span < 4000) return;
  bad = late > seen / 3 ? bad + 1 : 0;    // deux fois 4 s de suite : un ralentissement passager ne compte pas
  if (bad > 1 && level < 3) { bad = 0; level++; bloom.enabled = level < 2; place(); }
  seen = late = span = 0;
}

// ---------- Placement : l'orbe suit le bouton #reactor de l'interface ----------
const vise = new THREE.Vector3(); let taille = 1, pose = false;
function suivre1() {
  const w = innerWidth, h = innerHeight, el = document.getElementById("reactor");
  if (!el) return;
  const r = el.getBoundingClientRect(), worldH = 2 * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * 10, k = worldH / h;
  vise.set((r.left + r.width / 2 - w / 2) * k, -(r.top + r.height / 2 - h / 2) * k, 0);
  taille = (r.height * k) / 6.1;
  if (!pose) { pose = true; reactor.position.copy(vise); reactor.scale.setScalar(taille); }
}
let suivi = 0, vu = 0;
function suivre() { suivi = performance.now() + 900; }      // pendant que l'interface se réorganise
function place() {
  const w = innerWidth, h = innerHeight;
  renderer.setPixelRatio(ratio()); composer.setPixelRatio(ratio());
  renderer.setSize(w, h); composer.setSize(w, h);
  if (LOW) bloom.setSize(w / 3, h / 3);   // après composer.setSize, qui remet la lueur en pleine taille
  camera.aspect = w / h; camera.updateProjectionMatrix(); suivre1(); suivre();
}
addEventListener("resize", place);
place(); setTimeout(place, 50); setTimeout(place, 2200);      // tout de suite, sinon la première image est étirée

// ---------- Parallaxe (souris / gyroscope) ----------
let px = 0, py = 0;
addEventListener("pointermove", (e) => { px = e.clientX / innerWidth - 0.5; py = e.clientY / innerHeight - 0.5; });
// ---------- On attrape l'orbe : il tourne sous le doigt ou la souris, garde son élan, puis se calme ----------
const prise = { id: null, x: 0, y: 0, t: 0, vx: 0, vy: 0, ax: 0, ay: 0, loin: 0, muet: 0 }, orbe = document.getElementById("reactor");
if (orbe && !CALME) {
  orbe.style.touchAction = "none";
  orbe.addEventListener("pointerdown", (e) => { if (e.button) return; Object.assign(prise, { id: e.pointerId, x: e.clientX, y: e.clientY, t: performance.now(), vx: 0, vy: 0, loin: 0 }); });
  addEventListener("pointermove", (e) => {
    if (e.pointerId !== prise.id) return;
    const dx = e.clientX - prise.x, dy = e.clientY - prise.y, n = performance.now(), dt = Math.max(0.008, (n - prise.t) / 1000), f = 5 / orbe.offsetWidth;
    prise.loin += Math.abs(dx) + Math.abs(dy); if (prise.loin < 9) return;      // un simple appui reste un appui
    if (!orbe.classList.contains("pris")) { orbe.classList.add("pris"); try { orbe.setPointerCapture(e.pointerId); } catch {} }
    prise.ax += dx * f; prise.ay += dy * f; prise.vx = prise.vx * 0.5 + Math.max(-14, Math.min(14, dx * f / dt)) * 0.5; prise.vy = prise.vy * 0.5 + Math.max(-14, Math.min(14, dy * f / dt)) * 0.5;
    prise.x = e.clientX; prise.y = e.clientY; prise.t = n; touche = Math.min(1, touche + 0.05);
  });
  const lache = (e) => { if (e.pointerId !== prise.id) return; prise.id = null; prise.muet = prise.loin >= 9 ? performance.now() + 400 : 0; if (performance.now() - prise.t > 90) prise.vx = prise.vy = 0; setTimeout(() => { orbe.classList.remove("pris"); }, 0); if (prise.loin >= 9 && Math.hypot(prise.vx, prise.vy) > 3) choc = -0.4; };
  addEventListener("pointerup", lache); addEventListener("pointercancel", lache);
  addEventListener("click", (e) => { if ((prise.id !== null && prise.loin >= 9 || performance.now() < prise.muet) && orbe.contains(e.target)) { e.stopPropagation(); e.preventDefault(); } }, true);      // faire tourner n'ouvre pas le micro
}
addEventListener("deviceorientation", (e) => { if (e.gamma != null) { px = Math.max(-.5, Math.min(.5, e.gamma / 90)); py = Math.max(-.5, Math.min(.5, (e.beta - 45) / 90)); } });

// ---------- Ce que Jarvis a compris : pendant qu'il réfléchit, ses points dessinent le sujet de la question ----------
const o = (x, y, r) => `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0`;
const SUJETS = [
  [/\b(?:incendie|flammes?|extincteurs?|ssiap)\b/, "M12 2.5c.5 4 6 6 6 11.6a6 6 0 0 1-12 0c0-2.600 1.200-4.100 2.500-5.300.200 1.700.800 2.600 1.700 3.100C10 8.500 10.500 5.500 12 2.500Z"],
  [/\bsuisses?\b|\b(?:lausanne|geneve|sion|fribourg|neuchatel|valais|vaud)\b/, "M9.300 3.500h5.400v5.800h5.800v5.400h-5.800v5.800H9.300v-5.800H3.500V9.300h5.800Z"],
  [/\b(?:motos?|motard|casque|guidon)\b/, o(4.800, 16.300, 3.700) + o(4.800, 16.300, 2.700) + o(19.200, 16.300, 3.700) + o(19.200, 16.300, 2.700) + "M4.800 16.300 7.800 12.500 2.500 10l6 .3 2.300-2.300h4.400l1.200 2.600-2.200 2.400H8.500M19.200 16.300 15 5.800h-2.600M16 8.300l2.300-.800M9 13v3.800h5.200l1.800-4.300M9 17.800H3.800M10 15h3.500"],
  [/\b(?:voitures?|garage|vidange|permis|conduire|essence|pneus?)\b/, "M4.500 16H2.500v-3.600l3.200-1.100L8.200 7.500h7l3.600 3.900 2.900.900V16h-2M15.500 16h-7M12 7.500v4M5.700 11.400h13" + o(6.500, 16.200, 2) + o(17.500, 16.200, 2)],
  [/\b(?:meteo|pluie|pleuvoir|neige|temps (?:fait|fera)|temperature|orage)\b/, "M7 17a4.400 4.400 0 0 1-.400-8.700A5.800 5.800 0 0 1 17.600 8 4.700 4.700 0 0 1 17 17ZM8 19.500l-1 2.300M12.500 19.500l-1 2.300M17 19.500l-1 2.300"],
  [/\b(?:heures?|minuteur|chrono\w*|reveil|alarme|rappel\w*|retard)\b/, o(12, 12, 9.200) + "M12 6v6.200l4 2.500"],
  [/\b(?:mails?|e-mails?|courriers?|lettres?|messages?|sms)\b/, "M2.800 5.500h18.400v13H2.800ZM2.800 6l9.200 7.300L21.200 6"],
  [/\b(?:argent|euros?|budget|prix|salaires?|impots?|factures?|devis|banque|epargne|coute\w*|payer|vendre|ventes?)\b/, "M18.500 6A8 8 0 1 0 18.500 18M2.800 10.200H14.500M2.800 13.800H13.500"],
  [/\b(?:livres?|romans?|chapitres?|ebook|personnages?|ecrire|scene|histoire)\b/, "M12 6.300C9.500 4.600 6.500 4.300 2.800 4.800v14c3.700-.500 6.700-.100 9.200 1.500 2.500-1.600 5.500-2 9.200-1.500v-14c-3.700-.500-6.700-.200-9.200 1.500ZM12 6.300v14"],
  [/\b(?:musiques?|chansons?|playlist|spotify|morceau)\b/, "M9 17.500V5.300L19.500 3v12.500M9 8.600l10.500-2.300" + o(6.400, 17.500, 2.600) + o(16.900, 15.500, 2.600)],
  [/\b(?:videos?|tiktok|youtube|filmer|camera|films?|instagram)\b/, "M2.500 6h13v12h-13ZM15.500 11l6-3.800v9.600l-6-3.800M6 9h3"],
  [/\b(?:lutte|sport|muscu\w*|musculation|entrainement|seances?|boxe|courir|exercices?|ventre)\b/, "M1.800 10v4M4.600 7.300v9.400M7.500 5.500v13M16.500 5.500v13M19.400 7.300v9.400M22.200 10v4M7.500 12h9"],
  [/\b(?:malaise|blesse\w*|douleurs?|sante|coeur|medecin|medicaments?|vaccin\w*|soigner|saigne\w*|brulure|fievre|mal au|mal a la)\b/, "M12 20.800C4.800 15.500 2.600 12.200 2.600 8.700A4.900 4.900 0 0 1 12 6.700a4.900 4.900 0 0 1 9.400 2c0 3.500-2.200 6.800-9.400 12.100ZM4 12.500h4l1.700-3.300 2.700 6 1.700-2.700H20"],
  [/\b(?:securite|surete|agent|patients?|visiteurs?|urgences|agress\w*|hopital|police|vol)\b/, "M12 2.500 20.500 5.800v5.800c0 5.200-3.600 8.500-8.500 10.200-4.900-1.700-8.500-5-8.500-10.200V5.800ZM8 12l2.800 2.900L16.200 9"],
  [/\b(?:dormir|sommeil|sieste|nuit|fatigue\w*)\b/, "M20.800 14.800A9.200 9.200 0 1 1 9.200 3.200 7.400 7.400 0 0 0 20.800 14.800Z"],
  [/\b(?:manger|repas|recettes?|cuisin\w*|courses|proteines?|restaurants?|cuire|cuisson)\b/, "M5 2.800v6a2.700 2.700 0 0 0 5.400 0v-6M7.700 2.800v18.400M17.500 21.200V2.800c-2.800 1.700-3.700 4.700-3.700 8.200v2.500h3.700"],
  [/\b(?:avion|voyages?|vacances|vols|train|trajet|partir)\b/, "M12 2.300c1.100 0 1.700 1.400 1.700 3.200v4l8 4.700v2.200l-8-2.400v4.200l2.500 2v1.500L12 20.500l-4.200 1.200v-1.500l2.500-2V14l-8 2.400v-2.200l8-4.700v-4c0-1.800.600-3.200 1.700-3.200Z"],
  [/\b(?:maison|appartements?|logements?|loyer|demenag\w*|proprietaire|colocation)\b/, "M2.500 11.800 12 3.800l9.500 8M5.300 9.800v10.700h13.400V9.800M9.700 20.500v-6h4.600v6"],
  [/\b(?:agenda|calendrier|planning|rendez-vous|conges?|semaine)\b/, "M3.500 5.500h17v15h-17ZM3.500 10h17M8 3v4.500M16 3v4.500M7.500 14h2M14.500 14h2M7.500 17.200h2M14.500 17.200h2"],
  [/\b(?:telephone|appeler|appelle|smartphone)\b/, "M7 2h10v20H7ZM10.500 19h3M7 5h10M7 16.500h10"],
  [/\b(?:3d|piece a imprimer|imprimante|cube)\b/, "M12 2.500 20.500 7v10L12 21.500 3.500 17V7ZM3.500 7l8.500 4.500L20.500 7M12 11.500v10"],
  [/\b(?:cv|candidature|emploi|entretien|document|rapport|contrat|affiche|dessine\w*|page|appli\w*|cree|creer)\b/, "M3.500 20.500l1.200-5L16.300 3.900a1.500 1.500 0 0 1 2.100 0l1.700 1.700a1.500 1.500 0 0 1 0 2.100L8.500 19.300ZM14 6.200l3.800 3.800M4.700 15.500l3.800 3.800"],
];
const signe = { jusqu: 0, min: 0, vu: "" };
// Un dessin fait au trait devient la place de chaque point
function vise2(dessine, T, ech) {
  const c = document.createElement("canvas"); c.width = c.height = T; const x = c.getContext("2d", { willReadFrequently: true }); dessine(x, T);
  const d = x.getImageData(0, 0, T, T).data, L = []; for (let i = 3; i < d.length; i += 4) if (d[i] > 110) L.push(i >> 2);
  if (!L.length) return false;
  const a = peau.geometry.attributes.cible, v = peau.geometry.attributes.ancien; if (U.forme.value > 0.3) { v.array.set(a.array); U.glisse.value = 0; } else U.glisse.value = 1; v.needsUpdate = true;      // déjà un dessin : les points passent de l'un à l'autre
  for (let i = 0; i < a.count; i++) { const k = L[Math.floor(Math.random() * L.length)]; a.setXY(i, (((k % T + Math.random()) / T) * 2 - 1) * ech, (1 - ((Math.floor(k / T) + Math.random()) / T) * 2) * ech); }
  return a.needsUpdate = true;
}
// Réponse courte (« 36 », « 14 h 05 ») : l'orbe l'écrit
function ecrit(texte, duree = 4200) {
  if (CALME || FX.perdu || FX.urgence || document.hidden || !texte || texte.length > 8) return false;
  const ok = vise2((x, T) => { x.textAlign = "center"; x.textBaseline = "middle"; x.font = "500 100px Saira, system-ui, sans-serif"; const p = Math.min(T * 0.62, (T * 0.96 * 100) / x.measureText(texte).width); x.font = `500 ${p}px Saira, system-ui, sans-serif`; x.fillText(texte, T / 2, T / 2 + p * 0.04); }, 200, 1.16);
  if (!ok) return false; signe.vu = ""; signe.min = performance.now() + duree; signe.jusqu = 0; touched = performance.now(); return true;
}
// En veille, il rêve : de temps en temps un symbole se forme, sans qu'on lui parle ; la lune revient la nuit. Rien qui ressemble à une alerte (courrier, appel, feu)
function reve() {
  if (CALME || level > 2 || FX.perdu || FX.urgence || document.hidden || artifice >= 0 || signe.min > performance.now()) return false;
  const h = new Date().getHours(), lune = SUJETS.find(([r]) => r.test("sommeil")), L = SUJETS.filter((s) => s !== lune && s[1] !== signe.reve && !["mail", "telephone", "incendie", "malaise", "rappel"].some((x) => s[0].test(x))), s = (h >= 21 || h < 7) && Math.random() < 0.4 && signe.reve !== lune[1] ? lune : L[Math.floor(Math.random() * L.length)];
  if (!vise2((x, T) => { x.scale(T / 24, T / 24); x.lineWidth = 0.95; x.lineCap = x.lineJoin = "round"; x.stroke(new Path2D(s[1])); }, 132, 1)) return false;
  signe.reve = s[1]; signe.vu = ""; signe.min = performance.now() + 5200; signe.jusqu = 0; return true;
}
// Un itinéraire : les points de l'orbe le parcourent, du départ à l'arrivée. T : points [x, y] entre 0 et 1
function trace(T) {
  T = T.filter((p) => p?.length === 2 && p.every((v) => v >= 0 && v <= 1)); if (T.length < 3 || CALME || FX.perdu || FX.urgence || document.hidden || artifice >= 0) return false;
  const lx = Math.max(...T.map((p) => p[0])), ly = Math.max(...T.map((p) => p[1])), N = 7; let n = 0; clearInterval(trace.h); signe.vu = ""; signe.jusqu = 0;
  const pas = () => {
    if (++n > N || FX.urgence || FX.perdu || FX.state === "listening" || FX.state === "thinking") return clearInterval(trace.h);
    const L = T.slice(0, Math.max(2, Math.ceil(T.length * n / N)));
    vise2((x, s) => { const m = s * 0.8, X = (p) => s / 2 + (p[0] - lx / 2) * m, Y = (p) => s / 2 + (p[1] - ly / 2) * m; x.lineWidth = s * 0.034; x.lineCap = x.lineJoin = "round"; x.beginPath(); L.forEach((p, i) => x[i ? "lineTo" : "moveTo"](X(p), Y(p))); x.stroke(); for (const p of [L[0], L[L.length - 1]]) { x.beginPath(); x.arc(X(p), Y(p), s * 0.05, 0, 7); x.fill(); } }, 160, 1.12);
    signe.min = performance.now() + (n === N ? 6500 : 1500); touched = performance.now();
  };
  setTimeout(() => { pas(); trace.h = setInterval(pas, 420); }, 900); return true;
}
// Action réussie : une coche ; ratée : une croix. Les points du symbole en cours y vont directement
const ISSUE = { ok: "M4.600 12.800l4.900 4.900L19.600 7", ko: "M6.500 6.500l11 11M17.500 6.500l-11 11" };
function issue(quoi) {
  if (CALME || FX.perdu || FX.urgence || document.hidden || artifice >= 0 || !ISSUE[quoi]) return;
  if (vise2((x, T) => { x.scale(T / 24, T / 24); x.lineWidth = 1.9; x.lineCap = x.lineJoin = "round"; x.stroke(new Path2D(ISSUE[quoi])); }, 132, 0.92)) { signe.vu = ""; signe.min = performance.now() + (quoi === "ko" ? 1500 : 1250); signe.jusqu = 0; }
}
// Feu d'artifice : sept gerbes calculées par la carte graphique, une demi-seconde entre chaque
const gerbes = (() => {
  const G = 7, P = LOW ? 110 : 170, n = G * P, dir = new Float32Array(n * 3), inf = new Float32Array(n * 4), c = new Float32Array(n * 3), k = new THREE.Color(), TE = [0.09, 0.53, 0.94, 0.42, 0.12, 0.6, 0.02];
  for (let g = 0, i = 0; g < G; g++) { const cx = [-0.62, 0.55, -0.15, 0.78, -0.82, 0.3, -0.42][g], cy = [1.6, 2.1, 2.9, 0.9, 0.7, 1.2, 2.5][g]; k.setHSL(TE[g], 0.95, 0.62);
    for (let j = 0; j < P; j++, i++) { const y = 1 - (2 * j + 1) / P, r = Math.sqrt(1 - y * y), a = j * 2.399963, f = 0.72 + Math.random() * 0.4; dir.set([Math.cos(a) * r * f, y * f, Math.sin(a) * r * f], i * 3); inf.set([cx, cy, g * 0.52, Math.random()], i * 4); c.set([k.r, k.g, k.b], i * 3); } }
  const b = new THREE.BufferGeometry(); b.setAttribute("position", new THREE.BufferAttribute(dir, 3)); b.setAttribute("inf", new THREE.BufferAttribute(inf, 4)); b.setAttribute("teint", new THREE.BufferAttribute(c, 3));
  const m = new THREE.Points(b, new THREE.ShaderMaterial({ uniforms: { t: { value: 0 }, large: { value: 5 }, px: { value: 1 } }, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
    vertexShader: `uniform float t, large, px; attribute vec4 inf; attribute vec3 teint; varying vec4 c;
void main(){ float a = t - inf.z, vie = clamp(a / 2.4, 0., 1.), e = 1. - exp(-a * 2.6); vec3 p = vec3(inf.x * large, inf.y, 1.) + position * e * 1.9; p.y -= a * a * .16;
  float l = step(0., a) * (1. - vie) * (1. - vie) * (.65 + .35 * sin(inf.w * 60. + t * 22. * vie)); c = vec4(mix(teint, vec3(1.), exp(-a * 5.) * .8), l * 1.5);
  vec4 m = modelViewMatrix * vec4(p, 1.); gl_PointSize = px * (5. - 2.4 * vie) * 10. / -m.z; gl_Position = projectionMatrix * m; }`,
    fragmentShader: `varying vec4 c; void main(){ float d = length(gl_PointCoord - .5) * 2.; if (d > 1.) discard; gl_FragColor = vec4(c.rgb, (1. - d) * c.a); }` }));
  m.frustumCulled = false; m.visible = false; scene.add(m); return m;
})();
let artifice = -1;
function fete(texte) { if (CALME || document.hidden) return false; artifice = 0; if (texte) ecrit(texte, 6200); vague(); touched = performance.now(); return true; }
function sujet(texte) {
  if (CALME || FX.perdu || FX.urgence || document.hidden) return false;
  const q = texte.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, ""), s = SUJETS.find(([r]) => r.test(q)); if (!s) { signe.jusqu = 0; return false; }
  if (s[1] !== signe.vu) {
    if (!vise2((x, T) => { x.scale(T / 24, T / 24); x.lineWidth = 0.95; x.lineCap = x.lineJoin = "round"; x.stroke(new Path2D(s[1])); }, 132, 1)) return false;
    signe.vu = s[1];
  }
  signe.min = performance.now() + 2300; signe.jusqu = performance.now() + 9000; touched = performance.now(); return true;
}

// ---------- Animation ----------
const penche = { x: 0, y: 0 }, boule = new THREE.Group(); reactor.add(boule); boule.add(peau, filaments, noyau);      // seuls les volumes tournent, le cadran reste en face
const tmpCol = new THREE.Color(), HUMEUR = { idle: [0.1, 0.55], listening: [0.075, 0.9], thinking: [0.17, 2.6], speaking: [0.12, 1.3] };
let last = 0, t0 = performance.now(), touched = performance.now(), avant = "idle", choc = 9, amp = 0.1, vit = 0.55, voix = 0, eclat = 1, fin = 0, humeur = "", tourne = 1, recu = 0, pense = 0, touche = 0;
const poids = U.etat.value, but = new THREE.Vector3(), FLASH = { ok: 0x8dffc4, ko: 0xff5148 };
// Réussite ou échec : bref, puis l'orbe reprend la couleur de son état
function signal(quoi) {
  if (quoi === "recu") { choc = -0.4; vague(); recu = CALME ? 0 : 1; touched = performance.now(); return; }      // une question vient d'entrer
  if (quoi === "touche") { touche = Math.min(1, touche + 0.34); touched = performance.now(); return; }      // chaque lettre tapée effleure la surface
  humeur = quoi; fin = performance.now() + (quoi === "ko" ? 1500 : 1350); touched = performance.now(); if (quoi === "ok") { eclat = CALME ? eclat : 0; choc = CALME ? choc : -0.4; vague(); } issue(quoi); }
U.naiss.value = CALME ? 1 : 0;
for (const ev of ["pointermove", "pointerdown", "keydown", "wheel"]) addEventListener(ev, () => { touched = performance.now(); }, { passive: true });
let elan = 0, pluieOr = 0; const OR = new THREE.Color(0xffc861);      // dernière minute de l'année : la poussière d'or accélère, l'orbe se dore
let vise3 = null; const lum = document.getElementById("s-lum"); if (lum) lum.vu = 0;
function frame(now) {
  requestAnimationFrame(frame);
  const idle = (FX.state || "idle") === "idle", goal = level > 2 ? 50 : LOW ? 33 : 22;
  if (document.hidden || now - last < (window.FX_SLEEP && idle ? 250 : LOW && idle && now - touched > 60000 ? 50 : goal) - 4) return;   // - 4 : sinon une image arrivée à 32,9 ms est sautée (saccade)
  if (!window.FX_SLEEP && !(LOW && idle && now - touched > 59000)) watchLag(now - last, goal + 8);
  const dt = Math.min(0.1, (now - last) / 1000); last = now;
  const t = (now - t0) / 1000, st = HUMEUR[FX.state] ? FX.state : "idle", lvl = FX.level || 0, k = Math.min(1, dt * 4);
  if (st !== avant) { if (avant === "thinking") { for (const s of sats) s.on = 0; nSat = 0; } else if (st === "thinking") pense = 0; avant = st; choc = -0.4; vague(); }        // chaque changement d'état traverse l'orbe de haut en bas
  if (choc < 4) choc += dt * 3.4;

  const flash = now < fin, ko = flash && humeur === "ko" ? (fin - now) / 850 : 0;
  tmpCol.setHex(flash ? FLASH[humeur] : FX.perdu ? PERDU : FX.urgence && st !== "listening" ? ALERTE : STATE_COL[st]); if (!flash && st === "idle" && !FX.perdu && !FX.urgence) tmpCol.offsetHSL(Math.sin(t * 0.11) * 0.025, 0, 0);      // en veille, la teinte dérive à peine
  { const c = flash ? FLASH[humeur] : FX.perdu ? PERDU : FX.urgence && st !== "listening" ? ALERTE : STATE_COL[st]; if (c !== vise3) { U.avant.value.copy(vise3 === null ? tmpCol : accent); vise3 = c; U.vire.value = CALME ? 9 : 0; } if (U.vire.value < 9) U.vire.value = Math.min(9, U.vire.value + dt * (flash ? 7 : 3.4)); U.neuf.value.copy(CALME ? accent : tmpCol); }
  { const r = dixieme.an ? dixieme.fin - now : -1; elan += ((r > 0 && r < 60000 ? 1 - r / 60000 : 0) - elan) * Math.min(1, dt * 2); if (elan > 0.01 && !flash && !FX.urgence && !FX.perdu) { tmpCol.lerp(OR, 0.25 + elan * 0.6); if (!CALME) U.neuf.value.copy(tmpCol); } }
  accent.lerp(tmpCol, Math.min(1, dt * (flash ? 12 : 3)));
  but.set(st === "listening" ? 1 : 0, st === "thinking" && !CALME ? 1 : 0, st === "speaking" ? 1 : 0); poids.lerp(but, Math.min(1, dt * 2.6));
  if (eclat < 1) eclat = Math.min(1, eclat + dt * 0.85); U.eclat.value = eclat;
  if (FX.perdu && !CALME) U.naiss.value += (0.52 + 0.07 * Math.sin(t * 0.9) - U.naiss.value) * Math.min(1, dt * 1.1);      // plus de liaison avec le PC : l'orbe se défait, il se reforme au retour
  else if (U.naiss.value < 1) U.naiss.value = Math.min(1, U.naiss.value + dt * 0.55);
  for (const m of mats) m.color.copy(accent);
  amp += (HUMEUR[st][0] - amp) * k; vit += dt * (HUMEUR[st][1]);
  const v = st === "speaking" ? FX.voix != null ? 0.08 + FX.voix * 1.05 : 0.3 + 0.7 * Math.abs(Math.sin(t * 5.3) * Math.sin(t * 2.1 + 1)) : st === "listening" ? 0.1 + lvl * 1.3 : 0;
  voix += (v - voix) * Math.min(1, dt * (FX.voix != null ? 22 : 12));
  // Urgence : l'orbe bat comme un cœur, deux temps, 70 par minute
  const ph = (t * 1.17) % 1, bat = FX.urgence && !CALME ? Math.exp(-Math.pow((ph - .12) * 15, 2)) + .6 * Math.exp(-Math.pow((ph - .34) * 13, 2)) : 0;
  if (st === "thinking" && signe.vu && signe.jusqu && now > signe.jusqu + 5000 && level < 3 && !CALME) { signe.jusqu = now + 6500; signe.min = now + 2300; }      // attente longue : le symbole se reforme toutes les douze secondes
  const montre = now < signe.min || st === "thinking" && now < signe.jusqu; if (FX.urgence || FX.perdu) signe.jusqu = signe.min = 0;
  if (U.glisse.value < 1) U.glisse.value = Math.min(1, U.glisse.value + dt * 3.2);
  U.forme.value = Math.max(0, Math.min(1, U.forme.value + dt * (montre ? 1.25 : -1.5))); U.centre.value.set(reactor.position.x, reactor.position.y, reactor.position.z, reactor.scale.x);
  const fo = U.forme.value * U.forme.value * (3 - 2 * U.forme.value); coeur.material.opacity = 0.95 * (1 - fo * 0.93); halo.material.opacity = 0.34 * (1 - fo * 0.35);
  regarde(now, dt, st, fo);
  U.t.value = t % 1000; U.vit.value = vit; U.amp.value = amp + touche * 0.05 + bat * 0.07; U.voix.value = voix; U.onde.value = choc;
  U.px.value = ratio() * Math.max(0.55, reactor.scale.x) * innerHeight / 900 * (LOW ? 1.25 : 1);

  if (now < suivi || now > vu) { vu = now + 400; suivre1(); }      // le texte qui s'allonge déplace aussi l'orbe
  reactor.position.lerp(vise, Math.min(1, dt * 9)); reactor.scale.setScalar(reactor.scale.x + (taille - reactor.scale.x) * Math.min(1, dt * 9));
  U.bug.value = CALME ? 0 : Math.max(ko > 0.12 ? ko : 0, FX.perdu && Math.sin(t * 1.9) * Math.sin(t * 0.73) > 0.86 ? 0.4 : 0);
  if (ko && !CALME) reactor.position.x += Math.sin(now * 0.055) * 0.09 * ko * taille;      // un refus de la tête
  tourne += ((st === "thinking" ? 3 : st === "listening" ? 0.45 : 1) - tourne) * k; const sp = tourne;
  peau.rotation.y += dt * 0.09 * sp; filaments.rotation.y = peau.rotation.y; noyau.rotation.y -= dt * 0.3 * sp; noyau.rotation.x += dt * 0.12 * sp;
  orbite1.rotation.z += dt * 0.22 * sp; orbite2.rotation.z -= dt * 0.16 * sp;
  arcs.rotation.z += dt * 0.16 * sp; grad.rotation.z -= dt * 0.02;
  scan.material.opacity += ((st === "thinking" ? 0.9 : 0) - scan.material.opacity) * k; scan.rotation.z -= dt * 3.6;
  appels.forEach((c, i) => { const f = (t * 0.55 + i / 3) % 1; c.scale.setScalar(1.42 - 0.44 * f); c.material.opacity = poids.x * Math.sin(f * Math.PI) * (0.2 + voix * 0.35); });
  for (const s of sats) {
    const la = s.on ? 1 : 0; s.vu += (la - s.vu) * Math.min(1, dt * (la ? 4 : 3.2)); if (s.vu < 0.01) { s.g.visible = false; continue; } s.g.visible = true;
    s.r += ((s.on ? 3.22 : 0.15) - s.r) * Math.min(1, dt * (s.on ? 3 : 5)); if (!CALME) s.a += dt * s.v * (s.on ? 1 : 3);
    s.s.position.set(Math.cos(s.a) * s.r, Math.sin(s.a) * s.r, 0); s.s.scale.setScalar(0.62); s.s.material.opacity = s.vu; s.o.scale.setScalar(s.r); s.o.material.opacity = s.vu * 0.16; s.q.scale.setScalar(s.r); s.q.rotation.z = s.a; s.q.material.opacity = s.vu * 0.5;
  }
  if (st === "thinking") pense += dt; else if (pense > 0 && attente.material.opacity < 0.02) pense = 0;
  attente.material.opacity += ((st === "thinking" && pense > 1.5 ? 0.75 : 0) - attente.material.opacity) * k;
  const n = attente.geometry.index.count, part = Math.min(1, pense / 30); attente.geometry.setDrawRange(Math.floor((1 - part) * n / 6) * 6, n);      // se remplit dans le sens des aiguilles
  { const D = dixieme, r = Math.max(0, D.fin - now), p = Math.min(1, r / D.total), a = Math.PI / 2 + p * Math.PI * 2, fort = r < 10500 && r > 0 ? 0.55 + 0.45 * Math.cos((r % 1000) / 1000 * 6.2832) : 1;
    D.vu += ((D.fin ? 1 : 0) - D.vu) * Math.min(1, dt * 3); D.vide.visible = D.plein.visible = D.tete.visible = D.vu > 0.01; D.vide.material.opacity = 0.14 * D.vu; D.plein.material.opacity = D.vu * fort; D.plein.geometry.setDrawRange(0, Math.ceil(p * 120) * 2);
    D.tete.position.set(Math.cos(a) * 3.18, Math.sin(a) * 3.18, 0); D.tete.material.opacity = D.vu * (D.fin ? 0.9 * fort : 0); }
  { const on = document.body.classList.contains("repos") && !dixieme.fin; J24.vu += ((on ? 1 : 0) - J24.vu) * Math.min(1, dt * (on ? 0.9 : 5)); jour24.visible = J24.vu > 0.01;
    if (jour24.visible) { const d = new Date(), a = angle24(d.getHours() + d.getMinutes() / 60 + d.getSeconds() / 3600); maintenant.position.set(Math.cos(a) * 3.2, Math.sin(a) * 3.2, 0); for (const m of J24.mats) m.opacity = m.userData.op * J24.vu; if (!CALME) maintenant.scale.setScalar(0.5 + 0.07 * Math.sin(t * 1.4)); } }
  if (lum) { const on = document.body.classList.contains("scene") && !FX.perdu; if (on || lum.vu > 0.01) {      // la lumière de l'orbe tombe sur la fiche
    const but2 = on ? (st === "speaking" ? 0.42 + voix * 0.75 : st === "thinking" ? 0.5 + 0.2 * Math.sin(t * 3.1) : 0.5 + 0.06 * Math.sin(t * 1.5)) + (1 - eclat) * 0.5 + bat * 0.5 : 0; lum.vu += (but2 - lum.vu) * Math.min(1, dt * (st === "speaking" ? 14 : 4));
    lum.style.opacity = Math.min(1, lum.vu).toFixed(3); if (!CALME) lum.style.transform = `translate3d(${(regard.x * 130).toFixed(1)}px,${(-regard.y * 26).toFixed(1)}px,0) scale(${(1 + voix * 0.22).toFixed(3)})`; } }
  onde.scale.setScalar(1 + (1 - Math.pow(1 - eclat, 3)) * 1.15); onde.material.opacity = eclat < 1 ? (1 - eclat) * 0.8 : 0;
  const souffle = 1 + 0.05 * Math.sin(t * 1.5) + voix * 0.22;
  recu = Math.max(0, recu - dt * 1.7); touche = Math.max(0, touche - dt * 2.4);
  coeur.scale.setScalar(1.25 * souffle * (1 + recu * 1.1 + touche * 0.35 + bat * 0.75)); halo.scale.setScalar(6.4 * souffle * (1 + recu * .22 + bat * .2));
  bloom.strength = (LOW ? 0.55 : 0.65) + voix * 0.3;
  { const u = couronne.material.uniforms, on = (st === "speaking" || st === "listening") && !dixieme.fin ? 1 : 0; u.vu.value += (on - u.vu.value) * Math.min(1, dt * (on ? 5 : 3)); u.dedans.value += ((st === "listening" ? 1 : 0) - u.dedans.value) * Math.min(1, dt * 6); couronne.visible = u.vu.value > 0.01; }
  { const u = flux.material.uniforms, f = CALME || level > 2 ? 0 : st === "thinking" ? 0.85 : st === "speaking" ? 0.22 + voix * 0.4 : 0; u.force.value += (f - u.force.value) * Math.min(1, dt * (f ? 2.2 : 3.5)); flux.visible = u.force.value > 0.01;
    if (flux.visible) { if (st === "thinking" || st === "speaking") u.sens.value = st === "thinking" ? 1 : -1; u.cours.value = (u.cours.value + dt * (u.sens.value > 0 ? 1 + Math.min(1.2, pense * 0.12) : -0.75) + 1000) % 1000; } }
  if (meteo.visible) { const u = meteo.material.uniforms, on = now < meteo.fin && !FX.urgence && !FX.perdu; u.t.value = t % 600; u.force.value += ((on ? 1 : 0) - u.force.value) * Math.min(1, dt * (on ? 1.6 : 1.1)); u.eclair.value = meteo.orage && Math.sin(t * 1.7) * Math.sin(t * 0.61) > 0.8 ? 0.5 + 0.5 * Math.sin(t * 47) : 0; if (on) touched = now; else if (u.force.value < 0.01) meteo.visible = false; }
  cielNuit(now, dt, t);
  if (artifice >= 0) { artifice += dt; const u = gerbes.material.uniforms; gerbes.visible = true; u.t.value = artifice; u.px.value = ratio(); u.large.value = Math.min(5, 3.6 * innerWidth / innerHeight); touched = now; if (artifice > 6.2) { artifice = -1; gerbes.visible = false; } }
  if (rond < 40) rond += dt * (6.5 + rond * 0.35); { const u = sol.material.uniforms; u.onde.value = rond; u.px.value = ratio(); u.foyer.value = reactor.position.x; u.vie.value = CALME ? 1 : Math.min(1, u.vie.value + dt * 0.45); sol.visible = level < 3 && !FX.perdu; }
  if (arcManque.visible) arcManque.material.opacity = CALME ? 0.7 : 0.5 + 0.4 * Math.sin(t * 2.4);
  if (paillettes) { paillettes.visible = level < 3 && !FX.urgence && !FX.perdu; pluieOr += dt * (1 + 13 * elan * elan); paillettes.material.uniforms.t.value = pluieOr; paillettes.material.uniforms.px.value = ratio(); }
  sillage(dt); dust.material.uniforms.haut.value = innerHeight * ratio();
  dust.rotation.y = Math.sin(t * 0.03) * 0.1; dust.position.y = (t * 0.02) % 0.6;

  if (prise.id === null) { prise.ax += prise.vx * dt; prise.ay += prise.vy * dt; prise.vx *= Math.exp(-dt * 1.5); prise.vy *= Math.exp(-dt * 1.5); prise.ay += (Math.round(prise.ay / 6.2832) * 6.2832 - prise.ay) * Math.min(1, dt * 0.9); }      // l'élan s'éteint, l'orbe se redresse
  penche.x += (py * 0.35 - penche.x) * Math.min(1, dt * 3); penche.y += (px * 0.5 - penche.y) * Math.min(1, dt * 3);
  reactor.rotation.y = penche.y; reactor.rotation.x = penche.x;
  boule.rotation.y = prise.ax; boule.rotation.x = prise.ay;
  composer.render();
}
requestAnimationFrame(frame);
window.FX3D = { trace, meteo: meteoVue, place, suivre, signal, outil, sujet, minuteur, journee, ecrit, reve, vague, manque, fete, teinte() { const c = window.Couleur || {}; STATE_COL.idle = c.d3; STATE_COL.thinking = c.chaud3; STATE_COL.speaking = c.dit3; touched = performance.now(); }, get level() { return level; } };
