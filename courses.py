"""Liste de courses : une page unique dans Applis, rangée par rayon, prix estimés et budget. L'IA répondait par une phrase sans quantité ni prix (29/12).
Prix : estimations grossières en premier prix, corrigées par l'utilisateur dans la page puis retenues."""
import hashlib, json, pathlib, re

NOM = "Mes-courses.html"
RAYONS = ["Fruits et légumes", "Viande, poisson, œufs", "Frais", "Épicerie", "Boissons", "Maison", "Divers"]
# nom affiché : (rayon, prix estimé en euros, quantité habituelle)
CAT = {"Bananes": (0, 2, "1 kg"), "Pommes": (0, 2.5, "1 kg"), "Oranges": (0, 2.5, "1 kg"), "Citrons": (0, 1.5, "3"), "Tomates": (0, 3, "1 kg"), "Carottes": (0, 1.5, "1 kg"), "Pommes de terre": (0, 3, "2 kg"), "Oignons": (0, 1.8, "1 kg"), "Ail": (0, 1, "1 tête"), "Courgettes": (0, 2.5, "1 kg"), "Salade": (0, 1.3, "1"), "Brocoli": (0, 1.8, "1"), "Légumes surgelés": (0, 2.5, "1 kg"), "Champignons": (0, 1.8, "250 g"), "Concombre": (0, 1.2, "1"), "Poivrons": (0, 2.5, "3"), "Avocats": (0, 2.5, "2"),
       "Œufs": (1, 3.2, "12"), "Poulet": (1, 8, "1 kg"), "Steaks hachés": (1, 5.5, "4"), "Thon": (1, 3.5, "3 boîtes"), "Sardines": (1, 1.5, "1 boîte"), "Saumon": (1, 7, "2 pavés"), "Dinde": (1, 6, "500 g"), "Jambon": (1, 2.8, "4 tranches"),
       "Lait": (2, 1.1, "1 l"), "Yaourts": (2, 2, "8"), "Fromage blanc": (2, 2.5, "1 kg"), "Beurre": (2, 2.6, "250 g"), "Fromage râpé": (2, 2, "200 g"), "Fromage": (2, 3, "1"), "Crème": (2, 1.3, "20 cl"),
       "Riz": (3, 2, "1 kg"), "Pâtes": (3, 1.2, "1 kg"), "Flocons d'avoine": (3, 1.5, "500 g"), "Pain": (3, 1.8, "1"), "Lentilles": (3, 2, "500 g"), "Pois chiches": (3, 1, "1 boîte"), "Haricots rouges": (3, 1, "1 boîte"), "Sauce tomate": (3, 1.3, "1 pot"), "Huile d'olive": (3, 7, "75 cl"), "Farine": (3, 1, "1 kg"), "Sucre": (3, 1.4, "1 kg"), "Sel": (3, .6, "1"), "Miel": (3, 4, "1 pot"), "Confiture": (3, 2, "1 pot"), "Chocolat": (3, 1.8, "1 tablette"), "Beurre de cacahuète": (3, 3, "1 pot"), "Céréales": (3, 2.8, "1 paquet"), "Amandes": (3, 3, "200 g"), "Semoule": (3, 1.5, "1 kg"),
       "Eau": (4, 1.8, "6 bouteilles"), "Café": (4, 3.8, "250 g"), "Thé": (4, 2, "1 boîte"), "Jus d'orange": (4, 2.2, "1 l"),
       "Papier toilette": (5, 3.5, "6 rouleaux"), "Essuie-tout": (5, 2, "2 rouleaux"), "Lessive": (5, 6, "1 bidon"), "Liquide vaisselle": (5, 1.5, "1"), "Éponges": (5, 1.2, "3"), "Sacs poubelle": (5, 2, "1 rouleau"), "Dentifrice": (5, 1.8, "1"), "Gel douche": (5, 2, "1"), "Shampoing": (5, 2.5, "1"), "Litière": (5, 5, "1 sac"), "Croquettes pour chat": (5, 7, "1 sac")}
PANIER = ["Œufs", "Riz", "Pâtes", "Poulet", "Légumes surgelés", "Bananes", "Flocons d'avoine", "Lait", "Fromage blanc", "Carottes", "Oignons", "Sauce tomate", "Thon", "Pain", "Lentilles", "Pommes", "Pommes de terre", "Tomates", "Yaourts", "Fromage râpé", "Pois chiches", "Dinde", "Brocoli", "Café", "Huile d'olive", "Amandes", "Saumon"]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mes courses</title><style>
body{padding:24px 20px 60px}main{max-width:680px}h1{font-size:clamp(24px,4vw,30px);margin-bottom:10px}.tot{display:flex;flex-wrap:wrap;gap:4px 18px;align-items:baseline;margin-bottom:10px}.tot b{font:600 clamp(30px,7vw,42px)/1.1 var(--titre);letter-spacing:-.02em;font-variant-numeric:tabular-nums}.tot span{color:var(--doux)}.tot .trop{color:var(--rouge)}.tot button{min-height:36px;padding:0 10px;font-size:14px}.jauge{margin-bottom:18px}.jauge.trop i{background:var(--rouge)}
form.n{display:flex;gap:10px;margin-bottom:8px}form.n input{flex:1;min-width:0}h2{font-size:15px;font-weight:600;color:var(--doux);margin:22px 0 2px}
.i{display:grid;grid-template-columns:30px minmax(0,1fr) auto;gap:12px;align-items:center;border-top:1px solid var(--trait);min-height:54px}.i input[type=checkbox]{width:24px;height:24px;min-height:24px;padding:0;accent-color:var(--accent)}.i label{display:flex;flex-wrap:wrap;gap:0 10px;padding:12px 0;cursor:pointer;font-weight:600;font-size:17px;color:var(--encre)}.i small{font-weight:400;color:var(--doux);font-size:15px}.i button{min-height:40px;padding:0 6px;font-size:15px;font-variant-numeric:tabular-nums;font-weight:400}.i.ok label{opacity:.45;text-decoration:line-through}
.b{display:flex;flex-wrap:wrap;gap:8px;margin-top:22px}.note{color:var(--doux);font-size:14px;margin-top:18px}@media print{form.n,.b,.i button{display:none}}
</style></head><body data-theme="nuit"><main><h1>Mes courses</h1><div class="tot" id="t"></div><div class="jauge" id="j"><i></i></div><form class="n"><input id="a" list="c" placeholder="Ajouter : lait, œufs, riz" aria-label="Ajouter des articles" autocomplete="off"><datalist id="c"></datalist><button class="fort">Ajouter</button></form><div id="l"></div><div class="b"><button id="v">Retirer les articles pris</button><button class="nu" id="z">Tout effacer</button></div><p class="note">Prix estimés. Touchez un prix pour le corriger : il sera retenu.</p></main><script>
const C=__C__,R=__R__,d=Kit.memo("courses",{l:[],b:0,p:{}}),$=Kit.$,el=Kit.el,e=Kit.esc,E=n=>new Intl.NumberFormat("fr-FR",{style:"currency",currency:"EUR"}).format(n||0),P=s=>s.toLowerCase().replace(/œ/g,"oe").normalize("NFD").replace(/[\\u0300-\\u036f]/g,"").replace(/s\\b/g,"").trim(),K=Object.fromEntries(Object.keys(C).map(n=>[P(n),n]));
$("#c").innerHTML=Object.keys(C).map(n=>`<option value="${e(n)}">`).join("");const sauve=()=>{d.garder();dessine()},efface=(l,m)=>{const a=d.v.l;d.v.l=l;sauve();Kit.mot(m,"Annuler",()=>{d.v.l=a;sauve()})};
function ajoute(t){let n=0;for(let x of t.split(/,|;| et |\\n/)){x=x.trim();if(!x)continue;const m=x.match(/^(\\d+(?:[.,]\\d+)?\\s*(?:kg|g|l|cl|x|boîtes?|paquets?|bouteilles?)?)\\s+(?:de |d')?(.+)$/i),q=m?m[1]:"",nom=(m?m[2]:x).slice(0,60),k=K[P(nom)],c=C[k]||[6,0,""],f=k||nom[0].toUpperCase()+nom.slice(1);const v=d.v.l.find(y=>P(y.n)===P(f));if(v){v.c=false;if(q)v.q=q}else d.v.l.push({n:f,q:q||c[2],r:c[0],p:d.v.p[f]??c[1],c:false});n++}if(n)sauve()}
function dessine(){const L=d.v.l,T=L.reduce((a,x)=>a+(x.p||0),0),pris=L.filter(x=>x.c),r=L.length-pris.length,trop=d.v.b&&T>d.v.b;$("#t").innerHTML=L.length?`<b class="${trop?"trop":""}">${E(T)}</b><span>${r?r+" article"+(r>1?"s":"")+" à prendre":"tout est pris"}${pris.length?", "+E(pris.reduce((a,x)=>a+(x.p||0),0))+" dans le panier":""}</span>`:'<span>Liste vide. Ajoutez vos articles, séparés par des virgules.</span>';
 const b=el(`<button class="nu">${d.v.b?"Budget "+E(d.v.b)+(trop?", dépassé de "+E(T-d.v.b):""):"Fixer un budget"}</button>`);b.onclick=()=>Kit.fiche("Budget des courses",[{nom:"b",label:"Montant en euros",type:"number"}],{b:d.v.b||null},x=>{d.v.b=x.b||0;sauve()});$("#t").append(b);$("#j").hidden=!d.v.b;$("#j").classList.toggle("trop",!!trop);$("#j i").style.width=Math.min(100,T/(d.v.b||1)*100)+"%";$("#v").hidden=!pris.length;$("#z").hidden=!L.length;
 $("#l").replaceChildren(...R.flatMap((n,i)=>{const l=L.filter(x=>x.r===i).sort((a,b)=>a.c-b.c);return l.length?[el(`<h2>${e(n)}</h2>`),...l.map((x,k)=>{const w=el(`<div class="i ${x.c?"ok":""}"><input type="checkbox" id="x${i}-${k}" ${x.c?"checked":""}><label for="x${i}-${k}">${e(x.n)}<small>${e(x.q)}</small></label><button class="nu">${x.p?E(x.p):"prix ?"}</button></div>`);w.querySelector("input").onchange=q=>{x.c=q.target.checked;sauve()};w.querySelector("button").onclick=()=>Kit.fiche(x.n,[{nom:"q",label:"Quantité",demi:1},{nom:"p",label:"Prix en euros",demi:1},{nom:"s",label:"Retirer de la liste",type:"checkbox"}],{q:x.q,p:x.p?String(x.p).replace(".",","):""},v=>{if(v.s)return efface(d.v.l.filter(y=>y!==x),x.n+" retiré");x.q=v.q;x.p=parseFloat(String(v.p).replace(",","."))||0;d.v.p[x.n]=x.p;sauve()});return w})]:[]}))}
$("form.n").onsubmit=q=>{q.preventDefault();ajoute($("#a").value);$("#a").value="";$("#a").focus()};$("#v").onclick=()=>efface(d.v.l.filter(x=>!x.c),"Articles pris retirés");$("#z").onclick=()=>efface([],"Liste effacée");dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        v = json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("courses") or "{}")
    except (OSError, ValueError, AttributeError):
        v = {}
    return {"l": v.get("l") or [], "b": v.get("b") or 0, "p": v.get("p") or {}}


def _garde(v):
    f = _fichier()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"courses": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")


def shopping_page():
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__C__", json.dumps(CAT, ensure_ascii=False)).replace("__R__", json.dumps(RAYONS, ensure_ascii=False))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[courses] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def _cle(s):
    from toolbox import plain
    return re.sub(r"s\b", "", plain(str(s).replace("œ", "oe").replace("Œ", "Oe"))).strip()


def _connu(nom):
    k = _cle(re.sub(r"^(?:du|de la|de l'|des|de|d'|le|la|les|un|une|l')\s*", "", str(nom).strip(), flags=re.I))
    return next((n for n in CAT if _cle(n) == k), None)


def _eur(x):
    return f"{x:.2f}".replace(".", ",").replace(",00", "") + " €"


def _prix(q, hab, p):
    """2 kg quand le prix vaut pour 1 kg : le double."""
    lu = lambda s: (lambda m: (float(m[1].replace(",", ".")) * {"g": .001, "cl": .01}.get(m[2] or "", 1), {"g": "kg", "cl": "l"}.get(m[2] or "", m[2] or "")) if m else None)(re.match(r"\s*(\d+(?:[.,]\d+)?)\s*(kg|g|cl|l)?\b", str(s or "")))
    a, b = lu(q), lu(hab)
    return round(p * a[0] / b[0], 2) if a and b and a[1] and a[1] == b[1] and b[0] else p


def shopping_add(items: list):
    """Ajoute des articles à la liste."""
    if isinstance(items, str):
        items = [x for x in re.split(r",|;|\n", items)]
    v, mis = lire(), []
    for x in items or []:
        nom, q = (str(x.get("name") or ""), str(x.get("quantity") or "")) if isinstance(x, dict) else (str(x), "")
        nom = re.sub(r"\s+", " ", nom).strip(" .")[:60]
        if not nom:
            continue
        k = _connu(nom)
        n = k or re.sub(r"^(?:du|de la|de l'|des|un|une)\s+", "", nom, flags=re.I)
        n = n[:1].upper() + n[1:]
        r, p, hab = CAT.get(k, (6, 0, ""))
        a = next((y for y in v["l"] if _cle(y["n"]) == _cle(n)), None)
        if a:
            a["c"] = False
            a["q"] = q or a["q"]
            a["p"] = _prix(q, hab, v["p"].get(n, p)) if q else a["p"]
        else:
            v["l"].append({"n": n, "q": q.strip()[:20] or hab, "r": r, "p": _prix(q, hab, v["p"].get(n, p)), "c": False})
        mis.append(n.lower())
    if not mis:
        return "Quels articles ajouter ?"
    _garde(v)
    if not _page().is_file():
        shopping_page()
    return f"Ajouté à la liste : {', '.join(mis)}. {bilan()}"


def _page():
    import studio
    return studio.APPS / NOM


def bilan():
    v = lire()
    r = [x for x in v["l"] if not x.get("c")]
    if not r:
        return "Liste de courses vide."
    t = sum(x.get("p") or 0 for x in r)
    return f"{len(r)} article{'s' if len(r) > 1 else ''} à prendre, environ {_eur(t)}." + (f" Budget {_eur(v['b'])}." if v["b"] else "")


def dis(m=None):
    v = [x for x in lire()["l"] if not x.get("c")]
    return "Votre liste de courses est vide." if not v else "\n".join(["À prendre :"] + [f"- {x['n']}" + (f", {x['q']}" if x.get("q") else "") for x in sorted(v, key=lambda x: x["r"])] + [bilan()])


def direct(q):
    """« Fais-moi une liste de courses pour la semaine, budget 50 euros »."""
    import brain
    v, plus = lire(), ""
    m = re.search(r"(\d{2,3}) ?(?:euros?|€|e\b)", q)
    reste = [x for x in v["l"] if not x.get("c")]
    if m or "semaine" in q:
        b = int(m[1]) if m else v["b"] or 50
        v["b"] = b
        if not reste:
            t, L = 0.0, []
            for n in PANIER:
                r, p, hab = CAT[n]
                p = v["p"].get(n, p)
                if t + p <= b * .95:
                    t += p
                    L.append({"n": n, "q": hab, "r": r, "p": p, "c": False})
            v["l"] = L
            plus = f"Panier de base pour une personne : {len(L)} articles, environ {_eur(t)} pour {b} €. Prix estimés : gardez une marge, et corrigez-les dans la page, je les retiens.\nEnlevez ce que vous avez déjà."
        else:
            plus = f"Il y avait déjà {len(reste)} articles : je n'ai rien ajouté. " + bilan().split(" Budget")[0]
        _garde(v)
    brain._cartes("shopping_page", shopping_page())
    return "Votre liste de courses est ouverte, monsieur.\n" + (plus or (bilan() if reste else "Elle est vide. Dites « ajoute du lait et des œufs à ma liste de courses »."))


def ajoute(texte):
    """« ajoute du lait et des œufs à la liste de courses » : sans IA si tous les articles sont connus."""
    L = [x for x in re.split(r",| et | (?=(?:du|de la|de l'|des|un|une|deux|trois|quatre|\d+(?: ?(?:kg|g|l|cl))?) )", texte) if x.strip()]
    L = [re.fullmatch(r"\s*(?:(\d+ ?(?:kg|g|l|cl)?|deux|trois|quatre) (?:de |d')?)?(.+?)\s*", x) for x in L]
    if not L or not all(x and _connu(x[2]) for x in L):
        return None
    return shopping_add([{"name": _connu(x[2]), "quantity": {"deux": "2", "trois": "3", "quatre": "4"}.get(x[1] or "", x[1] or "")} for x in L])


S = {"type": "string"}
SPECS = [("shopping_page", "Ouvre la liste de courses de l'utilisateur.", {"type": "object", "properties": {}, "required": []}),
         ("shopping_add", "Ajoute des articles à la liste de courses de l'utilisateur, avec la quantité s'il la dit. Aussi pour mettre dans la liste les ingrédients d'une recette, s'il le demande.",
          {"type": "object", "properties": {"items": {"type": "array", "items": {"type": "object", "properties": {"name": S, "quantity": S}, "required": ["name"]}}}, "required": ["items"]})]
FUNCS = {"shopping_page": shopping_page, "shopping_add": shopping_add}
DANGEROUS = set()
