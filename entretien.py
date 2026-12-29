"""Carnet d'entretien : une page unique dans Applis, échéances en kilomètres et en mois, historique et coût. L'IA rendait un Word figé, sans rien à cocher (29/12).
Intervalles indicatifs, modifiables dans la page : le carnet du constructeur fait foi."""
import datetime, hashlib, json, pathlib, re

NOM = "Mon-entretien.html"
AUTO = [["Vidange et filtre à huile", 15000, 12], ["Filtre à air", 30000, 24], ["Liquide de frein", 0, 24], ["Liquide de refroidissement", 45000, 36], ["Contrôle technique", 0, 24]]
PLAN = [["Moto 450SR", [["Vidange et filtre à huile", 5000, 12], ["Chaîne : nettoyage et graissage", 500, 0], ["Filtre à air : contrôle", 10000, 12], ["Liquide de frein", 0, 24], ["Liquide de refroidissement", 35000, 24], ["Jeu aux soupapes : contrôle", 40000, 0], ["Contrôle technique", 0, 36]]],
        ["Coupé 2.7 V6", AUTO[:4] + [["Courroie de distribution", 60000, 72]] + AUTO[4:]],
        ["Polo 1.4", AUTO[:4] + AUTO[4:]]]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mon entretien</title><style>
body{padding:24px 20px 60px}main{max-width:860px}h1{font-size:clamp(24px,4vw,30px);margin-bottom:14px}.gros{font:600 clamp(28px,6vw,42px)/1.12 var(--titre);letter-spacing:-.02em}.dit{color:var(--doux);margin:6px 0 18px}
.km{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:center;margin-bottom:8px}.km input{width:150px;text-align:right;font-variant-numeric:tabular-nums;font-size:19px}.km span{color:var(--doux);font-size:15px}
.o{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:4px 16px;align-items:center;padding:13px 0;border-top:1px solid var(--trait)}.o b{font-weight:600}.o small{display:block;color:var(--doux);font-size:14px}.o .q{text-align:right;font-size:15px;color:var(--doux);font-variant-numeric:tabular-nums}.o.du .q{color:var(--rouge);font-weight:600}.o.tot .q{color:var(--second);font-weight:600}.o button{min-height:40px;padding:0 16px}
.o .j{grid-column:1/4;height:4px;border-radius:4px;background:var(--trait);overflow:hidden}.o .j i{display:block;height:100%;background:var(--accent)}.o.tot .j i{background:var(--second)}.o.du .j i{background:var(--rouge)}h2{font-size:19px;margin:30px 0 4px}.h{display:flex;flex-wrap:wrap;gap:2px 14px;padding:10px 0;border-top:1px solid var(--trait);font-size:15px}.h time{color:var(--doux);min-width:112px}.h span{margin-left:auto;color:var(--doux)}.h button{min-height:30px;padding:0 8px;font-size:14px}
.b{display:flex;flex-wrap:wrap;gap:8px;margin-top:18px}.note{color:var(--doux);font-size:14px;margin-top:22px}@media(max-width:520px){.o{grid-template-columns:minmax(0,1fr) auto}.o .q{grid-column:1/3;text-align:left;order:3}.o .j{order:4;grid-column:1/3}}
</style></head><body data-theme="nuit"><main><h1>Mon entretien</h1><div id="v"></div><div id="t"></div><div class="km"><label for="k">Compteur</label><input id="k" inputmode="numeric" placeholder="km"><span id="kd"></span></div><div id="l"></div><div class="b"><button class="nu" id="ao">Ajouter une opération</button><button class="nu" id="av">Ajouter un véhicule</button><button class="nu" id="x">Exporter pour Excel</button></div><div id="h"></div><p class="note">Intervalles indicatifs. Le carnet du constructeur fait foi : touchez une opération pour corriger l'intervalle.</p></main><script>
const P=__P__,neuf=(n,o)=>({n,km:0,kd:"",o:o.map(([n,k,m])=>({n,k,m,dk:null,dd:""})),h:[]}),d=Kit.memo("entretien",P.map(x=>neuf(...x))),$=Kit.$,el=Kit.el,e=Kit.esc,N=Kit.nombre,J=864e5;let c=0;const V=()=>d.v[c];
const fin=(s,m)=>{const x=new Date(s+"T12:00");x.setMonth(x.getMonth()+m);return x.toISOString().slice(0,10)},jours=s=>Math.round((new Date(s+"T12:00")-new Date(Kit.auj()+"T12:00"))/J),duree=n=>n<45?n+" jour"+(n>1?"s":""):Math.round(n/30.4)+" mois";
function etat(o,v){if(!o.dd&&o.dk==null)return{r:2,t:"jamais noté",p:0};let L=[];if(o.k&&o.dk!=null&&v.km){const n=o.dk+o.k-v.km;L.push({r:n/o.k,t:n<=0?"dépassé de "+N(-n)+" km":"dans "+N(n)+" km",p:1-n/o.k})}if(o.m&&o.dd){const n=jours(fin(o.dd,o.m));L.push({r:n/(o.m*30.4),t:n<=0?"dépassé de "+duree(-n):"dans "+duree(n),p:1-n/(o.m*30.4)})}
 return L.sort((a,b)=>a.r-b.r)[0]||{r:1.9,t:"fait le "+Kit.date(o.dd),p:0}}
const sauve=()=>{d.garder();dessine()},pas=o=>[o.k?"tous les "+N(o.k)+" km":"",o.m?(o.m%12?o.m+" mois":o.m/12+" an"+(o.m>12?"s":"")):""].filter(Boolean).join(" ou ").replace(/^(?=\\d)/,"tous les ").replace("tous les 1 an","tous les ans");
const fait=o=>Kit.fiche(o.n,[{nom:"d",label:"Fait le",type:"date",demi:1},{nom:"k",label:"Kilométrage",type:"number",demi:1},{nom:"p",label:"Coût en euros",type:"number",demi:1},{nom:"r",label:"Garage, pièces",demi:1}],{k:V().km||null},x=>{const v=V(),a=structuredClone(v);o.dd=x.d;o.dk=x.k;if(x.k>v.km){v.km=x.k;v.kd=x.d}v.h.push({d:x.d,k:x.k,n:o.n,p:x.p,r:x.r});const i=c;sauve();Kit.mot("Noté : "+o.n,"Annuler",()=>{d.v[i]=a;sauve()})},"Noter");
const regle=o=>Kit.fiche(o?o.n:"Nouvelle opération",[{nom:"n",label:"Opération",requis:1},{nom:"k",label:"Tous les (km)",type:"number",demi:1},{nom:"m",label:"Ou tous les (mois)",type:"number",demi:1}],o||{},x=>{if(o)Object.assign(o,x);else V().o.push({...x,dk:null,dd:""});sauve()});
function dessine(){const v=V(),L=v.o.map(o=>({o,s:etat(o,v)})).sort((a,b)=>a.s.r-b.s.r),du=L.filter(x=>x.s.r<=0),pro=L.find(x=>x.s.r>0&&x.s.r<1.5),su=L.filter(x=>x.s.r<1.95).length;
 const t=du.length===1?du[0].o.n+" : à faire":du.length?du.length+" opérations à faire":pro?pro.o.n+" "+pro.s.t:su?"Rien à prévoir":"Notez la dernière vidange";const C=v.h.filter(x=>x.d>=fin(Kit.auj(),-12)).reduce((a,x)=>a+(x.p||0),0);
 $("#t").innerHTML=`<div class="gros">${e(t)}</div><p class="dit">${su?`${C?Kit.euro(C)+" dépensés en douze mois. ":""}${L.length-su?L.length-su+" sans date connue.":"Tout est suivi."}`:"Entrez le compteur, puis touchez « Fait » pour chaque opération déjà réalisée."}</p>`;
 if(document.activeElement!==$("#k"))$("#k").value=v.km?N(v.km):"";$("#kd").textContent=v.kd?"relevé le "+Kit.date(v.kd):"";
 $("#l").replaceChildren(...L.map(({o,s})=>{const r=el(`<div class="o ${s.r<=0?"du":s.r<.15?"tot":""}"><div tabindex="0" role="button" style="cursor:pointer"><b>${e(o.n)}</b><small>${e(pas(o)||"intervalle à fixer")}</small></div><div class="q">${e(s.t)}</div><button>Fait</button>${s.r<1.5?`<div class="j"><i style="width:${Math.max(2,Math.min(100,s.p*100))}%"></i></div>`:""}</div>`);r.querySelector("button").onclick=()=>fait(o);const z=r.firstElementChild;z.onclick=()=>regle(o);z.onkeydown=q=>{if(q.key==="Enter")regle(o)};return r}));
 const H=[...v.h].sort((a,b)=>a.d<b.d?1:-1);$("#h").replaceChildren(...(H.length?[el("<h2>Historique</h2>"),...H.map(x=>{const r=el(`<div class="h"><time>${e(Kit.date(x.d,{day:"numeric",month:"short",year:"numeric"}))}</time><b>${e(x.n)}</b>${x.r?`<i>${e(x.r)}</i>`:""}<span>${e([x.k?N(x.k)+" km":"",x.p?Kit.euro(x.p):""].filter(Boolean).join(", "))}</span><button class="nu">Retirer</button></div>`);r.querySelector("button").onclick=()=>{const a=v.h;v.h=a.filter(y=>y!==x);sauve();Kit.mot("Retiré","Annuler",()=>{v.h=a;sauve()})};return r})]:[]))}
const noms=()=>{Kit.onglets("#v",d.v.map(x=>x.n),n=>{c=Math.max(0,d.v.findIndex(x=>x.n===n));dessine()})};
$("#k").onchange=q=>{const n=+q.target.value.replace(/\\D/g,"");V().km=n;V().kd=n?Kit.auj():"";q.target.blur();sauve()};$("#ao").onclick=()=>regle();
$("#av").onclick=()=>Kit.fiche("Nouveau véhicule",[{nom:"n",label:"Nom",requis:1}],{},x=>{if(d.v.some(y=>y.n===x.n))return Kit.mot("Ce nom existe déjà");d.v.push(neuf(x.n,__A__));d.garder();noms();[...$("#v").children].at(-1).click()});
$("#x").onclick=()=>Kit.csv("entretien.csv",[["Véhicule","Date","Kilométrage","Opération","Coût","Détail"],...d.v.flatMap(v=>v.h.map(x=>[v.n,x.d,x.k,x.n,x.p,x.r]))]);noms();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        v = json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("entretien") or "null")
    except (OSError, ValueError, AttributeError):
        v = None
    return v or [{"n": n, "km": 0, "kd": "", "o": [{"n": a, "k": k, "m": m, "dk": None, "dd": ""} for a, k, m in o], "h": []} for n, o in PLAN]


def maintenance_page():
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__P__", json.dumps(PLAN, ensure_ascii=False)).replace("__A__", json.dumps(AUTO, ensure_ascii=False))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[entretien] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def _vehicule(v, nom):
    from toolbox import plain
    q = plain(nom or "")
    q += " 450sr" if "moto" in q else " coupe" if "hyundai" in q else ""
    return next((x for x in v if any(m in re.findall(r"[a-z0-9]{4,}", q) for m in re.findall(r"[a-z0-9]{4,}", plain(x["n"])))), None)


def _reste(o, km):
    """(part restante, texte) ; None si rien n'est noté."""
    L = []
    if o.get("k") and o.get("dk") is not None and km:
        n = o["dk"] + o["k"] - km
        L.append((n / o["k"], f"dans {n} km" if n > 0 else f"dépassé de {-n} km"))
    if o.get("m") and o.get("dd"):
        a = datetime.date.fromisoformat(o["dd"])
        n = o["m"] * 30.4 - (datetime.date.today() - a).days
        L.append((n / (o["m"] * 30.4), (f"dans {max(1, round(n / 30.4))} mois" if n > 0 else f"dépassé de {max(1, round(-n / 30.4))} mois")))
    return min(L) if L else None


def maintenance_log(vehicle: str, operation: str = "", km: int = 0, date: str = "", cost: float = 0):
    """Note un kilométrage ou une opération faite, dits par l'utilisateur."""
    import creator
    from toolbox import plain
    v, dit = lire(), re.sub(r"(?<=\d)[\s.\u202f\xa0](?=\d{3}\b)", "", plain(getattr(creator.CONNU, "t", "") or ""))
    x = _vehicule(v, vehicle)
    if not x:
        return "Quel véhicule ? " + ", ".join(y["n"] for y in v) + "."
    try:
        km = int(re.sub(r"\D", "", str(km)) or 0) if not isinstance(km, (int, float)) else int(km)
    except ValueError:
        km = 0
    if km and dit and str(km) not in re.findall(r"\d+", dit):
        return "Refusé : l'utilisateur n'a pas donné ce kilométrage. Demande-le ou laisse 0."
    if not km and not operation:
        return "Donnez le kilométrage ou l'opération faite."
    auj = str(datetime.date.today())
    try:
        j = str(datetime.date.fromisoformat(str(date)[:10]))
    except ValueError:
        j = auj
    if j > auj:
        return "Cette date est dans le futur : pour prévoir, demandez un rappel."
    if km and km > x["km"]:
        x["km"], x["kd"] = km, j
    r = f"{x['n']} : compteur à {x['km']} km." if x["km"] else f"{x['n']}."
    if operation:
        mots = [w[:5] for w in re.findall(r"[a-z]{4,}", plain(operation)) if w not in ("filtre", "liquide", "faite", "fait", "changement", "controle")] or [w[:5] for w in re.findall(r"[a-z]{4,}", plain(operation))]
        o = next((o for o in x["o"] if any(w in plain(o["n"]) for w in mots)), None)
        if not o:
            o = {"n": operation.strip()[:60].capitalize(), "k": 0, "m": 0, "dk": None, "dd": ""}
            x["o"].append(o)
        prix = float(cost or 0) if not dit or re.sub(r"\.0$", "", str(cost)) in dit.replace(",", ".") else 0
        o["dd"], o["dk"] = j, km or None
        x["h"].append({"d": j, "k": km or None, "n": o["n"], "p": prix or None, "r": ""})
        suite = " ou ".join(y for y in (f"à {km + o['k']} km" if km and o["k"] else "", f"dans {o['m']} mois" if o["m"] else "") if y)
        jj = datetime.date.fromisoformat(j)
        r = f"Noté : {o['n'].lower()}, {x['n']}, le {jj.day}/{jj.month:02d}{f' à {km} km' if km else ''}{f', {prix:g} €' if prix else ''}." + (f" Prochaine : {suite}." if suite else "") + ("" if km or not o["k"] else " Kilométrage à compléter.")
    f = _fichier()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"entretien": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
    maintenance_page()
    return r


def bilan(q=""):
    v = lire()
    x = _vehicule(v, q)
    L = []
    for y in [x] if x else v:
        s = sorted((r[0], r[1], o["n"]) for o in y["o"] if (r := _reste(o, y["km"])))
        if s:
            L.append(f"{y['n']} : " + " ; ".join(f"{n.lower()} {t}" for _, t, n in s[:3]) + ".")
    return "\n".join(L) or "Rien n'est encore noté. Dites par exemple « j'ai fait la vidange de la moto à 5000 km », ou « ouvre mon carnet d'entretien »."


def direct(m):
    import brain
    brain._cartes("maintenance_page", maintenance_page())
    b = bilan()
    return "Votre carnet d'entretien est ouvert, monsieur.\n" + (b if not b.startswith("Rien") else "Entrez le compteur, puis « Fait » pour chaque opération déjà réalisée. Les échéances se calculent.")


S = {"type": "string"}
SPECS = [("maintenance_page", "Ouvre le carnet d'entretien des véhicules de l'utilisateur (moto, voitures) : échéances, historique, coûts.", {"type": "object", "properties": {}, "required": []}),
         ("maintenance_log", "Note un entretien que l'utilisateur dit avoir fait sur un véhicule, ou son kilométrage : « j'ai fait la vidange de la moto », « la Polo a 180000 km ». Uniquement ce qu'il dit.",
          {"type": "object", "properties": {"vehicle": S, "operation": {"type": "string", "description": "vide si seul le kilométrage est donné"}, "km": {"type": "integer"}, "date": {"type": "string", "description": "AAAA-MM-JJ"}, "cost": {"type": "number"}}, "required": ["vehicle"]})]
FUNCS = {"maintenance_page": maintenance_page, "maintenance_log": maintenance_log}
DANGEROUS = set()
