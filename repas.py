"""Menus de la semaine : une page unique dans Applis. L'IA proposait de les faire au lieu de les faire (29/12).
Une cuisson le soir, le même plat le lendemain midi. Protéines calculées sur les quantités crues ; aucun objectif de calories ni de poids."""
import hashlib, json, math, pathlib, random, re

NOM = "Mes-menus.html"
JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
# aliment (noms de courses.CAT) : protéines pour 100 g crus, grammes par unité achetée, unité écrite dans la liste de courses
ALIM = {"Poulet": (23, 0, ""), "Dinde": (23, 0, ""), "Steaks hachés": (21, 125, ""), "Thon": (26, 100, "boîtes"), "Sardines": (24, 95, "boîtes"), "Saumon": (20, 125, "pavés"), "Œufs": (12, 55, ""), "Riz": (7.5, 0, ""), "Pâtes": (12, 0, ""), "Semoule": (12, 0, ""), "Lentilles": (24, 0, ""),
        "Pois chiches": (8, 265, "boîtes"), "Haricots rouges": (8, 255, "boîtes"), "Pommes de terre": (2, 0, ""), "Flocons d'avoine": (13, 0, ""), "Pain": (9, 400, ""), "Fromage blanc": (7.5, 0, ""), "Lait": (3.3, 0, "l"), "Fromage râpé": (27, 0, ""), "Amandes": (21, 0, ""), "Beurre de cacahuète": (25, 350, "pots"),
        "Légumes surgelés": (2.5, 0, ""), "Brocoli": (3, 400, ""), "Carottes": (.8, 0, ""), "Tomates": (.9, 0, ""), "Courgettes": (1.2, 0, ""), "Champignons": (2.5, 0, ""), "Oignons": (1.1, 0, ""), "Bananes": (1.1, 0, ""), "Pommes": (.3, 0, ""), "Salade": (1.2, 250, ""), "Sauce tomate": (1.5, 400, "pots"), "Avocats": (2, 150, "")}
MATIN = {"Flocons d'avoine, fromage blanc, banane": {"Flocons d'avoine": 80, "Fromage blanc": 200, "Bananes": 120}, "Œufs brouillés, pain, pomme": {"Œufs": 165, "Pain": 80, "Pommes": 150},
         "Porridge au lait, beurre de cacahuète, banane": {"Flocons d'avoine": 80, "Lait": 250, "Beurre de cacahuète": 20, "Bananes": 120}, "Tartines avocat et œufs": {"Pain": 80, "Avocats": 75, "Œufs": 110}}
COLLATION = {"Fromage blanc et amandes": {"Fromage blanc": 200, "Amandes": 25}, "Tartine beurre de cacahuète, banane": {"Pain": 50, "Beurre de cacahuète": 20, "Bananes": 120}, "Deux œufs durs, une pomme": {"Œufs": 110, "Pommes": 150}, "Pomme et amandes": {"Pommes": 150, "Amandes": 30}}
PLATS = {"Poulet, riz, brocoli": (25, {"Poulet": 150, "Riz": 90, "Brocoli": 200}), "Chili de bœuf et haricots rouges": (35, {"Steaks hachés": 125, "Haricots rouges": 125, "Riz": 70, "Sauce tomate": 130, "Oignons": 50}), "Pâtes au thon et tomate": (15, {"Pâtes": 100, "Thon": 100, "Sauce tomate": 130, "Oignons": 40}),
         "Saumon, pommes de terre, courgettes": (30, {"Saumon": 125, "Pommes de terre": 300, "Courgettes": 200}), "Curry de lentilles et carottes": (35, {"Lentilles": 100, "Carottes": 150, "Riz": 50, "Oignons": 50}), "Dinde, semoule, légumes": (20, {"Dinde": 150, "Semoule": 80, "Légumes surgelés": 200}),
         "Bolognaise": (30, {"Pâtes": 100, "Steaks hachés": 125, "Sauce tomate": 130, "Carottes": 80}), "Poulet au four, pommes de terre, carottes": (50, {"Poulet": 150, "Pommes de terre": 300, "Carottes": 150}), "Pois chiches épicés, semoule, tomates": (20, {"Pois chiches": 200, "Semoule": 70, "Tomates": 200}),
         "Omelette aux champignons, pommes de terre": (25, {"Œufs": 165, "Champignons": 125, "Pommes de terre": 250}), "Riz sauté aux œufs et légumes": (20, {"Riz": 90, "Œufs": 165, "Légumes surgelés": 200}), "Gratin de pâtes au brocoli": (35, {"Pâtes": 90, "Brocoli": 200, "Fromage râpé": 50, "Lait": 100}),
         "Salade de lentilles et sardines": (25, {"Lentilles": 90, "Sardines": 95, "Tomates": 150, "Salade": 60}), "Haricots rouges, riz, avocat": (20, {"Haricots rouges": 200, "Riz": 80, "Avocats": 75, "Tomates": 100})}
VIANDE, POISSON = {"Poulet", "Dinde", "Steaks hachés"}, {"Thon", "Sardines", "Saumon"}
SANS = {"viande": VIANDE, "poisson": POISSON, "boeuf": {"Steaks hachés"}, "volaille": {"Poulet", "Dinde"}, "poulet": {"Poulet"}, "porc": set(), "thon": {"Thon"}, "saumon": {"Saumon"}, "oeufs": {"Œufs"}, "lentilles": {"Lentilles"}, "avocat": {"Avocats"}, "champignons": {"Champignons"}, "brocoli": {"Brocoli"},
        "lait": {"Lait", "Fromage blanc", "Fromage râpé"}, "lactose": {"Lait", "Fromage blanc", "Fromage râpé"}, "laitages": {"Lait", "Fromage blanc", "Fromage râpé"}, "gluten": {"Pâtes", "Semoule", "Pain", "Flocons d'avoine"}, "vegetarien": VIANDE | POISSON}
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mes menus</title><style>
body{padding:24px 20px 60px}main{max-width:760px}h1{font-size:clamp(24px,4vw,30px);margin-bottom:6px}.intro{color:var(--doux);margin-bottom:16px;max-width:60ch}
.jj{display:flex;gap:4px;margin-bottom:20px;overflow-x:auto;scrollbar-width:none}.jj button{position:relative;flex:1;min-width:52px;min-height:46px;padding:0 6px;border:0;background:none;color:var(--doux);font-weight:500;border-bottom:2px solid transparent;border-radius:0}.jj button.on{color:var(--encre);border-color:var(--accent)}.jj .auj::after{content:"";position:absolute;left:50%;bottom:3px;width:5px;height:5px;margin-left:-2.5px;border-radius:50%;background:var(--accent)}
.prot{display:flex;align-items:baseline;gap:10px;margin-bottom:6px}.prot b{font:600 clamp(34px,8vw,46px)/1 var(--titre);letter-spacing:-.02em;font-variant-numeric:tabular-nums}.prot span{color:var(--doux)}.prot{margin-bottom:14px!important}
.r{display:grid;grid-template-columns:104px minmax(0,1fr) auto;gap:4px 16px;align-items:start;border-top:1px solid var(--trait);padding:15px 0}.r em{font-style:normal;color:var(--doux);font-size:15px;padding-top:2px}.r b{font-size:17.5px;font-weight:600;display:block}.r p{color:var(--doux);font-size:15px;margin-top:3px}.r button{min-height:40px;padding:0 10px;font-size:15px}.r mark{background:none;color:var(--accent)}
h2{font-size:18px;margin:34px 0 8px}.ing{columns:2;column-gap:34px;list-style:none;padding:0}.ing li{display:flex;justify-content:space-between;gap:12px;padding:7px 0;border-top:1px solid var(--trait);break-inside:avoid}.ing span{color:var(--doux);font-variant-numeric:tabular-nums}.b{display:flex;flex-wrap:wrap;gap:8px;margin-top:20px}.note{color:var(--doux);font-size:14px;margin-top:16px;max-width:64ch}
@media(max-width:560px){.ing{columns:1}.r{grid-template-columns:minmax(0,1fr) auto}.r em{grid-column:1/3;padding:0}}@media print{.jj,.b,.r button{display:none}}
</style></head><body data-theme="nuit"><main><h1>Mes menus</h1><p class="intro" id="n"></p><div class="jj" id="j"></div><div class="prot" id="p"></div><div id="l"></div><h2>À acheter pour la semaine</h2><ul class="ing" id="i"></ul><div class="b"><button id="v">Copier la liste</button><button class="nu" id="h"></button></div><p class="note">Portions pour une personne active, pesées crues : ajustez à votre faim. Pour remplir votre liste de courses, dites à Jarvis « mets les ingrédients du menu dans ma liste de courses ».</p></main><script>
const A=__A__,M=__M__,J=__J__,d=Kit.memo("menus",{s:[],nuit:false}),$=Kit.$,el=Kit.el,e=Kit.esc,nf=n=>new Intl.NumberFormat("fr-FR",{maximumFractionDigits:1}).format(n),auj=(new Date().getDay()+6)%7;let k=auj;
const quoi=i=>M[[0,2,1,2][i]],ing=(i,n)=>{const x=quoi(i)[n];return x?(Array.isArray(x)?x[1]:x):{}},prot=o=>Object.entries(o).reduce((a,[n,g])=>a+g*A[n][0]/100,0),q=(n,g)=>{const[,u,m]=A[n];return u&&!(g%u)&&n!=="Avocats"?String(g/u)+(m?" "+(g/u>1?m:m.replace(/s$/,"")):""):m==="l"?nf(g/10)+" cl":g+" g"};
const achat=(n,g)=>{const[,u,m]=A[n];if(u){const c=Math.ceil(g/u-.05);return c+(m?" "+(c>1?m:m.replace(/s$/,"")):"")}return m==="l"?nf(Math.ceil(g/500)/2)+" l":g>950?nf(Math.ceil(g/100)/10)+" kg":Math.ceil(g/50)*50+" g"};
function total(){const t={};d.v.s.forEach(j=>j.forEach((n,i)=>Object.entries(ing(i,n)).forEach(([a,g])=>t[a]=(t[a]||0)+g)));return Object.entries(t)}
function dessine(){const S=d.v.s;if(!S.length){$("#n").textContent="Aucun menu. Dites à Jarvis « fais-moi un menu de la semaine ».";for(const x of ["#j","#p","#l","#i"])$(x).replaceChildren();return}
 $("#n").textContent="Un seul plat à cuisiner par jour : ce que vous préparez le soir revient le lendemain midi.";$("#h").textContent=d.v.nuit?"Je travaille de jour":"Je travaille de nuit";
 $("#j").replaceChildren(...J.map((n,i)=>{const b=el(`<button class="${i===k?"on ":""}${i===auj?"auj":""}" aria-label="${n}">${n.slice(0,3)}</button>`);b.onclick=()=>{k=i;dessine()};return b}));
 const j=S[k],noms=d.v.nuit?["Au réveil","Avant le poste","Pendant la nuit","Vrai repas"]:["Matin","Midi","Collation","Soir"],ordre=d.v.nuit?[0,3,2,1]:[0,1,2,3];$("#p").innerHTML=`<b>${Math.round(j.reduce((a,n,i)=>a+prot(ing(i,n)),0))} g</b><span>de protéines, ${J[k].toLowerCase()}</span>`;
 $("#l").replaceChildren(...ordre.map((i,rang)=>{const n=j[i],x=quoi(i)[n],o=ing(i,n),deja=i===1&&k>0&&S[k-1][3]===n,w=el(`<div class="r"><em>${noms[rang]}</em><div><b>${e(n)}</b><p>${Object.entries(o).map(([a,g])=>e(a.toLowerCase())+" "+q(a,g)).join(", ")}</p><p>${deja?"<mark>Déjà prêt</mark>, cuisiné la veille. ":Array.isArray(x)?x[0]+" min. ":""}${Math.round(prot(o))} g de protéines</p></div><button class="nu">Changer</button></div>`);
  w.querySelector("button").onclick=()=>Kit.fiche("Changer ce repas",[{nom:"n",label:"Repas",options:Object.keys(quoi(i))}],{n},v=>{const a=JSON.stringify(S);if(i===3&&k<6&&S[k+1][1]===n)S[k+1][1]=v.n;j[i]=v.n;d.garder();dessine();Kit.mot("Repas changé","Annuler",()=>{d.v.s=JSON.parse(a);d.garder();dessine()})});return w}));
 $("#i").innerHTML=total().sort((a,b)=>a[0].localeCompare(b[0],"fr")).map(([n,g])=>`<li>${e(n)}<span>${achat(n,g)}</span></li>`).join("")}
$("#v").onclick=async()=>{try{await navigator.clipboard.writeText(total().map(([n,g])=>n+" : "+achat(n,g)).join("\\n"));Kit.mot("Liste copiée")}catch{Kit.mot("Copie refusée ici")}};$("#h").onclick=()=>{d.v.nuit=!d.v.nuit;d.garder();dessine()};dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        v = json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("menus") or "{}")
    except (OSError, ValueError, AttributeError):
        v = {}
    return {"s": v.get("s") or [], "nuit": bool(v.get("nuit"))}


def _garde(v):
    f = _fichier()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"menus": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")


def _ing(i, n):
    return PLATS.get(n, (0, {}))[1] if i in (1, 3) else (MATIN if i == 0 else COLLATION).get(n, {})


def _page():
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p, j = studio.APPS / NOM, lambda x: json.dumps(x, ensure_ascii=False)
    p.write_text(studio.avec_kit(PAGE.replace("__A__", j(ALIM)).replace("__M__", j([MATIN, COLLATION, PLATS])).replace("__J__", j(JOURS))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[repas] vignette : {type(e).__name__} {e}", flush=True)
    return p


def _mot(x):
    from toolbox import plain
    return plain(str(x).replace("œ", "oe").replace("Œ", "Oe"))


def _cle(x):
    k = _mot(x).strip()
    return next((c for c in SANS if c.rstrip("s") == k.rstrip("s")), None)


def composer(sans=(), riche=False):
    """Sept jours : [matin, midi, collation, soir]. None si les exclusions ne laissent pas assez de plats."""
    ote = set().union(*(SANS[x] for x in sans)) if sans else set()
    ok = lambda d, f=lambda v: v: [n for n, v in d.items() if not ote & set(f(v))]
    m, c, p = ok(MATIN), ok(COLLATION), ok(PLATS, lambda v: v[1])
    if not m or not c or len(p) < 4:
        return None
    if riche:      # « pour prendre du muscle » : les repas les plus riches en protéines
        tri = lambda l, i, n: sorted(l, key=lambda x: -sum(g * ALIM[a][0] for a, g in _ing(i, x).items()))[:n]
        m, c, p = tri(m, 0, 2), tri(c, 2, 2), tri(p, 3, 9)
    random.shuffle(p), random.shuffle(m), random.shuffle(c)
    soirs = [p[i % len(p)] for i in range(7)]
    midis = [next(x for x in reversed(p) if x != soirs[0])] + soirs[:6]
    return [[m[i % min(2, len(m))], midis[i], c[i % min(2, len(c))], soirs[i]] for i in range(7)]


def menu_page(new=False, without=None, night=None, protein=False):
    """Ouvre les menus ; en compose s'il n'y en a pas, ou si une nouvelle semaine est demandée."""
    v, dits = lire(), [x for x in (without or []) if str(x).strip()]
    sans = [_cle(x) for x in dits]
    if None in sans:
        return f"Je ne sais pas encore retirer « {dits[sans.index(None)]} » des menus. Je sais retirer : {', '.join(SANS)}."
    if not v["s"] or new or sans:
        s = composer(sans, protein)
        if not s:
            return "Avec toutes ces exclusions, il reste trop peu de plats pour une semaine. Enlevez-en une."
        v["s"] = s
    if night is not None:
        v["nuit"] = bool(night)
    _garde(v)
    return f"Suivi créé : {_page()}"


def proteines(j):
    return round(sum(g * ALIM[a][0] / 100 for i, n in enumerate(j) for a, g in _ing(i, n).items()))


def direct(q):
    """« Fais-moi un menu de la semaine pour prendre du muscle, sans poisson »."""
    import brain
    sans = [x for m in re.finditer(r"\bsans ((?:\w+)(?:(?:, | ni | et | ou )(?:sans )?\w+)*)", q) for x in re.split(r", | ni | et | ou ", m[1])]
    sans = [re.sub(r"^sans ", "", x) for x in sans if x] + (["vegetarien"] if re.search(r"\bvegetarien", q) else [])
    if any(_cle(x) is None for x in sans):
        return None
    avant, neuf = bool(lire()["s"]), bool(re.search(r"\b(?:nouveaux?|nouvelle|autres?|refais|change)\b", q))
    r = menu_page(neuf, sans, True if re.search(r"\b(?:de|la) nuit\b", q) else None, bool(re.search(r"\b(?:muscles?|muscler|masse|proteines?|proteine)\b", q)))
    if not r.startswith("Suivi"):
        return r
    brain._cartes("menu_page", r)
    P = [proteines(j) for j in lire()["s"]]
    return (("Votre menu de la semaine est ouvert, monsieur." if avant and not (neuf or sans) else "Votre menu de la semaine est prêt, monsieur.") + f"\nUn plat à cuisiner par soir, le même le lendemain midi. Entre {min(P)} et {max(P)} g de protéines par jour."
            + "\nUn plat ne vous plaît pas : « Changer », dans la page. Pour les courses, dites « mets les ingrédients du menu dans ma liste de courses ».")


def _achat(n, g):
    _, u, m = ALIM[n]
    f = lambda x: f"{x:g}".replace(".", ",")
    if u:
        return f(math.ceil(g / u - .05))
    return f(math.ceil(g / 500) / 2) + " l" if m == "l" else f(math.ceil(g / 100) / 10) + " kg" if g > 950 else f"{math.ceil(g / 50) * 50} g"


def menu_shopping():
    """Met les ingrédients du menu dans la liste de courses."""
    import courses
    t = {}
    for j in lire()["s"]:
        for i, n in enumerate(j):
            for a, g in _ing(i, n).items():
                t[a] = t.get(a, 0) + g
    if not t:
        return "Pas encore de menu, monsieur. Dites « fais-moi un menu de la semaine »."
    courses.shopping_add([{"name": a, "quantity": _achat(a, g)} for a, g in t.items()])
    return f"C'est fait, monsieur : {len(t)} ingrédients du menu sont dans votre liste. {courses.bilan()}\nPrix estimés. Rayez ce que vous avez déjà."


def dis(q):
    """« Qu'est-ce que je mange ce soir ? »"""
    import datetime
    v = lire()
    if not v["s"]:
        return None
    k = (datetime.date.today().weekday() + (1 if "demain" in q else 0)) % 7
    j, i = v["s"][k], 3 if "soir" in q else 1 if "midi" in q else 0 if "matin" in q else None
    if i is None:
        return f"{JOURS[k]}, au menu :\n" + "\n".join(f"- {n} : {p}" for n, p in zip(("Matin", "Midi", "Collation", "Soir"), j))
    d = _ing(i, j[i])
    veille = i == 1 and k and v["s"][k - 1][3] == j[1]
    return f"{j[i]}." + (" C'est le plat d'hier soir, il est prêt." if veille and "demain" not in q else f" {PLATS[j[i]][0]} minutes de préparation." if i in (1, 3) else "") + "\nPour une personne : " + ", ".join(f"{a.lower()} {g} g" if a != "Lait" else f"lait {g // 10} cl" for a, g in d.items()) + "."


def bilan():
    v = lire()
    if not v["s"]:
        return "Aucun menu."
    import datetime
    return f"Ce soir : {v['s'][datetime.date.today().weekday()][3].lower()}."


SPECS = [("menu_page", "Menus de la semaine de l'utilisateur : ouvre la page, ou compose une nouvelle semaine de repas équilibrés et riches en protéines. Jamais pour un régime, une perte de poids ou une maladie.",
          {"type": "object", "properties": {"new": {"type": "boolean", "description": "Vrai seulement s'il demande un nouveau menu"}, "without": {"type": "array", "items": {"type": "string", "enum": list(SANS)}, "description": "Aliments qu'il a dit ne pas vouloir"}, "night": {"type": "boolean", "description": "Vrai s'il dit travailler de nuit"}, "protein": {"type": "boolean", "description": "Vrai s'il veut prendre du muscle ou plus de protéines"}}, "required": []}),
         ("menu_shopping", "Met tous les ingrédients du menu de la semaine dans la liste de courses.", {"type": "object", "properties": {}, "required": []})]
FUNCS = {"menu_page": menu_page, "menu_shopping": menu_shopping}
DANGEROUS = set()
