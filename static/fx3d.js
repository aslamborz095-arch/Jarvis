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
const STATE_COL = { idle: 0x4fcfff, listening: 0xc4f0ff, thinking: 0xffa24a, speaking: 0x5cf0bc }, PERDU = 0x7d929c, ALERTE = 0xff6a55;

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
const U = { t: { value: 0 }, amp: { value: 0.1 }, voix: { value: 0 }, vit: { value: 0 }, col: { value: accent }, px: { value: 1 }, onde: { value: 9 }, etat: { value: new THREE.Vector3() }, eclat: { value: 1 }, naiss: { value: 0 } };
const CALME = matchMedia("(prefers-reduced-motion:reduce)").matches;

const reactor = new THREE.Group();   // l'orbe
scene.add(reactor);

// Relief vivant : trois sinus croisés, bien moins cher qu'un vrai bruit et sans répétition visible
const RELIEF = `
uniform float t, amp, voix, vit, onde, eclat, naiss; uniform vec3 etat;      // etat : écoute, réflexion, parole (0 à 1, se fondent l'un dans l'autre)
// Réflexion : la peau se tord en bandes qui tournent les unes contre les autres
vec3 tors(vec3 n){
  float a = etat.y * (sin(n.y*3.4 + t*1.25)*1.15 + sin(n.y*7. - t*.8)*.3), c = cos(a), s = sin(a);
  return vec3(c*n.x + s*n.z, n.y, c*n.z - s*n.x);
}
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
const matPoints = (o) => new THREE.ShaderMaterial({ uniforms: { ...U, rayon: { value: o.rayon }, taille: { value: o.taille }, force: { value: o.force }, blanc: { value: o.blanc || 0 } }, transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending,
  vertexShader: `${RELIEF}
uniform float rayon, taille, px; attribute float g; varying float l;
void main(){
  vec3 n = tors(position); float h = relief(n);
  // Réussite : une partie des points s'envole puis renaît à sa place. Démarrage : l'orbe se forme à partir d'un nuage.
  float part = step(.7, fract(g * 7.31)), e = eclat / .72, vol = part * step(eclat, .72) * (1. - (1. - e) * (1. - e)) * (.7 + g * 1.3);
  float vie = mix(1., eclat < .72 ? (1. - e) * 2.2 : (eclat - .72) / .28, part), ne = smoothstep(g * .55, g * .55 + .45, naiss);
  vec4 m = modelViewMatrix * vec4(n * (rayon + h * rayon + g * .05 + vol + (1. - ne) * (1.2 + g * 3.5)), 1.);
  vec3 f = normalize(normalMatrix * n);
  float bord = 1. - abs(f.z);
  l = (.16 + bord * bord * 1.1 + max(h, 0.) * 2.4) * (f.z < 0. ? .45 : 1.) * (.55 + .45 * sin(g * 40. + t * (1.6 + etat.y * 5.))) * vie * ne;
  gl_PointSize = taille * px * (1. + g * .9 + max(h, 0.) * 3.) * (10. / -m.z);
  gl_Position = projectionMatrix * m;
}`,
  fragmentShader: `uniform vec3 col; uniform float force, blanc; varying float l;
void main(){ float d = length(gl_PointCoord - .5) * 2.; if (d > 1.) discard; float a = (1. - d) * (1. - d); gl_FragColor = vec4(mix(col, vec3(1.), blanc + l * .22), a * l * force); }` });
function nuee(n, o) {
  const g = new THREE.BufferGeometry(), p = new Float32Array(n * 3), s = new Float32Array(n);
  FIB(n, (i, x, y, z) => { p[i * 3] = x; p[i * 3 + 1] = y; p[i * 3 + 2] = z; s[i] = Math.random(); });
  g.setAttribute("position", new THREE.BufferAttribute(p, 3)); g.setAttribute("g", new THREE.BufferAttribute(s, 1));
  const m = new THREE.Points(g, matPoints(o)); m.frustumCulled = false; reactor.add(m); return m;
}
const peau = nuee(LOW ? 5200 : 11000, { rayon: 1.95, taille: 3.1, force: 1.15 });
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
    vertexShader: `${RELIEF} attribute float g; varying float l; void main(){ vec3 n = tors(normalize(position)); float h = relief(n); vec3 f = normalize(normalMatrix * n);
      float train = fract(g - t * .16 - vit * .05); l = naiss * naiss * (.1 + .5 * pow(1. - abs(f.z), 2.) + (.9 + etat.y * .8) * pow(train, 14. - etat.y * 6.)) * (f.z < 0. ? .4 : 1.);
      gl_Position = projectionMatrix * modelViewMatrix * vec4(n * 1.95 * (1. + h), 1.); }`,
    fragmentShader: `uniform vec3 col; varying float l; void main(){ gl_FragColor = vec4(mix(col, vec3(1.), l * .35), l); }` }));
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
cadran.add(cercle(2.72, 0.2));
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

// Poussière lointaine
const N = LOW ? 260 : 700, pos = new Float32Array(N * 3);
for (let i = 0; i < N; i++) { pos[i * 3] = (Math.random() - 0.5) * 26; pos[i * 3 + 1] = (Math.random() - 0.5) * 15; pos[i * 3 + 2] = -9 + Math.random() * 11; }
const dust = new THREE.Points(new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(pos, 3)),
  add(new THREE.PointsMaterial({ color: accent, size: 0.05, map: glowTex, transparent: true, opacity: 0.5, depthWrite: false, blending: THREE.AdditiveBlending })));
scene.add(dust);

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
setTimeout(place, 50); setTimeout(place, 2200);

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

// ---------- Animation ----------
const penche = { x: 0, y: 0 }, boule = new THREE.Group(); reactor.add(boule); boule.add(peau, filaments, noyau);      // seuls les volumes tournent, le cadran reste en face
const tmpCol = new THREE.Color(), HUMEUR = { idle: [0.1, 0.55], listening: [0.075, 0.9], thinking: [0.17, 2.6], speaking: [0.12, 1.3] };
let last = 0, t0 = performance.now(), touched = performance.now(), avant = "idle", choc = 9, amp = 0.1, vit = 0.55, voix = 0, eclat = 1, fin = 0, humeur = "", tourne = 1, recu = 0, pense = 0, touche = 0;
const poids = U.etat.value, but = new THREE.Vector3(), FLASH = { ok: 0x8dffc4, ko: 0xff5148 };
// Réussite ou échec : bref, puis l'orbe reprend la couleur de son état
function signal(quoi) {
  if (quoi === "recu") { choc = -0.4; recu = CALME ? 0 : 1; touched = performance.now(); return; }      // une question vient d'entrer
  if (quoi === "touche") { touche = Math.min(1, touche + 0.34); touched = performance.now(); return; }      // chaque lettre tapée effleure la surface
  humeur = quoi; fin = performance.now() + (quoi === "ko" ? 850 : 650); touched = performance.now(); if (quoi === "ok" && !CALME) { eclat = 0; choc = -0.4; } }
U.naiss.value = CALME ? 1 : 0;
for (const ev of ["pointermove", "pointerdown", "keydown", "wheel"]) addEventListener(ev, () => { touched = performance.now(); }, { passive: true });
function frame(now) {
  requestAnimationFrame(frame);
  const idle = (FX.state || "idle") === "idle", goal = level > 2 ? 50 : LOW ? 33 : 22;
  if (document.hidden || now - last < (window.FX_SLEEP && idle ? 250 : LOW && idle && now - touched > 60000 ? 50 : goal) - 4) return;   // - 4 : sinon une image arrivée à 32,9 ms est sautée (saccade)
  if (!window.FX_SLEEP && !(LOW && idle && now - touched > 59000)) watchLag(now - last, goal + 8);
  const dt = Math.min(0.1, (now - last) / 1000); last = now;
  const t = (now - t0) / 1000, st = HUMEUR[FX.state] ? FX.state : "idle", lvl = FX.level || 0, k = Math.min(1, dt * 4);
  if (st !== avant) { if (avant === "thinking") { for (const s of sats) s.on = 0; nSat = 0; } else if (st === "thinking") pense = 0; avant = st; choc = -0.4; }        // chaque changement d'état traverse l'orbe de haut en bas
  if (choc < 4) choc += dt * 3.4;

  const flash = now < fin, ko = flash && humeur === "ko" ? (fin - now) / 850 : 0;
  tmpCol.setHex(flash ? FLASH[humeur] : FX.perdu ? PERDU : FX.urgence && st !== "listening" ? ALERTE : STATE_COL[st]); if (!flash && st === "idle" && !FX.perdu && !FX.urgence) tmpCol.offsetHSL(Math.sin(t * 0.11) * 0.025, 0, 0);      // en veille, la teinte dérive à peine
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
  U.t.value = t % 1000; U.vit.value = vit; U.amp.value = amp + touche * 0.05 + bat * 0.07; U.voix.value = voix; U.onde.value = choc;
  U.px.value = ratio() * Math.max(0.55, reactor.scale.x) * innerHeight / 900 * (LOW ? 1.25 : 1);

  if (now < suivi || now > vu) { vu = now + 400; suivre1(); }      // le texte qui s'allonge déplace aussi l'orbe
  reactor.position.lerp(vise, Math.min(1, dt * 9)); reactor.scale.setScalar(reactor.scale.x + (taille - reactor.scale.x) * Math.min(1, dt * 9));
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
  onde.scale.setScalar(1 + (1 - Math.pow(1 - eclat, 3)) * 1.15); onde.material.opacity = eclat < 1 ? (1 - eclat) * 0.8 : 0;
  const souffle = 1 + 0.05 * Math.sin(t * 1.5) + voix * 0.22;
  recu = Math.max(0, recu - dt * 1.7); touche = Math.max(0, touche - dt * 2.4);
  coeur.scale.setScalar(1.25 * souffle * (1 + recu * 1.1 + touche * 0.35 + bat * 0.75)); halo.scale.setScalar(6.4 * souffle * (1 + recu * .22 + bat * .2));
  bloom.strength = (LOW ? 0.55 : 0.65) + voix * 0.3;
  dust.rotation.y = Math.sin(t * 0.03) * 0.1; dust.position.y = (t * 0.02) % 0.6;

  if (prise.id === null) { prise.ax += prise.vx * dt; prise.ay += prise.vy * dt; prise.vx *= Math.exp(-dt * 1.5); prise.vy *= Math.exp(-dt * 1.5); prise.ay += (Math.round(prise.ay / 6.2832) * 6.2832 - prise.ay) * Math.min(1, dt * 0.9); }      // l'élan s'éteint, l'orbe se redresse
  penche.x += (py * 0.35 - penche.x) * Math.min(1, dt * 3); penche.y += (px * 0.5 - penche.y) * Math.min(1, dt * 3);
  reactor.rotation.y = penche.y; reactor.rotation.x = penche.x;
  boule.rotation.y = prise.ax; boule.rotation.x = prise.ay;
  composer.render();
}
requestAnimationFrame(frame);
window.FX3D = { place, suivre, signal, outil, get level() { return level; } };
