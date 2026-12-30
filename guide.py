"""Séance guidée : étirements après une nuit debout, respiration. Silhouette calculée qui prend la pose, minuteur, un côté puis l'autre.
Avant (30/12) : deux phrases et des liens de sites inconnus."""
import json, re

NOM = "Seance-guidee.html"
# articulations en vue de côté : tête, cou, milieu du dos, bassin ; près = côté clair, loin = côté sombre ; jambe = genou, cheville, pointe
DEBOUT = {"t": [150, 56], "c": [150, 88], "m": [150, 130], "b": [150, 172], "bp": [[150, 130], [153, 170]], "bl": [[150, 130], [147, 170]], "jp": [[152, 228], [150, 284], [174, 284]], "jl": [[148, 228], [146, 284], [170, 284]]}
POSES = [
    {"n": "Mollets au mur", "d": 30, "deux": 1, "x": "Mains au mur, jambe arrière tendue, talon au sol. Avancez le bassin jusqu'à sentir le mollet.", "mur": 252,
     "p": {"t": [188, 66], "c": [174, 96], "m": [160, 136], "b": [142, 176], "bp": [[212, 122], [246, 106]], "bl": [[208, 112], [246, 96]], "jl": [[186, 224], [178, 284], [202, 284]], "jp": [[114, 232], [84, 284], [108, 284]]}},
    {"n": "Avant de la cuisse", "d": 30, "deux": 1, "x": "Une main au mur. Ramenez le talon vers la fesse, genoux côte à côte, dos droit.", "mur": 252,
     "p": {"t": [150, 56], "c": [150, 88], "m": [152, 130], "b": [150, 172], "bp": [[126, 134], [108, 184]], "bl": [[202, 116], [246, 108]], "jl": [[152, 228], [150, 284], [174, 284]], "jp": [[150, 230], [106, 192], [94, 174]]}},
    {"n": "Arrière de la cuisse", "d": 30, "deux": 1, "x": "Talon devant, jambe tendue, pointe vers vous. Penchez le buste depuis les hanches, dos plat.", "mur": 0,
     "p": {"t": [204, 88], "c": [184, 112], "m": [160, 142], "b": [134, 176], "bp": [[188, 152], [170, 200]], "bl": [[180, 156], [158, 198]], "jl": [[152, 232], [122, 284], [146, 284]], "jp": [[172, 228], [208, 280], [218, 258]]}},
    {"n": "Dos rond, dos plat", "d": 40, "deux": 0, "x": "Mains sur les genoux. Soufflez en arrondissant le dos, inspirez en l'allongeant. Lentement.", "mur": 0,
     "p": {"t": [212, 112], "c": [190, 128], "m": [156, 150], "b": [118, 176], "bp": [[178, 178], [146, 222]], "bl": [[172, 180], [140, 224]], "jl": [[142, 230], [124, 284], [148, 284]], "jp": [[146, 230], [130, 284], [154, 284]]},
     "q": {"t": [206, 184], "c": [186, 152], "m": [148, 128], "b": [118, 180], "bp": [[186, 192], [146, 222]], "bl": [[180, 194], [140, 224]], "jl": [[142, 230], [124, 284], [148, 284]], "jp": [[146, 230], [130, 284], [154, 284]]}},
    {"n": "Poitrine et épaule", "d": 30, "deux": 1, "x": "Avant-bras contre un encadrement de porte, coude à hauteur d'épaule. Avancez un pied, tournez doucement le buste.", "mur": 84,
     "p": {"t": [170, 58], "c": [164, 90], "m": [160, 132], "b": [154, 174], "bp": [[104, 96], [98, 46]], "bl": [[166, 134], [172, 174]], "jl": [[186, 226], [184, 284], [208, 284]], "jp": [[140, 230], [122, 284], [146, 284]]}},
    {"n": "Jambes au mur", "d": 120, "deux": 0, "x": "Allongé, fesses près du mur, jambes levées et relâchées. Respirez par le ventre. Les jambes lourdes se vident.", "mur": 252,
     "p": {"t": [92, 262], "c": [122, 268], "m": [166, 270], "b": [214, 268], "bp": [[148, 284], [182, 286]], "bl": [[144, 280], [176, 282]], "jl": [[230, 206], [236, 146], [216, 142]], "jp": [[234, 208], [242, 148], [222, 144]]}}]
SOUFFLES = [["Pour dormir", "Inspirez 4 secondes, soufflez 6. Le souffle long ralentit le corps.", [4, 0, 6, 0]], ["Cohérence", "Cinq secondes, cinq secondes. Six respirations par minute.", [5, 0, 5, 0]], ["Carrée", "Quatre temps égaux, pour se recentrer avant un combat ou un entretien.", [4, 4, 4, 4]]]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Séance guidée</title><style>
body{padding:20px 20px 40px}main{max-width:900px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:6px 36px;align-items:center}.h{grid-column:1/3;display:flex;flex-wrap:wrap;gap:8px 20px;align-items:center;justify-content:space-between}h1{font-size:clamp(22px,4vw,28px)}
svg{width:100%;max-height:62vh;display:block}#nom{font:600 clamp(28px,5vw,40px)/1.1 var(--titre);letter-spacing:-.015em}#cote{color:var(--accent);min-height:1.5em;font-weight:500}#x{color:var(--doux);font-size:17px;line-height:1.5;min-height:4.6em;margin-top:8px;max-width:44ch}#s{font:600 clamp(64px,14vw,104px)/1 var(--titre);letter-spacing:-.03em;font-variant-numeric:tabular-nums;margin:6px 0 10px}
.b{display:flex;flex-wrap:wrap;gap:8px}.pts{display:flex;gap:6px;margin-top:20px}.pts i{height:5px;flex:1;border-radius:3px;background:var(--trait);overflow:hidden}.pts i::after{content:"";display:block;height:100%;width:var(--f,0%);background:var(--accent)}.note{grid-column:1/3;color:var(--doux);font-size:14px;margin-top:20px;max-width:70ch}
@media(max-width:680px){main{grid-template-columns:minmax(0,1fr)}.h,.note{grid-column:1}svg{max-height:42vh}#s{font-size:72px}#x{min-height:0}}
</style></head><body data-theme="nuit"><main><div class="h"><h1>Séance guidée</h1><div id="o"></div></div><svg viewBox="40 20 240 280" role="img" aria-label="Pose à prendre" id="v"></svg><div><p id="cote"></p><p id="nom"></p><div id="s"></div><div class="b"><button class="fort" id="go">Commencer</button><button id="pas">Suivant</button><span id="ch" class="b"></span></div><p id="x"></p><div class="pts" id="pts"></div></div><p class="note" id="note"></p></main><script>
const P=__P__,D=__D__,R=__R__,$=Kit.$,CALME=matchMedia("(prefers-reduced-motion:reduce)").matches,V=$("#v");let mode="__K__",i=0,t=0,marche=false,avant=0,pose=structuredClone(D),sf=0,tot=0,prep=0;
const E=[];P.forEach(p=>p.deux?E.push([p,"Côté droit"],[p,"Côté gauche"]):E.push([p,""]));
const mix=(a,b,k)=>typeof a==="number"?a+(b-a)*k:Array.isArray(a)?a.map((x,n)=>mix(x,b[n],k)):Object.fromEntries(Object.keys(a).map(n=>[n,mix(a[n],b[n],k)]));
const pt=a=>a.map(n=>n.toFixed(1)).join(" "),membre=(d,c,l)=>`<path d="${d}" stroke="${c}" stroke-width="${l}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>`;
function corps(p,mur){const c="var(--accent)",f="#2c6d88",jambe=(j,k)=>membre(`M${pt(p.b)}L${pt(j[0])}L${pt(j[1])}`,k,17)+membre(`M${pt(j[1])}L${pt(j[2])}`,k,10),bras=(b,k)=>membre(`M${pt(p.c)}L${pt(b[0])}L${pt(b[1])}`,k,12);
 const q=[2*p.m[0]-(p.c[0]+p.b[0])/2,2*p.m[1]-(p.c[1]+p.b[1])/2];return`<path d="M44 293H276" stroke="var(--trait)" stroke-width="3"/>${mur?`<path d="M${mur+(mur>150?6:-6)} 30V292" stroke="var(--trait)" stroke-width="6"/>`:""}${bras(p.bl,f)}${jambe(p.jl,f)}${membre(`M${pt(p.c)}Q${pt(q)} ${pt(p.b)}`,c,27)}<circle cx="${p.t[0]}" cy="${p.t[1]}" r="18" fill="${c}"/>${jambe(p.jp,c)}${bras(p.bp,"#a8e4fb")}`}
const temps=n=>n>=60?Math.floor(n/60)+":"+String(Math.ceil(n%60)%60).padStart(2,"0"):String(Math.ceil(n));
const fin=()=>{marche=false;$("#nom").textContent="Terminé";$("#cote").textContent="";$("#s").textContent="";$("#x").textContent=mode==="e"?"Buvez un verre d'eau. Refaites la séance après chaque nuit debout.":"Restez une minute sans bouger, puis reprenez doucement.";$("#go").textContent="Recommencer";[0,160,320].forEach((d,k)=>setTimeout(()=>Kit.son(440+k*140,220),d))};
function etape(n){i=n;if(i>=E.length)return fin();t=E[i][0].d;prep=i&&E[i][1]==="Côté gauche"?3:marche?5:0}
function ecran(){if(mode==="e"){if(i<E.length){const[p,c]=E[i];$("#nom").textContent=p.n;$("#cote").textContent=prep>0?"Placez-vous":c;$("#x").textContent=p.x;$("#s").textContent=prep>0?Math.ceil(prep):temps(t)}$("#pts").replaceChildren(...E.map((_,k)=>{const b=document.createElement("i");b.style.setProperty("--f",k<i?"100%":k===i?(1-t/E[k][0].d)*100+"%":"0%");return b}))}
 else{const f=SOUF(),r=R[sf][2],nb=r.reduce((a,b)=>a+b,0);if(tot>=300&&f.p<.05)return fin();$("#nom").textContent=marche||tot?["Inspirez","Gardez","Soufflez","Gardez"][f.k]:R[sf][0];$("#cote").textContent=marche||tot?R[sf][0]:"";$("#s").textContent=marche||tot?Math.max(1,Math.ceil(f.reste)):"5:00";$("#x").textContent=R[sf][1];$("#pts").innerHTML=`<i style="--f:${Math.min(100,tot/3)}%"></i>`}}
const SOUF=()=>{const r=R[sf][2],n=r.reduce((a,b)=>a+b,0);let x=tot%n,k=0;const p=x/n;while(x>=r[k]){x-=r[k];k++}return{k,reste:r[k]-x,p,g:k===0?x/r[0]:k===1?1:k===2?1-x/r[2]:0}};
function dessin(d){if(mode==="e"){const p=(E[i]||E.at(-1))[0];let but=i<E.length?p.p:D;if(p.q&&i<E.length&&!CALME)but=mix(p.p,p.q,.5-.5*Math.cos(performance.now()/1000*.9));pose=mix(pose,but,CALME?1:Math.min(1,d*3.2));const g=E[i]?.[1]==="Côté gauche";V.innerHTML=g?`<g transform="translate(320 0) scale(-1 1)">${corps(pose,p.mur)}</g>`:corps(pose,i<E.length?p.mur:0)}
 else{const f=SOUF(),e=f.g*f.g*(3-2*f.g),r=34+70*(CALME?.5:e),fin=1-f.reste/(R[sf][2][f.k]||1);V.innerHTML=`<circle cx="160" cy="160" r="112" fill="none" stroke="var(--trait)" stroke-width="4"/><circle cx="160" cy="160" r="112" fill="none" stroke="var(--accent)" stroke-width="4" stroke-linecap="round" stroke-dasharray="${704*fin} 704" transform="rotate(-90 160 160)"/>${[1,.72,.46].map((k,n)=>`<circle cx="160" cy="160" r="${r*k}" fill="var(--accent)" opacity="${.16+n*.2}"/>`).join("")}`}}
let bip="";function tour(now){requestAnimationFrame(tour);const d=Math.min(1,(now-avant)/1000);if(now-avant<30)return;avant=now;if(marche){if(mode==="e"){if(prep>0)prep-=d;else{const a=Math.ceil(t);t-=d;const b=Math.ceil(t);if(b<a&&b<=3&&b>0)Kit.son(520,70);if(t<=0){Kit.son(780,240);etape(i+1)}}}else{tot+=d;const k=SOUF().k+":"+Math.floor(tot/R[sf][2].reduce((a,b)=>a+b,0));if(k!==bip){bip=k;Kit.son([392,330,262,330][SOUF().k],160,"sine",.05)}}ecran()}if(!document.hidden)dessin(Math.min(d,.06))}
function choisir(m){mode=m;marche=false;tot=0;etape(0);prep=0;$("#go").textContent="Commencer";$("#pas").hidden=m!=="e";$("#ch").replaceChildren(...(m==="e"?[]:R.map((r,n)=>{const b=Kit.el(`<button class="${n===sf?"actif":"nu"}">${r[0]}</button>`);b.onclick=()=>{sf=n;choisir("r")};return b})));$("#note").textContent=m==="e"?"Tirer, oui ; avoir mal, non. Douleur vive, mollet chaud et gonflé d'un seul côté, ou jambe qui s'endort : arrêtez et consultez. Durée : environ sept minutes.":"Tête qui tourne : revenez à votre respiration normale. Jamais au volant ni dans l'eau. Durée : cinq minutes.";ecran()}
$("#go").onclick=()=>{if($("#go").textContent==="Recommencer")choisir(mode);marche=!marche;if(marche&&mode==="e"&&t===E[i][0].d)prep=5;Kit.son(620,60);$("#go").textContent=marche?"Pause":"Reprendre";ecran()};$("#pas").onclick=()=>{etape(i+1);if(i<E.length)ecran()};
Kit.onglets("#o",["Étirements","Respiration"],x=>choisir(x[0]==="É"?"e":"r"));[...$("#o").children].forEach((b,n)=>b.classList.toggle("actif",(n?"r":"e")==="__K__"));choisir("__K__");requestAnimationFrame(tour);
if("wakeLock"in navigator)$("#go").addEventListener("click",()=>navigator.wakeLock.request("screen").catch(()=>{}));
</script></body></html>"""


def session_show(kind="etirements"):
    """Ouvre la séance guidée."""
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p, j = studio.APPS / NOM, lambda x: json.dumps(x, ensure_ascii=False)
    p.write_text(studio.avec_kit(PAGE.replace("__P__", j(POSES)).replace("__D__", j(DEBOUT)).replace("__R__", j(SOUFFLES)).replace("__K__", "r" if str(kind).startswith("resp") else "e")), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[guide] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def direct(q):
    import brain
    r = bool(re.search(r"respir|souffl|coherence", q))
    brain._cartes("session_show", session_show("respiration" if r else "etirements"))
    if r:
        return "La respiration guidée est ouverte, monsieur. Cinq minutes : suivez le cercle.\n- Pour dormir : 4 secondes d'inspiration, 6 de souffle.\n- Cohérence : 5 et 5.\n- Carrée : quatre temps de 4 secondes, avant un combat ou un entretien.\nJamais au volant. Tête qui tourne : respirez normalement."
    return ("La séance guidée est ouverte, monsieur : environ sept minutes, la silhouette montre chaque pose.\n1. Mollets au mur, 30 secondes par côté.\n2. Avant de la cuisse, 30 secondes par côté.\n3. Arrière de la cuisse, 30 secondes par côté.\n"
            "4. Dos rond, dos plat, 40 secondes.\n5. Poitrine et épaule, 30 secondes par côté.\n6. Jambes au mur, 2 minutes.\nSans douleur et sans à-coups. Mollet chaud, gonflé et douloureux d'un seul côté : médecin le jour même.")


SPECS = [("session_show", "Ouvre une séance guidée à l'écran, avec minuteur : étirements après une nuit ou une journée debout, ou respiration pour dormir et se calmer.",
          {"type": "object", "properties": {"kind": {"type": "string", "enum": ["etirements", "respiration"]}}, "required": ["kind"]})]
FUNCS = {"session_show": session_show}
DANGEROUS = set()
