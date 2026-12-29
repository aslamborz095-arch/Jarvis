"""Aide à la décision : deux à quatre options notées critère par critère ; l'utilisateur note, la page calcule et dit ce qui pèse vraiment.
« Aide-moi à choisir entre … » donnait deux phrases tranchées par l'IA ; « compare trois offres », trois offres inventées (29/12)."""
import json, re

THEMES = (
    ("emploi", r"travail|emploi|poste|offre|hopital|suisse|entreprise|metier|cdi|cdd|patron|employeur|securite|mission",
     ["Argent qui reste après logement et santé", "Horaires et nuits", "Stabilité du contrat", "Intérêt du travail", "Évolution possible", "Trajet ou logement", "Proches et vie privée"]),
    ("achat", r"acheter|garder|voiture|moto|telephone|imprimante|ordinateur|camera|casque|appareil|modele|neuf|occasion|vendre",
     ["Prix total, frais compris", "Fiabilité", "Coût d'entretien", "Répond à mon besoin réel", "Plaisir à l'utiliser", "Valeur à la revente"]),
    ("logement", r"appartement|studio|maison|colocation|louer|quartier|demenager",
     ["Loyer et charges", "Trajet jusqu'au travail", "Calme pour dormir", "Surface et état", "Quartier et commerces"]),
    ("projet", r"projet|niche|ebook|livre|roman|boutique|appli|formation|video|etsy|coaching",
     ["Revenu possible dans six mois", "Argent à avancer", "Temps par semaine", "Envie de le faire longtemps", "Première vente rapide", "Risque si ça rate"]),
)
DEFAUT = ["Coût", "Temps demandé", "Envie réelle", "Risque", "Effet dans un an"]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__T__</title><style>
body{padding:24px 20px 60px}main{max-width:900px}h1{font:500 16px/1.4 var(--texte);letter-spacing:0;color:var(--doux);margin-bottom:10px}.gros{font:600 clamp(28px,5.4vw,42px)/1.14 var(--titre);letter-spacing:-.02em;text-wrap:balance}.dit{color:var(--doux);margin:8px 0 24px}
.b{display:grid;grid-template-columns:minmax(90px,190px) minmax(0,1fr) 44px;gap:4px 14px;align-items:center;padding:6px 0;font-size:16px}.b i{display:block;height:14px;border-radius:7px;background:var(--trait);overflow:hidden}.b i u{display:block;height:100%;border-radius:7px;background:var(--doux);transition:width .35s}.b.un{font-weight:650}.b.un u{background:var(--accent)}.b span:last-child{text-align:right;font-variant-numeric:tabular-nums}
.c{border-top:1px solid var(--trait);padding:16px 0 12px}.c:first-child{margin-top:26px}.t{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:4px 16px;margin-bottom:6px}.t b{font-size:18px;font-weight:620}.p{display:flex;align-items:center}.p button{min-height:36px;padding:0 10px;font-size:14px;border:0;background:none;color:var(--doux);border-radius:8px}.p button[aria-pressed=true]{color:var(--encre);background:color-mix(in srgb,var(--encre) 10%,transparent)}
.n{display:grid;grid-template-columns:minmax(90px,190px) auto minmax(0,1fr);gap:4px 14px;align-items:center;min-height:46px;font-size:16px}.n>span:last-child{color:var(--doux);font-size:14px}.r{display:flex;gap:4px}.r button{width:38px;min-height:38px;padding:0;border-radius:50%;font-size:15px;color:var(--doux);font-variant-numeric:tabular-nums}.r button.on{background:var(--accent);border-color:var(--accent);color:var(--sur)}
.f{display:flex;flex-wrap:wrap;gap:8px;margin-top:20px;border-top:1px solid var(--trait);padding-top:18px}@media(max-width:560px){.n{grid-template-columns:minmax(0,1fr) auto}.n>span:first-child{grid-column:1/3;margin-top:6px}.n>span:last-child{text-align:right}.n .r{grid-column:1}.b{grid-template-columns:minmax(0,1fr) 44px}.b i{grid-column:1/3;order:3}}@media print{.p button:not([aria-pressed=true]),.f{display:none!important}.r button:not(.on){visibility:hidden}}
</style></head><body data-theme="nuit"><main><h1>__T__</h1><div id="h"></div><div id="l"></div><div class="f"><button id="ac">Ajouter un critère</button><button id="ao">Ajouter un choix</button><button class="nu" id="mo">Renommer ou retirer</button></div></main><script>
const D=__D__,d=Kit.memo("choix",{o:D.o,c:D.c.map(n=>({n,p:2,v:{}}))}),$=Kit.$,el=Kit.el,e=Kit.esc,MOT=["","mauvais","faible","correct","bon","excellent"],POIDS=["","Peu","Important","Décisif"],K=[0,1,2,4];
const plein=c=>d.v.o.every((_,i)=>c.v[i]),pts=(L,f)=>d.v.o.map((_,i)=>{const s=L.reduce((a,c)=>a+K[f?f(c):c.p],0);return s?L.reduce((a,c)=>a+K[f?f(c):c.p]*(c.v[i]-1)/4,0)/s*100:0}),tete=P=>P.indexOf(Math.max(...P)),sauve=()=>{d.garder();dessine()},min=s=>s[0].toLowerCase()+s.slice(1);
function verdict(){const L=d.v.c.filter(plein),N=d.v.c.length,P=pts(L),q=[...P].sort((a,b)=>b-a),i=tete(P);if(!L.length)return{t:"Notez chaque choix, de 1 à 5",s:"Le résultat se calcule à mesure. Réglez aussi l'importance de chaque critère : c'est elle qui décide.",P,i:-1};
 const reste=N-L.length,ec=q[0]-q[1],fin=reste?` Encore ${reste} critère${reste>1?"s":""} à noter.`:"";if(L.length<Math.min(3,N))return{t:"Continuez : trop tôt pour conclure",s:"Il faut au moins trois critères notés."+fin,P,i:-1};
 if(ec<4)return{t:"Presque à égalité",s:"Vos notes ne départagent pas. Demandez-vous lequel vous regretteriez de ne pas avoir pris, puis montez ce critère à « Décisif »."+fin,P,i:-1};
 const k=q.length>1?P.indexOf(q[1]):0,k2=k===i?P.lastIndexOf(q[1]):k,g=[...L].sort((a,b)=>K[b.p]*(b.v[i]-b.v[k2])-K[a.p]*(a.v[i]-a.v[k2])),pour=g.filter(c=>c.v[i]>c.v[k2]).slice(0,2).map(c=>min(c.n)),contre=g.filter(c=>c.v[i]<c.v[k2]).slice(-1).map(c=>min(c.n)),fragile=L.find(c=>c.p>1&&tete(pts(L,x=>x===c?1:x.p))!==i);
 return{t:d.v.o[i]+(ec<12?" passe devant, de peu":ec<30?" passe devant":" l'emporte nettement"),s:(pour.length?"Ce qui fait la différence : "+pour.join(", puis ")+". ":"")+(contre.length?"Son point faible : "+contre[0]+". ":"")+(fragile?`Attention, si « ${min(fragile.n)} » comptait peu, le résultat changerait.`:reste?"":"Le résultat tient même si un critère compte moins.")+fin,P,i}}
function dessine(){const R=verdict(),V=d.v,note=V.c.some(plein);$("#h").innerHTML=`<div class="gros">${e(R.t)}</div><p class="dit">${e(R.s)}</p>`+(note?V.o.map((o,i)=>`<div class="b ${i===R.i?"un":""}"><span>${e(o)}</span><i><u style="width:${R.P[i]}%"></u></i><span>${Math.round(R.P[i])}</span></div>`).join(""):"");
 $("#l").replaceChildren(...V.c.map(c=>{const k=el(`<div class="c"><div class="t"><b>${e(c.n)}</b><div class="p" role="group" aria-label="Importance"></div></div></div>`);k.querySelector(".p").append(...[1,2,3].map(p=>{const b=el(`<button aria-pressed="${c.p===p}">${POIDS[p]}</button>`);b.onclick=()=>{c.p=p;sauve()};return b}));
  V.o.forEach((o,i)=>{const n=el(`<div class="n"><span>${e(o)}</span><div class="r" role="group" aria-label="Note de ${e(o)}"></div><span>${MOT[c.v[i]||0]}</span></div>`);n.querySelector(".r").append(...[1,2,3,4,5].map(x=>{const b=el(`<button class="${c.v[i]===x?"on":""}" aria-label="${x}, ${MOT[x]}">${x}</button>`);b.onclick=()=>{c.v[i]===x?delete c.v[i]:c.v[i]=x;sauve()};return b}));k.append(n)});return k}))}
$("#ac").onclick=()=>Kit.fiche("Nouveau critère",[{nom:"n",label:"Ce qui compte pour vous",requis:1}],{},x=>{d.v.c.push({n:x.n,p:2,v:{}});sauve()});
$("#ao").onclick=()=>d.v.o.length>3?Kit.mot("Quatre choix au plus : au-delà, éliminez d'abord."):Kit.fiche("Nouveau choix",[{nom:"n",label:"Nom",requis:1}],{},x=>{d.v.o.push(x.n);sauve()});
$("#mo").onclick=()=>Kit.fiche("Renommer ou retirer",[...d.v.o.map((o,i)=>({nom:"o"+i,label:"Choix "+(i+1)})),...d.v.c.map((c,i)=>({nom:"c"+i,label:"Critère "+(i+1)+" (vide : retiré)"}))],Object.fromEntries([...d.v.o.map((o,i)=>["o"+i,o]),...d.v.c.map((c,i)=>["c"+i,c.n])]),x=>{const a=JSON.stringify(d.v);d.v.o.forEach((o,i)=>{d.v.o[i]=(x["o"+i]||"").trim()||o});d.v.c.forEach((c,i)=>{c.n=(x["c"+i]||"").trim()});d.v.c=d.v.c.filter(c=>c.n);sauve();Kit.mot("Modifié","Annuler",()=>{d.v=JSON.parse(a);sauve()})});dessine();
</script></body></html>"""


def criteres(texte):
    from toolbox import plain
    q = plain(texte)
    return next((c for _, rx, c in THEMES if re.search(rf"\b(?:{rx})", q)), DEFAUT)


def _propre(x, n=60):
    x = re.sub(r"\s+", " ", re.sub(r"[*<>{}\\]", "", str(x or ""))).strip(" .,;:!?«»\"")
    x = re.sub(r"^(?:de |d')(?=\w+(?:er|ir|re)\b)", "", x, flags=re.I)
    return (x[:1].upper() + x[1:])[:n].strip()


def create_decision(options: list, criteria: list = None, title: str = ""):
    """Page où l'utilisateur note ses choix. Aucune note ni fait n'est rempli à sa place."""
    import html, studio
    if isinstance(options, str):
        options = re.split(r"\s*(?:;|\n|\|)\s*", options)
    o = list(dict.fromkeys(filter(None, (_propre(x if not isinstance(x, dict) else x.get("name") or x.get("nom")) for x in options or []))))[:4]
    if len(o) < 2:
        return "Il me faut au moins deux choix à comparer."
    c = list(dict.fromkeys(filter(None, (_propre(x if not isinstance(x, dict) else x.get("name") or x.get("nom")) for x in criteria or []))))[:9]
    if len(c) < 3:
        c = criteres(" ".join(o) + " " + title)
    t = _propre(title, 90) or (" ou ".join([", ".join(o[:-1]), o[-1][:1].lower() + o[-1][1:]]) + " ?")
    nom = re.sub(r'[\\/:*?"<>|]', "", t).strip(" .")[:70] or "Choix"
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p, n = studio.APPS / f"Choix - {nom}.html", 2
    while p.exists():      # un choix déjà noté n'est jamais écrasé
        p, n = studio.APPS / f"Choix - {nom} ({n}).html", n + 1
    d = json.dumps({"o": o, "c": c}, ensure_ascii=False).replace("<", "\\u003c")
    p.write_text(studio.avec_kit(PAGE.replace("__T__", html.escape(t)).replace("__D__", d)), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[choix] vignette : {type(e).__name__} {e}", flush=True)
    return f"Appli créée : {p}"


NB = {"deux": 2, "trois": 3, "quatre": 4, "2": 2, "3": 3, "4": 4}


def direct(m):
    """« Aide-moi à choisir entre A et B », « compare trois offres d'emploi »."""
    import brain, instant
    q = instant.SOURCE.t if getattr(instant.SOURCE, "t", "") else m.string
    x = re.search(r"\bentre\s+(.+)$", q.strip(" ?.!"), re.I)
    if x:
        o = re.split(r"\s*,\s*(?:et |ou )?|\s+(?:et|ou)\s+", x[1])
        if not 2 <= len(o) <= 4 or any(not 2 < len(y) <= 60 for y in o) or re.fullmatch(r"(?i)(?:les? )?(?:deux|trois|2|3)(?: \w+)?", o[0]):
            return None
        r = [re.sub(r"^(?:de |d')(?=\w+(?:er|ir|re)\b)", "", y.strip(), flags=re.I) for y in o]
        titre = ", ".join(r[:-1]) + " ou " + r[-1] + " ?"
    else:
        k = re.search(r"\b(deux|trois|quatre|[234])\b", m.string)
        quoi = re.search(r"\b(offres?|appartements?|voitures?|motos?|studios?|telephones?|projets?)\b", m.string)[1].rstrip("s")
        o, titre = [f"{quoi.capitalize().replace('Telephone', 'Téléphone')} {'ABCD'[i]}" for i in range(NB[k[1]] if k else 3)], {"offre": "Quelle offre d'emploi choisir ?", "appartement": "Quel appartement choisir ?", "studio": "Quel studio choisir ?", "voiture": "Quelle voiture choisir ?", "moto": "Quelle moto choisir ?", "projet": "Quel projet choisir ?"}.get(quoi, "Quel téléphone choisir ?")
    r = create_decision(o, title=titre)
    if not r.startswith("Appli créée"):
        return None
    brain._cartes("create_decision", r)
    return ("Votre comparateur est ouvert, monsieur. Notez chaque choix de 1 à 5 et dites ce qui est décisif : le résultat se calcule, avec ce qui fait la différence.\n"
            + ("" if x else "Renommez les choix avec leur vrai nom. ") + "Je n'ai rien noté à votre place.")


L = {"type": "array", "items": {"type": "string"}}
SPECS = [("create_decision", "Crée un comparateur interactif pour prendre une décision : 2 à 4 choix, critères pondérés que l'utilisateur note lui-même, résultat calculé. Pour « aide-moi à choisir », « j'hésite entre ». "
          "options = les choix nommés par l'utilisateur ; criteria = 4 à 8 critères concrets de sa situation.", {"type": "object", "properties": {"options": L, "criteria": L, "title": {"type": "string"}}, "required": ["options"]})]
FUNCS = {"create_decision": create_decision}
DANGEROUS = set()
