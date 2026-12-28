"""Cartes et invitations : bouquet ou feu d'artifice dessiné par calcul, texte exact. Sans IA : marche même quand les quotas sont vides (28/12)."""
import html, json, math, random, re, time

L, H = 840, 1188
# occasion : (motif, fond, texte, couleurs, titre de la carte, message, « pour » de l'invitation)
OCCASIONS = {
    "anniversaire": ("fleurs", "#0f3b33", "#fdf6e8", ("#ff7a5c", "#ffc14d", "#f7a8c4", "#fdf6e8", "#e8456b"), "Joyeux anniversaire", "Que cette nouvelle année t'apporte tout ce que tu espères.", "l'anniversaire"),
    "mere": ("fleurs", "#5a1238", "#fff4ee", ("#ff9e80", "#ffd27a", "#ff7fa8", "#fff4ee", "#ffb3a0"), "Bonne fête", "Merci pour tout ce que tu fais, tous les jours.", "la fête"),
    "merci": ("fleurs", "#16325c", "#f6f4ec", ("#ffb84d", "#ff7d66", "#9fd0ff", "#f6f4ec", "#ffd98a"), "Merci", "Ton aide a vraiment compté.", "un moment"),
    "mariage": ("fleurs", "#f3ede4", "#26352c", ("#c4563f", "#e0a13a", "#7a2e3a", "#e8b7a6", "#95613a"), "Félicitations", "Tous mes vœux de bonheur à vous deux.", "le mariage"),
    "naissance": ("fleurs", "#cfe6ea", "#14343c", ("#f2784b", "#f5b83d", "#2f7f8c", "#ffffff", "#e35d6a"), "Bienvenue", "Félicitations aux parents, et longue vie à ce petit être.", "la naissance"),
    "voeux": ("eclats", "#111a44", "#fff8e6", ("#ffcf5c", "#ff7a59", "#8fd3ff", "#fff8e6", "#f59ac0"), "Bonne année", "Santé, joie et beaux projets.", "le nouvel an"),
    "fete": ("eclats", "#3b1450", "#fff5e8", ("#ffd04d", "#ff6f61", "#6fe0d0", "#fff5e8", "#ff9ad0"), "Bravo", "Tu l'as mérité.", "une soirée"),
}


def occasion(texte):
    from toolbox import plain
    p = plain(texte)
    for k, rx in (("mere", r"fete des (?:meres?|peres?)"), ("anniversaire", r"anniv"), ("mariage", r"mariage|marient|fiancailles"), ("naissance", r"naissance|bebe|bapteme"), ("voeux", r"voeux|nouvel an|bonne annee|reveillon|noel"), ("merci", r"merci|remerciement"), ("fete", r"fete|soiree|bravo|felicit|cremaillere|reussite|diplome")):
        if re.search(rx, p):
            return k
    return ""


def _fleur(r, x, y, t, c, coeur):
    genre, a0 = r.randrange(3), r.uniform(0, 60)
    n = (8, 13, 6)[genre]
    lx, ly = ((.2, .5), (.1, .52), (.3, .46))[genre]
    s = "".join(f'<ellipse cx="0" cy="{-t * ly:.1f}" rx="{t * lx:.1f}" ry="{t * ly:.1f}" transform="rotate({a0 + 360 * i / n:.1f})"/>' for i in range(n))
    trait = "".join(f'<line y1="{-t * .3:.1f}" y2="{-t * .72:.1f}" transform="rotate({a0 + 360 * i / n:.1f})"/>' for i in range(n)) if genre != 1 else ""
    graines = "".join(f'<circle cx="{t * .15 * math.cos(i * 2.4) * math.sqrt(i / 9):.1f}" cy="{t * .15 * math.sin(i * 2.4) * math.sqrt(i / 9):.1f}" r="{t * .022:.1f}"/>' for i in range(10))
    return (f'<g transform="translate({x:.0f} {y:.0f})"><g fill="{c}" stroke="#0002" stroke-width="1">{s}</g><g stroke="#0000001f" stroke-width="2" stroke-linecap="round">{trait}</g>'
            f'<circle r="{t * .23:.1f}" fill="{coeur}"/><g fill="#00000040">{graines}</g></g>')


def fleurs(r, coul, clair, bas):
    """Bouquet qui monte du bas : tiges courbes, feuilles, têtes de tailles différentes, les plus grosses devant."""
    vert, vert2 = ("#3f7355", "#6c9a62") if clair else ("#2f8a68", "#8cbf7a")
    tetes = [(120, bas + 150, 118), (330, bas + 80, 92), (520, bas + 165, 128), (735, bas + 70, 104), (225, bas + 330, 132), (430, bas + 372, 110), (650, bas + 330, 138), (50, bas + 400, 104), (815, bas + 430, 96)]
    tetes = [(x + r.uniform(-14, 14), y + r.uniform(-14, 14), t * r.uniform(.92, 1.06)) for x, y, t in tetes]
    tiges = feuilles = ""
    for x, y, t in tetes:
        fx = 420 + (x - 420) * .35
        tiges += f'<path d="M{x:.0f} {y:.0f}Q{x:.0f} {(y + H) / 2:.0f} {fx:.0f} {H + 60}"/>'
        for k, cote in ((.3, 1), (.5, -1), (.68, 1)):
            px, py = x + (fx - x) * k * k, y + (H + 60 - y) * k
            feuilles += f'<path fill="{r.choice((vert, vert2))}" transform="translate({px:.0f} {py:.0f}) rotate({cote * r.uniform(42, 74):.0f})" d="M0 0C{t * .26:.0f} {-t * .32:.0f} {t * .2:.0f} {-t * .85:.0f} 0 {-t * 1.15:.0f}C{-t * .2:.0f} {-t * .85:.0f} {-t * .26:.0f} {-t * .32:.0f} 0 0"/>'
    brins = ""
    for x, haut in ((215, 40), (430, -34), (625, -16), (800, 200), (30, 190)):
        y = bas + haut
        brins += f'<path d="M{x} {y}Q{x + 6} {y + 200} {420 + (x - 420) * .5:.0f} {H}" fill="none" stroke="{vert2}" stroke-width="3"/>'
        brins += "".join(f'<circle cx="{x + (-1) ** i * (13 + i * 1.6):.0f}" cy="{y + i * 17}" r="{6.5 + i * .5}" fill="{coul[1]}"/>' for i in range(7))
    ordre = sorted(range(len(tetes)), key=lambda i: tetes[i][1])
    pris = []
    corps = ""
    for i in ordre:
        x, y, t = tetes[i]
        voisines = {c for (a, b, c) in pris if math.hypot(a - x, b - y) < 270}
        c = next((c for c in r.sample(coul, len(coul)) if c not in voisines), r.choice(coul))
        pris.append((x, y, c))
        corps += _fleur(r, x, y, t, c, coul[1] if c != coul[1] else coul[0])
    return f'<g fill="none" stroke="{vert}" stroke-width="7" stroke-linecap="round">{tiges}</g>{brins}{feuilles}{corps}'


def eclats(r, coul, clair, bas):
    """Feu d'artifice : gerbes de traits courbés par leur chute, étoiles au bout."""
    s = ""
    for x, y, t, c in ((235, bas + 190, 205, coul[0]), (610, bas + 130, 175, coul[1]), (500, bas + 420, 225, coul[2]), (120, bas + 480, 130, coul[4]), (760, bas + 420, 130, coul[0])):
        n = 26
        for i in range(n):
            a = 2 * math.pi * i / n + r.uniform(-.04, .04); k = t * (1 if i % 2 else .68) * r.uniform(.93, 1.05)
            dx, dy = math.cos(a) * k, math.sin(a) * k
            s += (f'<path d="M{x + dx * .22:.0f} {y + dy * .22:.0f}Q{x + dx * .7:.0f} {y + dy * .7:.0f} {x + dx:.0f} {y + dy + k * .13:.0f}" fill="none" stroke="{c}" stroke-width="{3.6 if i % 2 else 2.4}" stroke-linecap="round"/>'
                  f'<circle cx="{x + dx * 1.07:.0f}" cy="{y + dy * 1.07 + k * .16:.0f}" r="{5 if i % 2 else 3.4}" fill="{coul[3] if i % 2 else c}"/>')
        s += f'<circle cx="{x}" cy="{y}" r="5" fill="{coul[3]}"/>'
    return s


def _taille(txt, maxi, large=690, lignes=2):
    """Taille où le titre tient en deux lignes sans couper un mot (Georgia : ~0,53 em par lettre)."""
    long_ = max((len(m) for m in txt.split()), default=1)
    return int(min(maxi, large / (long_ * .56), lignes * large / (max(1, len(txt)) * .6)))


def page(v):
    motif, fond, encre, coul, *_ = OCCASIONS[v["occasion"]]
    clair = int(fond[1:3], 16) > 160
    e = lambda x: re.sub(r"(\[[^\]]{2,30}\])", r"<u>\1</u>", html.escape(x))
    r = random.Random(v["titre"] + v["message"] + v["lieu"])
    infos = [x for x in (v["date"], v["heure"], v["lieu"]) if x]
    bas = 640 if v["invitation"] else 560
    corps = f"<h1 style='font-size:{_taille(v['titre'], 92)}px'>{e(v['titre'])}</h1>"
    if v["invitation"]:
        corps += (f"<p class=m>{e(v['message'])}</p>" if v["message"] else "") + "<dl>" + "".join(f"<div><dt>{a}</dt><dd>{e(b)}</dd></div>" for a, b in zip(("Date", "Heure", "Lieu"), (v["date"], v["heure"], v["lieu"])) if b) + "</dl>"
        corps += f"<p class=r>{e(v['reponse'])}</p>" if v["reponse"] else ""
    else:
        corps += f"<p class=m>{e(v['message'])}</p>" + (f"<p class=s>{e(v['signature'])}</p>" if v["signature"] else "")
    return f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><title>{html.escape(v['titre'])}</title><style>html,body{{margin:0;width:{L}px;height:{H}px;overflow:hidden;background:{fond}}}*{{box-sizing:border-box}}
svg{{position:absolute;inset:0}}main{{position:absolute;left:74px;right:74px;top:78px;color:{encre};font-family:Georgia,"Times New Roman",serif}}h1{{margin:0;font-weight:400;line-height:1.04;letter-spacing:-.02em;text-wrap:balance}}p{{margin:0}}
.m{{font-size:31px;line-height:1.4;margin-top:24px;max-width:21em;text-wrap:pretty}}.s{{font-size:36px;font-style:italic;margin-top:20px}}dl{{display:flex;flex-wrap:wrap;gap:16px 52px;margin:30px 0 0}}dt{{font:600 19px "Segoe UI",sans-serif;opacity:.8}}dd{{margin:3px 0 0;font-size:33px;line-height:1.2}}.r{{font-size:24px;margin-top:22px;opacity:.92}}
u{{text-decoration-style:dotted;text-decoration-thickness:2px;text-underline-offset:6px}}</style></head><body><svg viewBox="0 0 {L} {H}" width="{L}" height="{H}">{(fleurs if motif == "fleurs" else eclats)(r, coul, clair, bas)}</svg><main>{corps}</main></body></html>"""


CHAMPS = ("occasion_", "kind", "pour", "message", "signature", "date", "heure", "lieu", "reponse", "titre")


def _dit(v, motif=False):
    """L'utilisateur l'a-t-il dit ? Sans demande connue (création directe) : oui."""
    import creator
    from toolbox import plain
    dem = plain(getattr(creator.CONNU, "t", ""))
    if not dem or not v:
        return True
    if motif:
        return bool(re.search(v, dem.split("\n")[-1]))
    mots = [m for m in re.findall(r"[a-z]{3,}|\d+", plain(str(v))) if m not in ("chez", "les", "des", "une", "the")]
    return not mots or sum(m in dem for m in mots) >= .6 * len(mots)


def _derniere(kind=""):
    """Réglages de la dernière carte (du même genre si possible), créée depuis moins d'une semaine."""
    import visuel
    fs = sorted((f for f in visuel.SOURCES.glob("*.carte.json") if time.time() - f.stat().st_mtime < 7 * 86400), key=lambda f: f.stat().st_mtime, reverse=True)
    memes = [f for f in fs if ("invit" in kind.lower()) == f.name.startswith("Invitation")]
    return (memes or fs or [None])[0]


def create_card(occasion_: str = "", kind: str = "carte", pour: str = "", message: str = "", signature: str = "", date: str = "", heure: str = "", lieu: str = "", reponse: str = "", titre: str = "", modifie: bool = False):
    import creator, mentale, studio, visuel
    champs = {k: str(x or "").strip() for k, x in locals().items() if k in CHAMPS}
    if (m := re.fullmatch(r"(?:à )?(\d{1,2}) ?[h:] ?(\d\d)?", champs["heure"])):      # « 19:00 » écrit par l'IA pour « 19 h »
        champs["heure"] = f"{int(m[1])} h" + (f" {m[2]}" if m[2] and m[2] != "00" else "")
    for k in ("pour", "signature", "date", "heure", "lieu", "reponse"):
        if not _dit(champs[k]):      # date du jour et titre ajoutés par l'IA à une simple retouche (28/12)
            champs[k] = ""
    pour, signature, date, heure, lieu, reponse = (champs[k] for k in ("pour", "signature", "date", "heure", "lieu", "reponse"))
    dem = getattr(creator.CONNU, "t", "").split("\n")[-1]
    if re.search(r"(?i)invit", kind + dem):      # l'IA oublie l'heure une fois sur deux
        if not champs["heure"] and (m := re.search(r"\b(\d{1,2}) ?h(?: ?(\d\d))?\b", dem)):
            heure = champs["heure"] = f"{int(m[1])} h" + (f" {m[2]}" if m[2] and m[2] != "00" else "")
        if not champs["date"] and (m := re.search(r"(?i)\ble (\d{1,2}(?:er)?) (janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[ûu]t|septembre|octobre|novembre|d[ée]cembre)\b", dem)):
            date = champs["date"] = f"Le {m[1]} {m[2].lower()}"
    ancien = _derniere(kind) if modifie else None
    if re.search(r"\d{4}-\d\d-\d\d", date):      # jamais une date de machine sur une carte
        import instant
        _, mo, jo = re.search(r"(\d{4})-(\d\d)-(\d\d)", date).groups()
        date = champs["date"] = f"Le {int(jo)}{'er' if int(jo) == 1 else ''} {instant.MOIS[int(mo) - 1]}"
    if ancien:
        for k, rx in (("titre", r"titre|intitul|appelle"), ("message", r"message|texte|phrase|\bmots?\b|ecris")):
            if not _dit(rx, True):
                champs[k] = ""
    if ancien:      # seuls les champs donnés changent, le reste de la carte est repris
        avant = json.loads(ancien.read_text(encoding="utf-8"))
        neuf = {k: champs[k] or avant.get(k, "") for k in CHAMPS}
        neuf["kind"], neuf["occasion_"] = avant["kind"], avant["occasion_"]
        if not champs["titre"] and not pour:
            neuf["titre"] = avant["titre"]
        champs = neuf
        occasion_, kind, pour, message, signature, date, heure, lieu, reponse, titre = (champs[k] for k in CHAMPS)
    t = lambda x, n: re.sub(r"\s+", " ", str(x or "")).strip()[:n]
    occ = occasion_ if occasion_ in OCCASIONS else occasion(occasion_) or occasion(f"{titre} {message}") or "fete"
    inv = bool(re.search(r"(?i)invit", kind)); d = OCCASIONS[occ]
    pour = t(pour, 40)
    if inv:
        de = (("d'" if re.match(r"(?i)[aeiouyéèêh]", pour) else "de ") + pour) if pour else ""
        titre = t(titre, 60) or f"{d[6][0].upper()}{d[6][1:]} {de}".strip()
        message = t(message, 170) or "Viens faire la fête avec nous."
    else:
        titre = t(titre, 60) or d[4] + (f", {pour}" if pour else "")
        message = t(message, 220) or d[5]
    v = {"occasion": occ, "invitation": inv, "titre": titre, "message": message, "signature": t(signature, 40), "date": t(date, 40) or ("[date]" if inv else ""), "heure": t(heure, 20) or ("[heure]" if inv else ""),
         "lieu": t(lieu, 70) or ("[lieu]" if inv else ""), "reponse": creator.sans_contact(t(reponse, 90))}
    if (faute := mentale.accents(titre + " " + message)):
        return faute
    page_ = page(v)
    nom = ancien.name[:-len(".carte.json")] if ancien else f"{creator._slug(('Invitation ' if inv else 'Carte ') + titre)[:55]}-{time.strftime('%Y%m%d-%H%M%S')}"
    png, pdf = visuel.SORTIE / f"{nom}.png", visuel.SORTIE / f"{nom}.pdf"
    if not visuel.photo(page_, "flyer", png, pdf):
        return "Carte impossible : ni Edge ni Chrome n'a pu la dessiner."
    visuel.SOURCES.mkdir(parents=True, exist_ok=True)
    (visuel.SOURCES / f"{nom}.flyer.html").write_text(page_, encoding="utf-8")
    champs.update(occasion_=occ, kind="invitation" if inv else "carte", titre=titre, message=message)
    (visuel.SOURCES / f"{nom}.carte.json").write_text(json.dumps(champs, ensure_ascii=False), encoding="utf-8")
    studio.APERCUS.mkdir(parents=True, exist_ok=True)
    (studio.APERCUS / f"{nom}.titre").write_text(("Invitation, " if inv else "Carte, ") + titre[0].lower() + titre[1:], encoding="utf-8")
    vides = [x for x in ("date", "heure", "lieu") if v[x].startswith("[")]
    return f"Visuel créé : {png}\nPour imprimer (A5) : {pdf}" + (f"\nÀ compléter : {', '.join(vides)}. Donnez-les moi, je la refais." if vides else "")


PROCHES = {"ma mere": "maman", "maman": "maman", "mon pere": "papa", "papa": "papa", "ma grand mere": "mamie", "mon grand pere": "papi"}


def direct(texte):
    """« Fais une carte d'anniversaire pour ma mère » : sans IA. Demande plus précise que ce qu'on sait lire → None."""
    from toolbox import plain
    p = re.sub(r"[^a-z0-9' ]+", " ", plain(texte)).strip()
    p = re.sub(r"\b(?:s'il te plait|stp|merci d'avance)\b", "", re.sub(r"\s+", " ", p)).strip()
    m = re.fullmatch(r"(?:(?:peux tu|tu peux|est ce que tu peux) )?(?:me )?(?:cree|creer|fais|faire|prepare|preparer|dessine|dessiner|genere)(?: moi)? (?:une |la )?(?:jolie |belle )?(carte|invitation)(?: (?:d'invitation|de|du|d'|pour l'|pour le|pour la|pour une?))? ?(?:l'|la )?"
                     r"(d'anniversaire|anniversaire|voeux|bonne annee|nouvel an|remerciements?|mariage|naissance|fete des meres|fete des peres)(?: (?:pour|de|a) (ma mere|maman|mon pere|papa|ma grand mere|mon grand pere|ma copine|mon frere|ma soeur|[a-z]{3,14}))?"
                     r"(?: (le \d{1,2}(?:er)? (?:janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)))?(?: a (\d{1,2}) ?h ?(\d\d)?)?", p)
    if not m:
        return None
    inv = m[1] == "invitation" or "d'invitation" in p
    qui = m[3] or ""
    if qui in ("ma", "mon", "une", "des", "les", "tous", "demain", "moi", "nous"):
        return None
    if inv:
        pour = {"ma mere": "ma mère", "ma grand mere": "ma grand-mère", "mon grand pere": "mon grand-père", "mon pere": "mon père", "ma soeur": "ma sœur", "mon frere": "mon frère"}.get(qui, qui if qui in ("maman", "papa", "ma copine") else qui.capitalize())
    else:
        pour = PROCHES.get(qui, "" if qui.startswith(("ma ", "mon ")) else qui.capitalize())
    date = m[4] or ""
    if date:
        import instant
        date = "Le " + re.sub(r"[a-z]{3,}$", lambda x: next((y for y in instant.MOIS if plain(y) == x[0]), x[0]), date[3:])
    import brain, creator
    creator.CONNU.t = ""
    r = create_card(m[2], "invitation" if inv else "carte", pour, "Merci pour tout ce que tu fais. Passe une très belle journée." if pour in ("maman", "papa") and "anniv" in m[2] and not inv else "", "", date, f"{int(m[5])} h{' ' + m[6] if m[6] else ''}" if m[5] else "")
    brain._cartes("create_card", r)
    return (brain.fichier_cree(r) + " Le texte se change : dites-moi lequel.") if brain.fichier_cree(r) else r


S = {"type": "string"}
SPECS = [("create_card", "Crée une carte (anniversaire, vœux, merci, mariage, naissance, bravo) ou une invitation, illustrée, format A5, image et PDF, en quelques secondes. kind = carte | invitation. occasion_ = anniversaire | mere (fête des mères ou des pères) | merci | mariage | naissance | voeux | fete. "
          "Date, heure, lieu et prénom : seulement s'ils sont donnés, sinon laisse vide. N'attends pas ces informations pour créer. Pour changer une carte déjà faite : modifie = true et seulement les champs à changer.",
          {"type": "object", "properties": {"occasion_": S, "kind": S, "pour": S, "message": S, "signature": S, "date": S, "heure": S, "lieu": S, "reponse": S, "titre": S, "modifie": {"type": "boolean"}}, "required": ["occasion_", "kind"]})]
FUNCS = {"create_card": create_card}
DANGEROUS = set()
