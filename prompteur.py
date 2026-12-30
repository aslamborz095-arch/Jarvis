"""Prompteur : un texte qui défile à la vitesse de la voix, pour parler face à la caméra ou répéter un entretien. Une page unique dans Applis, sans IA (30/12)."""
import hashlib, json, pathlib, re

NOM = "Prompteur.html"
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Prompteur</title><style>
body{padding:20px 20px 50px}main{max-width:780px}h1{font-size:clamp(23px,4vw,29px);margin-bottom:4px}.dit{color:var(--doux);margin-bottom:14px;max-width:62ch}
textarea{width:100%;min-height:min(44vh,360px);font-size:18px;line-height:1.55;resize:vertical}.r{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:6px 26px;margin:18px 0}.r label{display:grid;gap:2px;color:var(--doux);font-size:15px}.r output{color:var(--texte);font-variant-numeric:tabular-nums}.r input[type=range]{width:100%;min-height:44px;accent-color:var(--accent)}.r label.c{display:flex;gap:10px;align-items:center;min-height:44px}
.b{display:flex;flex-wrap:wrap;gap:8px}.b button{min-height:52px}
#p{position:fixed;inset:0;background:#000;color:#fff;overflow:hidden;z-index:50;cursor:pointer;touch-action:none;user-select:none}#p[hidden]{display:none}#d{position:absolute;left:0;right:0;top:0;padding:0 max(5vw,calc(50vw - 520px));will-change:transform;font-weight:600;line-height:1.42;text-align:center;overflow-wrap:break-word}#d p{margin:0 0 .75em}#d p.dite{opacity:.38}
#v{position:absolute;inset:0;pointer-events:none;background:linear-gradient(#000 2%,transparent 24%,transparent 62%,#000 98%)}#v::before,#v::after{content:"";position:absolute;top:36%;border:11px solid transparent}#v::before{left:0;border-left-color:var(--accent)}#v::after{right:0;border-right-color:var(--accent)}
#h{position:absolute;left:0;right:0;bottom:0;display:flex;gap:10px;align-items:center;padding:12px 16px calc(12px + env(safe-area-inset-bottom));font-variant-numeric:tabular-nums;transition:opacity .3s}#h button{min-height:48px;min-width:52px;background:#1b1f24;color:#fff;border:0}#h span{flex:1;white-space:pre-line;font-size:15px;line-height:1.35;text-align:center;color:#c9d1d8}.va #h{opacity:.28}#j{position:absolute;left:0;bottom:0;height:3px;width:100%;background:var(--accent);transform-origin:0 50%;transform:scaleX(0)}
#k{position:absolute;inset:0;display:grid;place-items:center;font:600 clamp(110px,34vw,260px)/1 var(--titre);background:rgba(0,0,0,.72)}#k[hidden]{display:none}
</style></head><body data-theme="nuit"><main><h1>Prompteur</h1><p class="dit" id="i"></p><textarea id="t" aria-label="Texte à dire" placeholder="Collez votre texte. Une ligne vide marque une pause."></textarea>
<div class="r"><label><span>Vitesse : <output id="ov"></output> mots par minute</span><input type="range" id="vi" min="70" max="230" step="5"></label><label><span>Taille : <output id="ot"></output></span><input type="range" id="ta" min="26" max="110" step="2"></label><label class="c"><input type="checkbox" id="mi"> Texte en miroir (vitre de prompteur)</label></div>
<div class="b"><button class="fort" id="go">Lancer</button><button id="ch">Chronométrer ma lecture</button></div></main>
<div id="p" hidden><div id="d"></div><div id="v"></div><div id="j"></div><div id="k" hidden></div><div id="h"><button id="x">Fermer</button><button id="mo" aria-label="Moins vite">−</button><span id="s"></span><button id="pl" aria-label="Plus vite">+</button><button id="re">Début</button></div></div><script>
const $=Kit.$,el=Kit.el,e=Kit.esc,d=Kit.memo("prompteur",{t:"",v:140,s:54,m:false}),V=d.v;V.v=V.v||140;V.s=V.s||54;
const mots=t=>(t.match(/[\\p{L}\\p{N}]+(?:['’-][\\p{L}\\p{N}]+)*/gu)||[]).length,dur=s=>s<60?Math.round(s)+" s":Math.floor(s/60)+" min "+String(Math.round(s%60)).padStart(2,"0")+" s";let H=0;
const info=()=>{const n=mots(V.t);$("#i").textContent=n?n+" mot"+(n>1?"s":"")+", environ "+dur(n/V.v*60)+" à voix haute.":"Regardez l'objectif, le texte passe au milieu. Touchez l'écran pour mettre en pause.";$("#ov").textContent=V.v;$("#ot").textContent=V.s};
$("#t").value=V.t;$("#vi").value=V.v;$("#ta").value=V.s;$("#mi").checked=V.m;info();const garde=()=>{clearTimeout(H);H=setTimeout(()=>d.garder(),500);info()};
$("#t").oninput=()=>{V.t=$("#t").value;garde()};$("#vi").oninput=()=>{V.v=+$("#vi").value;garde()};$("#ta").oninput=()=>{V.s=+$("#ta").value;garde()};$("#mi").onchange=()=>{V.m=$("#mi").checked;garde()};
let y=0,ma=false,der=0,P=[],total=0,cr=0,ec=null;
function mesure(){let c=0;const D=$("#d"),h0=$("#p").clientHeight*.38;P=[...D.children].map(p=>{const n=Math.max(1,mots(p.textContent)),a=p.offsetTop-h0,o={p,a,h:p.offsetHeight,s:n+(p.dataset.v?2.5:.8)};c+=o.s;return o});P.forEach((o,i)=>{o.z=(P[i+1]?.a??o.a+o.h)-o.a});total=c}
function pose(){const D=$("#d");D.style.transform=`translateY(${-y}px)${V.m?" scaleX(-1)":""}`;let r=0;for(const o of P){const f=Math.min(1,Math.max(0,(y-o.a)/o.z));o.p.classList.toggle("dite",f>=1);r+=o.s*(1-f)}$("#j").style.transform=`scaleX(${total?1-r/total:0})`;$("#s").textContent=(ma?"":"Pause, ")+"reste "+dur(r/V.v*60)+"\\n"+V.v+" mots/min";return r}
function pas(t){if($("#p").hidden)return;if(ma){const dt=Math.min(.1,(t-der)/1e3),o=P.find(o=>y<o.a+o.z)||P.at(-1);y+=o.z/(o.s/V.v*60)*dt;if(pose()<=0){ma=false;$("#p").classList.remove("va");$("#s").textContent="Terminé"}}der=t;requestAnimationFrame(pas)}
function compte(n){const k=$("#k");clearTimeout(cr);k.hidden=!n;if(!n){ma=true;$("#p").classList.add("va");der=performance.now();return}k.textContent=n;cr=setTimeout(()=>compte(n-1),900)}
function debut(){mesure();y=P[0]?.a||0;pose();ma=false;compte(3)}
$("#go").onclick=async()=>{if(!mots(V.t))return Kit.mot("Écrivez ou collez d'abord un texte");$("#d").style.fontSize=V.s+"px";$("#d").replaceChildren(...V.t.trim().split(/\\n\\s*\\n/).flatMap((b,i,B)=>b.split("\\n").filter(l=>l.trim()).map((l,j,L)=>{const p=el(`<p>${e(l.trim())}</p>`);if(j===L.length-1&&i<B.length-1)p.dataset.v=1;return p})));$("#p").hidden=false;try{await $("#p").requestFullscreen?.()}catch{}try{ec=await navigator.wakeLock?.request("screen")}catch{}setTimeout(()=>{debut();requestAnimationFrame(pas)},120)};
const ferme=()=>{clearTimeout(cr);ma=false;$("#p").hidden=true;$("#p").classList.remove("va");try{ec?.release()}catch{}if(document.fullscreenElement)document.exitFullscreen?.()},pause=()=>{if(!$("#k").hidden)return;ma=!ma;$("#p").classList.toggle("va",ma);pose()},vit=n=>{V.v=Math.max(70,Math.min(230,V.v+n));$("#vi").value=V.v;garde();pose()};
$("#p").onclick=v=>{if(!v.target.closest("#h"))pause()};$("#x").onclick=ferme;$("#mo").onclick=()=>vit(-10);$("#pl").onclick=()=>vit(10);$("#re").onclick=debut;
addEventListener("keydown",v=>{if($("#p").hidden)return;const k={" ":pause,Escape:ferme,ArrowUp:()=>vit(10),ArrowDown:()=>vit(-10),Home:debut}[v.key];if(k){v.preventDefault();k()}});addEventListener("resize",()=>{if(!$("#p").hidden){const i=P.findIndex(o=>y<o.a+o.z);mesure();if(P[i])y=P[i].a;pose()}});
$("#ch").onclick=()=>{const n=mots(V.t);if(!n)return Kit.mot("Écrivez ou collez d'abord un texte");const b=$("#ch");if(!b.dataset.t){b.dataset.t=performance.now();b.textContent="J'ai fini de lire";return}const s=(performance.now()-b.dataset.t)/1e3;delete b.dataset.t;b.textContent="Chronométrer ma lecture";if(s<4)return Kit.mot("Lisez tout le texte à voix haute, puis touchez");V.v=Math.max(70,Math.min(230,Math.round(n/s*12)*5));$("#vi").value=V.v;garde();Kit.mot("Votre vitesse : "+V.v+" mots par minute")};
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def _lire():
    try:
        return json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("prompteur") or "{}")
    except (OSError, ValueError, AttributeError):
        return {}


def teleprompter_show(text=""):
    """Ouvre le prompteur ; avec un texte, le place dedans."""
    import brain, creator, studio
    text = re.sub(r"\n{3,}", "\n\n", str(text or "")).strip()[:20000]
    q = getattr(creator.CONNU, "q", "") if text else ""
    if (m := re.search(r"(\d+) ?(secondes?|sec\b|s\b|minutes?|min\b)", q, re.I)):      # « 20 secondes » : l'IA écrivait moitié trop court
        vise, n = round(int(m[1]) * (60 if m[2].lower().startswith("m") else 1) * 140 / 60), len(re.findall(r"\w+(?:['’-]\w+)*", text))
        if n < vise * .75 or n > vise * 1.35:
            return f"Erreur : {n} mots pour {m[1]} {m[2]}. Réécris le texte avec environ {vise} mots, phrases courtes, puis rappelle l'outil."
    if text and getattr(brain._TLS, "essai", None) is None:
        f, v = _fichier(), {"v": 140, "s": 54, "m": False, **_lire(), "t": text}
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"prompteur": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[prompteur] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}" + (f"\nTexte : {_duree(text)}" if text else "")


def _duree(text):
    n = len(re.findall(r"\w+(?:['’-]\w+)*", text or ""))
    d = round(n / 140 * 60)
    return f"{n} mots, environ {f'{d} secondes' if d < 60 else f'{d // 60} min {d % 60:02d}'}. Touchez « Lancer »."


def direct(text=""):
    import brain
    brain._cartes("teleprompter_show", teleprompter_show(text))
    return (f"Texte dans le prompteur, monsieur : {_duree(text)}" if text else
            "Le prompteur est ouvert, monsieur. Collez un texte, ou dites « mets ce texte dans le prompteur : … ». Pour l'écrire avec moi : « écris un script de 30 secondes sur… et mets-le dans le prompteur ».")


DICTE = re.compile(r"^\s*(?:jarvis[, ]+)?(?:mets|met|place|ouvre|lance|affiche)(?:[ -]moi)?\s+(?:(?:ce|le|mon) texte\s+)?(?:dans |sur |avec )?(?:le |mon |un )?(?:prompteur|t[ée]l[ée]prompteur)(?:\s+avec(?: ce texte)?)?\s*:\s*(.+)$", re.I | re.S)


def dictee(message):
    """« Mets ce texte dans le prompteur : … » : gardé mot pour mot, sans IA."""
    m = DICTE.match(re.sub(r"^\s*\[[^\]]*\]\s*", "", message or ""))
    return direct(m[1]) if m else None


SPECS = [("teleprompter_show", "Ouvre le prompteur (texte qui défile face à la caméra). Donne « text » quand l'utilisateur demande d'y mettre un script : seulement les phrases à dire, sans titre ni indication de plan.", {"type": "object", "properties": {"text": {"type": "string", "description": "Texte à dire, une idée par ligne"}}, "required": []})]
FUNCS = {"teleprompter_show": teleprompter_show}
DANGEROUS = set()
