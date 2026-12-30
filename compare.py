"""Comparer deux versions d'un document ou deux textes : ce qui a été ajouté, retiré, changé, et les nombres qui diffèrent. Calculé, sans IA (30/12)."""
import difflib, html, pathlib, re

LIMITE = 900_000
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>@TITRE@</title><style>
body{padding:20px 20px 60px}main{max-width:820px}h1{font-size:clamp(22px,4vw,28px);margin-bottom:6px;overflow-wrap:anywhere}.dit{color:var(--doux);margin-bottom:18px;max-width:66ch;line-height:1.5}.dit b{color:var(--texte)}
table{width:100%;border-collapse:collapse;margin:6px 0 24px;font-variant-numeric:tabular-nums}th{text-align:left;color:var(--doux);font-weight:400;font-size:14px;padding:6px 10px 6px 0}td{border-top:1px solid var(--trait);padding:10px 10px 10px 0;vertical-align:top;line-height:1.4}td:nth-child(-n+2){white-space:nowrap;font-weight:600}
.b{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:18px;position:sticky;top:0;background:var(--fond);padding:8px 0;z-index:2}.p{line-height:1.62;margin:0 0 10px;padding-left:14px;border-left:3px solid transparent;overflow-wrap:anywhere}.p.x{border-left-color:var(--accent)}.p.a{border-left-color:var(--vert)}.p.r{border-left-color:var(--rouge)}.p.ici{background:color-mix(in srgb,var(--accent) 9%,transparent)}
ins{text-decoration:none;background:color-mix(in srgb,var(--vert) 24%,transparent);border-radius:4px;padding:0 2px}del{background:color-mix(in srgb,var(--rouge) 22%,transparent);border-radius:4px;padding:0 2px;color:var(--doux)}.sauf .p.i{display:none}.saut{display:none;color:var(--doux);font-size:14px;margin:0 0 12px 17px}.sauf .saut{display:block}h2{font-size:18px;margin:4px 0}
</style></head><body data-theme="nuit"><main><h1>@TITRE@</h1><p class="dit">@BILAN@</p>@NOMBRES@<div class="b"><button id="f" class="fort">Tout afficher</button><button id="v">Changement suivant</button></div><div id="t" class="sauf">@CORPS@</div></main><script>
const t=document.querySelector("#t"),f=document.querySelector("#f"),L=[...document.querySelectorAll(".p:not(.i)")];let i=-1;f.onclick=()=>{f.textContent=t.classList.toggle("sauf")?"Tout afficher":"Seulement les changements"};
document.querySelector("#v").onclick=()=>{if(!L.length)return;L[i]?.classList.remove("ici");i=(i+1)%L.length;L[i].classList.add("ici");L[i].scrollIntoView({block:"center",behavior:matchMedia("(prefers-reduced-motion:reduce)").matches?"auto":"smooth"})};if(!L.length)document.querySelector(".b").style.display="none";
</script></body></html>"""


def _phrases(t):
    t = re.sub(r"[ \t\u00a0\u202f]+", " ", t.replace("\r", ""))
    return [x.strip() for l in t.split("\n") for x in re.split(r"(?<=[.!?…])\s+(?=[A-ZÀ-Ý«\"(—-])", l) if x.strip()]


def _mots(a, b):
    """Les mots retirés et ajoutés dans une même phrase."""
    x, y = re.findall(r"\s+|\w+(?:[,.]\d+)*|[^\w\s]", a), re.findall(r"\s+|\w+(?:[,.]\d+)*|[^\w\s]", b)
    r = []
    for op, i, j, k, l in difflib.SequenceMatcher(None, x, y, autojunk=False).get_opcodes():
        u, v = html.escape("".join(x[i:j])), html.escape("".join(y[k:l]))
        r.append(u if op == "equal" else (f"<del>{u}</del>" if u else "") + (f"<ins>{v}</ins>" if v else ""))
    return "".join(r)


NB = re.compile(r"\d+(?:[ .,/:]\d+)*(?: ?(?:€|%|euros?|francs?|CHF|h\b|heures?|jours?|mois|ans?|semaines?|km|kg))?")


def analyse(a, b):
    """→ (html du corps, liste des nombres changés, comptes)"""
    A, B = _phrases(a), _phrases(b)
    H, N, c = [], [], {"ajout": 0, "retrait": 0, "change": 0, "pareil": 0}
    for op, i, j, k, l in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        if op == "equal":
            c["pareil"] += j - i
            H += [f'<p class="p i">{html.escape(x)}</p>' for x in A[i:j]] + [f'<p class="saut">{j - i} phrase{"s" if j - i > 1 else ""} identique{"s" if j - i > 1 else ""}</p>']
            continue
        X, Y = A[i:j], B[k:l]
        while X or Y:      # chaque phrase retirée cherche la phrase ajoutée qui lui ressemble
            p = None
            if X and Y:
                n = max(range(min(len(Y), 6)), key=lambda n: difflib.SequenceMatcher(None, X[0].split(), Y[n].split(), autojunk=False).ratio())
                if difflib.SequenceMatcher(None, X[0].split(), Y[n].split(), autojunk=False).ratio() >= .4:
                    p = n
            if p is not None:
                for y in Y[:p]:
                    H.append(f'<p class="p a"><ins>{html.escape(y)}</ins></p>'); c["ajout"] += 1
                x, y = X.pop(0), Y[p]
                Y = Y[p + 1:]
                H.append(f'<p class="p x">{_mots(x, y)}</p>'); c["change"] += 1
                u, v = NB.findall(x), NB.findall(y)
                if u != v and len(u) == len(v):
                    N += [(m.strip(), n.strip(), y) for m, n in zip(u, v) if m.strip() != n.strip()]
            elif X:
                H.append(f'<p class="p r"><del>{html.escape(X.pop(0))}</del></p>'); c["retrait"] += 1
            else:
                H.append(f'<p class="p a"><ins>{html.escape(Y.pop(0))}</ins></p>'); c["ajout"] += 1
    return "\n".join(H), N, c


def _bilan(c, N):
    if not (c["ajout"] or c["retrait"] or c["change"]):
        return "Aucune différence de texte."
    s = lambda n, m: f"{n} phrase{'s' if n > 1 else ''} {m}{'s' if n > 1 else ''}"
    L = [s(c["change"], "modifiée")] * bool(c["change"]) + [s(c["ajout"], "ajoutée")] * bool(c["ajout"]) + [s(c["retrait"], "retirée")] * bool(c["retrait"])
    return ", ".join(L) + f", {c['pareil']} identique{'s' if c['pareil'] > 1 else ''}." + (f" Nombres changés : {len(N)}." if N else "")


def compare_documents(first="", second="", text1="", text2=""):
    """Compare deux fichiers (par leur nom) ou deux textes : first = l'ancien, second = le nouveau."""
    import docs, livre, studio
    T, noms = [], []
    chemins = []
    for nom, texte, defaut in ((first, text1, "Texte 1"), (second, text2, "Texte 2")):
        if str(texte or "").strip():
            T.append(str(texte)[:LIMITE]); noms.append(str(nom or defaut).strip() or defaut)
            continue
        p = livre.trouver(re.sub(r"(?i)\.(?:pdf|docx?|txt|md)$", "", str(nom or "").strip(" «»\"'.")) if not re.search(r"[\\/]", str(nom or "")) else str(nom))
        if not p:
            return f"Erreur : je ne trouve pas le document « {nom or '?'} ». Donnez son nom exact, ou collez les deux textes."
        t = docs.text_of(p)
        if len(t.strip()) < 3:
            return f"Erreur : « {p.name} » ne contient pas de texte lisible (scan ou image)."
        T.append(t[:LIMITE]); noms.append(p.name); chemins.append(p)
    if len(chemins) == 2 and chemins[0] == chemins[1]:
        return f"Erreur : les deux noms mènent au même fichier, « {chemins[0].name} ». Donnez les noms complets."
    corps, N, c = analyse(*T)
    e = html.escape
    tab = ("<h2>Nombres qui changent</h2><table><tr><th>Avant</th><th>Après</th><th>Phrase</th></tr>" + "".join(f"<tr><td>{e(a)}</td><td>{e(b)}</td><td>{e(p[:220])}</td></tr>" for a, b, p in N[:40]) + "</table>") if N else ""
    court = [re.sub(r'[\\/:*?"<>|]', " ", pathlib.Path(n).stem)[:40].strip() for n in noms]
    titre = f"Comparaison - {court[0]} et {court[1]}"
    page = PAGE
    for k, v in (("@TITRE@", e(titre)), ("@BILAN@", f"Avant : <b>{e(noms[0])}</b>. Après : <b>{e(noms[1])}</b>.<br>{e(_bilan(c, N))}"), ("@NOMBRES@", tab), ("@CORPS@", corps)):
        page = page.replace(k, v)
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / f"{titre}.html"
    p.write_text(studio.avec_kit(page), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as x:
        print(f"[compare] vignette : {type(x).__name__} {x}", flush=True)
    return f"Page créée : {p}\nRésultat : {_bilan(c, N)}" + "".join(f"\n- {a} devient {b}" for a, b, _ in N[:6])


DEMANDE = re.compile(r"^\s*(?:jarvis[, ]+)?(?:peux[- ]tu )?compare[rz]?(?:[- ]moi)?\s+(?:(?:les|mes|ces)\s+)?(?:deux\s+)?(?:fichiers?|documents?|versions?|contrats?|pdf|word|manuscrits?)\s+(.+?)\s+(?:et|avec)\s+(.+?)\s*[.?!]*$", re.I | re.S)


def demande(message):
    """« Compare les documents bail-2025 et bail-2026 » : sans IA."""
    m = DEMANDE.match(re.sub(r"^\s*\[[^\]]*\]\s*", "", message or ""))
    if not m or len(m[1]) > 90 or len(m[2]) > 90 or re.match(r"(?i)(?:de|du|des|d'|sur|pour)\b", m[1]):
        return None
    import brain
    r = compare_documents(m[1], m[2])
    if r.startswith("Erreur : "):
        return r[9:10].upper() + r[10:]
    brain._cartes("compare_documents", r)
    return "Comparaison faite, monsieur. " + r.split("Résultat : ", 1)[1]


SPECS = [("compare_documents", "Compare deux documents (fichiers Word, PDF ou texte, par leur nom) ou deux textes : phrases ajoutées, retirées, modifiées, nombres changés. Pas pour comparer des produits ou des offres.", {"type": "object", "properties": {"first": {"type": "string", "description": "Nom de l'ancien document"}, "second": {"type": "string", "description": "Nom du nouveau document"}, "text1": {"type": "string", "description": "Ancien texte, si collé"}, "text2": {"type": "string", "description": "Nouveau texte, si collé"}}, "required": []})]
FUNCS = {"compare_documents": compare_documents}
DANGEROUS = set()
