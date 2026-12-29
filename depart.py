"""Départ en Suisse : une page unique dans Applis ; la date d'arrivée place chaque démarche, la prochaine est en tête, l'argent à prévoir est calculé.
Délais relus le 29/12/2026 : ch.ch (annonce, 14 jours), caisse maladie (3 mois), douane (formulaire 18.44), canton de Vaud (permis de conduire, 12 mois)."""
import datetime, hashlib, json, pathlib, re

NOM = "Mon-depart.html"
# jours par rapport à l'arrivée, démarche, précision, délai fixé par la loi
ETAPES = [
    [-120, "Contrat de travail signé", "Rien d'irréversible avant. Sécurité, santé : l'employeur demande aussi l'autorisation du canton.", 0],
    [-90, "Date de démission calculée", "Comptez le préavis écrit dans votre contrat, puis envoyez la lettre.", 0],
    [-90, "Préavis du logement en France", "Trois mois, un seul en zone tendue. Lettre recommandée.", 0],
    [-60, "Logement en Suisse trouvé", "Dossier : contrat, pièce d'identité, extrait de l'office des poursuites ou équivalent.", 0],
    [-45, "Devis de déménagement ou camion réservé", "Demandez trois devis, passage en douane compris.", 0],
    [-30, "Liste des affaires pour la douane", "Formulaire 18.44, avec la voiture et la moto, même si elles arrivent plus tard. Utilisées depuis six mois au moins.", 0],
    [-30, "Énergie, internet, assurances résiliés", "Gardez l'assurance des véhicules jusqu'aux plaques suisses.", 0],
    [-30, "Contrôle des véhicules", "Ils passeront l'expertise du canton : réparez avant, c'est moins cher en France.", 0],
    [-15, "Impôts, Assurance maladie et banque prévenus", "Donnez la nouvelle adresse et la date de départ.", 0],
    [-15, "Ordonnances et dossier médical", "De quoi tenir jusqu'au premier médecin suisse.", 0],
    [-10, "Courrier réexpédié", "Contrat de réexpédition internationale à La Poste.", 0],
    [0, "Passage en douane", "Bureau ouvert aux marchandises, du lundi au vendredi. Liste, contrat et bail en main.", 0],
    [0, "Garantie de loyer déposée", "Trois mois de loyer au plus, sur un compte bloqué à votre nom.", 0],
    [14, "Annonce à la commune", "Avant le premier jour de travail. Elle lance le permis de séjour.", 1],
    [30, "Assurance ménage et responsabilité civile", "Souvent demandée par le bailleur.", 0],
    [90, "Assurance maladie de base", "Comparez sur priminfo.admin.ch. La prime est due dès l'arrivée, même si vous signez plus tard.", 1],
    [365, "Permis de conduire échangé", "Passé douze mois, plus le droit de conduire en Suisse.", 1],
    [365, "Véhicules immatriculés dans le canton", "Expertise, assurance suisse, puis plaques.", 1],
]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mon départ</title><style>
body{padding:24px 20px 60px}main{max-width:820px}h1{font:500 16px/1.4 var(--texte);letter-spacing:0;color:var(--doux);margin-bottom:10px}.gros{font:600 clamp(28px,5.4vw,42px)/1.14 var(--titre);letter-spacing:-.02em;text-wrap:balance}.dit{color:var(--doux);margin:8px 0 22px}
.q{display:grid;align-items:end;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;margin:0 0 10px}.q label{color:var(--doux);font-weight:500}.fric{margin:0 0 8px;font-size:17px}.fric b{font-variant-numeric:tabular-nums}
h2{font-size:19px;margin:32px 0 4px}.e{display:grid;grid-template-columns:28px minmax(0,1fr) auto;gap:2px 14px;padding:14px 0;border-top:1px solid var(--trait)}.e input{width:22px;height:22px;min-height:22px;margin-top:2px;padding:0;accent-color:var(--accent)}.e label{display:block;font-size:17px;font-weight:600;cursor:pointer}.e p{grid-column:2;color:var(--doux);font-size:15px}.e .j{grid-column:3;grid-row:1/4;text-align:right;font-size:15px;color:var(--doux);font-variant-numeric:tabular-nums}.e .j small{display:block;font-size:13px}.e.loi .j small{color:var(--second)}.e.tard .j{color:var(--rouge);font-weight:600}.e.ok label{opacity:.5;text-decoration:line-through;font-weight:400}.e.ok p{display:none}.e .x{grid-column:2;justify-self:start;min-height:34px;padding:0;font-size:14px}
.pied{margin-top:22px;display:flex;flex-wrap:wrap;gap:8px}.note{color:var(--doux);font-size:14px;margin-top:24px}@media(max-width:560px){.q{grid-template-columns:1fr 1fr}.q label:first-child{grid-column:1/3}.e{gap:2px 10px}.e .j{font-size:14px}}@media print{button{display:none!important}}
</style></head><body data-theme="nuit"><main><h1>Mon départ en Suisse</h1><div id="t"></div><div class="q"><label>Arrivée prévue<input id="d" type="date"></label><label>Loyer suisse, francs<input id="l" inputmode="numeric" placeholder="1 300"></label><label>Frais du premier mois<input id="m" inputmode="numeric" placeholder="1 200"></label></div><p class="fric" id="f"></p><div id="v"></div><div class="pied"><button id="p">Ajouter une démarche</button></div><p class="note">Pour un citoyen de l'Union européenne ou de l'AELE. Autre nationalité : l'autorisation de travail vient avant tout le reste. Sources : ch.ch, bazg.admin.ch, vd.ch, relues le 29/12/2026.</p></main><script>
const E=__E__,d=Kit.memo("depart",{d:"",l:"",m:"",e:E.map(([j,t,p,o])=>({j,t,p,o,c:""}))}),$=Kit.$,el=Kit.el,e=Kit.esc,J=864e5,A=Kit.auj;
const le=j=>new Date(new Date(d.v.d+"T12:00").getTime()+j*J).toISOString().slice(0,10),ec=s=>Math.round((new Date(s+"T12:00")-new Date(A()+"T12:00"))/J),min=s=>s[0].toLowerCase()+s.slice(1),num=s=>+String(s||"").replace(/[^0-9]/g,"")||0;
const quand=n=>n===0?"aujourd'hui":n===1?"demain":n<0?"en retard de "+-n+" jour"+(n<-1?"s":""):n<60?"dans "+n+" jours":"dans "+Math.round(n/30.4)+" mois",rel=j=>j===0?"le jour même":(Math.abs(j)<28?Math.abs(j)+" jours":Math.abs(j)>=365?"12 mois":Math.round(Math.abs(j)/30)+" mois")+(j<0?" avant":" après");
const jolie=s=>Kit.date(s,{day:"numeric",month:"long",...(s.slice(0,4)!==A().slice(0,4)?{year:"numeric"}:{})}).replace(/^1 /,"1er "),sauve=()=>{d.garder();dessine()};
function dessine(){const V=d.v,L=[...V.e].sort((a,b)=>a.j-b.j),r=L.filter(x=>!x.c),n=r[0],k=V.e.length-r.length,tard=V.d?r.filter(x=>ec(le(x.j))<0).length:0;
 const h=!n?["Tout est fait","Bonne installation."]:!V.d?["Choisissez une date d'arrivée","Même approximative : chaque démarche prendra sa date. En attendant, commencez par : "+min(n.t)+"."]:[(ec(le(n.j))<0?"À rattraper : ":"Prochaine démarche : ")+min(n.t),(ec(le(n.j))<0?"Elle était prévue le "+jolie(le(n.j)):"À faire avant le "+jolie(le(n.j))+", "+quand(ec(le(n.j))))+". "+(ec(V.d)>0?"Arrivée "+quand(ec(V.d))+". ":"")+k+" démarche"+(k>1?"s":"")+" sur "+V.e.length+" faite"+(k>1?"s":"")+"."+(tard>3?" La date est proche pour tout faire : reculez-la, ou faites d'abord les délais légaux.":"")];
 $("#t").innerHTML=`<div class="gros">${e(h[0])}</div><p class="dit">${e(h[1])}</p>`;const l=num(V.l),m=num(V.m);$("#f").innerHTML=l?`À avoir en arrivant : <b>${Kit.nombre(l*4+m)} francs</b>. Garantie ${Kit.nombre(l*3)} au plus, premier loyer ${Kit.nombre(l)}${m?", premier mois "+Kit.nombre(m):""}. Le premier salaire tombe en fin de mois.`:"";
 const bloc=(t,x)=>x.length?[el(`<h2>${t}</h2>`),...x.map(o=>{const i=V.e.indexOf(o),s=V.d?le(o.j):"",q=s?ec(s):9,w=el(`<div class="e ${o.c?"ok":q<0?"tard":""} ${o.o?"loi":""}"><input type="checkbox" id="k${i}" ${o.c?"checked":""}><label for="k${i}">${e(o.t)}</label><div class="j">${o.c?"fait":s?e(jolie(s)):e(rel(o.j))}${o.c?"":o.o?"<small>délai légal</small>":s&&q<45?`<small>${e(quand(q))}</small>`:""}</div>${o.p?`<p>${e(o.p)}</p>`:""}</div>`);w.querySelector("input").onchange=y=>{o.c=y.target.checked?A():"";sauve()};
  if(o.a){const z=el('<button class="nu x">Retirer</button>');z.onclick=()=>{const a=V.e;V.e=a.filter(y=>y!==o);sauve();Kit.mot("Démarche retirée","Annuler",()=>{V.e=a;sauve()})};w.append(z)}return w})]:[];
 $("#v").replaceChildren(...bloc("Avant le départ",L.filter(x=>x.j<0)),...bloc("Le jour de l'arrivée",L.filter(x=>x.j===0)),...bloc("Une fois sur place",L.filter(x=>x.j>0)))}
for(const k of["d","l","m"]){$("#"+k).value=d.v[k]||"";$("#"+k).onchange=x=>{d.v[k]=x.target.value;sauve()}}
$("#p").onclick=()=>Kit.fiche("Nouvelle démarche",[{nom:"t",label:"Démarche",requis:1},{nom:"n",label:"Combien de jours",type:"number",defaut:30,demi:1},{nom:"s",label:"Par rapport à l'arrivée",options:["avant","après"],demi:1},{nom:"p",label:"Précision"}],{},x=>{d.v.e.push({t:x.t,p:x.p,j:(x.s==="avant"?-1:1)*Math.abs(x.n||0),o:0,c:"",a:1});sauve()});dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        v = json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("depart") or "{}")
        return v if isinstance(v, dict) and v.get("e") else None
    except (OSError, ValueError, AttributeError):
        return None


def departure_page(date: str = ""):
    """Ouvre la page ; date = arrivée dite par l'utilisateur."""
    import studio
    if date:
        try:
            j = datetime.date.fromisoformat(str(date)[:10])
        except ValueError:
            return "Date illisible : AAAA-MM-JJ."
        if not datetime.date.today() <= j <= datetime.date.today() + datetime.timedelta(1500):
            return "Refusé : la date d'arrivée doit être à venir. Demande-la à l'utilisateur."
        v = lire() or {"l": "", "m": "", "e": [{"j": a, "t": t, "p": p, "o": o, "c": ""} for a, t, p, o in ETAPES]}
        v["d"] = str(j)
        f = _fichier(); f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"depart": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__E__", json.dumps(ETAPES, ensure_ascii=False))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[départ] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def bilan():
    v = lire()
    if not v or not (v.get("d") or any(x.get("c") for x in v["e"])):
        return "Rien de noté pour votre départ."
    r = sorted((x for x in v["e"] if not x.get("c")), key=lambda x: x["j"])
    if not r:
        return "Départ en Suisse : toutes les démarches sont faites."
    t = r[0]["t"][0].lower() + r[0]["t"][1:]
    if not v.get("d"):
        return f"Départ en Suisse : prochaine démarche, {t}. Date d'arrivée à choisir."
    j = datetime.date.fromisoformat(v["d"]) + datetime.timedelta(r[0]["j"])
    return f"Départ en Suisse : {t}, " + (f"à rattraper, prévu le {j:%d/%m}." if j < datetime.date.today() else f"avant le {j:%d/%m/%Y}.")


def direct(m):
    import brain
    brain._cartes("departure_page", departure_page())
    b = bilan()
    return ("Votre page de départ est ouverte, monsieur. " + ("Donnez une date d'arrivée, même approximative : les dix-huit démarches prennent leur date, délais légaux compris. Avec le loyer, elle calcule l'argent à avoir en arrivant." if b.startswith("Rien") else b))


SPECS = [("departure_page", "Ouvre la page « Mon départ en Suisse » : démarches datées avant et après l'arrivée, délais légaux, argent à prévoir. Pour préparer, planifier ou organiser son départ ou déménagement en Suisse. "
          "date = date d'arrivée, seulement si l'utilisateur l'a dite.", {"type": "object", "properties": {"date": {"type": "string", "description": "AAAA-MM-JJ"}}, "required": []})]
FUNCS = {"departure_page": departure_page}
DANGEROUS = set()
