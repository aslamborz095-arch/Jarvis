"""Clients de coaching : une page unique dans Applis ; séances faites, forfaits, paiements, ce qui reste dû. L'IA rendait un Excel avec des clients inventés (29/12).
Suivi personnel : les factures restent dans billing.py."""
import datetime, hashlib, json, pathlib, re

NOM = "Mes-clients.html"
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mes clients</title><style>
body{padding:24px 20px 60px}main{max-width:840px}.haut{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;margin-bottom:12px}h1{font-size:clamp(24px,4vw,30px)}.gros{font:600 clamp(32px,8vw,50px)/1.1 var(--titre);letter-spacing:-.02em;font-variant-numeric:tabular-nums}.gros small{font-size:.45em;font-weight:500;color:var(--doux);letter-spacing:0}.dit{color:var(--doux);margin:6px 0 22px}
.c{padding:16px 0;border-top:1px solid var(--trait)}.c .h{display:flex;justify-content:space-between;gap:14px;align-items:baseline}.c b{font-weight:600;font-size:18px}.c .h span{font-variant-numeric:tabular-nums;color:var(--doux);text-align:right}.c.du .h span{color:var(--second);font-weight:600}.c.av .h span{color:var(--vert)}.c p{color:var(--doux);font-size:15px;margin-top:2px}.a{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}.a button{min-height:40px;padding:0 12px;font-size:15px}
details{margin-top:8px}summary{cursor:pointer;color:var(--doux);font-size:15px;padding:8px 0}.m{display:grid;grid-template-columns:96px minmax(0,1fr) auto auto;gap:12px;align-items:center;font-size:15px;border-top:1px solid var(--trait);min-height:44px}.m time{color:var(--doux)}.m span{font-variant-numeric:tabular-nums}.m button{min-height:34px;padding:0 8px;font-size:14px}.b{display:flex;flex-wrap:wrap;gap:8px;margin-top:20px}.note{color:var(--doux);font-size:14px;margin-top:18px}
</style></head><body data-theme="nuit"><main><div class="haut"><h1>Mes clients</h1><button class="fort" id="plus">Ajouter</button></div><div id="t"></div><div id="l"></div><div class="b"><button class="nu" id="x">Exporter pour Excel</button></div><p class="note">Suivi personnel, qui ne remplace pas les factures. Dites « fais une facture ».</p></main><script>
const d=Kit.memo("clients",[]),$=Kit.$,el=Kit.el,e=Kit.esc,E=Kit.euro,A=Kit.auj,CH=[{nom:"n",label:"Nom",requis:1},{nom:"t",label:"Tarif d'une séance (€)",type:"number",demi:1},{nom:"tel",label:"Téléphone",demi:1},{nom:"c",label:"Objectif, blessures, notes",type:"long"}];
const solde=c=>c.m.reduce((a,x)=>a+(x.k==="p"?x.v:-x.v),0),sauve=()=>{d.garder();dessine()},note=(c,x,t)=>{c.m.push(x);sauve();Kit.mot(t,"Annuler",()=>{c.m=c.m.filter(y=>y!==x);sauve()})};let ouvert=new Set;
function dessine(){const V=d.v,du=V.reduce((a,c)=>a+Math.max(0,-solde(c)),0),mois=A().slice(0,7),rec=V.reduce((a,c)=>a+c.m.filter(x=>x.k==="p"&&x.d.startsWith(mois)).reduce((b,x)=>b+x.v,0),0),n=V.reduce((a,c)=>a+c.m.filter(x=>x.k==="s"&&x.d.startsWith(mois)).length,0);
 $("#t").innerHTML=V.length?`<div class="gros">${E(rec)} <small>reçus en ${e(Kit.date(A(),{month:"long"}))}</small></div><p class="dit">${n} séance${n>1?"s":""} ce mois-ci. ${du?"Reste à encaisser : "+E(du)+".":"Tout le monde est à jour."}</p>`:'<div class="gros">Aucun client</div><p class="dit">Ajoutez un nom et un tarif : séances et paiements se comptent tout seuls.</p>';$("#x").hidden=!V.length;
 $("#l").replaceChildren(...[...V].sort((a,b)=>solde(a)-solde(b)||a.n.localeCompare(b.n)).map(c=>{const s=solde(c),S=c.m.filter(x=>x.k==="s"),der=S.map(x=>x.d).sort().at(-1),av=c.t&&s>0?Math.floor(s/c.t):0,r=el(`<div class="c ${s<0?"du":s>0?"av":""}"><div class="h"><b>${e(c.n)}</b><span>${s<0?"doit "+E(-s):s>0?"avance "+E(s)+(av?", "+av+" séance"+(av>1?"s":""):""):"à jour"}</span></div><p>${e([c.t?E(c.t)+" la séance":"tarif à fixer",S.length?S.length+" séance"+(S.length>1?"s":"")+", dernière le "+Kit.date(der):"",c.tel].filter(Boolean).join(", "))}</p>${c.c?`<p>${e(c.c)}</p>`:""}<div class="a"><button>Séance faite</button><button>Paiement reçu</button><button class="nu">Modifier</button></div>${c.m.length?`<details ${ouvert.has(c.n)?"open":""}><summary>Historique</summary></details>`:""}</div>`),[a,b,m]=r.querySelectorAll(".a button");
  a.onclick=()=>Kit.fiche("Séance avec "+c.n,[{nom:"d",label:"Date",type:"date",demi:1},{nom:"v",label:"Prix (€)",type:"number",demi:1}],{v:c.t},x=>note(c,{k:"s",d:x.d,v:x.v||0},"Séance notée"),"Noter");b.onclick=()=>Kit.fiche("Paiement de "+c.n,[{nom:"d",label:"Date",type:"date",demi:1},{nom:"v",label:"Montant (€)",type:"number",requis:1,demi:1},{nom:"q",label:"Moyen",options:["Espèces","Virement","Carte","Chèque","Autre"]}],{v:s<0?-s:c.t},x=>note(c,{k:"p",d:x.d,v:x.v||0,q:x.q},"Paiement noté"),"Noter");
  m.onclick=()=>Kit.fiche("Modifier",[...CH,{nom:"z",label:"Supprimer ce client",type:"checkbox"}],c,x=>{const z=x.z;delete x.z;if(z){const t=d.v;d.v=t.filter(y=>y!==c);sauve();return Kit.mot("Client supprimé","Annuler",()=>{d.v=t;sauve()})}Object.assign(c,x);sauve()});
  const D=r.querySelector("details");if(D){D.ontoggle=()=>D.open?ouvert.add(c.n):ouvert.delete(c.n);D.append(...[...c.m].sort((x,y)=>x.d<y.d?1:-1).map(x=>{const w=el(`<div class="m"><time>${e(Kit.date(x.d,{day:"numeric",month:"short"}))}</time><div>${x.k==="s"?"Séance":"Paiement"+(x.q?", "+e(x.q.toLowerCase()):"")}</div><span>${x.k==="p"?"+":"−"}${E(x.v)}</span><button class="nu">Retirer</button></div>`);w.querySelector("button").onclick=()=>{const t=c.m;c.m=t.filter(y=>y!==x);sauve();Kit.mot("Retiré","Annuler",()=>{c.m=t;sauve()})};return w}))}return r}))}
$("#plus").onclick=()=>Kit.fiche("Nouveau client",CH,{},x=>{d.v.push({...x,m:[]});sauve()});$("#x").onclick=()=>Kit.csv("clients.csv",[["Client","Date","Type","Montant","Moyen"],...d.v.flatMap(c=>c.m.map(x=>[c.n,x.d,x.k==="s"?"Séance":"Paiement",x.v,x.q||""]))]);dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        return json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("clients") or "[]")
    except (OSError, ValueError, AttributeError):
        return []


def _page():
    import studio
    return studio.APPS / NOM


def clients_page():
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = _page()
    p.write_text(studio.avec_kit(PAGE), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[clients] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def _solde(c):
    return sum(x["v"] if x["k"] == "p" else -x["v"] for x in c["m"])


def _eur(x):
    return (f"{x:.2f}".replace(".", ",").replace(",00", "")) + " €"


def _etat(c):
    s = _solde(c)
    return f"{c['n']} doit {_eur(-s)}." if s < 0 else f"{c['n']} a {_eur(s)} d'avance." if s > 0 else f"{c['n']} est à jour."


def client_log(client: str, kind: str, amount: float = 0, date: str = "", rate: float = 0):
    """Séance faite ou paiement reçu, dits par l'utilisateur."""
    import creator
    from toolbox import plain
    dit = plain(getattr(creator.CONNU, "t", "") or "")
    nom = re.sub(r"\s+", " ", str(client or "")).strip()[:60]
    if not nom:
        return "Quel client ?"
    if dit and not any(m in dit for m in re.findall(r"[a-z]{3,}", plain(nom))):
        return "Refusé : l'utilisateur n'a pas nommé ce client."
    ok = lambda x: not x or not dit or f"{float(x):g}" in re.findall(r"\d+(?:\.\d+)?", dit.replace(",", "."))
    if not ok(amount) or not ok(rate):
        return "Refusé : l'utilisateur n'a pas donné ce montant. Demande-le ou laisse 0."
    v, auj = lire(), datetime.date.today()
    c = next((c for c in v if plain(c["n"]) == plain(nom)), None) or next((c for c in v if plain(nom).split()[0] == plain(c["n"]).split()[0]), None)
    neuf = c is None
    if neuf:
        c = {"n": nom[:1].upper() + nom[1:], "t": None, "tel": "", "c": "", "m": []}
        v.append(c)
    if rate:
        c["t"] = float(rate)
    try:
        j = str(min(auj, datetime.date.fromisoformat(str(date)[:10])))
    except ValueError:
        j = str(auj)
    if kind == "payment":
        if not amount:
            return "Combien a-t-il payé ?"
        c["m"].append({"k": "p", "d": j, "v": float(amount), "q": ""})
        r = f"Paiement noté : {_eur(float(amount))} de {c['n']}. "
    elif kind == "session":
        if amount and not c["t"]:
            c["t"] = float(amount)
        c["m"].append({"k": "s", "d": j, "v": float(amount or c["t"] or 0)})
        r = f"Séance notée avec {c['n']}" + ("" if amount or c["t"] else ", tarif à compléter") + ". "
    else:
        r = f"Client {'ajouté' if neuf else 'mis à jour'} : {c['n']}. "
    f = _fichier()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"clients": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
    if not _page().is_file():
        clients_page()
    return r + (_etat(c) if c["m"] else "")


def bilan():
    v = lire()
    if not v:
        return "Aucun client noté. Dites par exemple « séance faite avec Paul, 40 euros »."
    m = str(datetime.date.today())[:7]
    r = sum(x["v"] for c in v for x in c["m"] if x["k"] == "p" and x["d"].startswith(m))
    d = [c for c in v if _solde(c) < 0]
    return f"{len(v)} client{'s' if len(v) > 1 else ''}, {_eur(r)} reçus ce mois-ci." + (" À encaisser : " + ", ".join(f"{c['n']} {_eur(-_solde(c))}" for c in d[:6]) + "." if d else " Tout le monde est à jour.")


def direct(m):
    import brain
    brain._cartes("clients_page", clients_page())
    return "Votre suivi de clients est ouvert, monsieur. " + bilan()


S = {"type": "string"}
SPECS = [("clients_page", "Ouvre le suivi des clients de coaching : séances, paiements, sommes dues.", {"type": "object", "properties": {}, "required": []}),
         ("client_log", "Note une séance faite avec un client, un paiement reçu ou un nouveau client, dits par l'utilisateur : « séance faite avec Paul », « Paul m'a payé 80 euros ». Uniquement ce qu'il dit.",
          {"type": "object", "properties": {"client": S, "kind": {"type": "string", "enum": ["session", "payment", "client"]}, "amount": {"type": "number"}, "date": {"type": "string", "description": "AAAA-MM-JJ"}, "rate": {"type": "number", "description": "tarif habituel d'une séance, s'il le dit"}}, "required": ["client", "kind"]})]
FUNCS = {"clients_page": clients_page, "client_log": client_log}
DANGEROUS = set()
