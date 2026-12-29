"""Suivi des candidatures : une page unique dans Applis, relances calculées, données gardées sur le PC.
L'IA rendait un Excel déjà rempli de candidatures jamais envoyées (29/12)."""
import datetime, hashlib, json, pathlib, re

NOM = "Mes-candidatures.html"
ETATS = ["À envoyer", "Envoyée", "Relancée", "Entretien", "Acceptée", "Refus"]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mes candidatures</title><style>
body{padding:24px 20px 60px}main{max-width:880px}.haut{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;margin-bottom:14px}h1{font-size:clamp(24px,4vw,30px)}
.gros{font:600 clamp(28px,6vw,40px)/1.12 var(--titre);letter-spacing:-.02em}.dit{color:var(--doux);margin:6px 0 20px}.voie{display:flex;gap:3px;height:12px;margin-bottom:8px}.voie i{border-radius:4px;min-width:6px}.leg{display:flex;flex-wrap:wrap;gap:4px 20px;font-size:14px;color:var(--doux);margin-bottom:22px}.leg i{display:inline-block;width:9px;height:9px;border-radius:3px;margin-right:7px}
.k{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:4px 14px;padding:15px 0;border-top:1px solid var(--trait)}.k b{font-weight:600;font-size:17px}.k p{color:var(--doux);font-size:15px}.k .n{white-space:pre-line}.k .q{text-align:right;font-size:15px;white-space:nowrap}.k .q small{display:block;color:var(--doux);font-size:14px}.k.du .q small{color:var(--second);font-weight:600}.k.fin b,.k.fin p{opacity:.55}
.k .a{grid-column:1/3;display:flex;flex-wrap:wrap;gap:8px;margin-top:6px}.k .a button{min-height:38px;padding:0 14px;font-size:14px}.pied{margin-top:20px}@media(max-width:480px){.k .q{white-space:normal;max-width:120px}}@media print{button,.onglets{display:none}}
</style></head><body data-theme="nuit"><main><div class="haut"><h1>Mes candidatures</h1><button class="fort" id="plus">Ajouter</button></div><div id="t"></div><div id="o"></div><div id="l"></div><button class="nu pied" id="x">Exporter pour Excel</button></main><script>
const E=["À envoyer","Envoyée","Relancée","Entretien","Acceptée","Refus"],C=["var(--doux)","var(--accent)","var(--second)","var(--vert)","var(--vert)","var(--rouge)"],R=10,d=Kit.memo("candidatures",[]),$=Kit.$,el=Kit.el,e=Kit.esc,J=864e5;
const plus=(s,n)=>new Date(new Date(s+"T12:00").getTime()+n*J).toISOString().slice(0,10),ecart=s=>Math.round((new Date(s+"T12:00")-new Date(Kit.auj()+"T12:00"))/J);
const suite=x=>x.s==="Envoyée"&&x.d?plus(x.d,R):x.s==="Relancée"&&x.r?plus(x.r,R):x.s==="Entretien"&&x.e?x.e:"";
const CH=[{nom:"n",label:"Entreprise",requis:1},{nom:"p",label:"Poste"},{nom:"v",label:"Ville",demi:1},{nom:"s",label:"Où en est-elle ?",options:E,demi:1},{nom:"d",label:"Envoyée le",type:"date",defaut:" ",demi:1},{nom:"e",label:"Entretien le",type:"date",defaut:" ",demi:1},{nom:"u",label:"Lien de l'annonce"},{nom:"c",label:"Contact, notes",type:"long"}];
let vue="En cours";const sauve=()=>{d.garder();dessine()},dit=s=>{const n=ecart(s);return n===0?"aujourd'hui":n===1?"demain":n===-1?"hier":n>0?"dans "+n+" jours":"il y a "+-n+" jours"};
const change=(x,o)=>{const a={...x};Object.assign(x,o);sauve();Kit.mot(x.n+" : "+x.s,"Annuler",()=>{for(const k in x)delete x[k];Object.assign(x,a);sauve()})};
function bouton(x){const h=Kit.auj();return{"À envoyer":["Je l'ai envoyée",()=>change(x,{s:"Envoyée",d:h})],"Envoyée":["J'ai relancé",()=>change(x,{s:"Relancée",r:h})],"Relancée":["J'ai relancé encore",()=>change(x,{r:h})]}[x.s]}
function ligne(x){const q=suite(x),n=q?ecart(q):99,du=n<=0&&x.s!=="Entretien",fin=x.s==="Refus"||x.s==="Acceptée";
 const quoi=q?(x.s==="Entretien"?"entretien "+dit(q):du?"à relancer":"relance "+dit(q)):x.s==="Entretien"?"date à noter":"";
 const k=el(`<div class="k ${du?"du":""} ${fin?"fin":""}"><div><b>${e(x.n)}</b><p>${e([x.p,x.v].filter(Boolean).join(", "))}</p>${x.c?`<p class="n">${e(x.c)}</p>`:""}</div><div class="q">${e(x.s)}${quoi?`<small>${e(quoi)}</small>`:x.d&&!fin?`<small>${e(Kit.date(x.d))}</small>`:""}</div><div class="a"></div></div>`),a=k.querySelector(".a"),b=(t,f,c="nu")=>{const y=el(`<button class="${c}">${e(t)}</button>`);y.onclick=f;a.append(y)};
 const m=bouton(x);if(m)b(m[0],m[1],du||x.s==="À envoyer"?"":"nu");if(x.s==="Envoyée"||x.s==="Relancée")b("Entretien obtenu",()=>Kit.fiche("Entretien chez "+x.n,[{nom:"e",label:"Date",type:"date"}],{},v=>change(x,{s:"Entretien",e:v.e})));if(x.s==="Entretien"){b("Acceptée",()=>change(x,{s:"Acceptée"}),"")}if(x.s==="Entretien"||x.s==="Relancée")b("Refus",()=>change(x,{s:"Refus"}));
 if(/^https?:/.test(x.u||"")){const y=el('<a class="bouton" target="_blank" rel="noopener">Annonce</a>');y.href=x.u;y.style.cssText="min-height:38px;padding:0 14px;font-size:14px;border-color:transparent;background:none;color:var(--doux)";a.append(y)}
 b("Modifier",()=>Kit.fiche(x.n,CH,x,v=>{Object.assign(x,v);sauve()}));b("Supprimer",()=>{const t=d.v;d.v=t.filter(y=>y!==x);sauve();Kit.mot("Supprimée","Annuler",()=>{d.v=t;sauve()})});return k}
function dessine(){const V=d.v,N=E.map(s=>V.filter(x=>x.s===s).length),du=V.filter(x=>suite(x)&&ecart(suite(x))<=0&&x.s!=="Entretien"),en=V.filter(x=>x.s==="Entretien"&&x.e&&ecart(x.e)>=0).sort((a,b)=>a.e<b.e?-1:1)[0],env=V.filter(x=>x.s!=="À envoyer").length,sem=V.filter(x=>x.d&&ecart(x.d)>-7&&ecart(x.d)<=0).length;
 const titre=!V.length?"Aucune candidature notée":en&&ecart(en.e)<=3?"Entretien chez "+en.n+" "+dit(en.e):du.length?(du.length===1?du[0].n+" : à relancer":du.length+" candidatures à relancer"):N[0]?(N[0]===1?"Une candidature à envoyer":N[0]+" candidatures à envoyer"):"Rien à faire aujourd'hui";
 $("#t").innerHTML=`<div class="gros">${e(titre)}</div><p class="dit">${V.length?`${env} envoyée${env>1?"s":""} au total, ${sem} cette semaine. Une relance est proposée ${R} jours après l'envoi.`:"Ajoutez une entreprise : la date de relance se calcule toute seule."}</p>`+(V.length?`<div class="voie">${N.map((n,i)=>n?`<i style="flex:${n};background:${C[i]}"></i>`:"").join("")}</div><div class="leg">${N.map((n,i)=>n?`<span><i style="background:${C[i]}"></i>${E[i]} ${n}</span>`:"").join("")}</div>`:"");
 $("#o").hidden=$("#x").hidden=!V.length;const L=V.filter(x=>vue==="Toutes"||(vue==="Terminées")===(x.s==="Refus"||x.s==="Acceptée")).sort((a,b)=>(suite(a)||(a.s==="À envoyer"?Kit.auj()+"~":"9999")).localeCompare(suite(b)||(b.s==="À envoyer"?Kit.auj()+"~":"9999")));
 $("#l").replaceChildren(...L.map(ligne));if(V.length&&!L.length)$("#l").append(el('<p class="dit" style="padding:20px 0">Aucune candidature ici.</p>'))}
$("#plus").onclick=()=>Kit.fiche("Nouvelle candidature",CH,{s:"À envoyer",d:"",e:""},v=>{if(v.s!=="À envoyer"&&!v.d)v.d=Kit.auj();d.v.push(v);sauve()});
$("#x").onclick=()=>Kit.csv("candidatures.csv",[["Entreprise","Poste","Ville","État","Envoyée le","Relancée le","Entretien le","Annonce","Notes"],...d.v.map(x=>[x.n,x.p,x.v,x.s,x.d,x.r,x.e,x.u,x.c])]);
Kit.onglets("#o",["En cours","Terminées","Toutes"],k=>{vue=k;dessine()});dessine();
</script></body></html>"""


def _fichier():
    """Même fichier que la page (server._memo)."""
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        return json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("candidatures") or "[]")
    except (OSError, ValueError, AttributeError):
        return []


def _garde(v):
    f = _fichier()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"candidatures": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")


def applications_page():
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[candidatures] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def application_add(company: str, job: str = "", city: str = "", status: str = "", date: str = "", note: str = ""):
    """Ajoute ou met à jour une candidature, dite par l'utilisateur."""
    import creator
    from toolbox import plain
    t = lambda x, n=80: re.sub(r"\s+", " ", str(x or "")).strip()[:n]
    nom = t(company)
    dit = plain(getattr(creator.CONNU, "t", "") or "")
    if not nom:
        return "Quelle entreprise ?"
    if dit and not any(m in dit for m in re.findall(r"[a-z0-9]{3,}", plain(nom))):
        return "Refusé : l'utilisateur n'a pas nommé cette entreprise. N'invente aucune candidature."
    s = next((e for e in ETATS if plain(e)[:6] == plain(status)[:6]), "")
    try:
        j = str(datetime.date.fromisoformat(str(date)[:10]))
    except ValueError:
        j = ""
    v, auj = lire(), str(datetime.date.today())
    x = next((x for x in v if plain(x.get("n", "")) == plain(nom) and (not job or not x.get("p") or plain(x["p"]) == plain(job))), None)
    neuf = x is None
    if neuf:
        x = {"n": nom, "p": "", "v": "", "s": "À envoyer", "d": "", "e": "", "u": "", "c": ""}
        v.append(x)
    for k, y in (("p", t(job)), ("v", t(city, 40)), ("c", t(note, 300))):
        if y:
            x[k] = y
    if s:
        x["s"] = s
        if s == "Entretien":
            x["e"] = j or x.get("e", "")
        elif s == "Relancée":
            x["r"] = j or auj
        elif s == "Envoyée":
            x["d"] = j or auj
    _garde(v)
    applications_page()
    r = f"Candidature {'ajoutée' if neuf else 'mise à jour'} : {x['n']}{', ' + x['p'] if x['p'] else ''}, {x['s'].lower()}."
    if x["s"] in ("Envoyée", "Relancée"):
        a = datetime.date.fromisoformat(x["d"] if x["s"] == "Envoyée" else x["r"]) + datetime.timedelta(10)
        r += f" Relance conseillée le {a.day}/{a.month:02d}."
    if x["s"] == "Entretien" and not x["e"]:
        r += " Date de l'entretien à noter."
    return r


def bilan():
    v = lire()
    if not v:
        return "Aucune candidature notée pour l'instant. Dites « j'ai postulé chez … » et je la note, avec la date de relance."
    auj, dix = datetime.date.today(), datetime.timedelta(10)
    du = [x["n"] for x in v if (x["s"] == "Envoyée" and x.get("d") and datetime.date.fromisoformat(x["d"]) + dix <= auj) or (x["s"] == "Relancée" and x.get("r") and datetime.date.fromisoformat(x["r"]) + dix <= auj)]
    n = {e: sum(x["s"] == e for x in v) for e in ETATS}
    return (f"{len(v)} candidature{'s' if len(v) > 1 else ''} : " + ", ".join(f"{e.lower()} {k}" for e, k in n.items() if k) + "."
            + (f"\nÀ relancer : {', '.join(du[:6])}." if du else "\nAucune relance à faire aujourd'hui."))


def direct(m):
    import brain
    r = applications_page()
    brain._cartes("applications_page", r)
    v = lire()
    return bilan() if v else "Votre suivi de candidatures est ouvert, monsieur. Il est vide : ajoutez une entreprise, ou dites-moi « j'ai postulé chez … ». La relance se calcule toute seule."


S = {"type": "string"}
SPECS = [("applications_page", "Ouvre la page de suivi des candidatures de l'utilisateur (emplois auxquels il postule). Pour tout tableau ou suivi de candidatures.", {"type": "object", "properties": {}, "required": []}),
         ("application_add", "Note ou met à jour une candidature que l'utilisateur dit avoir faite ou prévoir : « j'ai postulé chez X », « X m'a refusé », « entretien chez X le 5 ». Uniquement ce qu'il dit.",
          {"type": "object", "properties": {"company": S, "job": S, "city": S, "status": {"type": "string", "enum": ETATS}, "date": {"type": "string", "description": "AAAA-MM-JJ : date d'envoi, de relance ou d'entretien"}, "note": S}, "required": ["company", "status"]})]
FUNCS = {"applications_page": applications_page, "application_add": application_add}
DANGEROUS = set()
