// JARVIS — atelier holographique : objets 3D (formes + modèles créés par Jarvis) manipulés à la main, à la souris ou au doigt
import * as THREE from "three";
import { Gestes } from "/static/gestes3d.js";

const $ = (id) => document.getElementById(id);
const kv = (k) => { try { return window.JarvisAndroid?.kvGet?.(k) || localStorage.getItem(k) || ""; } catch { return ""; } };
const say = (t) => { $("msg").textContent = t; };
async function call(path, opts = {}) {
  const r = await fetch(path, { ...opts, headers: { "X-Jarvis-Token": kv("jarvis_token"), ...(opts.headers || {}) } });
  if (r.status === 401) throw new Error("code d'accès requis : ouvre d'abord l'accueil de Jarvis");
  if (!r.ok) throw new Error("réponse " + r.status);
  return r;
}

// ---------- Scène ----------
const renderer = new THREE.WebGLRenderer({ canvas: $("v"), antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
renderer.setClearColor(0x03080d);
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(38, 1, 0.1, 100);
camera.position.set(0, 1.1, 9); camera.lookAt(0, 0, 0);
const grid = new THREE.GridHelper(30, 30, (window.Couleur?.d3 || 0x4fcfff), (window.Couleur?.d3 || 0x4fcfff));
grid.material.transparent = true; grid.material.opacity = 0.14; grid.position.y = -2.3; scene.add(grid);
const holo = new THREE.ShaderMaterial({
  transparent: true, depthWrite: false, side: THREE.DoubleSide, blending: THREE.AdditiveBlending,
  uniforms: { t: { value: 0 }, c: { value: new THREE.Color((window.Couleur?.d3 || 0x4fcfff)) } },
  vertexShader: `varying vec3 n; varying vec3 v; varying float y;
    void main(){ vec4 w = modelMatrix*vec4(position,1.); y = w.y; vec4 m = viewMatrix*w; v = normalize(-m.xyz); n = normalize(normalMatrix*normal); gl_Position = projectionMatrix*m; }`,
  fragmentShader: `varying vec3 n; varying vec3 v; varying float y; uniform float t; uniform vec3 c;
    void main(){ float f = pow(1.-abs(dot(normalize(n),v)),1.6); float s = .82+.18*sin(y*60.-t*3.); float b = smoothstep(.12,0.,abs(fract(y*.18-t*.12)-.5));
      float l = .10+.16*max(0.,dot(normalize(n),normalize(vec3(.4,.8,.5)))); gl_FragColor = vec4(c*min(.62,f*.7+l+b*.12)*s,1.); }`,
});
const lineMat = new THREE.LineBasicMaterial({ color: 0x9ff2ff, transparent: true, opacity: 0.75, blending: THREE.AdditiveBlending, depthWrite: false });
const pivot = new THREE.Group(), obj = new THREE.Group(); pivot.add(obj); scene.add(pivot);

// ---------- Objets ----------
const G = { "Cube": () => new THREE.BoxGeometry(40, 40, 40), "Sphère": () => new THREE.SphereGeometry(25, 36, 24), "Cylindre": () => new THREE.CylinderGeometry(18, 18, 50, 40).rotateX(Math.PI / 2),
  "Anneau": () => new THREE.TorusGeometry(25, 7, 18, 60), "Cristal": () => new THREE.IcosahedronGeometry(28, 0) };
let items = [], cur = -1, base = new THREE.Vector3(1, 1, 1), scale = 1, vis = 1, geo = null, seq = 0;

function parseSTL(buf) {
  const dv = new DataView(buf), n = buf.byteLength >= 84 ? dv.getUint32(80, true) : 0;
  let p;
  if (n && 84 + n * 50 === buf.byteLength) {
    p = new Float32Array(n * 9);
    for (let i = 0; i < n; i++) for (let k = 0; k < 9; k++) p[i * 9 + k] = dv.getFloat32(84 + i * 50 + 12 + k * 4, true);
  } else {
    const m = [...new TextDecoder().decode(buf).matchAll(/vertex\s+(\S+)\s+(\S+)\s+(\S+)/g)];
    if (!m.length) throw new Error("fichier STL illisible");
    p = new Float32Array(m.flatMap((x) => [+x[1], +x[2], +x[3]]));
  }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(p, 3)); return g;
}
async function show(i) {
  if (!items.length) return;
  i = (i + items.length) % items.length;
  const me = ++seq, it = items[i];
  let g;
  try {
    if (it.make) g = it.make();
    else { say("Chargement…"); g = parseSTL(await (await call("/api/doc/3D/" + encodeURIComponent(it.file))).arrayBuffer()); }
  } catch (e) { if (me === seq) say("Objet illisible : " + e.message); return; }
  if (me !== seq) return;                                         // un autre objet a été choisi entre-temps
  if (g.index) g = g.toNonIndexed();
  g.computeVertexNormals(); g.center(); g.computeBoundingBox(); g.boundingBox.getSize(base);
  obj.children.forEach((c) => c.geometry.dispose()); obj.clear();
  geo = g; cur = i;
  obj.add(new THREE.Mesh(g, holo));
  if (g.attributes.position.count < 240000) obj.add(new THREE.LineSegments(new THREE.EdgesGeometry(g, 28), lineMat));
  $("nom").textContent = it.name; say("");
  [...$("liste").children].forEach((b, k) => b.classList.toggle("on", k === i));
  $("liste").children[i]?.scrollIntoView({ block: "nearest", inline: "nearest" });
  reset();
}
function reset() {
  scale = vis = 1; pivot.position.set(0, 0, 0);
  pivot.quaternion.setFromEuler(new THREE.Euler(-Math.PI / 2 + 0.35, 0, 0.6)); dims(); wake();
}
function dims() {
  const v = [base.x, base.y, base.z].map((x) => (x * scale).toFixed(1).replace(".", ","));
  $("dim").textContent = `${v[0]} × ${v[1]} × ${v[2]} mm`;
  $("sub").textContent = `Échelle ${Math.round(scale * 100)} %`;
}
// zoom = taille réelle de l'objet (exportée) ; l'affichage reste borné pour garder l'objet à l'écran
const setScale = (s) => { scale = Math.min(20, Math.max(0.05, s)); dims(); };
const unit = () => 3.4 / Math.max(base.x, base.y, base.z, 1e-6);
const X = new THREE.Vector3(1, 0, 0), Y = new THREE.Vector3(0, 1, 0), Z = new THREE.Vector3(0, 0, 1), q = new THREE.Quaternion();
const turn = (rx, ry, rz = 0) => { for (const [a, r] of [[X, rx], [Y, ry], [Z, rz]]) if (r) pivot.quaternion.premultiply(q.setFromAxisAngle(a, r)); pivot.quaternion.normalize(); };
const shift = (dx, dy) => { const h = 6.2, p = pivot.position; p.x = Math.max(-h, Math.min(h, p.x + dx * h * camera.aspect)); p.y = Math.max(-3, Math.min(3, p.y - dy * h)); };

async function refresh(pick) {
  let files = [];
  try { files = (await (await call("/api/3d")).json()).modeles; } catch (e) { say("Modèles indisponibles : " + e.message); }
  items = [...files.map((f) => ({ name: f.replace(/\.stl$/i, "").replace(/-\d{6}$/, "").replace(/[-_]/g, " "), file: f })), ...Object.entries(G).map(([name, make]) => ({ name, make }))];
  $("liste").innerHTML = "";
  items.forEach((it, i) => { const b = document.createElement("button"); b.type = "button"; b.textContent = it.name; b.onclick = () => show(i); $("liste").append(b); });
  const k = pick ? items.findIndex((x) => x.file === pick) : -1;
  await show(k >= 0 ? k : 0);
}

// ---------- Souris / doigts ----------
const pts = new Map(); let last = null, touched = 0;
const cv = $("v");
cv.onpointerdown = (e) => { cv.setPointerCapture(e.pointerId); pts.set(e.pointerId, e); last = null; };
cv.onpointerup = cv.onpointercancel = (e) => { pts.delete(e.pointerId); last = null; };
cv.onpointermove = (e) => {
  if (!pts.has(e.pointerId)) return;
  pts.set(e.pointerId, e); wake();
  const [a, b] = [...pts.values()];
  const n = b ? { x: (a.clientX + b.clientX) / 2, y: (a.clientY + b.clientY) / 2, l: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) || 1 } : { x: a.clientX, y: a.clientY };
  if (last) {
    const dx = n.x - last.x, dy = n.y - last.y;
    if (b && last.l) { setScale(scale * n.l / last.l); shift(dx / innerWidth, dy / innerHeight); }
    else if (e.shiftKey) shift(dx / innerWidth, dy / innerHeight); else turn(dy * 0.008, dx * 0.008);
  }
  last = n;
};
cv.addEventListener("wheel", (e) => { e.preventDefault(); wake(); setScale(scale * Math.exp(-e.deltaY * 0.001)); }, { passive: false });
addEventListener("keydown", (e) => {
  if (e.target.tagName === "INPUT") return;
  const k = { ArrowRight: () => show(cur + 1), ArrowLeft: () => show(cur - 1), "+": () => setScale(scale * 1.1), "-": () => setScale(scale / 1.1), "0": reset }[e.key];
  if (k) { k(); wake(); }
});
function wake() { touched = performance.now(); }

// ---------- Mains ----------
const V = "/static/vendor/mediapipe", vid = $("vid"), pv = $("cam").querySelector("canvas"), pc = pv.getContext("2d"), marks = document.querySelectorAll(".pt");
const g3 = new Gestes(); let lm = null, stream = null, lastV = -1, lastDet = 0, seen = 0, nHands = 0;
const NAMES = { rotate: "Rotation", scale: "Taille et position", palm: "Main ouverte", fist: "Recentrage…", none: "Pince pour saisir" };
async function loadModel() {
  const { HandLandmarker, FilesetResolver } = await import(`${V}/vision_bundle.mjs`);
  const files = await FilesetResolver.forVisionTasks(V);
  for (const p of [`${V}/hand_landmarker.task`, "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"])
    for (const delegate of ["GPU", "CPU"]) try {
      return await HandLandmarker.createFromOptions(files, { baseOptions: { modelAssetPath: p, delegate }, runningMode: "VIDEO", numHands: 2,
        minHandDetectionConfidence: 0.5, minHandPresenceConfidence: 0.5, minTrackingConfidence: 0.5 });
    } catch {}
  throw new Error("modèle de suivi des mains introuvable");
}
function handsOff() {
  stream?.getTracks().forEach((t) => t.stop()); stream = null; g3.reset();
  $("cam").hidden = $("aide").hidden = true; marks.forEach((m) => (m.hidden = true)); $("mains").classList.remove("on");
}
$("mains").onclick = async () => {
  if (stream) return handsOff();
  const b = $("mains"); b.disabled = true; say("Démarrage de la caméra…");
  try {
    if (!navigator.mediaDevices) throw new Error("caméra bloquée ici : ouvre l'adresse https de Jarvis");
    if (/^(127\.0\.0\.1|localhost)$/.test(location.hostname))      // la caméra ne sert qu'à une appli à la fois
      await call("/api/hands", { method: "POST", headers: { "Content-Type": "application/json" }, body: '{"on":false}' }).catch(() => {});
    lm ||= await loadModel();
    stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 320 }, height: { ideal: 240 }, facingMode: "user" } });
    vid.srcObject = stream; await vid.play(); lastV = -1; seen = performance.now();
    $("cam").hidden = $("aide").hidden = false; b.classList.add("on"); say("");
  } catch (e) { handsOff(); say("Mains indisponibles : " + (e.name === "NotAllowedError" ? "autorise la caméra" : e.message)); }
  b.disabled = false;
};
function applyHands(hands, now) {
  const r = g3.update(hands, now); nHands = hands.length;
  if (r.mode === "rotate" || r.mode === "scale") { turn(r.rx, r.ry, r.roll); if (r.zoom !== 1) setScale(scale * r.zoom); shift(r.mx, r.my); wake(); }
  if (r.event === "next") show(cur + 1); else if (r.event === "prev") show(cur - 1); else if (r.event === "reset") reset();
  marks.forEach((m, i) => { const p = r.pinches[i]; m.hidden = !p; if (p) m.style.transform = `translate(${p.x * innerWidth}px,${p.y * innerHeight}px)`; });
  if (hands.length) seen = now;
  $("etat").textContent = now - seen > 2500 ? "Aucune main visible" : NAMES[r.mode];
  return r;
}
function handsFrame(now) {
  if (!stream || vid.readyState < 2 || vid.currentTime === lastV || now - lastDet < (now - seen > 4000 ? 220 : 40)) return;
  lastV = vid.currentTime; lastDet = now;
  const hands = lm.detectForVideo(vid, now).landmarks || [];
  pc.save(); pc.translate(pv.width, 0); pc.scale(-1, 1); pc.globalAlpha = 0.55; pc.clearRect(0, 0, pv.width, pv.height); pc.drawImage(vid, 0, 0, pv.width, pv.height);
  pc.globalAlpha = 1; pc.fillStyle = "#35e0ff";
  for (const h of hands) for (const p of h) pc.fillRect(p.x * pv.width - 1.5, p.y * pv.height - 1.5, 3, 3);
  pc.restore(); applyHands(hands, now);
}

// ---------- Créer / exporter ----------
$("f").onsubmit = async (e) => {
  e.preventDefault();
  const description = $("desc").value.trim(); if (!description) return $("desc").focus();
  $("creer").disabled = true; say("Jarvis modélise l'objet… (30 à 90 s)");
  try {
    const r = await (await call("/api/3d/create", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ description }) })).json();
    if (r.file) { $("desc").value = ""; await refresh(r.file); say("Objet créé."); } else say(r.reply);
  } catch (x) { say("Création impossible : " + x.message); }
  $("creer").disabled = false;
};
$("garder").onclick = async () => {                               // STL à la taille choisie, posé sur le plateau
  if (!geo) return;
  const p = geo.attributes.position.array, n = p.length / 9, buf = new ArrayBuffer(84 + n * 50), dv = new DataView(buf), z0 = geo.boundingBox.min.z;
  dv.setUint32(80, n, true);
  for (let i = 0; i < n; i++) for (let k = 0; k < 9; k++) dv.setFloat32(84 + i * 50 + 12 + k * 4, (p[i * 9 + k] - (k % 3 === 2 ? z0 : 0)) * scale, true);
  $("garder").disabled = true;
  try {
    const r = await (await call("/api/3d/save?name=" + encodeURIComponent(`${items[cur].name} ${Math.round(scale * 100)}pc`), { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: buf })).json();
    say(r.reply);
  } catch (x) { say("Export impossible : " + x.message); }
  $("garder").disabled = false;
};
$("taille1").onclick = reset;

// ---------- Boucle ----------
function size() { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.position.z = camera.aspect < 1 ? 14 : 10.5;
  camera.setViewOffset(innerWidth, innerHeight, 0, 45, innerWidth, innerHeight);   // centre l'objet au-dessus des boutons
  camera.updateProjectionMatrix(); }
addEventListener("resize", size); size();
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
let prev = 0;
function frame(now) {
  requestAnimationFrame(frame);
  if (document.hidden || now - prev < 22) return;
  const dt = Math.min(0.05, (now - prev) / 1000); prev = now;
  handsFrame(now);
  vis += (scale - vis) * 0.35;
  pivot.scale.setScalar(unit() * Math.min(2.2, Math.max(0.12, vis)));
  if (!calm && !stream && now - touched > 4000) turn(0, dt * 0.25);  // rotation de présentation au repos
  if (!calm) holo.uniforms.t.value = now / 1000;
  renderer.render(scene, camera);
}
requestAnimationFrame(frame);
window.atelier = { applyHands, state: () => ({ cur, name: items[cur]?.name, scale, q: pivot.quaternion.toArray(), pos: pivot.position.toArray(), n: items.length, mains: nHands }) };
refresh(new URLSearchParams(location.search).get("f"));
