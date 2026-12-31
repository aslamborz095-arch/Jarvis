"""Exercices de force montrés par la silhouette de guide.py : le geste en boucle, les points à surveiller, un compteur de séries. Sans IA (31/12)."""
import json, re

NOM = "Exercices.html"
A = lambda t, c, m, b, bras, jp, jl=None: {"t": t, "c": c, "m": m, "b": b, "bp": bras, "bl": [[x - 4, y - 2] for x, y in bras], "jp": jp, "jl": jl or [[x - 5, y - 1] for x, y in jp]}
EX = {
    "pompes": {"n": "Pompes", "s": [4, 10, 60], "p": A([234, 180], [206, 196], [170, 211], [134, 226], [[210, 240], [212, 284]], [[98, 252], [64, 276], [72, 288]]), "q": A([238, 248], [208, 255], [171, 259], [134, 262], [[176, 246], [212, 284]], [[98, 270], [64, 279], [72, 289]]),
               "ok": ["Mains un peu plus larges que les épaules, sous la poitrine.", "Corps droit de la tête aux talons, fesses et ventre serrés.", "Coudes à 45 degrés du corps, jamais en croix.", "Descendez en deux secondes, poitrine près du sol."],
               "non": ["Bassin qui tombe : arrêtez la série.", "Tête qui plonge vers le sol."], "plus": "Trop dur : mains sur une table, puis une chaise. Trop facile : pieds surélevés, ou trois secondes en bas."},
    "tractions": {"n": "Tractions", "s": [5, 4, 120], "barre": 42, "p": A([160, 92], [150, 122], [150, 162], [150, 202], [[150, 84], [150, 44]], [[157, 248], [126, 280], [115, 270]]), "q": A([160, 32], [147, 66], [146, 106], [146, 146], [[172, 92], [150, 44]], [[153, 192], [122, 224], [111, 214]]),
                  "ok": ["Paumes vers l'avant, mains à largeur d'épaules.", "D'abord les épaules descendent, ensuite les coudes tirent.", "Menton au-dessus de la barre, sans tendre le cou.", "Descendez en trois secondes, bras presque tendus."],
                  "non": ["Se balancer pour finir.", "Remonter les épaules vers les oreilles."], "plus": "Pas encore une seule ? Montez sur une chaise et descendez en cinq secondes, cinq fois."},
    "squats": {"n": "Squats", "s": [4, 12, 60], "p": A([150, 56], [150, 88], [150, 130], [150, 172], [[190, 98], [230, 94]], [[153, 228], [150, 284], [174, 284]]), "q": A([184, 122], [166, 150], [144, 188], [122, 226], [[206, 156], [244, 150]], [[180, 232], [150, 284], [174, 284]]),
               "ok": ["Pieds à largeur d'épaules, pointes un peu ouvertes.", "Les fesses partent en arrière, comme pour s'asseoir.", "Genoux dans l'axe des pieds.", "Talons au sol, dos long."],
               "non": ["Genoux qui rentrent.", "Talons qui se lèvent : descendez moins."], "plus": "Trop dur : touchez une chaise et remontez. Trop facile : sac à dos chargé contre la poitrine."},
    "gainage": {"n": "Gainage", "s": [4, 0, 45], "tenir": 30, "p": A([234, 220], [206, 232], [169, 238], [132, 244], [[206, 284], [244, 286]], [[98, 260], [64, 277], [72, 289]]), "q": A([234, 218], [206, 230], [169, 235], [132, 241], [[206, 284], [244, 286]], [[98, 258], [64, 277], [72, 289]]),
                "ok": ["Coudes sous les épaules.", "Fesses serrées, bas du dos légèrement arrondi.", "Respirez, ne bloquez pas.", "Regard au sol, nuque longue."],
                "non": ["Bassin qui tombe ou qui monte en tente.", "Continuer quand le dos tire."], "plus": "Trop dur : genoux au sol. Trop facile : une jambe levée, puis l'autre."},
    "fentes": {"n": "Fentes", "s": [3, 10, 60], "p": A([150, 56], [150, 88], [150, 130], [150, 172], [[152, 130], [154, 170]], [[153, 228], [150, 284], [174, 284]]), "q": A([150, 100], [148, 132], [147, 174], [146, 216], [[151, 174], [153, 214]], [[194, 232], [190, 284], [214, 284]], [[140, 274], [98, 270], [104, 287]]),
               "ok": ["Grand pas devant, buste droit.", "Le genou arrière frôle le sol.", "Poussez dans le talon de devant pour revenir.", "Une jambe, puis l'autre."],
               "non": ["Genou de devant qui rentre.", "Pas trop court, qui force sur le genou."], "plus": "Équilibre difficile : une main au mur. Trop facile : une charge dans chaque main."},
    "pont": {"n": "Pont fessier", "s": [4, 12, 45], "p": A([70, 270], [100, 276], [138, 279], [174, 277], [[132, 287], [164, 288]], [[214, 230], [220, 284], [242, 284]]), "q": A([70, 270], [100, 274], [138, 258], [174, 236], [[132, 287], [164, 288]], [[214, 224], [220, 284], [242, 284]]),
             "ok": ["Sur le dos, talons près des fesses.", "Poussez dans les talons, serrez les fesses en haut une seconde.", "Épaules, bassin et genoux alignés.", "Redescendez sans poser tout de suite."],
             "non": ["Cambrer le bas du dos.", "Pousser sur la nuque."], "plus": "Trop facile : une seule jambe. Bon exercice pour le dos après une nuit debout."},
}
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Exercices</title><style>
body{padding:18px 20px 40px}main{max-width:960px;margin:0 auto;width:100%}#o{margin-bottom:14px}.g{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:10px 40px;align-items:start}svg{width:100%;max-height:52vh;display:block}
h1{font-size:clamp(28px,5vw,40px);line-height:1.1;margin-bottom:12px}h2{font-size:16px;font-weight:600;margin:16px 0 4px}ul{list-style:none;padding:0;margin:0}li{padding:5px 0 5px 24px;position:relative;line-height:1.45}li::before{content:"";position:absolute;left:3px;top:14px;width:8px;height:4px;border:solid #6fe3a8;border-width:0 0 2px 2px;rotate:-45deg}.n li::before{border:0;top:15px;width:11px;height:2px;background:#ff8a80;rotate:0deg}
#s{font:600 clamp(52px,10vw,84px)/1 var(--titre);font-variant-numeric:tabular-nums;text-align:center;margin-top:6px}#e{text-align:center;color:var(--doux);min-height:1.5em;margin-bottom:12px}.b{display:flex;justify-content:center;gap:10px;flex-wrap:wrap}.p{color:var(--doux);margin-top:14px;line-height:1.5}
@media(max-width:680px){.g{grid-template-columns:minmax(0,1fr)}svg{max-height:34vh}}
</style></head><body data-theme="nuit"><main><div id="o"></div><div class="g"><div><svg viewBox="40 14 240 290" role="img" aria-label="Le mouvement" id="v"></svg><div id="s"></div><p id="e"></p><div class="b"><button class="fort" id="go">Commencer</button><button id="re">Série suivante</button></div></div><div><h1 id="n"></h1><div id="t"></div></div></div></main><script>
const X=__X__,$=Kit.$,CALME=matchMedia("(prefers-reduced-motion:reduce)").matches,V=$("#v");let k="__K__",serie=1,fait=0,repos=0,marche=false,t=0,avant=0,dit="";
const mix=(a,b,k)=>typeof a==="number"?a+(b-a)*k:Array.isArray(a)?a.map((x,n)=>mix(x,b[n],k)):Object.fromEntries(Object.keys(a).map(n=>[n,mix(a[n],b[n],k)]));
__CORPS__
const ease=x=>x*x*(3-2*x),T=3.2,phase=s=>{const x=s%T;return x<1.7?ease(x/1.7):x<1.9?1:x<2.9?1-ease((x-1.9)/1):0};
function choisir(n){k=n;serie=1;fait=0;repos=0;marche=false;t=0;const x=X[k];$("#n").textContent=x.n;V.setAttribute("viewBox",["pompes","gainage","pont"].includes(k)?"40 140 240 164":"40 8 240 296");$("#t").innerHTML=`<ul>${x.ok.map(l=>`<li>${l}</li>`).join("")}</ul><h2>À éviter</h2><ul class="n">${x.non.map(l=>`<li>${l}</li>`).join("")}</ul><p class="p">${x.plus}</p><p class="p">Douleur vive ou articulation qui coince : on arrête.</p>`;$("#go").textContent="Commencer";ecran()}
function ecran(){const x=X[k],[S,R,P]=x.s;$("#s").textContent=repos>0?Math.ceil(repos):x.tenir?Math.max(0,Math.ceil(x.tenir-fait)):marche||fait?fait:R;$("#e").textContent=serie>S?"Terminé. Buvez un peu d'eau.":repos>0?"Repos, puis série "+serie+" sur "+S:"Série "+serie+" sur "+S+(x.tenir?", tenez "+x.tenir+" secondes":", "+R+" répétitions")}
function suivante(){const[S,,P]=X[k].s;fait=0;t=0;serie++;if(serie>S){marche=false;$("#go").textContent="Recommencer";[0,160,320].forEach((d,i)=>setTimeout(()=>Kit.son(520+i*130,140),d))}else repos=P;ecran()}
function tour(now){requestAnimationFrame(tour);const d=Math.min(.1,(now-avant)/1000);if(now-avant<30)return;avant=now;const x=X[k];
 if(marche){if(repos>0){const a=Math.ceil(repos);repos-=d;if(Math.ceil(repos)<a&&a<=4&&a>1)Kit.son(520,70);if(repos<=0){Kit.son(780,240);t=0}ecran()}else if(x.tenir){fait+=d;if(fait>=x.tenir)suivante();else ecran()}else{const a=Math.floor(t/T);t+=d;if(Math.floor(t/T)>a){fait++;Kit.son(620,50);if(fait>=x.s[1])suivante();else ecran()}}}else if(!CALME)t+=d;
 const f=CALME&&!marche?0:marche&&repos>0?0:x.tenir?.5-.5*Math.cos(now/900):phase(t);V.innerHTML=(x.barre?`<path d="M96 ${x.barre}H206" stroke="var(--doux)" stroke-width="7" stroke-linecap="round"/>`:"")+corps(mix(x.p,x.q,f),0)}
$("#go").onclick=()=>{if(serie>X[k].s[0])choisir(k);marche=!marche;if(marche&&!fait)t=0;Kit.son(620,60);$("#go").textContent=marche?"Pause":"Reprendre";ecran()};$("#re").onclick=()=>{if(serie<=X[k].s[0]){repos=0;suivante()}};
const NO=Object.values(X).map(x=>x.n);Kit.onglets("#o",NO,n=>choisir(Object.keys(X).find(q=>X[q].n===n)));[...$("#o").children].forEach((b,i)=>b.classList.toggle("actif",Object.keys(X)[i]==="__K__"));choisir("__K__");requestAnimationFrame(tour);
if("wakeLock"in navigator)$("#go").addEventListener("click",()=>navigator.wakeLock.request("screen").catch(()=>{}));
</script></body></html>"""


def page(k):
    import guide
    i = guide.PAGE.index("const pt=")
    j = guide.PAGE.index("const temps=")
    return PAGE.replace("__CORPS__", guide.PAGE[i:j]).replace("__X__", json.dumps(EX, ensure_ascii=False)).replace("__K__", k)


def exercise_show(name="pompes"):
    import studio, threading
    from toolbox import plain
    q = plain(str(name))
    k = next((x for x in EX if x.rstrip("s") in q), "gainage" if "planche" in q else "pont" if "fessier" in q else "")
    if not k:
        return "Je sais montrer : " + ", ".join(v["n"].lower() for v in EX.values()) + "."
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(page(k)), encoding="utf-8")
    threading.Thread(target=lambda: studio.vignette(p, studio.APERCUS / f"{p.stem}.png"), daemon=True).start()
    x = EX[k]
    s, r, t = x["s"]
    return (f"Page créée : {p}\n{x['n']}, le geste est à l'écran :\n" + "\n".join(f"{i}. {l}" for i, l in enumerate(x["ok"], 1)) + "\nÀ éviter :\n" + "\n".join("- " + l for l in x["non"])
            + f"\n{x['plus']}\nPour commencer : {s} séries " + (f"de {x['tenir']} secondes" if x.get("tenir") else f"de {r}") + f", {t} secondes de repos.")


def dit(m):
    r = exercise_show(m.group("ex"))
    if r.startswith("Page créée : "):
        import brain
        brain._cartes("exercise_show", r)
        return r.split("\n", 1)[1]
    return r


SPECS = [("exercise_show", "Montre un exercice de force animé avec compteur de séries : " + ", ".join(EX) + ".", {"type": "object", "properties": {"name": {"type": "string", "enum": list(EX)}}, "required": ["name"]})]
FUNCS = {"exercise_show": exercise_show}
DANGEROUS = set()
