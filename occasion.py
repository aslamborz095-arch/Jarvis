"""Visite d'un véhicule d'occasion : une page dans Applis, points à contrôler, frais retirés du prix, verdict calculé. L'IA donnait une liste sans rien faire de la visite (29/12).
Frais : ordres de grandeur, à corriger dans la page. Le verdict ne juge que ce que l'utilisateur a coché."""
import hashlib, json, pathlib, re

NOM = "Visite-occasion.html"
# rubrique, point, quoi regarder, frais estimés en euros, m = moto, v = voiture
POINTS = [
    ("Papiers", "Carte grise au nom du vendeur", "Comparez avec sa pièce d'identité. Autre nom : demandez pourquoi.", 0, "mv"), ("Papiers", "Numéro de série", "Le même sur le véhicule et sur la carte grise, sans trace de meulage.", 0, "mv"),
    ("Papiers", "Situation administrative et HistoVec", "Certificat de moins de 15 jours. Demandez le lien HistoVec : kilométrage, sinistres, gage.", 0, "mv"), ("Papiers", "Contrôle technique", "Moins de 6 mois. Obligatoire pour une moto de plus de 5 ans. Lisez les défaillances.", 80, "m"),
    ("Papiers", "Contrôle technique", "Moins de 6 mois, pour une voiture de plus de 4 ans. Lisez les défaillances.", 80, "v"), ("Papiers", "Factures et carnet", "Dates et kilomètres qui se suivent. Pas de facture : comptez une vidange.", 120, "mv"),
    ("Moteur froid", "Démarrage à froid", "Moteur froid au toucher à votre arrivée. Déjà chaud : il cache peut-être un défaut.", 0, "mv"), ("Moteur froid", "Fumée", "Bleue : il brûle de l'huile. Blanche qui dure, moteur chaud : joint de culasse.", 0, "mv"),
    ("Moteur froid", "Bruits", "Claquement qui augmente avec le régime : partez.", 0, "mv"), ("Moteur froid", "Fuites", "Regardez sous le moteur, puis le sol après dix minutes.", 200, "mv"), ("Moteur froid", "Huile et liquide", "Mayonnaise sous le bouchon d'huile, ou huile dans le vase : partez.", 0, "mv"),
    ("Moto", "Cadre et butées de direction", "Peinture craquelée, butée tordue ou soudure : elle a tapé.", 0, "m"), ("Moto", "Traces de chute", "Leviers, embouts, carter, repose-pieds râpés.", 150, "m"), ("Moto", "Fourche", "Tubes secs, sans piqûre. Du gras : joints à refaire.", 180, "m"),
    ("Moto", "Kit chaîne", "Tirez la chaîne vers l'arrière de la couronne : elle ne doit pas décoller. Dents pointues : à changer.", 200, "m"), ("Moto", "Pneus", "Usure, craquelures, date DOT : plus de six ans, à changer.", 280, "m"), ("Moto", "Disques et plaquettes", "Rebord marqué au bord du disque : usé.", 250, "m"), ("Moto", "Réservoir", "Lampe à l'intérieur, bouchon ouvert, sans flamme : pas de rouille.", 200, "m"),
    ("Carrosserie", "Alignements et teinte", "Jours réguliers, même couleur partout. Écart : choc réparé.", 0, "v"), ("Carrosserie", "Rouille", "Bas de caisse, passages de roue, dessous.", 400, "v"), ("Carrosserie", "Pneus", "Usure d'un seul côté : train avant à voir. Date DOT.", 350, "v"),
    ("Intérieur", "Voyants", "Tous s'allument au contact, puis s'éteignent. Un voyant absent peut avoir été retiré.", 150, "v"), ("Intérieur", "Électricité", "Vitres, phares, climatisation froide en deux minutes, essuie-glaces.", 200, "v"), ("Intérieur", "Humidité", "Moquette et coffre secs, pas d'odeur de moisi.", 200, "v"),
    ("Essai", "Freinage", "Droit, sans vibration ni bruit.", 250, "mv"), ("Essai", "Embrayage", "En quatrième, accélérez : si le régime monte sans la vitesse, il patine.", 350, "m"), ("Essai", "Embrayage", "En quatrième, accélérez : si le régime monte sans la vitesse, il patine.", 900, "v"), ("Essai", "Boîte de vitesses", "Toutes passent sans craquer ni sauter.", 0, "mv"),
    ("Essai", "Direction", "Roue avant levée : elle tourne sans point dur. À 50, mains légères : tout droit.", 180, "m"), ("Essai", "Direction et train avant", "Volant droit, pas de vibration, pas de claquement en braquant.", 300, "v"), ("Essai", "Distribution", "Courroie : facture du remplacement. Sans preuve, elle est à faire.", 700, "v"),
    ("Essai", "Moteur chaud", "Température stable, ventilateur qui se lance, redémarrage facile.", 0, "mv")]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Visite d'occasion</title><style>
body{padding:0 20px 70px}main{max-width:760px}.haut{position:sticky;top:0;z-index:3;background:var(--fond);padding:20px 0 14px;border-bottom:1px solid var(--trait)}.l1{display:flex;gap:12px;align-items:center;justify-content:space-between}h1{font-size:clamp(21px,4vw,27px);min-width:0;overflow-wrap:anywhere}.l1 button{min-height:40px;padding:0 10px;font-size:15px;flex:none}
.v{display:flex;flex-wrap:wrap;gap:2px 16px;align-items:baseline;margin-top:8px}.v b{font:600 clamp(32px,8vw,44px)/1.1 var(--titre);letter-spacing:-.02em;font-variant-numeric:tabular-nums}.v span{color:var(--doux);max-width:46ch}.v.non b{color:var(--rouge);font-size:clamp(26px,6vw,34px)}.jauge{margin-top:12px}
h2{font-size:17px;font-weight:600;margin:28px 0 4px}.p{border-top:1px solid var(--trait);padding:14px 0;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px 18px;align-items:center}.p b{display:block;font-weight:600;font-size:17px}.p small{color:var(--doux);font-size:15px;line-height:1.45;display:block;margin-top:2px}
.c{display:flex;gap:6px}.c button{margin:0;min-height:44px;padding:0 13px;font-size:15px;border:1px solid var(--trait);background:none;color:var(--doux);border-radius:12px}.c button.on{color:var(--sur);font-weight:600}.c .on.a{background:var(--vert);border-color:var(--vert)}.c .on.b{background:var(--second);border-color:var(--second)}.c .on.g{background:var(--rouge);border-color:var(--rouge)}
.f{grid-column:1/3;justify-self:start;min-height:36px;padding:0;color:var(--second);background:none;border:0;font-size:15px;text-decoration:underline;text-underline-offset:3px}.b{display:flex;flex-wrap:wrap;gap:8px;margin-top:26px}.note{color:var(--doux);font-size:14px;margin-top:18px;max-width:64ch}.vide{padding:40px 0}.vide p{color:var(--doux);margin:8px 0 18px}
@media(max-width:600px){.p{grid-template-columns:minmax(0,1fr)}.f{grid-column:1}.c button{flex:1}}
</style></head><body data-theme="nuit"><main><div id="m"></div></main><script>
const P=__P__,d=Kit.memo("occasions",{l:[],k:0}),$=Kit.$,el=Kit.el,e=Kit.esc,E=n=>new Intl.NumberFormat("fr-FR",{style:"currency",currency:"EUR",maximumFractionDigits:0}).format(n||0);
const champs=[{nom:"n",label:"Quel véhicule ?",requis:1,placeholder:"Marque, modèle, année"},{nom:"t",label:"Type",options:[["m","Moto ou scooter"],["v","Voiture"]],demi:1},{nom:"p",label:"Prix demandé en euros",type:"number",demi:1}];
const nouvelle=()=>Kit.fiche("Nouvelle visite",champs,{},v=>{d.v.l.unshift({n:v.n,t:v.t,p:v.p||0,e:{}});d.v.k=0;sauve();scrollTo(0,0)},"Commencer"),sauve=()=>{d.garder();dessine()};
function bilan(x){const L=P.map((q,i)=>[q,i]).filter(([q])=>q[4].includes(x.t)),vus=L.filter(([,i])=>x.e[i]),graves=L.filter(([,i])=>x.e[i]?.[0]===3),frais=L.reduce((a,[,i])=>a+(x.e[i]?.[0]===2?x.e[i][1]:0),0);return{L,vus,graves,frais,offre:Math.max(0,Math.floor((x.p-frais)/50)*50)}}
function dessine(){const m=$("#m"),x=d.v.l[d.v.k]||d.v.l[0];if(!x){m.replaceChildren(el('<div class="vide"><h1>Visite d\\'un véhicule d\\'occasion</h1><p>Cochez chaque point devant le vendeur. Les frais se retirent du prix.</p><button class="fort">Commencer une visite</button></div>'));m.querySelector("button").onclick=nouvelle;return}
 const r=bilan(x),reste=r.L.length-r.vus.length;let t,s,non=0;
 if(r.graves.length){non=1;t="N'achetez pas";s="Défaut grave : "+r.graves.map(([q])=>q[1].toLowerCase()).join(", ")+"."}
 else if(!r.vus.length){t=x.p?E(x.p):"À contrôler";s=x.p?"Prix demandé. Commencez par les papiers.":"Commencez par les papiers."}
 else if(!x.p){t=E(r.frais);s="de frais à prévoir. Notez le prix demandé pour obtenir votre offre."}
 else{t=E(r.offre);s=(r.frais?"à proposer : "+E(x.p)+" demandés, moins "+E(r.frais)+" de frais.":"Aucun frais trouvé : le prix demandé se discute sur le marché, pas sur l'état.")}
 if(reste&&r.vus.length)s+=" Encore "+reste+" point"+(reste>1?"s":"")+" à voir.";
 const h=el(`<div class="haut"><div class="l1"><h1>${e(x.n)}</h1><button class="nu">Modifier</button></div><div class="v ${non?"non":""}"><b>${t}</b><span>${e(s)}</span></div><div class="jauge"><i style="width:${r.vus.length/r.L.length*100}%"></i></div></div>`);
 h.querySelector("button").onclick=()=>Kit.fiche("Cette visite",[...champs,{nom:"s",label:"Supprimer cette visite",type:"checkbox"}],{...x},v=>{if(v.s){const a=JSON.stringify(d.v);d.v.l=d.v.l.filter(y=>y!==x);d.v.k=0;sauve();return Kit.mot("Visite supprimée","Annuler",()=>{d.v=JSON.parse(a);sauve()})}Object.assign(x,{n:v.n,t:v.t,p:v.p||0});sauve()});
 const c=[h];let rub="";for(const[q,i]of r.L){if(q[0]!==rub)c.push(el(`<h2>${e(rub=q[0])}</h2>`));const z=x.e[i],w=el(`<div class="p"><div><b>${e(q[1])}</b><small>${e(q[2])}</small></div><div class="c" role="group" aria-label="${e(q[1])}"><button class="a ${z?.[0]===1?"on":""}">Bon</button><button class="b ${z?.[0]===2?"on":""}">Frais</button><button class="g ${z?.[0]===3?"on":""}">Grave</button></div>${z?.[0]===2?`<button class="f">${z[1]?E(z[1])+" à prévoir, corriger":"Noter le coût"}</button>`:""}</div>`);
  const cout=()=>Kit.fiche(q[1],[{nom:"c",label:"Frais à prévoir, en euros",type:"number"}],{c:x.e[i][1]||null},v=>{x.e[i][1]=v.c||0;sauve()});
  w.querySelectorAll(".c button").forEach((b,k)=>b.onclick=()=>{if(x.e[i]?.[0]===k+1)delete x.e[i];else{x.e[i]=[k+1,k===1?q[3]:0]}sauve();if(k===1&&x.e[i]&&!q[3])cout()});const f=w.querySelector(".f");if(f)f.onclick=cout;c.push(w)}
 const b=el('<div class="b"><button class="fort">Copier le bilan</button><button>Nouvelle visite</button></div>');b.children[0].onclick=async()=>{const y=[x.n,x.p?"Prix demandé : "+E(x.p):"",non?t+". "+s:"Offre : "+(x.p?E(r.offre):"prix à noter"),...r.L.filter(([,i])=>x.e[i]?.[0]>1).map(([q,i])=>"- "+q[1]+" : "+(x.e[i][0]===3?"défaut grave":E(x.e[i][1])))].filter(Boolean).join("\\n");try{await navigator.clipboard.writeText(y);Kit.mot("Bilan copié")}catch{Kit.mot("Copie refusée ici")}};b.children[1].onclick=nouvelle;c.push(b);
 if(d.v.l.length>1){c.push(el("<h2>Autres visites</h2>"));d.v.l.forEach((y,k)=>{if(y===x)return;const o=bilan(y),w=el(`<div class="p"><div><b>${e(y.n)}</b><small>${o.graves.length?"Défaut grave":y.p?"Offre "+E(o.offre)+", demandé "+E(y.p):"Prix à noter"}</small></div><button class="nu">Ouvrir</button></div>`);w.querySelector("button").onclick=()=>{d.v.k=k;sauve();scrollTo(0,0)};c.push(w)})}
 c.push(el('<p class="note">Frais estimés : corrigez-les avec un devis. Ne payez rien avant d\\'avoir vu le véhicule et ses papiers. Un doute sur le moteur ou le cadre : faites-le voir par un garage, ou laissez-le.</p>'));m.replaceChildren(...c)}
dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        v = json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("occasions") or "{}")
    except (OSError, ValueError, AttributeError):
        v = {}
    return {"l": v.get("l") or [], "k": v.get("k") or 0}


def visit_page(kind=None, name=None, price=None):
    """Ouvre la page de visite ; ajoute une visite si le véhicule ou son prix est donné."""
    import studio
    v = lire()
    if kind in ("moto", "voiture") and (name or price):
        n = re.sub(r"\s+", " ", str(name or "")).strip()[:60] or kind.capitalize()
        try:
            p = max(0, min(500000, int(float(str(price or 0).replace(" ", "").replace(",", ".")))))
        except ValueError:
            p = 0
        a = next((i for i, x in enumerate(v["l"]) if x["n"].lower() == n.lower() and x.get("p") == p), None)
        if a is None:
            v["l"].insert(0, {"n": n, "t": kind[0], "p": p, "e": {}})
            a = 0
        v["k"] = a
        f = _fichier()
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"occasions": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__P__", json.dumps(POINTS, ensure_ascii=False))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[occasion] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def direct(q):
    """« Quelles questions poser avant d'acheter une moto d'occasion ? »"""
    import brain
    moto = bool(re.search(r"\b(?:moto|scooter)\b", q))
    m = re.search(r"\b(\d{3,6}|\d{1,3} \d{3}) ?(?:euros?|€)", q)
    brain._cartes("visit_page", visit_page("moto" if moto else "voiture", None, m[1].replace(" ", "") if m else None))
    return ("La fiche de visite est ouverte, monsieur : cochez chaque point devant le vendeur, elle calcule votre offre.\nAu téléphone, avant de vous déplacer :\n"
            "- Depuis quand l'avez-vous, et pourquoi la vendez-vous ?\n- La carte grise est-elle à votre nom ?\n- A-t-elle eu une chute ou un accident ? Qui a réparé ?\n- Avez-vous les factures, et le lien HistoVec ?\n"
            + ("- De quand datent les pneus, le kit chaîne et la dernière vidange ?\n- Contrôle technique : de quelle date ? Obligatoire au-delà de 5 ans.\n" if moto else "- Courroie de distribution : faite quand, avec quelle facture ?\n- Contrôle technique de moins de 6 mois : quelles défaillances ?\n")
            + "- Pouvez-vous laisser le moteur froid jusqu'à ma visite ?\n- Un essai est-il possible ?\nRéponse vague sur les papiers ou l'accident : passez au suivant.")


def bilan():
    v = lire()["l"]
    return f"{len(v)} véhicule{'s' if len(v) > 1 else ''} visité{'s' if len(v) > 1 else ''}, dernier : {v[0]['n']}." if v else "Aucune visite."


S = {"type": "string"}
SPECS = [("visit_page", "Fiche de visite d'une moto ou d'une voiture d'occasion que l'utilisateur veut acheter : points à contrôler, frais, offre calculée.",
          {"type": "object", "properties": {"kind": {"type": "string", "enum": ["moto", "voiture"]}, "name": {**S, "description": "Marque, modèle et année, s'il les a dits"}, "price": {"type": "integer", "description": "Prix demandé en euros, s'il l'a dit"}}, "required": ["kind"]})]
FUNCS = {"visit_page": visit_page}
DANGEROUS = set()
