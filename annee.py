"""Objectifs de l'année : une page unique dans Applis ; un résultat, une échéance, des étapes à cocher, la prochaine action en tête."""
import datetime, hashlib, json, pathlib, re

NOM = "Mes-objectifs.html"
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mes objectifs</title><style>
body{padding:24px 20px 60px}main{max-width:820px}.haut{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;margin-bottom:12px}h1{font-size:clamp(24px,4vw,30px)}.gros{font:600 clamp(28px,6vw,42px)/1.14 var(--titre);letter-spacing:-.02em;text-wrap:balance}.dit{color:var(--doux);margin:6px 0 26px}
.o{padding:20px 0 14px;border-top:1px solid var(--trait)}.o h2{font-size:21px;line-height:1.25}.o .i{display:flex;flex-wrap:wrap;justify-content:space-between;gap:2px 16px;color:var(--doux);font-size:15px;margin:3px 0 10px}.o .i .tard{color:var(--second);font-weight:600}.o .jauge{height:6px;margin-bottom:8px}.o .r{color:var(--doux);font-size:15px;margin-bottom:8px}
.e{display:grid;grid-template-columns:30px minmax(0,1fr) 40px;gap:10px;align-items:center;min-height:46px}.e input{width:22px;height:22px;min-height:22px;padding:0;accent-color:var(--accent)}.e label{padding:10px 0;font-size:16px;font-weight:400;color:var(--encre);cursor:pointer}.e.suiv label{font-weight:600}.e.ok label{opacity:.45;text-decoration:line-through}.e button{min-height:36px;padding:0;border:0;background:none;color:var(--doux);font-size:19px}.a{display:flex;flex-wrap:wrap;gap:8px;margin-top:6px}.a button{min-height:38px;padding:0 12px;font-size:15px}.fini h2{opacity:.55}
@media print{button{display:none!important}}
</style></head><body data-theme="nuit"><main><div class="haut"><h1>Mes objectifs</h1><button class="fort" id="plus">Ajouter</button></div><div id="t"></div><div id="l"></div></main><script>
const d=Kit.memo("objectifs",[]),$=Kit.$,el=Kit.el,e=Kit.esc,A=Kit.auj,J=864e5,CH=[{nom:"t",label:"Résultat voulu, avec un chiffre",requis:1,placeholder:"Envoyer 20 candidatures"},{nom:"f",label:"Pour le",type:"date"},{nom:"r",label:"Pourquoi c'est important",type:"long"}];
const ec=s=>Math.round((new Date(s+"T12:00")-new Date(A()+"T12:00"))/J),fait=o=>o.e.filter(x=>x.c).length,fini=o=>o.e.length&&fait(o)===o.e.length,sauve=()=>{d.garder();dessine()};
function dessine(){const V=d.v,T=V.reduce((a,o)=>a+o.e.length,0),F=V.reduce((a,o)=>a+fait(o),0),tri=[...V].sort((a,b)=>fini(a)-fini(b)||(a.f||"9999").localeCompare(b.f||"9999")),p=tri.map(o=>[o,o.e.find(x=>!x.c)]).find(x=>x[1]);
 $("#t").innerHTML=!V.length?'<div class="gros">Aucun objectif</div><p class="dit">Trois ou quatre suffisent. Dites à Jarvis « aide-moi à fixer mes objectifs », ou ajoutez-en un.</p>':p?`<div class="gros">Prochaine étape : ${e(p[1].t[0].toLowerCase()+p[1].t.slice(1))}</div><p class="dit">${e(p[0].t)}. ${F} étape${F>1?"s":""} faite${F>1?"s":""} sur ${T}.</p>`:`<div class="gros">${T?"Toutes les étapes sont faites":"Découpez vos objectifs en étapes"}</div><p class="dit">${T?F+" étapes sur "+T+".":"Une première étape faisable cette semaine."}</p>`;
 $("#l").replaceChildren(...tri.map((o,i)=>{const n=fait(o),N=o.e.length,k=o.f?ec(o.f):null,s=o.e.find(x=>!x.c),r=el(`<div class="o ${fini(o)?"fini":""}"><h2>${e(o.t)}</h2><div class="i"><span>${N?n+" étape"+(n>1?"s":"")+" sur "+N:"aucune étape"}</span>${o.f?`<span class="${k<0&&!fini(o)?"tard":""}">${e(Kit.date(o.f,{day:"numeric",month:"long",year:"numeric"}))}${fini(o)?"":k<0?", dépassé":k<60?", dans "+k+" jour"+(k>1?"s":""):""}</span>`:""}</div>${N?`<div class="jauge"><i style="width:${n/N*100}%"></i></div>`:""}${o.r?`<p class="r">${e(o.r)}</p>`:""}<div class="s"></div><div class="a"><button>Ajouter une étape</button><button class="nu">Modifier</button></div></div>`);
  r.querySelector(".s").append(...o.e.map((x,j)=>{const w=el(`<div class="e ${x.c?"ok":x===s?"suiv":""}"><input type="checkbox" id="e${i}-${j}" ${x.c?"checked":""}><label for="e${i}-${j}">${e(x.t)}</label><button aria-label="Retirer l'étape">×</button></div>`);w.querySelector("input").onchange=q=>{x.c=q.target.checked?A():"";sauve()};w.querySelector("button").onclick=()=>{const a=o.e;o.e=a.filter(y=>y!==x);sauve();Kit.mot("Étape retirée","Annuler",()=>{o.e=a;sauve()})};return w}));
  const[a,m]=r.querySelectorAll(".a button");a.onclick=()=>Kit.fiche("Nouvelle étape",[{nom:"t",label:"Action précise",requis:1}],{},x=>{o.e.push({t:x.t,c:""});sauve()});m.onclick=()=>Kit.fiche("Modifier l'objectif",[...CH,{nom:"z",label:"Supprimer cet objectif",type:"checkbox"}],o,x=>{const z=x.z;delete x.z;if(z){const t=d.v;d.v=t.filter(y=>y!==o);sauve();return Kit.mot("Objectif supprimé","Annuler",()=>{d.v=t;sauve()})}Object.assign(o,x);sauve()});return r}))}
$("#plus").onclick=()=>Kit.fiche("Nouvel objectif",CH,{f:A().slice(0,4)*1+(A().slice(5,7)==="12"?1:0)+"-06-30"},x=>{d.v.push({...x,e:[]});sauve()});dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        return json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("objectifs") or "[]")
    except (OSError, ValueError, AttributeError):
        return []


def goals_page():
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[objectifs] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def goals_add(goals: list):
    """Range dans la page les objectifs que l'utilisateur a choisis."""
    from toolbox import plain
    if isinstance(goals, str):
        try:
            goals = json.loads(goals)
        except ValueError:
            return "Objectifs illisibles."
    t = lambda x, n: re.sub(r"\s+", " ", re.sub(r"\*\*", "", str(x or ""))).strip(" .")[:n]
    v, mis = lire(), []
    for g in goals or []:
        titre = t((g or {}).get("title"), 110)
        if not titre or any(plain(o["t"]) == plain(titre) for o in v):
            continue
        try:
            f = str(datetime.date.fromisoformat(str(g.get("deadline"))[:10]))
        except ValueError:
            f = ""
        if f and f < str(datetime.date.today()):
            f = ""
        v.append({"t": titre, "f": f, "r": t(g.get("why"), 200), "e": [{"t": t(x, 120), "c": ""} for x in (g.get("steps") or [])[:10] if t(x, 120)]})
        mis.append(titre)
    if not mis:
        return "Aucun nouvel objectif : déjà notés, ou sans titre."
    if len(v) > 8:
        return "Trop d'objectifs : huit au plus. Demandez lesquels garder."
    f = _fichier()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"objectifs": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
    return goals_page() + f"\n{len(mis)} objectif{'s' if len(mis) > 1 else ''} noté{'s' if len(mis) > 1 else ''}. " + bilan()


def bilan():
    v = lire()
    if not v:
        return "Aucun objectif noté. Dites « aide-moi à fixer mes objectifs »."
    n, k = sum(bool(x["c"]) for o in v for x in o["e"]), sum(len(o["e"]) for o in v)
    p = next((x["t"] for o in sorted(v, key=lambda o: o.get("f") or "9999") for x in o["e"] if not x["c"]), None)
    return f"{len(v)} objectif{'s' if len(v) > 1 else ''}, {n} étape{'s' if n > 1 else ''} sur {k}." + (f" Prochaine étape : {p}." if p else "")


def direct(m):
    import brain
    brain._cartes("goals_page", goals_page())
    return "Vos objectifs sont ouverts, monsieur. " + bilan()


S = {"type": "string"}
SPECS = [("goals_page", "Ouvre la page des objectifs personnels de l'utilisateur (année, résolutions) : étapes, échéances.", {"type": "object", "properties": {}, "required": []}),
         ("goals_add", "Enregistre dans sa page les objectifs que l'utilisateur vient de choisir ou de dicter (« garde les 1 et 3 », « ajoute l'objectif … »). Jamais une simple proposition qu'il n'a pas acceptée.",
          {"type": "object", "properties": {"goals": {"type": "array", "items": {"type": "object", "properties": {"title": {"type": "string", "description": "résultat mesurable"}, "deadline": {"type": "string", "description": "AAAA-MM-JJ"}, "why": S, "steps": {"type": "array", "items": S, "description": "3 à 6 actions précises, la première faisable cette semaine"}}, "required": ["title", "steps"]}}}, "required": ["goals"]})]
FUNCS = {"goals_page": goals_page, "goals_add": goals_add}
DANGEROUS = set()
