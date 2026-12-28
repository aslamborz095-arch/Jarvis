"""Fiches de révision : question d'un côté, réponse de l'autre ; les fiches ratées reviennent, les sues s'espacent (1, 3, 7, 16, 35 jours)."""
import html, json, re, time


def controle(cartes):
    if isinstance(cartes, str):
        try:
            cartes = json.loads(cartes)
        except ValueError:
            return "Fiches illisibles : liste d'objets question, reponse."
    out, vues = [], set()
    for c in cartes or []:
        if not isinstance(c, dict):
            return "Chaque fiche a une question et une réponse."
        q, r = (re.sub(r"[ \t]+", " ", str(c.get(k) or "")).strip() for k in ("question", "reponse"))
        if not q or not r:
            return "Chaque fiche a une question et une réponse."
        if q.lower() not in vues:
            vues.add(q.lower()); out.append([q[:240], r[:500]])
    return out[:60] if len(out) >= 3 else "Il faut au moins trois fiches différentes."


def relit(cs):
    """Deuxième lecture : les fiches dont la réponse est fausse ou douteuse sont retirées."""
    import evolve
    try:
        r = evolve._llm("Contrôle ces fiches de révision (France). Réponds UNIQUEMENT par les numéros des fiches dont la réponse contient une erreur de fait, séparés par des virgules, ou 0 si tout est exact.\n\n"
                        + "\n".join(f"{i}. {q} → {a}" for i, (q, a) in enumerate(cs, 1)), 120) or ""
    except Exception:
        return cs
    if not re.match(r"^\s*\d+(?:\s*,\s*\d+)*\s*\.?\s*$", r):
        return cs
    faux = {int(x) for x in re.findall(r"\d+", r)}
    return [c for i, c in enumerate(cs, 1) if i not in faux]


PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__T__</title><style>
body{padding:22px 20px 40px;min-height:0}main{max-width:660px}h1{font-size:clamp(20px,3.6vw,25px);line-height:1.25}.haut{display:flex;justify-content:space-between;gap:16px;color:var(--doux);margin:12px 0 8px;font-variant-numeric:tabular-nums}.jauge{margin-bottom:18px}
.face{display:flex;flex-direction:column;justify-content:center;width:100%;min-height:230px;padding:24px;border-radius:var(--r);text-align:left;font:400 18px/1.5 var(--texte);white-space:pre-line;align-items:flex-start}.face b{font:600 clamp(20px,3.8vw,25px)/1.35 var(--titre);text-wrap:balance}.face small{font-size:15px;margin-top:16px}.face p{margin-top:16px;padding-top:16px;border-top:1px solid var(--trait);width:100%}
.face:active{transform:none}.deux{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:14px}.deux button{min-height:52px;font-size:16px}.fin h2{font-size:23px;margin-bottom:8px}.fin p{margin-bottom:20px;color:var(--doux)}
</style></head><body data-theme="nuit"><main><h1>__T__</h1><div class="haut"><span id="n"></span><span id="s"></span></div><div class="jauge"><i id="j"></i></div><div id="z"></div></main><script>
const L=__L__,d=Kit.memo("fiches",{}),P=[0,1,3,7,16,35],el=(t,x,c)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;if(c)e.className=c;return e},$=s=>document.querySelector(s);
const plus=n=>{const x=new Date();x.setDate(x.getDate()+n);return Kit.auj(x)},etat=q=>d.v[q]||{b:0,le:""},due=c=>etat(c[0]).le<=Kit.auj();let file=[],total=0,vu=false,touches=[],libre=false;
function debut(l,tout){libre=!!tout;file=[...l];total=file.length;pose()}
function entete(){const su=L.filter(c=>etat(c[0]).b>=3).length;$("#n").textContent=file.length?file.length+(file.length>1?" fiches à voir":" fiche à voir"):"Terminé";$("#s").textContent="Acquises : "+su+" sur "+L.length;$("#j").style.width=(total?(total-file.length)/total*100:100)+"%"}
function pose(){vu=false;entete();const z=$("#z");if(!file.length)return fin();const c=file[0],f=el("button",null,"face");f.append(el("b",c[0]),el("small","Répondez dans votre tête, puis touchez la fiche."));f.onclick=montre;touches=[];z.replaceChildren(f);f.focus({preventScroll:true})}
function montre(){if(vu||!file.length)return;vu=true;const c=file[0],f=el("div",null,"face carte");f.append(el("b",c[0]),el("p",c[1]));const r=el("div",null,"deux"),a=el("button","À revoir"),b=el("button","Je savais","fort");a.onclick=()=>note(0);b.onclick=()=>note(1);r.append(a,b);touches=[a,b];$("#z").replaceChildren(f,r);b.focus({preventScroll:true})}
function note(ok){const c=file.shift(),e=etat(c[0]);if(ok){if(!c.r&&(!libre||due(c))){const b=Math.min(5,e.b+1);d.v[c[0]]={b,le:plus(P[b])}}else if(c.r)d.v[c[0]]={b:1,le:plus(1)}}else{d.v[c[0]]={b:0,le:Kit.auj()};const k=[...c];k.r=1;file.splice(Math.min(3,file.length),0,k)}d.garder();pose()}
function fin(){const z=$("#z"),f=el("div",null,"fin"),ds=L.map(c=>etat(c[0]).le).filter(x=>x>Kit.auj()).sort(),n=ds.filter(x=>x===ds[0]).length;f.append(el("h2","Terminé pour aujourd'hui"),el("p",ds.length?"Prochaine révision : "+(ds[0]===plus(1)?"demain":new Date(ds[0]+"T12:00").toLocaleDateString("fr-FR",{weekday:"long",day:"numeric",month:"long"}))+", "+n+(n>1?" fiches.":" fiche."):""));const b=el("button","Tout revoir maintenant");b.onclick=()=>debut(L,true);f.append(b);z.replaceChildren(f)}
addEventListener("keydown",e=>{if(vu&&(e.key==="1"||e.key==="2"))touches[e.key-1]?.click()});debut(L.filter(due));
</script></body></html>"""


def papier(titre, cs):
    e = html.escape
    return f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><title>{e(titre)}</title><style>@page{{size:A4;margin:15mm}}*{{box-sizing:border-box;margin:0;padding:0}}body{{font:11pt/1.45 "Segoe UI",sans-serif;color:#1a1d1f}}h1{{font-size:20pt;margin-bottom:12pt}}table{{width:100%;border-collapse:collapse}}td{{vertical-align:top;padding:7pt 10pt 7pt 0;border-top:.6pt solid #c9ced1;width:55%;white-space:pre-line}}td:first-child{{width:45%;font-weight:600}}tr{{break-inside:avoid}}</style></head><body><h1>{e(titre)}</h1><table>{"".join(f"<tr><td>{e(q)}</td><td>{e(a)}</td></tr>" for q, a in cs)}</table></body></html>"""


def create_flashcards(title: str, cards: list, relu: bool = False):
    import creator, docmaker, mentale, studio
    cs = controle(cards)
    if isinstance(cs, str):
        return cs
    if (faute := mentale.accents(title + str(cs))):
        return faute
    tout, cs = len(cs), cs if relu is True else relit(cs)
    if len(cs) < max(3, tout / 2):
        return "Trop de réponses douteuses à la relecture : refais ces fiches avec des faits certains."
    titre = title.strip()[:80] or "Fiches de révision"
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / f"{creator._slug('Fiches ' + re.sub(r'(?i)^fiches?(?: de révision)?\s*(?:pour (?:le |la |les )?|:|sur )?', '', titre))[:55]}-{time.strftime('%Y%m%d-%H%M%S')}.html"
    p.write_text(studio.avec_kit(PAGE.replace("__T__", html.escape(titre)).replace("__L__", json.dumps(cs, ensure_ascii=False).replace("<", "\\u003c"))), encoding="utf-8")
    try:
        docmaker.imprime(papier(titre, cs), p.with_suffix(".pdf"))
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[fiches] {type(e).__name__} {e}", flush=True)
    return f"Fiches créées : {p}"


# Fiches relues à la main (l'IA confondait recyclage et remise à niveau, 28/12). 2 : seulement pour le chef d'équipe.
SSIAP = [
    (2, "Quelles conditions pour entrer en formation SSIAP 2 ?", "SSIAP 1 valide, 1 607 heures d'exercice comme agent dans les 24 derniers mois, secourisme à jour (SST ou PSC1)."),
    (2, "Quelle durée pour la formation SSIAP 2 ?", "70 heures, hors examen."),
    (2, "Quel est le rôle du chef d'équipe SSIAP 2 ?", "Encadrer les agents, organiser les rondes et les plannings, former l'équipe, diriger l'intervention et accueillir les secours."),
    (2, "Que doit contenir une consigne donnée à un agent ?", "Qui fait quoi, où, quand, avec quel matériel, et à qui rendre compte. Puis la faire reformuler."),
    (2, "Que dit le chef d'équipe aux pompiers à leur arrivée ?", "Lieu exact du feu, ce qui brûle, personnes en danger ou manquantes, actions déjà faites, coupures, accès et plans."),
    (0, "Recyclage SSIAP : quand et combien d'heures (niveaux 1 et 2) ?", "Tous les trois ans, 14 heures. Date dépassée : remise à niveau de 21 heures."),
    (0, "Qu'est-ce que la levée de doute ?", "Aller vérifier sur place, sans délai, la réalité d'une alarme avant la fin de la temporisation."),
    (0, "Alarme restreinte ou alarme générale ?", "Restreinte : prévient seulement le poste de sécurité ou le personnel désigné. Générale : ordonne l'évacuation au public."),
    (0, "Qu'est-ce que l'alarme générale sélective ?", "Une alarme limitée au personnel, utilisée notamment à l'hôpital, où les patients ne peuvent pas évacuer seuls."),
    (0, "De quoi se compose un SSI de catégorie A ?", "Un système de détection incendie (SDI) et un système de mise en sécurité incendie (SMSI)."),
    (0, "À quoi sert le CMSI ?", "Centralisateur de mise en sécurité incendie : il commande le compartimentage, le désenfumage et l'évacuation."),
    (0, "Qu'est-ce qu'un DAS ? Donne des exemples.", "Dispositif actionné de sécurité : porte coupe-feu, clapet, volet ou exutoire de désenfumage."),
    (0, "Tableau incendie : voyant rouge ou voyant jaune ?", "Rouge : alarme feu. Jaune : dérangement ou défaut, à signaler et à faire réparer."),
    (0, "À quoi sert le désenfumage ?", "Évacuer fumées et gaz chauds : garder les chemins visibles et respirables, limiter la propagation, aider les secours."),
    (0, "À quoi sert le compartimentage ?", "Retenir le feu et les fumées dans une zone, avec murs, portes et clapets coupe-feu."),
    (0, "Quand faut-il un permis de feu ?", "Avant tout travail par point chaud : soudure, meulage, découpe. Zone surveillée au moins deux heures après la fin."),
    (0, "Que trouve-t-on dans le registre de sécurité ?", "Vérifications techniques, travaux, consignes, formations et exercices, visites de la commission."),
    (0, "À quoi sert la main courante ?", "Noter dans l'ordre et à l'heure exacte prises de poste, rondes, alarmes, anomalies et interventions."),
    (0, "Que fait la commission de sécurité ?", "Elle visite et donne un avis, favorable ou défavorable. Le maire décide de l'ouverture ou de la fermeture."),
    (0, "Les trois éléments du triangle du feu ?", "Combustible, comburant, énergie d'activation."),
    (0, "Les classes de feu ?", "A : solides. B : liquides. C : gaz. D : métaux. F : huiles de cuisson."),
    (0, "Quel extincteur sur un feu électrique ?", "CO2. Couper le courant dès que possible."),
    (0, "Les catégories d'ERP selon l'effectif ?", "1re : plus de 1 500. 2e : 701 à 1 500. 3e : 301 à 700. 4e : 300 et moins. 5e : sous le seuil du type."),
    (0, "À partir de quelle hauteur un immeuble est-il un IGH ?", "Plancher bas du dernier niveau à plus de 50 m pour l'habitation, plus de 28 m pour les autres."),
    (0, "Hôpital : que fait-on des patients d'abord ?", "Transfert horizontal vers la zone voisine, derrière une porte coupe-feu. L'évacuation totale vient en dernier."),
    (0, "Que dire en appelant le 18 ou le 112 ?", "Qui, où, quoi, combien de victimes, risques particuliers, accès. Ne pas raccrocher le premier."),
]


def ssiap(m):
    """« Fais-moi des fiches pour le SSIAP 2 » : paquet relu, sans IA."""
    import brain
    n = 1 if re.search(r"ssiap ?1\b", m.string) else 2
    r = create_flashcards(f"SSIAP {n}", [{"question": q, "reponse": a} for k, q, a in SSIAP if k in (0, n)], relu=True)
    brain._cartes("create_flashcards", r)
    f = brain.fichier_cree(r)
    return f + " Dix minutes par jour suffisent : les fiches ratées reviennent, les autres s'espacent." if f else r


S = {"type": "string"}
SPECS = [("create_flashcards", "Crée des fiches de révision (flashcards) à retourner, affichées tout de suite : les ratées reviennent, les sues s'espacent dans le temps ; PDF à imprimer. Pour « fais-moi des fiches », « aide-moi à mémoriser », vocabulaire, examen. 12 à 20 fiches si le nombre n'est pas dit ; question précise, réponse de 1 à 25 mots, faits certains seulement.",
          {"type": "object", "properties": {"title": S, "cards": {"type": "array", "items": {"type": "object", "properties": {"question": S, "reponse": S}, "required": ["question", "reponse"]}}}, "required": ["title", "cards"]})]
FUNCS = {"create_flashcards": create_flashcards}
DANGEROUS = set()
