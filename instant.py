"""Commandes instantanées sans IA (hors ligne, 0 quota) : son, écran, musique, rappels, calcul, météo du jour.

Règle : la phrase ENTIÈRE doit correspondre. Au moindre mot en trop, None → l'IA s'en charge.
"""
import ast, operator, re
import perso
import toolbox

PRE = r"(?:(?:hey |eh |ok )?jarvis[ ,]*)?(?:s'il te plait |stp |tu peux |peux-tu |peux tu |est-ce que tu peux )?"
POST = r"(?: s'il te plait| stp| jarvis| merci)?"


UN = {w: i for i, w in enumerate("zero un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize".split())}
DIZ = {"vingt": 20, "vingts": 20, "trente": 30, "quarante": 40, "cinquante": 50, "soixante": 60, "cent": 100, "cents": 100, "mille": 1000}
_NB = "(?:" + "|".join(sorted([*UN, *DIZ, "une"], key=len, reverse=True)) + ")"
_SEQ = re.compile(rf"(?<=\b)(?P<av>a|de|dans|font|fait|calcule|fois|plus|moins|par|sur|valent|convertis) (?P<nb>{_NB}(?:(?:[ -]| et ){_NB})*)"
                  r"(?= ?(?:$|%|h\b|heures?|min|fois|plus|moins|divise|multiplie|euros?|francs?|chf|dollars?|livres?|s'il|stp|merci|et\b))")


def _value(words):
    tot = cur = 0
    for w in re.split(r"[ -]+", words):
        if w == "et":
            continue
        v = 1 if w == "une" else UN.get(w, DIZ.get(w))
        if v == 1000:
            tot, cur = tot + max(cur, 1) * 1000, 0
        elif v == 100:
            cur = max(cur, 1) * 100
        elif v == 20 and cur % 100 == 4:          # quatre-vingt
            cur += 76
        else:
            cur += v
    return tot + cur


def digits(s):
    """« mets le son à quarante » → 40 ; seulement là où un nombre est attendu (« un casque neuf » ne change pas)."""
    for _ in range(4):
        t = _SEQ.sub(lambda m: f"{m.group('av')} {_value(m.group('nb'))}", s)
        if t == s:
            break
        s = t
    return s


SOURCE = __import__("threading").local()      # la phrase telle qu'écrite, accents compris


def _norm(s):
    s = re.sub(r"^\s*\[[^\]]*\]\s*", "", s)
    s = toolbox.plain(s).replace(" pour cent", "%")
    s = re.sub(r"[,!?;]+(?=\s|$)|\.+$", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\b(?:mes?|mais|met) lecons?(?= (?:a|sur) )", "mets le son", s)   # même prononciation, relevé sur le PC
    s = re.sub(r"\bpremier (?=janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)", "1er ", s)
    return digits(s)


def _pc(action, value=""):
    def go(m):
        import pctools
        return pctools.pc_settings(action, m.group("n") if value == "n" else value)
    return go


def _media(action, say):
    def go(m):
        import media
        media.media_control(action)
        return say
    return go


OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def _nouvel_an(m):
    import datetime
    t = datetime.datetime.now(); r = int((datetime.datetime(t.year + 1, 1, 1) - t).total_seconds())
    j, h, n = r // 86400, r // 3600 % 24, r // 60 % 60
    x = " ".join(y for y in (f"{j} jour{'s' if j > 1 else ''}" if j else "", f"{h} h" if h or j else "", f"{n} min" if n else "") if y) or f"{r} secondes"
    return f"{t.year + 1} arrive dans {x}, monsieur. Dans les dix dernières minutes, l'anneau de l'orbe compte tout seul si l'écran est ouvert."


def _semaine_de(m):
    """« la première semaine de janvier », « la semaine du 11 janvier »."""
    import datetime
    MO = "janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre".split()
    q, t = m.string, datetime.date.today()
    x = re.search(r"semaine du (\d{1,2})(?:er)? (" + "|".join(MO) + ")", q)
    y = re.search(r"(premiere|deuxieme|troisieme|quatrieme|derniere) semaine (?:de |d')(" + "|".join(MO) + ")", q)
    mo = MO.index((x or y)[2]) + 1
    a = t.year + (mo < t.month)
    try:
        j = datetime.date(a, mo, int(x[1])) if x else datetime.date(a, mo, {"premiere": 1, "deuxieme": 8, "troisieme": 15, "quatrieme": 22, "derniere": 25}[y[1]])
    except ValueError:
        return None
    f = j + datetime.timedelta(days=6)
    nom = lambda d: f"{'1er' if d.day == 1 else d.day} {['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet', 'août', 'septembre', 'octobre', 'novembre', 'décembre'][d.month - 1]}"
    return _google(lambda g: g.agenda_say(j, f, f"du {nom(j)} au {nom(f)}"))


def _voeux(m):
    import datetime
    t = datetime.date.today(); a = t.year + (t.month == 12)
    return f"Bonne année {a}, monsieur. Santé, réussite, et des nuits calmes."


def _num(x):
    return f"{x:,.2f}".replace(",", " ").replace(".", ",").removesuffix(",00")


def _calc(m):
    e = m.group("e")
    pc = re.fullmatch(r"([\d ]+(?:[.,]\d+)?) ?% (?:de|sur) ([\d ]+(?:[.,]\d+)?)", e)
    if pc:
        a, b = (float(v.replace(" ", "").replace(",", ".")) for v in pc.groups())
        return f"Cela fait {_num(a * b / 100)}, monsieur."
    for w, o in (("multiplie par", "*"), ("divise par", "/"), ("fois", "*"), ("plus", "+"), ("moins", "-"), ("x", "*"), (":", "/")):
        e = re.sub(rf"(?<![a-z]){w}(?![a-z])", o, e)
    e = re.sub(r"(?<=\d)[ ](?=\d{3}(?!\d))", "", e).replace(",", ".")
    if not re.fullmatch(r"[\d.+\-*/() ]+", e) or not re.search(r"\d\s*[+\-*/]", e) or "**" in e or "//" in e:
        return None

    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub):
            return -ev(n.operand)
        raise ValueError
    try:
        return f"Cela fait {_num(ev(ast.parse(e.strip(), mode='eval').body))}, monsieur."
    except ZeroDivisionError:
        return "On ne peut pas diviser par zéro, monsieur."
    except Exception:
        return None


JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
WHEN = (r"(?:dans (?P<n>\d{1,3}) ?(?P<u>minutes?|min|mn|heures?|h)(?: ?(?P<x>\d{1,2}|et demie)(?: ?(?:minutes?|min))?)?"
        r"|(?P<dem>demain (?:matin |soir )?|ce soir |(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche)(?: matin| soir| prochain)? )?a (?P<hh>\d{1,2}) ?(?:h|:|heures?) ?(?P<mm>\d{2})?(?P<dem2> demain)?)")
# un mot de date ou de répétition en plus : trop subtil, l'IA s'en charge
HARD = re.compile(r"\b(chaque|tous|toutes|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|semaines?|mois|matin|midi|soir|nuit|jours?|apres|avant|quand|demain|telephone)\b|\d ?h\b|\d ?(min|heures?)\b")


def _remind(m):
    import datetime, proactive
    g = m.groupdict()
    text = (g.get("t1") or g.get("t2") or "").strip()
    if not text or HARD.search(text):
        return None
    now = datetime.datetime.now()
    if g["n"]:
        n = int(g["n"])
        if g["u"].startswith("h"):
            extra = 30 if g["x"] == "et demie" else int(g["x"] or 0)
            dt = now + datetime.timedelta(hours=n, minutes=extra)
        elif g["x"]:
            return None
        else:
            dt = now + datetime.timedelta(minutes=n)
    else:
        hh, mm = int(g["hh"]), int(g["mm"] or 0)
        if hh > 23 or mm > 59:
            return None
        day = (g["dem"] or "").strip()
        if day.endswith("soir") and hh < 12:
            hh += 12
        dt = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if day.split(" ")[0] in JOURS:
            dt += datetime.timedelta(days=(JOURS.index(day.split(" ")[0]) - now.weekday()) % 7)
            if dt <= now:
                dt += datetime.timedelta(days=7)
        elif day == "ce soir":
            if dt <= now:
                return None
        elif day or g["dem2"] or dt <= now:
            dt += datetime.timedelta(days=1)
    return proactive.remind(_orig(m, text), dt.isoformat(timespec="minutes"))


_RAW = [""]


def _orig(m, text):
    """Texte du rappel avec ses accents d'origine."""
    raw = re.sub(r"\s+", " ", re.sub(r"[,!?;]+(?=\s|$)|\.+$", " ", _RAW[0]))
    i = toolbox.plain(raw).find(text)
    return raw[i:i + len(text)] if i >= 0 and len(toolbox.plain(raw)) == len(raw) else text


def _routine(m):
    import routines
    when, goal = (m.group("w1") or m.group("w2")), (m.group("g1") or m.group("g2"))
    if not routines.parse(when) or re.search(r"\b(chaque|tous|toutes|sauf|jusqu)", goal) or not re.match(
            r"(?:fais|donne|dis|envoie|lance|prepare|resume|lis|verifie|cherche|ouvre|mets|affiche|montre|regarde|raconte|analyse|surveille|cree|ecris)\b", goal):
        return None
    r = routines.routine_add(_orig(m, goal), when)
    return r if r.startswith("Routine") else None


def _habit(m):
    import habits
    return habits.habit_check(m.group("h"))


def _remember(m):
    import tools
    tools.remember(_orig(m, m.group("note")))
    return "C'est retenu, monsieur."


def _money(m):
    import money
    code = lambda s: "CHF" if "suisse" in s or "chf" in s else {"euro": "EUR", "doll": "USD", "livr": "GBP"}[s[:4]]
    a, b = code(m.group("d1")), code(m.group("d2"))
    if a == b:
        return None
    r = money.currency_convert(float(m.group("s").replace(" ", "").replace(",", ".")), a, b)
    x = re.match(r"[\d.]+ \w+ = ([\d.]+)", r)
    nom = {"EUR": "euros", "CHF": "francs suisses", "USD": "dollars", "GBP": "livres"}
    return f"{m.group('s').strip()} {nom[a]} font {_num(float(x.group(1)))} {nom[b]}, monsieur." if x else r


def _call(m):
    """Contact inconnu : réponse immédiate. Contact connu : l'IA lance l'appel, avec validation à l'écran."""
    import calls
    num, who = calls._resolve(m.group("qui"))
    return None if num else f"Je n'ai pas le numéro de {who[:1].upper() + who[1:]}, monsieur. Donnez-le-moi et je l'enregistre."


def _phone(action, say):
    def go(m):
        import phone, media
        if not phone.status().get("connected"):
            return "Le téléphone n'est pas relié pour l'instant, monsieur."
        media.media_control(action, "telephone")
        return say
    return go


def _mic(m):
    import os, webbrowser
    webbrowser.open(f"http://127.0.0.1:{os.getenv('PORT', '8765')}/micro")
    return "Réglage du micro ouvert, monsieur."


def _weather(m):
    import proactive
    q, v = m.groupdict().get("q") or "", m.groupdict().get("v") or ""
    r = (proactive.weather() if not v and q in ("", "aujourd'hui", "du jour") else "") or proactive.weather_forecast(q.replace("du jour", ""), v)
    return None if r.startswith(("Jour non", "Ville intr")) else r


def _meteo_heure(m):
    import proactive
    g = m.groupdict()
    h = 24 if g["h"] == "minuit" else 12 if g["h"] == "midi" else int(g["n"])
    return proactive.weather_hour(h, g.get("q") or g.get("q2") or "", g.get("v") or "") or None


def _paie_agent(m):
    """« Salaire net d'un agent de sécurité à Lausanne » : le net, pas seulement le brut."""
    import pratique
    t = m.string
    c = re.search(r"\b(?:geneve|vaud|valais|neuchatel|jura|berne|lausanne|sion|montreux|vevey|nyon|martigny|fribourg)\b", t)
    a = re.search(r"\b(\d\d) ans\b", t)
    r = pratique.salaire_suisse(53000 / 12, int(a.group(1)) if a else 26, c.group(0) if c else "")
    net = re.search(r"environ ([\d \xa0\u202f]+) CHF net", r).group(1)
    lieu = {"geneve": "à Genève", "vaud": "dans le canton de Vaud", "valais": "en Valais", "neuchatel": "à Neuchâtel", "jura": "dans le Jura", "fribourg": "à Fribourg"}.get(c.group(0), "à " + c.group(0).title()) if c else "en Suisse"
    imp = " À Genève, l'impôt d'un frontalier est retenu sur la paie." if c and c.group(0) == "geneve" else ""
    return (f"Agent de sécurité {lieu}, première année à temps plein : environ {net} francs net par mois.\n- Brut : environ 4 420 francs par mois, soit 53 000 par an (convention collective, barème 2023, un peu plus depuis).\n"
            f"- Retenues : cotisations, chômage, accidents, 2e pilier à {a.group(1) if a else 26} ans.\n- Encore à payer : impôt et assurance maladie.{imp}\n- Nuits et dimanches : des suppléments s'ajoutent, à lire dans le contrat.\nDites « simule mon salaire {lieu} avec 4 420 francs » pour voir ce qui reste à la fin du mois.")


def _allure(m):
    """Allure de course : distance et temps → allure ; distance et allure → temps."""
    q = m.string
    d = re.search(r"\b(\d{1,3}(?:[.,]\d+)?) ?(?:km|kilometres?)\b", q)
    km = float(d.group(1).replace(",", ".")) if d else 42.195 if re.search(r"(?<!semi )(?<!semi-)\bmarathon\b", q) else 21.0975 if "semi" in q else 0
    r = q.replace(d.group(0), " ") if d else q
    al = re.search(r"\b(\d{1,2}) ?(?:min(?:utes?)?|:|')? ?(\d{2})? ?(?:s(?:econdes?)?)? ?(?:au|par|/|le) ?(?:km|kilometre)", r)
    h = re.search(r"\b(\d) ?h(?:eures?)? ?(\d{2})?\b", r); mi = re.search(r"\b(\d{1,3}) ?(?:min(?:utes?)?|')\b ?(\d{2})?", r)
    if not 0.4 <= km <= 100:
        return None
    if al:
        s = int(al.group(1)) * 60 + int(al.group(2) or 0)
    elif h or mi:
        s = ((int(h.group(1)) * 3600 + int(h.group(2) or 0) * 60) if h else int(mi.group(1)) * 60 + int(mi.group(2) or 0)) / km
    else:
        return None
    if not 150 <= s <= 900:
        return None
    a = lambda x: f"{int(round(x)) // 60} min {int(round(x)) % 60:02d}"
    t = lambda x: f"{int(round(x)) // 3600} h {int(round(x)) % 3600 // 60:02d}" if x >= 3600 else a(x)
    k = f"{km:g}".replace(".", ",")
    return (f"{k} km en {t(s * km)} : allure de {a(s)} au kilomètre, soit {3600 / s:.1f} km/h.\n".replace(".", ",", 1) +
            "| Passage | Temps |\n| --- | --- |\n" + "\n".join(f"| {x} km | {t(s * x)} |" for x in sorted({1, 2, 3, 5, 10, 15, 20, 30, 40}) if x < km) + f"\n| {k} km | {t(s * km)} |\n\n"
            f"Partez cinq secondes plus lentement au premier kilomètre ({a(s + 5)}), puis tenez l'allure.\nPour l'essayer : 5 fois 1 km à {a(s)}, deux minutes de repos.")


def _remise(m):
    q = m.string
    p, x = re.search(r"(\d{1,2}(?:[.,]\d+)?) ?(?:%|pour ?cent)", q), re.search(r"(\d[\d ]*(?:[.,]\d+)?) ?(?:€|euros?|francs?|chf)", q)
    if not p or not x:
        return None
    v, t = (float(k.group(1).replace(" ", "").replace(",", ".")) for k in (x, p))
    r = round(v * t / 100 + 1e-9, 2)
    f = lambda y: f"{y:,.2f}".replace(",", " ").replace(".", ",")
    u = "francs" if re.search(r"franc|chf", x.group(0)) else "€"
    return f"Vous payez {f(v - r)} {u} au lieu de {f(v)} : {f(r)} {u} de moins."


def _age_chat(m):
    """Équivalences habituelles : 1 an = 15, 2 ans = 24, puis quatre par an."""
    x = re.search(r"\b(\d{1,2}) (ans?|mois)\b", m.string)
    n = int(x.group(1))
    if x.group(2) == "mois":
        T = {1: 1, 2: 2, 3: 4, 4: 6, 5: 8, 6: 10, 7: 11, 8: 12, 9: 13, 10: 14, 11: 14, 12: 15}
        if n not in T:
            return None
        return f"Un chat de {n} mois correspond à un enfant d'environ {T[n]} an{'s' if T[n] > 1 else ''}. " + ("Il apprend encore avec sa mère : rien d'autre que des soins doux." if n < 3 else "C'est l'âge des bêtises : jeux tous les jours, fenêtres et fils protégés.")
    if not 1 <= n <= 25:
        return None
    h = 15 if n == 1 else 24 + 4 * (n - 2)
    return f"Un chat de {n} an{'s' if n > 1 else ''} a environ {h} ans en âge humain. " + ("Jeune adulte : en pleine forme, un contrôle chez le vétérinaire par an." if n < 7 else "Il entre dans l'âge mûr : un contrôle par an, poids et reins surveillés." if n < 11 else "Chat âgé : deux contrôles par an, et une gamelle d'eau dans chaque pièce.")


def _lecture(m):
    """« Combien de temps pour lire 220 pages ? » : 250 mots par page, 250 mots par minute."""
    n = int(re.search(r"\b(\d{1,4}) pages?\b", m.string).group(1))
    if n < 5:
        return None
    h = lambda x: f"{x} min" if x < 60 else f"{x // 60} h" + (f" {x % 60:02d}" if x % 60 else "")
    s = -(-n // 30)
    return (f"{n} pages : environ {h(n)} de lecture tranquille.\n- Lecteur rapide : {h(round(n * .7))}. Texte difficile, ou lu pour corriger : {h(round(n * 1.7))}.\n- À trente minutes par soir : {s} soir{'s' if s > 1 else ''}.\n"
            "Repère : une minute par page de roman. Chronométrez dix pages pour avoir votre vraie vitesse.")


def _change_simple(m):
    """L'euro et le franc suisse expliqués avec le cours du jour."""
    import money
    x = re.search(r"1 EUR = ([\d.]+) CHF", money.currency_convert(1, "EUR", "CHF"))
    if not x:
        return None
    t = float(x.group(1)); f = lambda v: f"{v:,.0f}".replace(",", " "); g = lambda v: f"{v:.3f}".replace(".", ",")
    return (f"Un euro s'échange contre {g(t)} franc suisse aujourd'hui (cours de la Banque centrale européenne).\n"
            f"- Vous donnez 100 euros : vous recevez {f(100 * t)} francs.\n- Vous gagnez 4 000 francs : cela fait {f(4000 / t)} euros.\n"
            + ("- Sous 1, le franc vaut plus que l'euro. Plus le chiffre baisse, plus un salaire suisse vaut cher en France.\n" if t < 1 else "- Au-dessus de 1, l'euro vaut plus que le franc. Plus le chiffre baisse, plus un salaire suisse vaut cher en France.\n")
            + "- La banque prend une marge, souvent cachée dans son taux : comparez toujours avec ce cours.\nLe cours change chaque jour. Dites « convertis 500 euros en francs » pour le calcul.")


def _google(go):
    """Lecture Google sans IA. Accès coupé : dit tout de suite pourquoi, au lieu de laisser l'IA chercher."""
    import google_apps
    import agenda_lien
    if not google_apps.TOKEN.exists() and not agenda_lien.pret():
        return None
    try:
        return go(google_apps)
    except google_apps.Expired:
        return "La connexion Google a expiré, monsieur : ni mails ni agenda pour l'instant. Un clic la rétablit : à l'accueil, « Reconnecter ». Pour l'agenda, l'adresse secrète dans Réglages, Google évite ces coupures."


def _mails(m):
    d = m.group("d1") or m.group("d2") or ""
    return _google(lambda g: g.unread_summary("hier" if "hier" in d else "aujourd'hui" if d else ""))


def _agenda(m):
    import datetime
    q = m.group("q1") or m.group("q2") or "aujourd'hui"
    t = datetime.date.today()
    if "semaine" in q:
        return _google(lambda g: g.agenda_say(t, t + datetime.timedelta(days=6 if "prochains" in q else 6 - t.weekday()), "cette semaine"))
    n = 2 if q.startswith("apres") else 1 if q == "demain" else 0
    d = t + datetime.timedelta(days=n)
    return _google(lambda g: g.agenda_say(d, d, {0: "aujourd'hui", 1: "demain", 2: "après-demain"}[n]))


def _briefing(m):
    """Briefing vocal (agenda, mails importants, 3 priorités) tel quel : l'IA y ajoutait des détails faux (« pluie faible » le 24/12)."""
    import briefing
    return briefing.briefing_vocal(m.group("bm") or m.group("bm2") or "")


def _disk(m):
    import diskscan
    return diskscan.disk_report()


VILLES = {"tokyo": "Asia/Tokyo", "new york": "America/New_York", "los angeles": "America/Los_Angeles", "londres": "Europe/London", "moscou": "Europe/Moscow",
          "geneve": "Europe/Zurich", "zurich": "Europe/Zurich", "lausanne": "Europe/Zurich", "dubai": "Asia/Dubai", "pekin": "Asia/Shanghai", "shanghai": "Asia/Shanghai",
          "sydney": "Australia/Sydney", "montreal": "America/Montreal", "istanbul": "Europe/Istanbul", "alger": "Africa/Algiers", "casablanca": "Africa/Casablanca",
          "tunis": "Africa/Tunis", "dakar": "Africa/Dakar", "grozny": "Europe/Moscow", "seoul": "Asia/Seoul", "bangkok": "Asia/Bangkok", "berlin": "Europe/Berlin",
          "madrid": "Europe/Madrid", "rome": "Europe/Rome", "bruxelles": "Europe/Brussels", "rio": "America/Sao_Paulo", "miami": "America/New_York", "chicago": "America/Chicago"}


def _clock(m):
    import datetime
    z = VILLES.get(m.group("v").strip())
    if not z:
        return None
    try:
        from zoneinfo import ZoneInfo
        d = datetime.datetime.now(ZoneInfo(z))
    except Exception:              # Windows sans la base des fuseaux : l'IA répondra
        return None
    e = (d.date() - datetime.date.today()).days
    return f"Il est {d.hour} h {d.minute:02d} à {m.group('v').strip().title()}" + (", demain" if e > 0 else ", hier" if e < 0 else "") + ", monsieur."


def _route(m):
    import routes
    g = m.groupdict()
    r = routes.route_plan(g["a"].strip().title(), g["b"].strip().title(), {"a pied": "pied"}.get(g["m"] or "", (g["m"] or "en voiture").replace("en ", "").replace("a ", "")))
    return None if r.startswith(("Itinéraire impossible", "Calcul")) else r


def _route_ici(m):
    """« Combien de temps pour aller à Lausanne ? » : départ de sa ville."""
    import routes, proactive
    r = routes.route_plan(proactive.CITY, m.group("b").strip().title(), {"en moto": "moto", "a moto": "moto", "en velo": "velo", "a velo": "velo", "a pied": "pied"}.get(m.group("m") or m.group("m2") or "", "voiture"))
    return None if r.startswith(("Itinéraire impossible", "Calcul")) else r


def _taux(m):
    import money
    code = lambda s: "CHF" if "suisse" in s or "chf" in s else {"euro": "EUR", "doll": "USD", "livr": "GBP"}.get(s[:4], "CHF")
    a, b = code(m.group("d1")), code(m.group("d2") or ("euro" if code(m.group("d1")) != "EUR" else "chf"))
    r = money.currency_convert(1, a, b)
    x = re.search(r"taux BCE du (\S+) : (1 \w+ = [\d.]+ \w+)", r)
    return f"{x.group(2).replace('.', ',')} (taux BCE du {x.group(1)[8:]}/{x.group(1)[5:7]}), monsieur." if x else r


def _news(m):
    import news
    g = m.groupdict()
    r = news.news_headlines("", int(UN.get(g.get("n") or "", g.get("n") or 5)))
    return None if r.startswith("Je n'ai") else r


def _last_mails(m):
    k = m.group("k") or "3"
    return _google(lambda g: g.last_mails_say(max(2, min(10, int(UN.get(k, k))))))


def _last_mail(m):
    return _google(lambda g: g.last_mail_say())


def _non_lus(m):
    return _google(lambda g: g.last_mails_say(5, non_lus=True))


def _carburant(m):
    import pratique
    return pratique.fuel_prices(m.group("c"), (m.group("v") or "").strip().title())


def _cine(m):
    import pratique
    return pratique.cinema_today("soir" in m.group(0))


def _feries(m):
    import pratique
    return pratique.jours_feries(4 if "jours" in m.group(0) else 1)


def _pluie(m):
    import proactive
    r = proactive.weather_forecast(m.group("q") or "aujourd'hui", (m.group("v") or m.group("v2") or "").strip().title())
    return None if r.startswith(("Jour non", "Ville intr")) else r


def _quel_jour(m):
    import pratique
    return pratique.quel_jour(m.group("j"), m.group("mo"), m.group("an") or "")


def _unites(m):
    import pratique
    return pratique.convertir(m.group("n"), m.group("de"), m.group("vers") or "")


def _secours(m):
    import pratique
    return pratique.secours(m.group(0))


def _salaire(m):
    import pratique
    t = m.group(0)
    x = re.search(r"(\d[\d ']*\d)(?: ?(?:chf|francs?))", t)
    v = float(re.sub(r"[ ']", "", x.group(1))) if x else 0
    a = re.search(r"\b(\d\d) ans\b", t)
    cs = re.findall(r"\b(?:geneve|vaud|valais|neuchatel|jura|berne|lausanne|sion|montreux|vevey|nyon|martigny|fribourg|zurich)\b", t)
    if v >= 1000 and len(set(cs)) > 1:
        r = pratique.salaire_suisse(v, int(a.group(1)) if a else 26)
        return ("Même net avant impôt dans les deux cantons ; seul l'impôt change, monsieur. " + r + " Frontalier : Genève prélève à la source ; Vaud, Valais, Neuchâtel, Jura et Berne laissent en principe l'impôt à la France.")
    c = re.search(r"\b(?:geneve|vaud|valais|neuchatel|jura|berne|lausanne|sion|montreux|vevey|nyon|martigny|fribourg|zurich)\b", t)
    return pratique.salaire_suisse(v, int(a.group(1)) if a else 26, c.group(0) if c else "") if v >= 1000 else None


def _projets(m):
    import projects
    r = projects.overview()
    return "Vos projets en cours, monsieur :\n" + r if r else None


def _naissance(m):
    """« J'ai 26 ans, mon anniversaire est en janvier : en quelle année suis-je né ? » L'IA se trompait d'un an."""
    import datetime
    t = datetime.date.today()
    s = m.group(0)
    age = int(re.search(r"\b(\d{1,3}) ans\b", s).group(1))
    mois = [toolbox.plain(x) for x in MOIS]
    an = re.search(r"\b(20\d\d)\b", s)
    an = int(an.group(1)) if an else t.year
    a = re.search(r"\banniversaire\b.{0,25}?\b(" + "|".join(mois) + r")\b", s) or re.search(r"\bne en (" + "|".join(mois) + r")\b", s)
    if not a:
        return f"Vous êtes né en {an - age} si votre anniversaire est déjà passé cette année, sinon en {an - age - 1}, monsieur."
    c = re.search(r"\b(?:on est|nous sommes|date|en ce)\b.{0,15}?\b(" + "|".join(mois) + r")\b", s)
    ici = mois.index(c.group(1)) if c else t.month - 1
    n = mois.index(a.group(1))
    if n == ici:
        return f"Vous êtes né en {an - age} si l'anniversaire est passé, sinon en {an - age - 1}, monsieur."
    return f"Vous êtes né en {an - age - (n > ici)}, monsieur."


def _jours_entre(m):
    import pratique
    g = m.groupdict()
    a = (g["j1"], g["m1"], g["a1"] or "")
    return pratique.jours_entre(a, (g["j2"], g["m2"], g["a2"] or "") if g["j2"] else None)


def _signes(m):
    import pratique
    return pratique.SIGNES["avc" if re.search(r"avc|accident vasculaire|ait\b", m.group(0)) else "coeur"]


def _schema(m):
    import schema
    return schema.relu(m)


def _seances(m):
    if re.search(r"semaine", m.string) and re.search(r"gagne|rapporte|revenu|combien", m.string) and not re.search(r"\ban\b|annee|vacances|salaire|suisse|francs", m.string):      # « 840 € par mois » oubliait que le mois a plus de quatre semaines (31/12)
        n, p = int(m[1] or m[3]), int(m[2] or m[4]); f = lambda x: f"{round(x):,}".replace(",", " ")
        b = n * p * 52 / 12; c = b * .258
        return (f"{n} séances à {p} € par semaine :\n- Par semaine : {f(n * p)} €.\n- Par mois, en moyenne : {f(b)} €, car un mois compte 4,33 semaines.\n- Cotisations de micro-entreprise, environ 25,8 % : {f(c)} €.\n- Il vous reste environ {f(b - c)} € par mois, avant impôt et trajets.\n\n"
                f"Plus réaliste, avec huit semaines sans séance dans l'année : {f(n * p * 44 / 12 * .742)} € par mois.\nTaux 2026 des activités libérales, formation comprise ; un quart de cotisations en moins la première année si vous obtenez l'ACRE.")
    if not (re.search(r"semaine", m.string) and re.search(r"\ban\b|annee", m.string) and re.search(r"gagne|rapporte|revenu|combien", m.string)) or re.search(r"apres|charges|impot|net|vacances|mois", m.string):
        return None
    n, p = int(m[1] or m[3]), int(m[2] or m[4]); f = lambda x: f"{x:,}".replace(",", " ")
    return (f"{f(n * p * 52)} € par an, si vous ne vous arrêtez jamais ({n} × {p} € × 52 semaines).\nPlus réaliste : {f(n * p * 44)} €, avec 8 semaines sans séance (vacances, annulations).\n"
            f"Soit {f(round(n * p * 44 / 12))} € par mois en moyenne. C'est votre chiffre d'affaires : cotisations, impôt et trajets restent à déduire.")


PROT = (("poulet|dinde", "blanc de volaille", 23, 30), ("steak hache|boeuf|steak", "bœuf à 5 % de matière grasse", 21, 28), ("thon", "thon en boîte, égoutté", 26, 0), ("saumon", "saumon", 20, 24), ("skyr", "skyr", 10, 0), ("fromage blanc", "fromage blanc", 7.5, 0),
        ("lentilles", "lentilles cuites", 9, 0), ("pois chiches", "pois chiches cuits", 8, 0), ("riz", "riz cuit", 2.7, 0), ("pates", "pâtes cuites", 5, 0), ("flocons d'avoine|avoine", "flocons d'avoine", 13, 0), ("whey", "whey en poudre", 77, 0), ("tofu", "tofu ferme", 14, 0), ("amandes", "amandes", 21, 0))


FECULE = (("riz", "riz", 7.5, 2.7), ("pates?", "pâtes", 12, 5), ("lentilles", "lentilles", 24, 9), ("avoine", "flocons d'avoine", 13, 0), ("pain", "pain", 9, 0), ("pois chiches", "pois chiches", 19, 8), ("quinoa", "quinoa", 14, 4.4), ("semoule", "semoule", 12, 4))


def _proteines(q):
    if (o := re.search(r"\b(\d{1,2}|un|deux|trois|quatre|cinq|six) (?:gros |petits )?(?:oeufs?|ufs?)\b", q)) and re.search(r"\b\d{2,4} ?(?:g|grammes?)\b", q):      # œufs et aliments pesés ensemble : les œufs disparaissaient, ou le reste (31/12)
        k = {"un": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6}.get(o[1]) or int(o[1])
        x = [(int(g), next((a for a in FECULE + PROT if re.search(rf"\b(?:{a[0]})\b", t)), None)) for g, t in re.findall(r"\b(\d{2,4}) ?(?:g|grammes?) (?:de |d')?(.+?)(?= et |,|\+| \d{1,4} ?|$)", q)]
        if x and all(b for _, b in x):
            i = lambda v: f"{v:.0f}"
            return ("Protéines du repas :\n" + "\n".join(f"- {g} g de {b[1]} : {i(g * b[2] / 100)} g" + (f" pesés crus, {i(g * b[3] / 100)} g pesés cuits." if b[3] else ".") for g, b in x) + f"\n- {k} œuf{'s' if k > 1 else ''} : {i(k * 6.5)} g.\n"
                    f"Total : environ {i(sum(g * b[2] / 100 for g, b in x) + k * 6.5)} g" + (" si la viande et les féculents sont pesés crus." if any(b[3] for _, b in x) else "."))
        return None
    v = [(int(g), next((a for a in FECULE + PROT if re.search(rf"\b(?:{a[0]})\b", x)), None)) for g, x in re.findall(r"\b(\d{2,4}) ?(?:g|grammes?) (?:de |d')?(.+?)(?= et \d|,|\+| \d{2,4} ?g|$)", q)]
    if len(v) > 1 and all(a for _, a in v) and not re.search(r"\bpar jour|besoin", q):      # tout le repas, pas seulement le premier aliment (29/12)
        n = lambda x: f"{x:.0f}" if x >= 10 else f"{x:.1f}".replace(".", ",")
        L = [(g, a[1], g * a[2] / 100, g * (a[3] or a[2]) / 100) for g, a in v]
        return ("Protéines du repas :\n" + "\n".join(f"- {g} g de {nom} : {n(c)} g pesés crus" + (f", {n(k)} g pesés cuits." if k != c else ".") for g, nom, c, k in L)
                + f"\nTotal : environ {n(sum(x[2] for x in L))} g si tout est pesé cru, {n(sum(x[3] for x in L))} g si tout est pesé cuit.")
    if re.search(r"par jour|besoin|musculation|kilo|faut-il|dois", q):
        return None
    f = lambda x: f"{x:.0f}" if x >= 10 else f"{x:.1f}".replace(".", ",")
    if (m := re.search(r"\b(\d{1,2}|un|deux|trois|quatre|cinq|six) (?:gros |petits )?(?:oeufs?|ufs?)\b", q)):
        n = {"un": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6}.get(m[1]) or int(m[1])
        return f"Environ {f(n * 6.5)} g de protéines pour {n} œuf{'s' if n > 1 else ''} (6 à 7 g par œuf moyen)."
    p = re.search(r"\b(\d{2,4}) ?(?:g|grammes?)\b", q)
    if not p or not 10 <= int(p[1]) <= 2000:
        return None
    g = int(p[1])
    for rx, nom, cru, cuit in PROT:
        if re.search(rf"\b(?:{rx})\b", q):
            if cuit:
                if (e := re.search(r"\b(cru|crue|cuit|cuite)\b", q)):
                    return f"Environ {f(g * (cru if e[1].startswith('cru') else cuit) / 100)} g de protéines dans {g} g de {nom}, pesés {'crus' if e[1].startswith('cru') else 'cuits'}."
                return f"Dans {g} g de {nom} :\n- Pesés crus : environ {f(g * cru / 100)} g de protéines.\n- Pesés cuits : environ {f(g * cuit / 100)} g, car la viande perd de l'eau à la cuisson."
            return f"Environ {f(g * cru / 100)} g de protéines dans {g} g ({nom}, {f(cru)} g pour 100 g)."
    return None


def _charge(q):
    a = re.search(r"\b(\d{1,2}(?: \d)?|un|une|deux|trois|quatre) ?(?:a|amperes?)\b", re.sub(r"\b\d+(?: \d)? ?ah\b", "", q))
    c = re.search(r"\b(\d{1,3})(?: (\d))? ?ah\b", q)
    amp = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4}.get(a[1]) if a else 1
    amp = amp or float(a[1].replace(" ", "."))
    moto = bool(re.search(perso.rx(r"moto|§M"), q))
    cap = [float(c[1] + "." + (c[2] or "0"))] if c else [8, 10] if moto else [45, 60]
    h = [round(x * 1.2 / amp) for x in cap]
    f = lambda x: f"{x:g}".replace(".", ",")
    return (f"Batterie vide : environ {' à '.join(str(x) for x in dict.fromkeys(h))} heures à {f(amp)} A, pour {' à '.join(f(x) for x in cap)} Ah.\nÀ moitié vide : la moitié du temps.\n\n"
            "Calcul : capacité en Ah ÷ ampères du chargeur, plus 20 % de pertes. La capacité est écrite sur la batterie.\n"
            "Chargeur automatique : il s'arrête seul, laissez-le finir. Chargeur simple : débranchez au bout du temps. Endroit aéré, contact coupé. Batterie qui chauffe ou gonfle : arrêtez tout.\n"
            "Elle se revide en deux jours : la batterie est morte, ou quelque chose consomme moto arrêtée.".replace("moto arrêtée", "moto arrêtée" if moto else "voiture arrêtée"))


MET = (("lutte|grappling", "lutte", 6, 10.3), ("judo|jujitsu|jjb", "judo", 10.3, 11.3), ("sac de frappe|sac de boxe|frappe au sac", "sac de frappe", 7, 10.8), ("boxe|sparring|mma", "boxe avec partenaire", 7.8, 9.3),
       ("course|courir|footing|jogging", "course à 10 km/h", 9.3, 9.3))      # pacompendium.com, 2024, relu le 29/12/2026


def _calories(m):
    """MET × poids × durée ; l'IA cherchait 36 s et citait des sites de rameur."""
    q = m.group(0)
    s = next((x for x in MET if re.search(rf"\b(?:{x[0]})\b", q)), None)
    if not s:
        return None
    p = re.search(r"\b(\d{2,3}) ?(?:kg|kilos?)\b", q)
    kg = int(p[1]) if p else 80
    d = re.search(r"\b(\d{1,3}) ?(?:min|minutes?|mn)\b", q)
    h = re.search(r"\b(\d|une|deux|trois) ?(?:h|heures?)\b(?: (?:et )?(demie|\d{2}))?", q)
    t = {"une": 1, "deux": 2, "trois": 3}.get(h[1]) or int(h[1]) if h else 0
    t = t + (0.5 if h[2] == "demie" else int(h[2]) / 60) if h and h[2] else t
    t = t or (int(d[1]) / 60 if d else 0.5 if "demi" in q else 1)
    a, b = (int(round(x * kg * t, -1)) for x in s[2:])
    mn = round(t * 60)
    return (f"{s[1].capitalize()}, {mn} minutes à {kg} kg : " + (f"entre {a} et {b} kilocalories" if a != b else f"environ {a} kilocalories") + ".\n"
            + ("Le bas compte la technique et les pauses, le haut un effort presque continu.\n" if a != b else "") + ("" if p else "Donnez-moi votre poids pour affiner.\n") + "Une montre peut s'en écarter nettement.\nSource : https://pacompendium.com/sports/")


def _kdp(m):
    """Redevance d'un ebook sur Amazon.fr ; fourchette des 70 % élargie le 07/07/2026 (2,69 à 12,99 €), l'IA n'en parlait pas."""
    x = re.search(r"\b(\d{1,3}(?:[.,]\d{1,2})?) ?(?:€|euros?)", m.group(0))
    f = lambda v: f"{v:.2f}".replace(".", ",") + " €"
    p70 = lambda p: 2.69 <= p <= 12.99
    gain = lambda p: .7 * (p / 1.055 - .12) if p70(p) else .35 * p / 1.055
    prix = [float(x[1].replace(",", "."))] if x else [0.99, 2.99, 4.99, 6.99]
    if not .89 <= min(prix) <= 215:
        return "Amazon.fr accepte un ebook entre 0,89 et 215 €."
    return (("Prix d'un ebook sur Amazon.fr :\n\n" if not x else f"Ebook vendu {f(prix[0])} sur Amazon.fr :\n\n") + "| Prix affiché | Taux | Pour vous |\n| --- | --- | --- |\n"
            + "\n".join(f"| {f(p)} | {70 if p70(p) else 35} % | {f(gain(p))} |" for p in prix)
            + "\n\n- 70 % seulement entre 2,69 et 12,99 €. Au-dessous ou au-dessus : 35 %.\n- Compté : TVA de 5,5 % retirée, fichier d'environ 1 Mo. Un livre plein d'images coûte plus cher à livrer.\n- Restent vos cotisations et l'impôt."
            + ("" if x else "\n- Premier roman : 2,99 à 4,99 €. Le tome 1 d'une série peut descendre à 0,99 € pour faire lire la suite.\n- Regardez dix livres du même genre et du même nombre de pages, puis testez un prix pendant un mois.")
            + "\nSource : https://kdp.amazon.com/fr_FR/help/topic/G201645470")


def _heures_sup(m):
    """Heures supplémentaires d'un hôpital public (IHTS), calcul de justice.fr et service-public.fr relu le 30/12/2026."""
    q = m.string
    b = re.search(r"\b(\d[\d ]{2,5})(?:[.,]\d+)? ?(?:€|euros?)", q)
    n = re.search(r"\b(\d{1,3})(?:[.,](\d))? ?(?:h\b|heures?)", q)
    brut, h = float(b[1].replace(" ", "")) if b else 2000, float(f"{n[1]}.{n[2] or 0}") if n else 10
    if not 1000 <= brut <= 9000 or not 0 < h <= 60:
        return None
    f, taux = lambda v: f"{v:.2f}".replace(".", ",") + " €", brut * 12 / 1820
    p = lambda k: taux * k * (min(h, 14) * 1.25 + max(0, h - 14) * 1.27)
    return (f"Heures supplémentaires à l'hôpital public, pour {brut:.0f} € de traitement brut par mois" + ("" if b else " (exemple)") + " :\n\n"
            "| Moment | Une heure | " + f"{h:g} heures |".replace(".", ",") + "\n| --- | --- | --- |\n" + "\n".join(f"| {t} | {f(taux * 1.25 * k)} | {f(p(k))} |" for t, k in (("Jour", 1), ("Dimanche ou férié", 5 / 3), ("Nuit, 21 h à 7 h", 2)))
            + "\n\n- Calcul : traitement annuel ÷ 1 820, × 1,25 pour les 14 premières heures du mois, × 1,27 ensuite. Nuit : doublé. Dimanche : deux tiers en plus. Les deux ne se cumulent pas.\n"
            "- Seulement au-delà de votre cycle, à la demande du service, et si elles ne sont pas récupérées. Une nuit prévue au planning n'est pas une heure supplémentaire.\n- Plafond : 240 heures par an.\n"
            "- Seul le traitement de base compte, avec l'indemnité de résidence : pas les primes.\nVous êtes salarié d'une société privée ? Les règles changent, dites-le moi.\nSource : https://www.justice.fr/fiche/indemnites-horaires-travaux-supplementaires-ihts")


def _etsy(m):
    """Ce qui reste d'une vente Etsy en France, frais de novembre 2026."""
    x = re.search(r"\b(\d{1,3}(?:[.,]\d{1,2})?) ?(?:€|euros?)", m.group(0))
    f = lambda v: f"{v:.2f}".replace(".", ",") + " €"
    reste = lambda p: p - (p * .1164 + .48) * 1.2
    prix = [float(x[1].replace(",", "."))] if x else [4, 7, 12]
    if min(prix) < 1:
        return None
    return ("Prix d'un planner PDF sur Etsy :\n" if not x else f"Vente Etsy à {f(prix[0])} :\n") + "\n".join(f"- Vendu {f(p)} : il reste {f(reste(p))}." for p in prix) + (
        "\n\nCompté par vente, en France : commission 6,5 %, paiement 4 % + 0,30 €, frais réglementaires 1,14 %, annonce 0,20 dollar, et la TVA de 20 % sur ces frais. Retirez encore vos cotisations et l'impôt."
        + ("" if x else "\n\nPour choisir :\n1. Regardez dix planners semblables et bien vendus : placez-vous au milieu.\n2. Sous 4 €, les frais mangent plus d'un quart du prix.\n3. Un lot de trois se vend plus cher que trois pages seules, sans travail en plus.\n4. Changez un seul prix à la fois, pendant un mois.")
        + "\nPublicité externe d'Etsy : 12 à 15 % en plus sur les ventes qu'elle amène.\nSource : https://help.etsy.com/hc/fr/articles/115014483627-Frais-et-taxes-de-vente-sur-Etsy")


def _moi(m):
    if not perso.PRENOM:
        return None
    return f"Vous êtes {perso.COMPLET}, monsieur." + (f" Vous habitez {perso.VILLE}." if perso.VILLE and re.search("habite|qui", m.group(0)) else "")


JOURS_DITS = ("apres-demain", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def _jour_dit(q, moments):
    """Le moment nommé dans la question ; « samedi » donnait la météo du jour même (29/12)."""
    return next((x for x in (*moments, *JOURS_DITS) if re.search(rf"\b{x}\b", q)), "aujourd'hui")


def _ma_ville():
    import re, tools
    if perso.VILLE:
        return f"Vous habitez {perso.VILLE}, monsieur."
    for n in tools.load_notes():
        if (m := re.search(r"\b(?:[Vv]it|[Hh]abite|[Vv]is)\b(?: actuellement)? à ([A-ZÀ-Ý][\w'-]+(?:[ -](?:[A-ZÀ-Ý]|sur|en|le|la|les|de)[\w'-]*)*)", n.get("note", ""))):
            return f"{m.group(1)}, d'après ce que vous m'avez dit."
    from proactive import CITY
    return f"Je suis réglé sur {CITY}. Dites « j'habite à… » pour le confirmer."


def _relu(k):
    def f(m):
        import pratique
        return pratique.RELU.get(k)      # propre à la personne et absente : l'IA s'en charge
    return f


def _sos(m):
    import pratique
    if re.search(r"\b(?:chaleur|insolation|hyperthermie)\b", m.string):
        return pratique.premiers_secours("chaleur")
    if re.search(r"\bascenseur\b", m.string) and re.search(r"\b(?:bloque|coince|panne|arrete)", m.string):
        return pratique.RELU["ascenseur_bloque"]
    q = m.group(0)
    k = ("bebe" if re.search(r"\b(?:bebe|nourrisson)\b", m.string) and re.search(r"etouff|avale de travers", m.string) else "commotion" if "commotion" in q else "etouffement" if re.search(r"etouff|avale de travers", q) else "arret" if re.search(r"arret cardiaque|respire (?:plus|pas)|massage", q) else "saignement" if re.search(r"saign|hemorrag", q) else "brul" in q and "brulure"
         or "malaise")
    if k == "arret":
        return pratique.premiers_secours(k) + __import__("coeur").direct()
    return pratique.premiers_secours(k)


def _moto_temps(m):
    import pratique, proactive
    q = m.group(0)
    j = _jour_dit(q, ("demain matin", "demain soir", "apres-demain", "demain", "ce soir", "ce week-end"))
    r = proactive.weather_forecast("week-end" if j == "ce week-end" else j, "")
    if j == "ce week-end":
        return None
    c = pratique.moto_meteo(r or "")
    return f"{c} {r}" if c else None


def _sorties(m):
    import pratique
    return pratique.cinema_semaine()


def _sortie_deux(m):
    """« demain soir » : les musées sont fermés, on ne garde que la ligne du soir (29/12)."""
    import pratique
    t = pratique.RELU.get("sortie_deux")
    s = t and re.search(r"\bsoir\b", m.string) and re.search(r"^- Le soir : (.+)$", t, re.M)
    if not s:
        return t
    L = [x.strip(" .") for x in re.split(r",? ou |, ", s[1]) if x.strip(" .")]
    return "Sortie à deux, le soir :\n" + "\n".join(f"- {x[0].upper() + x[1:]}." for x in L) + "\nMon choix : le premier s'il y a une date ce soir-là, sinon le dernier. Dites « cinéma ce soir » pour les séances, « météo demain soir » pour le trajet."


def _habitants(m):
    import pratique
    v = next(x for x in m.groups() if x)
    return None if re.search(r"\b(?:suisse|france|canton|europe|monde|departement|region)\b", v) else pratique.habitants(v)


def _dimanche(m):
    import pratique, proactive
    return pratique.dimanche(proactive.CITY)


def _chrono(m):
    import chrono
    return chrono.lance(m.string)


def _placement(m):
    import pratique
    q = m.string
    n = lambda x: float(re.sub(r"\s", "", x).replace(",", "."))
    t, a = re.search(r"(\d+(?:[.,]\d+)?) ?(?:%|pour ?cent)", q), re.search(r"(\d+(?:[.,]\d+)?) ?ans?\b", q)
    par = re.search(r"(\d[\d ]*(?:[.,]\d+)?) ?(?:€|euros?) (?:par|chaque|tous les) mois", q)
    c = re.search(r"(\d[\d ]*(?:[.,]\d+)?) ?(?:€|euros?)", q.replace(par[0], " ") if par else q)
    if not (t and a and (par or c)):
        return None
    t, a, c, p = n(t[1]), n(a[1]), n(c[1]) if c else 0.0, n(par[1]) if par else 0.0
    return pratique.placement(c, t, a, p) if 0 < t <= 30 and 0 < a <= 60 and 0 < c + p < 1e8 else None


def _demission(m):
    import pratique
    return pratique.lettre_demission()


def _news_ville(m):
    import news, proactive
    v = m.group("v").strip()
    if v in ("ici", "chez moi", "dans ma ville"):
        v = toolbox.plain(proactive.CITY)
    if re.match(r"(?:propos|la |l'|une? )", v):
        return None
    r = news.news_headlines((perso.get("actu_ville", v) if v == perso.plain(perso.VILLE) else v) + " when:3d", 5)
    return re.sub(r" sur [^\n]{3,60}? when:3d", f" à {v.title()}", r)


def _gros(m):
    import diskscan
    return diskscan.disk_report()


def _matchs_jour(m):
    import sport
    r = sport.matchs_du_jour(m.group("j") or "aujourd'hui")
    return None if r.startswith("Matchs du jour indisponibles") else r


def _manteau(m):
    import pratique, proactive
    q = m.group(0)
    j = _jour_dit(q, ("demain matin", "demain soir", "apres-demain", "demain", "ce soir", "cette nuit"))
    v = re.search(r"\b(?:a|pour) (geneve|lausanne|paris|lyon|sion|fribourg|neuchatel|berne|zurich|annecy|grenoble|clermont-ferrand)\b", q)
    r = proactive.weather_forecast(j, v.group(1).title() if v else "")
    c = pratique.manteau(r or "")
    return f"{c} {r}" if c else None


def _appart(m):
    import appart
    v = m.group("v").strip()
    if toolbox.plain(v) not in appart.ZONES:
        return None
    x = m.group(0)
    p = re.search(r"(\d[\d ']{2,6})\s*(?:francs?|chf|fr\b)", x)
    n = re.search(r"(\d(?:[.,]5)?)\s*pieces?", x)
    v = {"geneve": "Genève", "neuchatel": "Neuchâtel", "delemont": "Delémont", "bale": "Bâle"}.get(v, v.title())
    if "studio" in x:
        return appart.rent_search(v, int(re.sub(r"\D", "", p.group(1))) if p else 0, 0, 1.5)
    return appart.rent_search(v, int(re.sub(r"\D", "", p.group(1))) if p else 0, float(n.group(1).replace(",", ".")) if n else 0)


def _depense_sup(m):
    import money
    return money.expense_remove()


def _habitude(m):
    import habits
    return habits.habit_add(_orig(m, m.group("x").strip()))


def _crees(m):
    """Fichiers rangés aujourd'hui dans Documents\\Jarvis."""
    import datetime, pathlib
    r = pathlib.Path.home() / "Documents" / "Jarvis"
    t = datetime.datetime.combine(datetime.date.today(), datetime.time()).timestamp()
    ls = sorted(((p.stat().st_mtime, p) for p in r.rglob("*") if p.is_file() and not p.name.startswith("~$") and not any(x.startswith(".") for x in p.relative_to(r).parts)), reverse=True) if r.exists() else []
    ls = [(s, p) for s, p in ls if s >= t]
    if not ls:
        return "Aucun fichier créé aujourd'hui, monsieur. Le détail de nos échanges est dans la conversation."
    return f"{len(ls)} fichier{'s' if len(ls) > 1 else ''} créé{'s' if len(ls) > 1 else ''} aujourd'hui, monsieur :\n" + "\n".join(f"- {datetime.datetime.fromtimestamp(s):%H:%M} {p.name}" for s, p in ls[:12])


def _conges(m):
    if re.search(r"\b(?:mi-temps|temps partiel|\d\d ?%|jours par semaine)", m.string):
        return __import__("pratique").RELU["conges_partiel"]
    return ("Privé : 30 jours ouvrables par an, soit 5 semaines (2,5 par mois). Fonction publique, hôpital public compris : 25 jours ouvrés pour un temps plein sur 5 jours. "
            "À l'hôpital public, 1 jour de plus pour 3 à 5 jours pris hors du 1er mai au 31 octobre, 2 jours à partir de 6. Source : https://www.service-public.gouv.fr/particuliers/vosdroits/F488")


def _tele(m):
    import tele
    t = m.group(0)
    c = next((k for k in sorted((toolbox.plain(v) for v in tele.NOMS.values()), key=len, reverse=True) if re.search(rf"\b{re.escape(k)}(?!\w)", t)), "")
    return tele.tv_programme("en ce moment" if re.search(r"moment|maintenant", t) else "demain" if "demain" in t else "ce soir", c)


def _heure_change(m):
    import pratique
    a = re.search(r"\b(20\d\d)\b", m.group(0))
    return pratique.heure_change(int(a.group(1)) if a else 0)


def _bouchons(m):
    import proactive, urllib.parse
    v = (m.group("v") or "").strip().title()
    if v and v != proactive.CITY:
        return f"Je ne lis pas le trafic en direct, monsieur. Trafic à {v} : https://www.google.com/maps/search/{urllib.parse.quote_plus('trafic ' + v)}"
    return f"Je ne lis pas le trafic en direct, monsieur. Carte du trafic à {proactive.CITY} : https://www.google.com/maps/@{proactive.LAT},{proactive.LON},13z/data=!5m1!1e1"


def _depenses(m):
    import money
    r = money.budget_report()
    return r if not r.startswith("Aucune") else "Aucune dépense notée ce mois-ci, monsieur. Dites par exemple « j'ai dépensé 12 euros en essence », je la note."


def _mail_de(m):
    return _google(lambda g: g.last_from_say(m.group("x").strip()))


def _batterie_tel(m):
    import phone
    s = phone.status_cached()
    if not s.get("connected"):
        return "Votre téléphone n'est pas relié à Jarvis en ce moment, monsieur : je ne peux pas lire sa batterie."
    b = s.get("battery")
    return f"Batterie du téléphone {s.get('model') or ''} : {b} %, monsieur.".replace("  ", " ") if b is not None else None


def _mdp(m):
    """Créé et affiché sur place : il ne passe par aucune IA en ligne."""
    import pctools
    return pctools.password_generate(16, "phrase" if "phrase" in m.group(0) else "mot de passe")


def _agenda_prochaine(m):
    import datetime
    t = datetime.date.today()
    l = t + datetime.timedelta(days=7 - t.weekday())
    return _google(lambda g: g.agenda_say(l, l + datetime.timedelta(days=6), "la semaine prochaine"))


def _ou_en_est(m):
    import projects
    return projects.etat(m.group("p"))


def _micro_coupe(m):
    import wake
    d = re.search(r"\b(?:pendant|pour) (?:(\d+|une?|deux|trois|quatre) )?(minutes?|heures?)", digits(m.string))
    n = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4}.get(d[1]) or int(d[1] or 1) if d else 0
    s = n * (3600 if d and d[2].startswith("h") else 60)
    wake.ecouter(False, s)
    quand = f" pendant {n} {'heure' if s >= 3600 and d[2].startswith('h') else 'minute'}{'s' if n > 1 else ''}" if s else ""
    return f"Micro coupé{quand}, monsieur. Je n'écoute plus rien. Pour le remettre : touchez « Micro coupé » en haut de l'écran, ou écrivez « remets le micro »."


def _micro_remis(m):
    import wake
    wake.ecouter(True)
    return "Micro remis, monsieur. « Hey Jarvis » marche dans quelques secondes."


def _micro(m):
    import pratique
    t = m.group(0)
    x = re.search(r"(\d[\d ]*(?:[.,]\d+)?) ?(?:€|euros?|e\b)", t)
    return pratique.charges_micro(float(x.group(1).replace(" ", "").replace(",", ".")), t) if x else None


def _gros_fichiers(m):
    import diskscan
    return diskscan.plus_gros_fichiers()


def _duree_train(m):
    import trains, proactive
    r = trains.train_search((m.group("a") or m.group("a2") or proactive.CITY).strip().title(), m.group("b").strip().title())
    return None if r.startswith("Jour non") else r


def _avale(m):
    import pratique
    return pratique.secours("antipoison") + " Ne faites pas vomir, ne donnez rien à boire sans leur avis. Gardez l'emballage."


def _rebours(m):
    import pratique
    return pratique.compte_a_rebours((m.group("d") or m.group("d2")).strip())


def _train(m):
    import trains
    g = m.groupdict()
    r = trains.train_search(g["a"].strip().title(), g["b"].strip().title(), g.get("q") or "")
    return None if r.startswith("Jour non") else r


def _prix(m):
    import shopping
    r = shopping.price_compare(m.group("x").strip())
    return None if r.startswith(("Aucun prix", "Je n'ai")) else r


def _match(m):
    import sport
    x = m.group("d") or ""
    r = sport.team_matches(m.group("e").strip(), "prochain" if x.startswith("proch") or "quand" in m.group(0)[:6] else "dernier")
    return None if r.startswith("Équipe introuvable") else r


def _soleil(m):
    import proactive
    return proactive.sun(m.group("j") or "", (m.group("v") or "").strip().title()) or None


def _journee(m):
    """Agenda + rappels + tâches : « rien à faire » ne doit pas oublier la liste de tâches."""
    import datetime, proactive
    j = m.group("j") or "aujourd'hui"
    days = proactive._jours(j)
    if len(days) != 1:
        return None
    d = datetime.date.today() + datetime.timedelta(days=days[0])
    out = [_google(lambda g: g.agenda_say(d, d, j)) or "Agenda non connecté."]
    r = [f"{x['when'][11:16]} {x['text']}" for x in proactive.pending() if x["when"][:10] == d.isoformat()]
    if r:
        out.append("Rappels : " + " ; ".join(r) + ".")
    t = proactive.tasks_list()
    out.append("Aucune tâche en attente." if t.startswith("Aucune") else "Tâches en attente :\n" + t)
    return "\n".join(out)


def _sauvegarde(m):
    import datetime, safefile, memory_ext
    z = sorted(safefile.SAVES.glob("20*.zip"), key=lambda p: p.stat().st_mtime) if safefile.SAVES.is_dir() else []
    out = [f"Dernière sauvegarde sur le PC : {datetime.datetime.fromtimestamp(z[-1].stat().st_mtime):%d/%m à %H:%M}." if z else "Aucune sauvegarde sur le PC."]
    if memory_ext.ETAT.get("fait"):
        out.append(f"Sur Google Drive : {str(memory_ext.ETAT['fait']).replace('T', ' à ')[:19]}.")
    if memory_ext.ETAT.get("erreur"):
        out.append(f"Dernière erreur Drive : {memory_ext.ETAT['erreur']}")
    return " ".join(out)


def _telecharge(m):
    import tools
    return tools.recent_downloads()


def _livre(m):
    import livre
    p = livre.trouver(re.sub(r"^(?:intitule |appele )", "", m.group("t").strip()))
    return livre.etat(livre.load(p)) if p else None


def _mon_chapitre(m):
    import livre
    n, u = m.group("n") or m.group("n2"), m.group("u") or m.group("u2") or ""
    n = UN.get(n, n)
    q = "" if not n else f"Résume ce passage en {n} phrases : qui, où, ce qui se passe." if u.startswith("phrase") else \
        f"Résume ce passage en exactement {n} points numérotés (1. 2. 3.), une ligne et une phrase par point, sans introduction."
    r = livre.book_read((m.group("t") or "mon livre").strip(), m.group("c"), q)
    return None if r.startswith(("Aucun", "Lecture")) else r


def _chapitre(m):
    import livre
    r = livre.book_read(m.group("t").strip(), m.group("c"))
    return None if r.startswith(("Aucun", "Lecture")) else r


def _offres(m):
    import offres
    v = m.group("v").strip()
    if toolbox.plain(v) not in offres.SUISSE:
        return None
    x = _RAW[0]
    k = re.search(r"emploi\s+(?:de\s+|d['’]\s*|comme\s+|pour\s+)?(.{3,50}?)\s+(?:à|a|en|au|dans le|sur)\s+", x, re.I) or re.search(r"offres?\s+(?:de\s+|d['’]\s*)(?!emploi)(.{3,50}?)\s+(?:à|a|en|au|dans le|sur)\s+", x, re.I)
    return offres.job_search(re.sub(r"^(?:un |une |des )", "", k.group(1)) if k and m.group("k") else "", v.title())


def _temps_pc(m):
    import awareness
    return awareness.activity_today("semaine" if "semaine" in m.group(0) else "")


def _oublie_tout(m):
    import memclean
    return memclean.oublier_nom(m.group("x") or m.group("y"))


def _oublie(m):
    import tools
    r = tools.forget(m.group("x").strip())
    return None if r.startswith("Je n'ai aucune") else r


def _ouvert(m):
    import urllib.parse, proactive
    v = (m.group("v") or proactive.CITY).strip().title()
    x = m.group("x")
    u = "https://www.google.com/maps/search/" + urllib.parse.quote_plus(f"{x} ouvert {v}")
    return f"Je ne peux pas vérifier les horaires d'ouverture, monsieur. Google Maps, {x} ouverts à {v} : {u}"


def _garde(m):
    import routes
    return routes.place_search("pharmacie de garde", "")


def _files(m):
    import tools
    q = re.sub(r"^(?:(?:mon|ma|mes|le|la|les|un|une|l'|d') ?)+", "", (m.group("f") or m.group("f2")).strip())
    if len(q) < 2 or len(q.split()) > 5:
        return None
    r = tools.find_files(q, limit=10)
    if r.startswith("Aucun"):
        return f"Aucun fichier dont le nom contient « {q} », monsieur."
    return r


def _task_del(m):
    import proactive
    r = proactive.task_remove(m.group("t"))
    return None if r == "Tâche introuvable." else r


def _tasks(m):
    import proactive
    r = proactive.tasks_list()
    return "Aucune tâche en cours, monsieur." if r.startswith("Aucune") else "Vos tâches :\n" + r


def _rappel_suivant(m):
    import datetime, proactive
    r = sorted(proactive.pending(), key=lambda x: x["when"])
    if not r:
        return "Aucun rappel prévu, monsieur."
    d = datetime.datetime.fromisoformat(r[0]["when"])
    mn = max(0, int((d - datetime.datetime.now()).total_seconds() // 60))
    dans = f"{mn} min" if mn < 60 else f"{mn // 60} h {mn % 60:02d}" if mn < 2880 else f"{mn // 1440} jours"
    return f"Prochain rappel : « {r[0]['text']} », le {d:%d/%m à %H:%M}, dans {dans}."


def _minuteur(m):
    import proactive
    n, u, x = int(1 if m.group("n") == "une" else UN.get(m.group("n"), m.group("n"))), m.group("u"), m.group("x")
    k = 3600 if u.startswith("h") else 60 if u.startswith("m") else 1
    s = n * k + (int(x) * (60 if k == 3600 else 1) if x else 0)
    if not 0 < s <= 86400:
        return None
    nom = "heure" if k == 3600 else "minute" if k == 60 else "seconde"
    return proactive.timer(s, f"{n} {nom}{'s' if n > 1 else ''}" + (f" {int(x):02d}" if x else ""))


def _minuteur_stop(m):
    import proactive
    return proactive.timer_stop()


def _routine_sup(m):
    import routines
    r = routines.routine_remove(m.group("x"))
    return "Je ne trouve pas cette routine. " + routines.routine_list() if r == "Routine introuvable." else r


def _rappel_repete(m):
    import routines
    when, goal = m.group("w1") or m.group("w2"), m.group("g1") or m.group("g2")
    if not routines.parse(when):
        return None
    r = routines.routine_add("rappel : " + _orig(m, goal), when)
    return re.sub(r"Routine \w+ créée : (.+?) — rappel : ", r"Rappel répété, \1 : ", r) if r.startswith("Routine") else r if "existe" in r else None


def _depense(m):
    import money
    return money.expense_add(m.group("n").replace(" ", ""), _orig(m, m.group("l")).strip() if m.group("l") else "")


def _depense_fix(m):
    import money
    return money.expense_fix(m.group("n"))


def _rappel_bouge(m):
    import proactive
    g = m.groupdict()
    r = proactive.reminder_move((("moins " if m.group(0).startswith("avance") else "de ") if g.get("p") in ("de ", "d'") else "") + g["w"].strip(), (g.get("x") or "").strip())
    return r if r.startswith("Rappel déplacé") or "déjà passé" in r or "Précisez" in r else None


def _rappel_ce(m):
    import proactive
    r = proactive._dernier()
    if not r:
        return None
    l = proactive._load()
    n = next(i for i, x in enumerate(l) if not x.get("done") and x["text"] == r["text"] and x["when"] == r["when"])
    del l[n]; proactive._save(l)
    return f"Rappel supprimé : « {r['text']} »."


def _rappel_sup(m):
    import proactive
    x = toolbox.plain(m.group("x")).strip()
    r = [y for y in proactive.pending() if x in toolbox.plain(y["text"])]
    return proactive.reminder_remove(r[0]["text"]) if len(r) == 1 else None


def _jour_dans(m):
    import datetime
    n = int(m.group("n")) * (7 if m.group("u").startswith("sem") else 1)
    d = datetime.date.today() + datetime.timedelta(days=n)
    return f"Dans {m.group('n')} {m.group('u')} : {JOURS[d.weekday()]} {d.day} {MOIS[d.month - 1]} {d.year}, monsieur."


def _reminders(m):
    import proactive
    return proactive.reminders_list()


DAYS = "(?:" + "|".join(JOURS) + ")"
HEURE = r"a (?:\d{1,2} ?(?:h|:) ?(?:\d{2})?|midi)"
EACH = (rf"(?:(?:tous les (?:jours|matins|midis|soirs|{DAYS}s?(?: et {DAYS}s?)?)|chaque (?:jour|matin|midi|soir|{DAYS})|en semaine|du {DAYS} au {DAYS}|le week-end) {HEURE})")
DEV = r"(?:euros?|francs? suisses?|chf|dollars?|livres?)"
RECENT = r"(?:aujourd'hui|depuis (?:hier|ce matin|aujourd'hui))"
JOUR = r"(?:aujourd'hui|demain|apres[- ]demain|(?:de )?(?:la|cette) semaine|(?:les |ces )?prochains jours de la semaine)"
MOMENT = rf"(?:ce soir|cette nuit|ce matin|cet apres[- ]midi|(?:demain|apres[- ]demain|{DAYS}) (?:matin|soir|apres[- ]midi))"
QUAND = rf"(?:{MOMENT}|aujourd'hui|du jour|demain|apres[- ]demain|{DAYS}(?: prochain)?|(?:ce |le )?week[- ]?end|(?:de )?(?:la|cette) semaine|les prochains jours)"
SON = r"(?:le |du )?(?:son|volume)"
RULES = [(re.compile("^" + PRE + r"(?:" + perso.rx(rx) + ")" + POST + "$"), f) for rx, f in [
    (r"(?=.*\bmassage cardiaque\b)(?=.*\b(?:entrain\w*|m'entrainer|exercice|reviser|pratiquer|metronome|rythme)\b)(?!.*\brappel\w*\b).{10,120}", lambda m: __import__("coeur").direct(m.string) if not m.string.count("metronome") else __import__("pratique").premiers_secours("arret") + __import__("coeur").direct()),
    (rf"(?:(?:mets|met|regle|baisse|monte|passe) )?{SON}(?: du pc)? (?:a |sur )?(?P<n>\d{{1,3}}) ?%?", _pc("volume", "n")),
    (rf"(?:monte|augmente)(?: un peu)? {SON}(?: un peu)?|plus fort", _media("volume+", "Volume augmenté.")),
    (rf"(?:baisse|diminue)(?: un peu)? {SON}(?: un peu)?|moins fort", _media("volume-", "Volume baissé.")),
    (rf"coupe {SON}|mets en muet|muet", _pc("muet")),
    (rf"(?:remets|remet|retablis|reactive) {SON}", _pc("son")),
    (r"(?:mets |met |regle |baisse |monte |passe )?(?:la )?luminosite (?:a |sur )?(?P<n>\d{1,3}) ?%?", _pc("luminosite", "n")),
    (r"verrouille (?:le pc|l'ordinateur|l'ordi|la session)", _pc("verrouiller")),
    (r"eteins l'ecran", _pc("ecran_off")),
    (r"annule l'(?:arret|extinction)(?: du pc)?", _pc("annuler")),
    (r"(?:musique|chanson|morceau|titre) suivante?|(?:passe|mets) (?:a )?la (?:musique|chanson) suivante", _media("suivant", "Morceau suivant.")),
    (r"(?:(?:je (?:te|vous) souhaite )?(?:une )?(?:tres )?(?:bonne|heureuse|belle) (?:et heureuse )?annee(?: 20\d\d)?(?: a (?:toi|vous|tous))?(?: jarvis)?(?: aussi)?)", _voeux),
    (r"(?=.*\b(?:changements?|change|changent|nouveautes?)\b)(?=.*\bjanvier\b|.*\b2027\b)(?=.*\b(?:france|salaries?|salaires?|paies?|smic|loi|lois|1er janvier)\b)(?!.*\b(?:heure|suisse|roman|livre|retraites?|impots?|voiture|malus)\b).{15,120}", _relu("janvier_2027")),
    (r"(?:(?:cherche|trouve|montre|affiche|liste|analyse)(?:[ -]moi)? )?(?:tous )?(?:mes |les |des |ai-je des |j'ai des |est-ce que j'ai des )(?:doublons|(?:fichiers?|photos?|videos?)(?: qui sont)? en double)(?: (?:sur|dans) (?:mon |le |l')?(?:pc|ordinateur|ordi|disque))?", lambda m: __import__("doublons").dit()),
    (r"(?=.*\b(?:lettre|courrier|mise en demeure|demande ecrite)\b)(?=.*\b(?:ecris|redige|fais|prepare|cree|veux|voudrais|besoin|faire|rediger|ecrire)\b)(?=.*\b(?:caution|depot de garantie)\b)(?!.*\bsuisse\b).{12,170}", lambda m: __import__("lettres").dit("caution", SOURCE.t)),
    (r"(?=.*\b(?:lettre|courrier|mise en demeure|demande ecrite)\b)(?=.*\b(?:ecris|redige|fais|prepare|cree|veux|voudrais|besoin|faire|rediger|ecrire)\b)(?=.*\bcumul\w*\b)(?=.*\b(?:activites?|emplois?|coach\w*|micro)\b).{12,170}", lambda m: __import__("lettres").dit("cumul")),
    (r"(?=.*\b(?:lettre|courrier|mise en demeure|demande ecrite)\b)(?=.*\b(?:ecris|redige|fais|prepare|cree|veux|voudrais|besoin|faire|rediger|ecrire)\b)(?=.*\b(?:colis|commande|livraison|livre)\b)(?=.*\b(?:jamais|pas|non|recue?|livree?)\b)(?=.*\b(?:recue?|livree?|arrivee?|livraison)\b)(?!.*\b(?:roman|editeur|vinted)\b).{12,170}", lambda m: __import__("lettres").dit("colis", SOURCE.t)),
    (r"(?=.*\b(?:lettre|courrier|mise en demeure|demande ecrite)\b)(?=.*\b(?:ecris|redige|fais|prepare|cree|veux|voudrais|besoin|faire|rediger|ecrire)\b)(?=.*\bcontest\w*\b)(?=.*\bfactures?\b).{12,170}", lambda m: __import__("lettres").dit("facture", SOURCE.t)),
    (r"(?=.*\b(?:caution|depot de garantie)\b)(?=.*\b(?:proprietaire|bailleur|agence|recuperer|rend\w*|rendre|garde)\b)(?!.*\b(?:lettre|courrier|suisse|combien)\b).{12,140}", _relu("caution_rendue")),
    (r"(?=.*\b(?:freins?|plaquettes?|disques?)\b)(?=.*\b(?:uses?|usure|usees?|changer|savoir)\b)(?=.*\b(?:voiture|auto|§A)\b)(?!.*\b(?:moto|velo|prix)\b).{12,120}", _relu("freins_voiture")),
    (r"(?=.*\b(?:fin|denouement|terminer|finir)\b)(?=.*\b(?:roman|livre|histoire)\b)(?=.*\b(?:comment|ecrire|reussir|conseils?)\b)(?!.*\b(?:page|promo\w*|vendre|date)\b).{12,110}", _relu("fin_roman")),
    (r"(?=.*\b(?:prises?|techniques?|bases?)\b)(?=.*\blutte\b)(?=.*\b(?:premier|premieres?|debutant\w*|commencer|apprendre)\b)(?!.*\b(?:seance|cours|enfants?|exercices?)\b).{12,120}", _relu("premieres_prises")),
    (r"(?=.*\btiktok\b)(?=.*\b(?:lancer|commencer|demarrer|zero|debuter|percer)\b)(?!.*\b(?:heure|plan|calendrier|script|idees?)\b).{12,120}", _relu("lancer_tiktok")),
    (r"(?=.*\b(?:garer|gare|stationne\w*|parking)\b)(?=.*\b(?:motos?|scooter|§M)\b).{12,130}", _relu("garer_moto")),
    (r"(?=.*\bchat(?:te|on)?\b)(?=.*\bage\b)(?=.*\b(?:humain|humaine|homme|equivalent)\b)(?=.*\b\d{1,2} (?:ans?|mois)\b).{12,110}", _age_chat),
    (r"(?=.*\b(?:dos|lumbago|reins)\b)(?=.*\b(?:coince\w*|bloque\w*|lumbago|tour de reins)\b)(?!.*\b(?:exercices? pour|roman|scene|patient|video)\b).{10,120}", _relu("dos_coince")),
    (r"(?=.*\b(?:idees?|sujets?)\b)(?=.*\b(?:videos?|tiktok|reels?|shorts?)\b)(?=.*\blutte\b)(?!.*\b(?:script|legende|titre|planning|calendrier|semaine)\b).{12,120}", _relu("videos_lutte")),
    (r"(?=.*\b(?:repos|recuperer|recuperation)\b)(?=.*\bnuits\b)(?=.*\b(?:combien|jours?|heures?|cycle|apres)\b)(?=.*\b(?:[2-5]|deux|trois|quatre|cinq) nuits\b)(?!.*\b(?:planning|calendrier|sommeil|dormir|dois je|fais|cree|entre deux)\b).{12,120}", _relu("repos_cycle")),
    (r"(?=.*\b(?:combien de temps|combien de jours|jusqu'a quand|garder|conserver|se (?:garde|conserve)\w*|encore bonn?e?s?)\b)(?=.*\b(?:garde\w*|garder|conserve\w*|conserver|frigo|entame\w*|ouvert\w*|manger|bonn?e?s?)\b)(?!.*\b(?:poulet|pates|plats?|restes?|papiers?|photos?|documents?|factures?|fiches?|moto|voiture|secret|chat|chien|cuire|cuisson|regime|recette|forme|calme|enfants?|sang froid)\b).{12,110}", lambda m: __import__("conserve").dit(m)),
    (r"(?=.*\b(?:discours|toast|mot|phrase)\b)(?=.*\b(?:minuit|nouvel an|reveillon|nouvelle annee|trinquer)\b)(?!.*\b(?:mail|clients?|collegues?|patron|sms|message)\b).{12,110}", _relu("discours_minuit")),
    (r"(?=.*\b(?:quelqu'un|ami|amie|copain|personne|invite\w*|il|elle|pote)\b)(?=.*\b(?:trop bu|bu trop|ivre mort|coma ethylique|saoul|cuite)\b)(?=.*\b(?:aider|faire|quoi|gerer|reveille|dort|comment)\b)(?!.*\b(?:patient|urgences|volant|roman|scene|garde|agent)\b).{12,120}", _relu("trop_bu")),
    (r"(?=.*\b(?:chat|chien|chaton|chiot|animal|animaux)\b)(?=.*\b(?:petards?|feux? d'artifice|explosions?)\b).{12,120}", _relu("animal_petards")),
    (r"(?=.*\b(?:magasins?|commerces?|supermarches?|courses|boulangeries?|ouverts?)\b)(?=.*\b(?:1er janvier|jour de l'an|nouvel an|jours? feries?)\b)(?=.*\b(?:ouverts?|ouvrent|ferme\w*|faire (?:mes|les|des) courses|trouver)\b)(?!.*\b(?:suisse|travail\w*|paye|majore\w*)\b).{12,120}", _relu("magasins_ferie")),
    (r"(?=.*\bsmic\b)(?=.*\b(?:combien|montant|vaut|est de|quel|net|brut|2027)\b)(?!.*\b(?:augment\w*|hausse|suisse|genev\w*|apprenti|calcule|heures?|mi[ -]temps|change\w*|1er janvier)\b).{6,80}", _relu("smic_2027")),
    (r"(?=.*\b(?:recuperer|recupere|tenir|remettre|apres)\b)(?=.*\bnuit blanche\b)(?!.*\b(?:roman|scene|conduire|volant|enfant)\b).{12,110}", _relu("nuit_blanche")),
    (r"(?=.*\b(?:plan|strategie|comment|etapes?|programme)\b)(?=.*\b(?:vendre|vente|lancer|ventes)\b)(?=.*\bplanners?\b)(?=.*\b(?:janvier|premiers?|premieres?|ce mois|quatre semaines|mois)\b)(?!.*\b(?:tiktok|instagram|photos?|annonce|publicite|pub|description|titre|tags?|prix|combien|quand|moment|semaine\b(?!s))\b).{12,120}", _relu("plan_planner")),
    (r"(?=.*\bobjectifs?\b)(?=.*\b(?:coaching|coach|seances?|clients?)\b)(?=.*\b(?:annee|2027|realistes?|fixer|mois)\b)(?!.*\b(?:range|note|ajoute|supprime|epargne)\b).{12,110}", _relu("objectif_coaching")),
    (r"(?:quel temps (?:fait-il|fera-t-il|il fera|va-t-il faire|il va faire)|(?:quelle (?:est |sera )?|donne(?:-moi| moi)? )?(?:la )?meteo) (?:pour |de |du |le |ce |au )*(?P<q>\d{1,2}(?:er)? (?:janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre))(?: a (?P<v>[a-z][a-z' -]{2,30}))?", lambda m: __import__("proactive").weather_forecast(m.group("q"), (m.group("v") or "").strip().title())),
    (r"(?=.*\brevenus?\b)(?=.*\b(?:possibles?|cette annee|sur l'annee|annuels?|2027|prevision\w*|estim\w*|simul\w*|projection)\b)(?=.*\b(?:tableau|fais|cree|simul\w*|estim\w*|combien|montre|calcule|prevision\w*|projection)\b)(?!.*\b(?:passifs?|suisse|impot|declar\w*|location|immobilier|depenses?|bilan)\b).{12,130}", lambda m: __import__("previsionnel").dit(m)),
    (r"(?=.*\b(?:revision|reviser|entretien|entretenir|vidange)\b)(?=.*\b(?:voiture|auto)\b)(?=.*\b(?:moi[ -]meme|seul|comment|etapes)\b)(?!.*\b(?:moto|prochaine?|quand|note|combien|prix|assurance|code|§A)\b).{12,110}", _relu("revision_voiture")),
    (r"(?=.*\b(?:appartement|appart|logement|loyer)\b)(?=.*\bgeneve\b)(?=.*\b(?:[2-4]|deux|trois|quatre) pieces\b)(?=.*\b(?:combien|cout\w*|prix|loyer|budget)\b)(?!.*\b(?:cherche|trouve|annonces?|acheter|achat|lausanne|sion)\b).{12,120}", _relu("loyer_geneve")),
    (r"(?=.*\b(?:saisies?|garde de mains?|kumi|grip|main dans la main)\b)(?=.*\b(?:lutte|lutter)\b)(?=.*\b(?:ameliorer|travailler|comment|exercices?|meilleure|renforcer|progresser)\b).{12,110}", _relu("saisie_lutte")),
    (r"(?=.*\bformats?\b)(?=.*\bebooks?\b)(?=.*\b(?:meilleur|quel|choisir|epub|pdf|kindle|kdp)\b)(?!.*\b(?:convertis|convertir|couverture|taille|cree|fais)\b).{10,110}", _relu("format_ebook")),
    (r"(?=.*\bpersonnages?\b)(?=.*\b(?:fiches?|releve|reprends|extrais|liste|ouvre|mes|bible|liens|relations)\b)(?=.*\b(?:roman|livre|manuscrit|personnages)\b)(?!.*\b(?:dessine|image|affiche|jeu|nom(?:s)? pour|prenoms?|idees?|ecris|decris|dialogue|mechant|3d)\b).{8,130}", lambda m: __import__("personnages").dit(m)),
    (r"(?=.*\b(?:conges?|absence|m'absenter|poser (?:un|une|mon|ma) (?:jour|journee|repos|rtt))\b)(?=.*\bentretien\b)(?=.*\b(?:embauche|suisse|emploi|poste|travail|passer)\b)(?!.*\b(?:annuel|moto|voiture)\b).{12,120}", _relu("conge_entretien")),
    (r"(?=.*\brouill\w*)(?=.*\b(?:carrosserie|voiture|peinture|aile|porte|bas de caisse|capot|§A)\b)(?=.*\b(?:retirer|enlever|traiter|reparer|comment|tache|point)\b)(?!.*\b(?:reservoir|moto|prix|achat|acheter)\b).{12,120}", _relu("rouille_carrosserie")),
    (r"(?=.*\bquestions?\b)(?=.*\bclients?\b)(?=.*\b(?:premiere seance|coaching|avant|debut)\b)(?=.*\b(?:poser|demander|questionnaire)\b)(?!.*\b(?:entretien|recruteur|etsy)\b).{12,120}", _relu("questions_client")),
    (r"(?=.*\bcombien de temps\b)(?=.*\ballemand\b)(?=.*\b(?:apprendre|parler|niveau|maitriser)\b).{12,110}", _relu("apprendre_allemand")),
    (r"(?=.*\btrousse\b)(?=.*\bsecours\b)(?=.*\b(?:moto|voiture|balade|route|mettre|contenu|contient)\b).{10,110}", _relu("trousse_moto")),
    (r"(?=.*\b(?:projection|projeter|prise|bras)\b)(?=.*\btete\b)(?=.*\b(?:lutte|lutteur|lutter)\b)(?=.*\b(?:comment|faire|apprendre|etapes|technique)\b)(?!.*\b(?:double|jambes?|garde|blessure|commotion)\b).{12,110}", _relu("bras_tete")),
    (r"(?=.*\b(?:plan|meubler|amenager|agencer|agencement|disposition)\b)(?=.*\b(?:studio|chambre|salon|sejour|garage|piece|appartement|cuisine|bureau|meubles)\b)(?=.*(?:\d ?m|\d ?(?:x|sur|par) ?\d|\b(?:fais|dessine|cree|trace|prepare)\b)).{10,260}(?<!\?)", lambda m: __import__("plan_piece").dit(m) if not re.search(r"\b(?:3d|roman|chapitre|budget|semaine|entrainement|jardin|attaque|affaires|action|travail|lecture|image|comment)\b", m.string.lower()) else None),
    (r"(?=.*\bbracelet\b)(?=.*\b(?:patient|patiente|identification|identite|malade)\b)(?=.*\b(?:refuse|arrache|enleve|veut pas|retire|sans|coupe)\b).{12,130}", _relu("bracelet_patient")),
    (r"(?=.*\b(?:dormir|sommeil|sieste|preparer|passer|rythme)\b)(?=.*\bjours?\b)(?=.*\b(?:nuits?)\b)(?=.*\b(?:changement|veille|premiere nuit|passer de|passage|basculer)\b)(?!.*\b(?:planning|noel|an|bebe|enfant)\b).{14,130}", _relu("premiere_nuit")),
    (r"(?=.*\bfourche\b)(?=.*\bhuile\b)(?=.*\b(?:quelle|changer|vidange|vidanger|viscosite|quand)\b).{12,110}", _relu("huile_fourche")),
    (r"(?=.*\b(?:ramassements?|simple jambe|single leg|jambe simple|saisie de jambe)\b)(?=.*\b(?:comment|faire|etapes?|apprendre|technique|explique)\b)(?!.*\b(?:defendre|defense|contrer|eviter|double)\b).{12,110}", _relu("simple_jambe")),
    (r"(?=.*\bquestions?\b)(?=.*\b(?:fin|poser|recruteur)\b)(?=.*\bentretien\b)(?=.*\bsuisse\b)(?!.*\b(?:moto|voiture|vont|va|me poser|on me)\b).{14,120}", _relu("poser_suisse")),
    (r"(?=.*\b(?:optiques?|phares?)\b)(?=.*\b(?:jaunis?|jaunies?|ternes?|opaques?|renover|polir|blanchis)\b).{12,110}", _relu("phares_jaunis")),
    (r"(?=.*(?:\btableau (?:de marque|des? scores?|d'affichage)\b|\b(?:scores?|arbitrer|marquer les points|compter les points)\b))(?=.*\b(?:lutte|lutteurs?|greco)\b)(?!.*\b(?:regles?|regle|diplome|devenir|hier|resultats?|qui a gagne|jeux olympiques|championnats?)\b).{10,140}", lambda m: __import__("marque").dit(m)),
    (r"(?=.*\b(?:patient|visiteur|quelqu'un|personne|gens|homme|famille)\b)(?=.*\b(?:me|m'a|nous) film\w+\b)(?!.*\b(?:rapport|drone|roman|scene)\b).{10,130}", _relu("on_me_filme")),
    (r"(?=.*\b(?:colis|commande|paquet|livraison)\b)(?=.*\b(?:marquee?|indiquee?|notee?|affichee?|dit|statut|declaree?)\b.{0,12}\blivree?\b)(?=.*\b(?:rien|pas|jamais|introuvable|absent)\b).{14,140}", _relu("colis_livre_absent")),
    (r"(?=.*\bcontrole technique\b)(?=.*\bvoyants?\b)(?!.*\bsuisse\b).{12,130}", _relu("voyant_ct")),
    (r"(?=.*\b(?:abonnements?|demi-tarif|demi tarif|ag|abonnement general)\b)(?=.*\b(?:trains?|cff|demi-tarif|demi tarif|transports?)\b)(?=.*\b(?:suisse|cff)\b)(?!.*\b(?:horaires?|billet pour)\b).{8,130}", _relu("abonnement_cff")),
    (r"(?=.*\bepaules?\b)(?=.*\b(?:echauff\w*|chauffer)\b)(?!.*\b(?:douleur|mal|blesse\w*|moto)\b).{12,120}", _relu("echauffer_epaules")),
    (r"(?=.*\bessuie[ -]glaces?\b)(?=.*\barriere\b).{10,110}", _relu("essuie_arriere")),
    (r"(?:(?:peux tu|tu peux) )?(?:me )?(?:cree|creer|fais|faire|prepare|genere|dessine|realise)(?:[ -]moi)? (?:une |la |ma |une nouvelle )?couverture\b(?=.*\b(?:roman|livre|ebook|kdp|kindle|broche|tome)\b)(?!.*\b(?:quatrieme de|3d|facebook|youtube)\b).{6,2400}", lambda m: __import__("couverture").dit(m)),
    (r"(?=.*\b(?:famille|familles|accompagnants?|visiteurs?|gens|monde)\b)(?=.*\b(?:bloque\w*|encombre\w*|gene\w*|dans le passage|attroupe\w*)\b)(?=.*\b(?:couloir|passage|entree|porte|sas|urgences)\b)(?!.*\b(?:ascenseur|roman|ambulance garee)\b).{14,140}", _relu("couloir_bloque")),
    (r"(?=.*\b(?:voiture|auto|§A|vehicule)\b)(?=.*\btire (?:a|vers la|sur la) (?:droite|gauche)\b).{12,130}", _relu("tire_un_cote")),
    (r"(?=.*\bclinch\b)(?!.*\b(?:regles?|interdit|roman)\b).{10,110}", _relu("clinch")),
    (r"(?=.*\b(?:plats?|repas|cuisiner|preparer a manger|gamelles?|recettes?)\b)(?=.*\b(?:a l'avance|d'avance|en avance|batch)\b)(?=.*\b(?:nuits?|travail|gardes?|poste)\b)(?!.*\b(?:noel|nouvel an|bebe)\b).{14,140}", _relu("plats_nuits")),
    (r"(?=.*\b(?:prix|tarifs?)\b)(?=.*\b(?:augment\w*|monter|hausse)\b)(?=.*\betsy\b).{12,120}", _relu("hausse_etsy")),
    (r"(?=.*\b(?:balade|viree|boucle|road ?trip|itineraire|tour)\b)(?=.*\b(?:moto|§M|motard)\b)(?=.*\b(?:fais|cree|prepare|propose|donne|trouve|organise|planifie|idee|veux|voudrais|ou)\b)(?!.*\b(?:temps|meteo|filmer|video|tenue|equipement|playlist|verifier|suisse|jours|semaine|sans permis)\b).{12,150}", lambda m: __import__("balade").dit(m)),
    (r"(?=.*\b(?:allure|courir|course|vitesse|marathon|footing|temps)\b)(?=.*(?:\b\d{1,3}(?:[.,]\d+)? ?(?:km|kilometres?)\b|marathon))(?=.*\b(?:allure|courir|course a pied|marathon|footing|au km)\b)(?=.*\d ?(?:min\w*|h\b|h\d|heures?|'|:)).{12,130}", _allure),
    (r"(?=.*\b(?:remise|reduction|solde|soldes|rabais|promo|promotion)\b)(?=.*\d ?(?:%|pour ?cent))(?=.*\d ?(?:€|euros?|francs?|chf))(?!.*\b(?:impot|etsy|planners?|clients?|tva|salaire)\b).{10,110}", _remise),
    (r"(?=.*\b(?:patient|visiteur|personne|quelqu'un|homme)\b)(?=.*\b(?:agitee?|enerve\w*|tendue?|agressi\w*)\b)(?=.*\b(?:calmer|apaiser|desamorcer|parler)\b)(?!.*\b(?:enfant|roman|scene|alcool\w*|ivre|attente|foule|telephone|rapport)\b).{12,120}", _relu("apaiser_parole")),
    (r"(?=.*\bcadeaux?\b)(?=.*\b(?:collegues?|chef|equipe)\b)(?!.*\b(?:mot|message|depart a la retraite|excuser|roman|patient|visiteur)\b).{12,120}", _relu("cadeau_collegue")),
    (r"(?=.*\b(?:moment|quand|date|jour|periode|mois)\b)(?=.*\b(?:poster|publier|mettre en (?:vente|ligne)|sortir|lancer|vendre)\b)(?=.*\bplanners?\b)(?!.*\b(?:tiktok|combien|gagner|instagram|video|cree|fais)\b).{15,120}", _relu("etsy_moment")),
    (r"(?=.*\b(?:defi|challenge)\b)(?=.*\b(?:sport\w*|pompes?|squats?|gainage|planche|abdos|tractions?|corde|marche|etirements?|souplesse|30 jours|trente jours|janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)\b)(?=.*\b(?:fais|cree|donne|propose|lance|prepare|trouve|veux|voudrais|idee)\b)(?!.*\b(?:ecriture|lecture|tiktok|instagram|video|clients?|budget|epargne|script|legende|nom)\b).{10,130}", lambda m: __import__("defi").dit(m)),
    (r"(?=.*\bcombien (?:de temps|d'heures)\b)(?=.*\b(?:lire|lecture)\b)(?=.*\b\d{1,4} pages?\b)(?!.*\b(?:audio|ecrire|voix)\b).{12,110}", _lecture),
    (r"(?=.*\b(?:taux de change|cours|change)\b)(?=.*\beuros?\b)(?=.*\bfrancs?(?: suisses?)?\b)(?=.*\b(?:explique\w*|comprendre|comment (?:ca |cela )?(?:marche|fonctionne)|simplement|c'est quoi)\b)(?!.*\d).{12,120}", _change_simple),
    (r"(?=.*\bvignettes?\b)(?=.*\bsuisse\b)(?=.*\b(?:combien|prix|cout\w*|tarif|acheter|valable|valide|obligatoire|moto)\b)(?!.*\b(?:trajet|aller|plein|peages?)\b).{12,110}", _relu("vignette_suisse")),
    (r"(?=.*\bgenoux?\b)(?=.*\b(?:renforcer|muscler|proteger|solidifier|stabiliser|exercices?)\b)(?!.*\b(?:entorse|operation|opere|gonfle|craque|roman|scene|dessine)\b).{12,120}", _relu("renforcer_genoux")),
    (r"(?=.*\b(?:message|sms|mot|texte|mail|voeux)\b)(?=.*\b(?:bonne annee|nouvel an|voeux)\b)(?=.*\b(?:clients?|eleves?)\b).{12,120}", _relu("voeux_clients")),
    (r"(?=.*\bplanners?\b)(?=.*\bdates?\b)(?=.*\b(?:non|sans|pas|ou|difference)\b)(?=.*\b(?:difference|choisir|mieux|vaut|vendre|ou|entre)\b)(?!.*\b(?:cree|fais|genere|sortie)\b).{12,120}", _relu("planner_date")),
    (r"(?:(?:peux[ -]tu|tu peux) )?(?:me )?(?:(?:fais|faire|cree|creer|prepare|propose|donne|trouve|compose|genere)(?:[ -]moi)? )(?:une |la |ma )?(?:bonne |nouvelle )?playlist\b(?!.*\b(?:youtube|telephone)\b).{0,90}", lambda m: __import__("playlist").dit(m)),
    (r"(?=.*\b(?:salaire|paye|paie|gagne|gagner|touche)\b)(?=.*\bnet\b)(?=.*\bagents? de (?:securite|surete)\b)(?=.*\b(?:suisse|geneve|vaud|valais|neuchatel|jura|berne|lausanne|sion|montreux|vevey|nyon|martigny|fribourg)\b)(?!.*\d{3})(?!.*\b(?:tableau|compare\w*|difference|mail|lettre)\b).{15,140}", _paie_agent),
    (r"(?=.*\baugmentation\b)(?=.*\b(?:comment|demander|negocier|obtenir)\b)(?=.*\b(?:responsable|chef|cadre|direction)\b)(?=.*\b(?:surete|securite)\b)(?!.*\b(?:mail|lettre|suisse|loyer|message)\b).{15,130}", _relu("augmentation_hopital")),
    (r"(?=.*\b(?:vitamines?|complements? alimentaires?|magnesium)\b)(?=.*\b(?:nuits?)\b)(?!.*\b(?:enceinte|enfant|bebe|medicament\w*|roman)\b).{12,120}", _relu("vitamines_nuit")),
    (r"(?=.*\b(?:recettes?|menu|repas|manger|cuisiner|plat|diner)\b)(?=.*\b(?:reveillon|nouvel an|31 decembre|saint[ -]sylvestre)\b)(?!.*\b(?:restaurant|resto|livr\w*|allergi\w*|vegetari\w*|vegan|halal|sans porc|personnes|enfants?|sans)\b).{12,120}", _relu("menu_reveillon")),
    (r"(?=.*\baugmentation\b)(?=.*\b(?:hopital|public|contractuel|chu)\b)(?!.*\b(?:mail|lettre|suisse)\b).{12,120}", _relu("augmentation_hopital")),
    (r"(?=.*\branger\b)(?=.*\b(?:appartement|studio|chambre|chez moi|maison)\b)(?!.*\b(?:telechargements?|dossier|fichiers?)\b).{12,110}", _relu("ranger_appart")),
    (r"(?:(?:verifie|controle|teste|analyse|regarde|fais le point sur)(?:[ -]moi)? )(?:la |si )?(?:securite (?:de mon |du |de l')(?:pc|ordinateur|ordi)|mon (?:pc|ordinateur|ordi) est (?:bien )?(?:protege|en securite|securise))|(?:est-ce que )?mon (?:pc|ordinateur|ordi) est(?:-il)? (?:bien )?(?:protege|en securite|securise|a l'abri)(?: contre les virus)?", lambda m: __import__("protection").pc_security()),
    (r"(?=.*\b(?:famille|proches?)\b)(?=.*\b(?:panique\w*|crient?|affole\w*|hurlent?)\b)(?=.*\b(?:malaise|inconscient\w*|arret cardiaque|tombe\w*|effondre\w*)\b).{15,160}", _relu("malaise_famille")),
    (r"(?=.*\b(?:hivernage|hiverner|remiser|stocker|rentrer)\b)(?=.*\b(?:moto|§M|scooter)\b).{10,110}|(?=.*\bhivernage\b)(?=.*\b(?:comment|preparer|faire)\b)(?!.*\b(?:piscine|voiture|bateau)\b).{10,110}", _relu("hivernage_moto")),
    (r"(?=.*\b(?:souplesse|souple|assouplir|mobilite)\b)(?=.*\b(?:lutte|sport|combat|hanches?|boxe|gagner|ameliorer)\b)(?!.*\b(?:professionnelle|roman|barriere)\b).{12,110}", _relu("souplesse_lutte")),
    (r"(?=.*\b(?:fideliser|garder|retenir)\b)(?=.*\b(?:clients?|eleves?)\b)(?!.*\b(?:message|mail|etsy)\b).{10,110}", _relu("fideliser")),
    (r"(?=.*\b(?:proteger|securiser|protection|eviter)\b)(?=.*\b(?:pc|ordinateur|ordi)\b)(?=.*\b(?:virus|pirat\w*|hack\w*|malwares?|securite|securiser)\b).{12,110}", _relu("proteger_pc")),
    (r"(?=.*\b(?:comparer|choisir)\b)(?=.*\b(?:offres?|postes?|contrats?)\b)(?=.*\bsuisses?\b)(?!.*\baide[ -]moi\b).{12,120}", _relu("offres_suisse")),
    (r"(?=.*\b(?:augmenter|monter)\b)(?=.*\b(?:prix|tarifs?)\b)(?=.*\b(?:planners?|etsy|boutique|ventes?|clients?|coaching|seances?)\b)(?=.*\b(?:comment|sans perdre|quand)\b).{12,120}", _relu("monter_prix")),
    (r"(?=.*\bcollegues?\b)(?=.*\b(?:ne fait (?:pas|rien)|fait rien|fait pas|paresseux|flemmard|glandeur|tire au flanc|me laisse tout)\b)(?!.*\b(?:roman|scene|mail)\b).{12,120}", _relu("collegue_paresseux")),
    (r"(?=.*\b(?:argent|billets?|euros|pourboire|cadeau|pot de vin)\b)(?=.*\b(?:visiteur|patient|famille|quelqu'un|homme|on|livreur)\b)(?=.*\b(?:propose|offre|donne|tend|glisse)\b)(?=.*\b(?:passer|entrer|laisser|repond\w*|accepter|quoi|droit|refuser)\b)(?!.*\b(?:roman|scene|anniversaire|copine|noel)\b).{15,150}", _relu("argent_propose")),
    (r"(?=.*\b(?:doubler|depasser|depassement)\b)(?=.*\b(?:motos?|§M|securite)\b)(?!.*\b(?:voiture|vitesse maximale|revenus?|budget)\b).{10,110}", _relu("doubler_moto")),
    (r"(?=.*\btension\b)(?=.*\b(?:amoureuse|romantique|sensuelle|sexuelle|entre (?:deux|mes) personnages|roman)\b)(?=.*\b(?:creer|comment|ecrire|monter|faire)\b).{12,110}", _relu("tension_amoureuse")),
    (r"(?=.*\b(?:recuperer|recuperation|courbatures?)\b)(?=.*\b(?:seance|entrainement|lutte|sport|boxe|muscu\w*)\b)(?!.*\b(?:competition|entre deux|combien de jours)\b).{12,110}", _relu("recup_seance")),
    (r"(?=.*\bannonce\b)(?=.*\b(?:leboncoin|bon coin|vinted|vente)\b)(?=.*\b(?:comment|conseils?|reussir|bonne)\b)(?!.*\b(?:ecris|redige|fais|moto|voiture)\b).{12,110}", _relu("annonce_vente")),
    (r"(?=.*\b(?:economiser|depenser moins|moins cher|reduire)\b)(?=.*\b(?:courses|nourriture|alimentation|supermarche)\b)(?=.*\b(?:comment|conseils?|astuces?|mes|sur)\b)(?!.*\bliste\b).{12,110}", _relu("economiser_courses")),
    (r"(?=.*\b(?:organiser|gerer|mener|avancer)\b)(?=.*\b(?:plusieurs|tous mes|mes) projets\b).{12,120}", _relu("plusieurs_projets")),
    (r"(?=.*\b(?:entretenir|entretien|lubrifier|graisser|maintenance|nettoyer)\b)(?=.*\b(?:imprimante|bambu|a1)\b)(?!.*\b(?:prix|papier|jet d'encre|cartouche)\b).{12,110}", _relu("entretien_3d")),
    (r"(?:(?:lance|affiche|montre|dis)(?:[ -]moi)? )?(?:le |un )?(?:compte a rebours (?:du nouvel an|de (?:l'an|la nouvelle annee)|avant minuit|jusqu'a minuit)|(?:combien de temps|dans combien de temps) (?:avant |est )?(?:le |la )?(?:nouvel an|nouvelle annee))", _nouvel_an),
    (r"(?=.*\b(?:freiner|freinage|rouler|conduire)\b)(?=.*\b(?:mouillee?|pluie|glissante?|aquaplaning)\b)(?=.*\b(?:voiture|route|auto|§A)\b)(?!.*\b(?:moto|§M|scooter)\b).{12,120}", _relu("voiture_pluie")),
    (r"(?=.*\b(?:defendre|defense|resister|sortir|tenir)\b)(?=.*\b(?:au sol|parterre|quatre pattes|a plat ventre)\b)(?=.*\b(?:lutte|lutteur|combat|retournement)\b).{12,110}", _relu("defense_sol")),
    (r"(?=.*\bfactures?\b)(?=.*\b(?:micro[ -]?entreprise|auto[ -]?entrepreneur|micro[ -]?entrepreneur)\b)(?=.*\b(?:comment|mentions?|obligatoires?|electronique|faire)\b)(?!.*\b(?:electricite|contest\w*|impayee)\b).{12,120}", _relu("facture_micro")),
    (r"(?=.*\bcadeaux?\b)(?=.*\b(?:copine|femme|fiancee|compagne|cherie)\b)(?!.*\b(?:excuser|minute|demain|livre|livraison)\b).{12,120}", _relu("cadeau_copine")),
    (r"(?=.*\b(?:offre|annonce|recruteur|poste)\b)(?=.*\b(?:arnaque|fausse|faux|vraie|fiable|serieuse|louche)\b)(?=.*\b(?:emploi|travail|recruteur|poste|job)\b)(?!.*\b(?:vinted|leboncoin|appartement|suisse)\b).{12,130}", _relu("fausse_offre")),
    (r"(?=.*\b(?:parler|prendre la parole|discours|presentation|expose)\b)(?=.*\b(?:public|trembler|groupe|assemblee|devant)\b)(?=.*\b(?:comment|sans|peur|trac|stress)\b)(?!.*\b(?:powerpoint|roman|diapo\w*)\b).{12,120}", _relu("parler_public")),
    (r"(?=.*\b(?:signer|signature|verifier|lire)\b)(?=.*\b(?:bail|contrat de location)\b)(?=.*\b(?:suisse|lausanne|geneve|sion|valais|vaud|fribourg)\b).{12,120}", _relu("bail_suisse")),
    (r"(?=.*\b(?:alcool|bu|boire|soiree|cuite|verres?)\b)(?=.*\b(?:conduire|rouler|volant|moto|§M|disparai\w*|eliminer?|sang|alcoolemie|reprendre la route)\b)(?=.*\b(?:combien|quand|peux|puis|lendemain|apres|heures?)\b)(?!.*\b(?:amende|patient|visiteur|roman|enfant|points|medicament\w*|risque)\b).{12,140}", _relu("alcool_route")),
    (r"(?=.*\b(?:ivres?|alcoolises?|bourres?|saouls?|fetards?)\b)(?=.*\b(?:nouvel an|reveillon|31 decembre|saint[ -]sylvestre|soir de fete)\b).{12,130}", _relu("nuit_reveillon")),
    (r"(?=.*\b(?:reprendre|reprise|revenir|progresser|retour)\b)(?=.*\blutte\b)(?=.*\b(?:pause|arret|annees|longtemps|blessure)\b).{12,120}", _relu("reprise_lutte")),
    (r"(?=.*\b(?:suite|tome 2|deuxieme tome|second tome)\b)(?=.*\b(?:roman|livre|histoire)\b)(?=.*\b(?:idees?|trouver|commencer|imaginer|ecrire|comment)\b)(?!.*\b(?:amazon|kdp|publier|vendre)\b).{12,120}", _relu("suite_roman")),
    (r"(?=.*\b(?:glace|givre|degivrer|gele)\b)(?=.*\b(?:pare[ -]brise|vitres?|voiture)\b)(?!.*\b(?:patinoire|verglas|demarre)\b).{10,110}", _relu("pare_brise")),
    (r"(?=.*\b(?:§A|voiture|auto)\b)(?=.*\b(?:demarre pas|demarre plus|demarre mal|veut pas demarrer)\b)(?=.*\b(?:froid|gel|gele|hiver)\b).{10,110}", _relu("voiture_froid")),
    (r"(?=.*\b(?:motivation|motive|discipline|procrastin\w*)\b)(?=.*\b(?:projets?|garder|rester|tenir|trouver)\b)(?!.*\b(?:lettre|sport|lutte|entretien|client)\b).{12,110}", _relu("motivation")),
    (r"(?=.*\b(?:reviser|etudier|apprendre|revisions?)\b)(?=.*\b(?:de nuit|la nuit|mes nuits)\b)(?!.*\b(?:anglais|allemand|roman|ssiap)\b).{12,110}", _relu("reviser_nuit")),
    (r"(?:(?:peux tu|tu peux) )?(?:me )?(?:cree|creer|fais|faire|fabrique|prepare|genere)(?:[ -]moi)? (?:les |des |mes |six |6 )?(?:photos?|images?|visuels?)(?: de vente| produit| etsy)? (?:de |du |pour |d')(?:mon |le |ce |un )?planners?\b.{0,60}", lambda m: __import__("planner").planner_photos()),
    (r"(?:(?:peux tu|tu peux) )?(?:me )?(?:cree|creer|fais|faire|fabrique|prepare|genere)(?:[ -]moi)? (?:un |mon |une version de mon |le )?planners?\b(?!.*\b(?:description|annonce|titre|tags?|prix|photos?|affiche|visuel|logo|mariage|repas|budget|sport|etudiants?|famille)\b).{0,110}", lambda m: __import__("planner").dit(m)),
    (r"(?:(?:peux tu|tu peux) )?(?:me )?(?:ecris|ecrire|cree|creer|fais|faire|redige|prepare|genere|donne)(?:[ -]moi)? (?:une |l'|la |mon )?(?:annonce|fiche produit)(?: complete)?(?: de vente)?(?: etsy)? (?:de |du |pour )(?:mon |le |ce |un )?planner(?: de nuit)?(?: (?:sur|pour) etsy)?", lambda m: __import__("planner").annonce()),
    (r"(?=.*\bplanners?\b)(?=.*\b(?:comment|faire|creer|reussir|bon|contenir|mettre)\b)(?!.*\b(?:prix|tags?|description|titre|photos?|vendre|combien|rembours\w*|referencement|proteger|copie|avis|client\w*|boutique|visib\w*)\b).{12,110}", _relu("bon_planner")),
    (r"(?=.*\b(?:hypoglycemie|manque de sucre|diabetique)\b)(?=.*\b(?:quoi|comment|faire|reagir|aider|malaise|crise)\b)(?!.*\b(?:recette|regime|roman|chiens?|chats?)\b).{12,130}", lambda m: __import__("pratique").premiers_secours("hypo")),
    (r"(?=.*\b(?:convulse|convulsions?|crise d'epilepsie)\b)(?!.*\b(?:chiens?|chats?|roman|scene|traitement|medicament|fievre|bebe|enfant)\b).{8,110}", _relu("epilepsie")),
    (r"(?=.*\b(?:deposer|depot|proteger|enregistrer)\b)(?=.*\b(?:marque|nom de (?:marque|boutique)|logo|inpi)\b)(?!.*\b(?:voiture|moto|plainte)\b).{12,120}", _relu("depot_marque")),
    (r"(?=.*\b(?:ecrire|ecris moi pas|reussir|rediger)\b)(?=.*\bscenes?\b)(?=.*\b(?:action|combat|poursuite|bagarre)\b)(?=.*\bcomment\b).{12,110}", _relu("scene_action")),
    (r"(?=.*\b(?:video|videos)\b)(?=.*\b(?:tiktok|reels?|shorts?)\b)(?=.*\b(?:marche|marchent|percer|vues|virale?|reussir|buzz)\b)(?=.*\bcomment\b).{12,120}", _relu("video_tiktok")),
    (r"(?=.*\b(?:regler|reglage|reglages)\b)(?=.*\b(?:suspensions?|amortisseur|fourche|precharge)\b).{10,110}", _relu("suspension_moto")),
    (r"(?=.*\b(?:questions? pieges?|question difficile|vos defauts|mes defauts|mon defaut|trou dans (?:mon|le) cv)\b)(?=.*\b(?:entretien|recruteur|embauche|repondre)\b)(?!.*\b(?:entraine|simule|quiz|suisse)\b).{12,120}", _relu("question_piege")),
    (r"(?=.*\b(?:explosivite|explosif|detente|puissance)\b)(?=.*\b(?:gagner|ameliorer|travailler|developper|lutte|jambes|exercices?|comment)\b)(?!.*\b(?:moteur|moto|voiture|§A|§M|chevaux|colis|engin|petard)\b).{12,110}", _relu("explosivite")),
    (r"(?=.*\bcamera\b)(?=.*\b(?:moto|casque|§M|balades?)\b)(?=.*\b(?:choisir|quelle|meilleure|conseil\w*|acheter)\b).{12,110}", _relu("camera_moto")),
    (r"(?=.*\b(?:insultes?|insulte|provocation|provoque\w*)\b)(?=.*\b(?:sang[ -]froid|calme|garder|enerver)\b).{12,120}", _relu("sang_froid")),
    (r"(?=.*\b(?:saigne\w*|saignement)\b)(?=.*\bnez\b)(?!.*\b(?:roman|scene|coup de poing)\b).{8,110}", _relu("saigne_nez")),
    (r"(?=.*\b(?:entorse|foule|tordu|tordue)\b)(?=.*\b(?:cheville|poignet|genou|doigt|pied|faire|quoi)\b)(?!.*\b(?:calmer|gerer|monde|roman)\b).{8,110}", _relu("entorse")),
    (r"(?=.*\b(?:pansement|plaie|coupure|ecorchure)\b)(?=.*\b(?:comment|faire|soigner|nettoyer|desinfecter)\b)(?!.*\b(?:courant|electricite|moto|roman|petard)\b).{10,110}", _relu("pansement")),
    (r"(?=.*\b(?:visiteurs?|quelqu'un|personne|famille|homme|patient)\b)(?=.*\b(?:filme|filment|photographie|prend en photo)\b)(?=.*\b(?:un|une|le|la|les|des|autre|dans sa) (?:autres? )?(?:patiente?s?|chambre|malades?)\b)(?!.*\b(?:rapport|m'a filme|me filme|drone)\b).{12,120}", _relu("filme_patient")),
    (r"(?=.*\bfoule\b)(?=.*\b(?:calmer|gerer|agitee|enervee|controler|panique)\b).{10,110}", _relu("foule")),
    (r"(?=.*\b(?:vetements?|tenue|habiller|s'habiller|costume|porter)\b)(?=.*\bentretien\b)(?!.*\b(?:moto|voiture|carnet)\b).{12,110}", _relu("tenue_entretien")),
    (r"(?=.*\blettre d'amour\b|.*\bdeclaration d'amour\b)(?=.*\bcomment\b).{12,100}", _relu("lettre_amour")),
    (r"(?=.*\bremerciements\b)(?=.*\b(?:livre|roman|ebook)\b).{12,110}", _relu("remerciements")),
    (r"(?=.*\b(?:coller|collage|assembler)\b)(?=.*\b(?:3d|pla|petg|pieces? imprimees?)\b)(?!.*\b(?:plateau|photos?)\b).{10,110}", _relu("coller_3d")),
    (r"(?=.*\b(?:chaine|compte)\b)(?=.*\byoutube\b)(?=.*\b(?:creer|lancer|ouvrir|demarrer|commencer)\b).{10,110}", _relu("chaine_youtube")),
    (r"(?=.*\b(?:essuie[ -]glaces?|balais d'essuie)\b)(?=.*\b(?:changer|remplacer|monter|poser|traces?|couine\w*)\b).{10,110}", _relu("essuie_glace")),
    (r"(?=.*\b(?:brocante|vide[ -]grenier|leboncoin|occasion)\b)(?=.*\b(?:negocier|marchander|baisser le prix)\b)(?!.*\b(?:moto|voiture|§A|§M)\b).{12,110}", _relu("negocier_brocante")),
    (r"(?=.*\bmatelas\b)(?=.*\b(?:choisir|quel|acheter|meilleur)\b).{10,100}", _relu("matelas")),
    (r"(?=.*\baccent\b)(?=.*\b(?:perdre|reduire|attenuer|corriger|enlever|ameliorer)\b).{10,100}", _relu("accent")),
    (r"(?=.*\b(?:rendez[ -]vous|rdv|consulter|voir)\b)(?=.*\b(?:medecin|docteur|generaliste|specialiste)\b)(?=.*\b(?:rapidement|vite|urgence|trouver|sans medecin traitant|aujourd'hui)\b).{12,120}", _relu("medecin_vite")),
    (r"(?=.*\bomelette\b)(?!.*\b(?:norvegienne|calories)\b).{8,90}", _relu("omelette")),
    (r"(?=.*\b(?:trop de|surdose de|toute la boite de|avale (?:des|plusieurs|tous))\b)(?=.*\b(?:medicaments?|cachets?|comprimes?|paracetamol|doliprane|somniferes?|pilules?)\b)(?!.*\b(?:roman|scene|personnage)\b).{10,130}", lambda m: __import__("pratique").premiers_secours("medicaments")),
    (r"(?=.*\b(?:electrocute\w*|electrise\w*|electrocution|electrisation|pris (?:le|du) (?:jus|courant)|choc electrique)\b)(?!.*\b(?:roman|scene|personnage)\b).{8,120}", lambda m: __import__("pratique").premiers_secours("courant")),
    (r"(?=.*\b(?:se noie|noyade|noye|noyee|en train de se noyer)\b)(?!.*\b(?:roman|scene|personnage|reve)\b).{8,120}", lambda m: __import__("pratique").premiers_secours("noyade")),
    (r"(?=.*\b(?:fractures?|os casse|bras casse|jambe cassee|os qui (?:sort|depasse))\b)(?=.*\b(?:faire|quoi|reagir|aider|ouverte|urgence)\b)(?!.*\b(?:roman|scene|personnage|chien|chat)\b).{8,120}", lambda m: __import__("pratique").premiers_secours("fracture")),
    (r"(?=.*\b(?:arme blanche|couteau|machette|poignard\w*)\b)(?=.*\b(?:agress\w*|reagir|attaque\w*|face a|menace\w*|sort|sorti)\b)(?!.*\b(?:roman|scene|cuisine|urgences|patient|visiteur|hopital)\b).{10,120}", _relu("arme_blanche")),
    (r"(?:(?:montre|explique)(?:[ -]moi)? |(?:comment )(?:bien )?(?:faire|realiser|executer) )(?:comment (?:bien )?faire )?(?:une? |des |du |les |la |le |de la )?(?:bonnes? |bon )?(?:exercice (?:de |du )?)?(?P<ex>pompes?|tractions?|squats?|gainage|planche|fentes?|pont fessier)(?: (?:correctement|bien|parfaites?|sans se blesser|a la maison))?", lambda m: __import__("exercices").dit(m)),
    (r"(?=.*\btractions?\b)(?=.*\b(?:passer|progresser|reussir|arriver|premiere|plus de|augmenter)\b)(?!.*\b(?:voiture|programme|semaines)\b).{10,110}", _relu("premieres_tractions")),
    (r"(?=.*\brelevee?\b)(?=.*\b(?:arrive pas|pas arrivee?|absente?|manque)\b)(?=.*\b(?:garde|poste|service|partir|collegue|quoi|comment)\b).{12,130}", _relu("releve_absente")),
    (r"(?=.*\b(?:chaine|kit chaine)\b)(?=.*\b(?:moto|§M)\b)(?=.*\b(?:nettoyer|graisser|laver|entretenir|lubrifier)\b).{10,110}", _relu("chaine_nettoyer")),
    (r"(?=.*\bcravate\b)(?=.*\b(?:noeud|nouer|mettre|faire)\b).{8,90}", _relu("cravate")),
    (r"(?=.*\b(?:enfant|fils|fille|petit)\b)(?=.*\b(?:colere|crise|hurle|caprice)\b)(?=.*\b(?:calmer|gerer|comment|faire)\b)(?!.*\b(?:epilepsie|asthme|convuls\w*|lutte|cours|urgences|hopital|perdu)\b).{12,110}", _relu("enfant_colere")),
    (r"(?=.*\b(?:evier|lavabo|canalisation|douche)\b)(?=.*\b(?:deboucher|bouchee?|s'ecoule (?:pas|mal))\b).{8,100}", _relu("evier")),
    (r"(?=.*\bplanners?\b)(?=.*\b(?:etapes?|lancer|publier|mettre en vente|mettre en ligne|vendre)\b)(?=.*\b(?:etapes?|semaine|publier|mettre en (?:vente|ligne))\b)(?!.*\b(?:prix|tags?|photos?|annonce|combien|reste|plus de)\b).{12,130}", _relu("planner_semaine")),
    (r"(?=.*\b(?:cumuler?|cumul|avoir)\b)(?=.*\b(?:hopital|fonctionnaire|agent public|fonction publique|contractuel)\b)(?=.*\b(?:micro[ -]?entreprise|auto[ -]?entrepreneur|activite|coach\w*|deuxieme|second)\b)(?!.*\b(?:lettre|courrier|ecris|redige|demande de)\b).{12,140}", _relu("cumul_activite")),
    (r"(?=.*\b(?:moment|quand|mois|date)\b)(?=.*\b(?:partir|depart|demenager|m'installer)\b)(?=.*\bsuisse\b)(?=.*\b(?:impots?|fiscal\w*|meilleure?)\b).{12,130}", _relu("suisse_quand")),
    (r"(?=.*\b(?:bande[ -]annonce|trailer|teaser)\b)(?=.*\b(?:roman|livre|ebook)\b)(?=.*\b(?:comment|reussir|conseils?|idees?)\b).{12,110}", _relu("bande_annonce")),
    (r"(?=.*\bpatiente?s?\b)(?=.*\b(?:peur|phobie|panique|angoisse\w*)\b)(?=.*\b(?:piqures?|aiguilles?|prise de sang|soins?|perfusion)\b).{12,120}", _relu("peur_piqure")),
    (r"(?=.*\bbadge\b)(?=.*\b(?:perds?|perdu|perte|vole|oublie)\b).{10,110}", _relu("badge_perdu")),
    (r"(?=.*\b(?:programme|agenda|prevu|rendez[ -]vous|planning)\b)(?=.*\bsemaine (?:du \d|de |d'))(?=.*\b(?:mon|mes|j'ai|quoi|ai[ -]je)\b)(?!.*\b(?:cree|fais|prepare|entrainement|sommeil|repas)\b).{12,110}", _semaine_de),
    (r"(?=.*\b(?:dire non|refuser)\b)(?=.*\b(?:heures? sup\w*|heure de plus|remplacement|rester plus)\b).{12,130}", _relu("refus_heure_sup")),
    (r"(?=.*\b(?:§M|moto)\b)(?=.*\b(?:printemps|sortie d'hivernage|remettre en route|reprendre la route|apres l'hiver)\b).{12,120}", _relu("moto_printemps")),
    (r"(?=.*\b(?:anglais|langue)\b)(?=.*\b(?:patients?|visiteurs?|hopital|urgences)\b)(?=.*\b(?:a l'aise|parler|comprendre|comment)\b)(?!.*\b(?:phrases?|vocabulaire|traduis|traduire|dis)\b).{12,120}", _relu("anglais_patient")),
    (r"(?=.*\bssiap\b)(?=.*\b(?:ads|aps|agent de (?:securite|surete)|tfp)\b)(?=.*\b(?:differences?|entre|compar\w*|quoi)\b)(?!.*\b(?:suisse|fiches?|quiz)\b).{10,120}", _relu("ads_ssiap")),
    (r"(?=.*\b(?:message|sms|mot|texte|souhaiter)\b)(?=.*\bbonne annee\b)(?=.*\b(?:collegues?|equipe|service)\b).{12,120}", _relu("voeux_collegues")),
    (r"(?=.*\b(?:ivre|alcoolise\w*|bourre|saoul|soul|drogue)\b)(?=.*\b(?:voiture|volant|conduire|cles?|moto|scooter|repartir)\b)(?=.*\b(?:visiteur|patient|homme|quelqu'un|personne|ami|collegue|proche)\b)(?!.*\b(?:roman|scene|amende|permis|sanction)\b).{15,130}", _relu("ivre_volant")),
    (r"(?=.*\b(?:demarr\w*|repartir|depart)\b)(?=.*\ben (?:cote|pente|montee)\b).{12,110}", _relu("cote_moto")),
    (r"(?=.*\bjalousie|jaloux|jalouse\b)(?=.*\b(?:scene|roman|livre|personnage|chapitre)\b)(?=.*\b(?:comment|conseils?|reussir)\b).{12,110}", _relu("jalousie_roman")),
    (r"(?=.*\bvinted\b)(?=.*\b(?:arnaque\w*|litige|escroqu\w*|rembourse\w*|pas recu|jamais recu|faux|contrefacon|non conforme)\b).{12,120}", _relu("vinted_litige")),
    (r"(?=.*\b(?:bras|mains|garde)\b)(?=.*\b(?:hauts?|hautes?|levee?s?|tenir|baisse\w*|tombe\w*)\b)(?=.*\b(?:boxe|mma|sparring|combat|round)\b)(?!.*\b(?:nuit|roman)\b).{12,120}", _relu("garde_haute")),
    (r"(?=.*\b(?:aides?|acre|arce|financement)\b)(?=.*\b(?:micro[ -]?entreprise|auto[ -]?entrepreneur|micro[ -]?entrepreneur|creer (?:mon|une|ma|sa|son) entreprise|creation d'entreprise)\b)(?!.*\b(?:aide[ -]moi|suisse)\b).{10,120}", _relu("aides_micro")),
    (r"(?=.*\bremboursement\w*|rembourser|rembourse\b)(?=.*\b(?:etsy|client\w*|acheteur\w*|planner)\b)(?=.*\b(?:repondre|comment|que dire|quoi dire|faire)\b)(?!.*\b(?:vinted|ecris|redige|sncf|train)\b).{12,120}", _relu("remboursement_etsy")),
    (r"(?=.*\bsac\b)(?=.*\b(?:garde|nuit|poste|service)\b)(?=.*\b(?:preparer|prendre|mettre|emporter|quoi|contenu)\b)(?!.*\b(?:competition|lutte|voyage|suspect|abandonne|fouille|valise|dos moto)\b).{10,110}", _relu("sac_garde")),
    (r"(?=.*\btitres?\b)(?=.*\b(?:ebook|guide|methode)\b)(?=.*\b(?:trouver|choisir|bon|comment)\b)(?!.*\b(?:propose|donne|roman|ecris)\b).{12,120}", _relu("titre_ebook")),
    (r"(?=.*\b(?:collegue|binome|agent)\b)(?=.*\b(?:dort|dormi|dormait|endormi\w*|s'endort)\b)(?=.*\b(?:garde|poste|service|ronde|nuit|quoi|faire)\b)(?!.*\b(?:roman|scene)\b).{12,130}", _relu("collegue_endormi")),
    (r"(?=.*\b(?:enfant|petit|bebe|gamin)\b)(?=.*\b(?:hurle|crie|panique|s'agite|pleure)\b)(?=.*\b(?:urgences|hopital|salle d'attente)\b)(?!.*\b(?:roman|scene)\b).{12,130}", _relu("enfant_urgences")),
    (r"(?=.*\b(?:equipement|equiper|gants?|tenue|habill\w*|vetements?)\b)(?=.*\b(?:moto|§M|motard)\b)(?=.*\b(?:hiver|froid|gel)\b)(?!.*\b(?:mouilles?|chauffants? ou)\b).{12,120}", _relu("moto_hiver")),
    (r"(?=.*\b(?:cardio|endurance|souffle)\b)(?=.*\b(?:boxe|mma|boxer|kick\w*)\b)(?=.*\b(?:ameliorer|augmenter|travailler|comment|avoir)\b)(?!.*\b(?:programme de|semaines)\b).{12,120}", _relu("cardio_boxe")),
    (r"(?=.*\b(?:questions?)\b)(?=.*\b(?:entretien|recruteur)\b)(?=.*\bsuisse\b)(?=.*\b(?:securite|surete|agent)\b)(?!.*\b(?:entrain\w*|simule|joue)\b).{15,140}", _relu("questions_suisse")),
    (r"(?=.*\bodeurs?\b)(?=.*\b(?:cigarettes?|tabac|clope|fumee|chien|moisi|renferme)\b)(?=.*\b(?:voiture|habitacle|auto|§A)\b).{12,120}", _relu("odeur_voiture")),
    (r"(?=.*\b(?:vendre|ventes?)\b)(?=.*\b(?:livres?|romans?|ebooks?)\b)(?=.*\b(?:sans (?:budget|pub|publicite|payer)|gratuitement|gratuit)\b)(?!.*\b(?:planner|etsy)\b).{12,120}", _relu("livre_sans_pub")),
    (r"(?=.*\b(?:premiere couche|1ere couche|piece|impression|filament|pla)\b)(?=.*\b(?:3d|plateau|couche|imprimante)\b)(?=.*\b(?:colle pas|adhere pas|se decolle|decolle|tient pas)\b)(?!.*\bpetg\b).{12,120}", _relu("premiere_couche")),
    (r"(?=.*\b(?:s'excuser|m'excuser|excuses?|pardon|reconcilier)\b)(?=.*\b(?:dispute|copine|femme|compagne|copain|couple)\b)(?=.*\b(?:comment|que dire|quoi dire)\b)(?!.*\b(?:roman|scene|ecris|sms|message|poeme)\b).{12,120}", _relu("excuses_couple")),
    (r"(?=.*\bbonnes? resolutions?\b).{12,130}", _relu("resolutions")),
    (r"(?=.*\bpatiente?\b)(?=.*\b(?:refuse|veut pas|ne veut)\b)(?=.*\b(?:chambre|lit|box|salle)\b)(?=.*\b(?:rendre|quitter|sortir|liberer|partir|laisser)\b)(?!.*\b(?:roman|rapport|scene)\b).{15,150}", _relu("chambre_refus")),
    (r"(?=.*\b(?:frein\w*)\b)(?=.*\b(?:virages?|courbes?|sur l'angle)\b)(?=.*\b(?:moto|§M|comment|bien)\b)(?!.*\b(?:voiture|coupe|bruit|voile)\b).{12,110}", _relu("frein_virage")),
    (r"(?=.*\bdialogues?\b)(?=.*\b(?:roman|livre|naturels?|personnages?|histoire)\b)(?=.*\b(?:comment|conseils?|ameliorer|reussir)\b).{12,110}", _relu("dialogue_roman")),
    (r"(?=.*\b(?:perdre|maigrir|seche|secher)\b)(?=.*\b(?:muscles?|masse musculaire|force)\b)(?=.*\b(?:sans|garder|conserver)\b)(?!.*\b(?:pesee|competition|combat)\b).{12,120}", _relu("poids_muscle")),
    (r"(?=.*\bphotos?\b)(?=.*\b(?:etsy|produits?|boutique|vinted|vendre)\b)(?=.*\b(?:reussir|comment|conseils?|belles?)\b)(?=.*\b(?:telephone|smartphone|produits?|etsy)\b)(?!.*\b(?:collage|avant apres|retouche|detoure\w*|moto|voiture)\b).{15,120}", _relu("photos_etsy")),
    (r"(?=.*\b(?:gueule de bois|lendemain (?:de fete|de soiree|d'alcool)|trop bu hier)\b)(?!.*\b(?:roman|scene|personnage)\b).{10,110}", _relu("gueule_bois")),
    (r"(?=.*\b(?:dormir|sommeil|dors)\b)(?=.*\b(?:en ete|l'ete|cet ete|juillet|aout)\b)(?!.*\b(?:bebe|enfant|chien|chat|camping)\b).{12,120}", _relu("dormir_chaleur")),
    (r"(?:musique|chanson|morceau|titre) precedente?", _media("precedent", "Morceau précédent.")),
    (r"(?:mets |passe (?:a )?)?(?:la )?(?:musique|chanson) suivante sur (?:mon|le) telephone", _phone("suivant", "Morceau suivant sur le téléphone.")),
    (r"mets (?:la )?musique (?:du|de mon|sur mon|sur le) telephone (?:en|sur) pause|mets (?:la )?musique en pause sur (?:mon|le) telephone", _phone("pause", "C'est fait, monsieur.")),
    (rf"rappelle(?:-moi| moi) (?P<w1>{EACH}) (?:de |d'|qu'il faut )(?P<g1>.{{4,150}}?)|rappelle(?:-moi| moi) (?:de |d')(?P<g2>.{{4,150}}?) (?P<w2>{EACH})", _rappel_repete),
    (r"(?:supprime|annule|enleve|efface|retire|arrete)(?:-moi| moi)? (?:la |ma |cette )?(?:routine|rappel repete) (?:de la |de l'|des |du |de |d'|pour |\")?(?P<x>.{3,80}?)\"?", _routine_sup),
    (r"(?:mets?|lance|demarre|programme|regle|fais)(?:-moi| moi)? (?:un |le )?(?:minuteur|minuterie|compte a rebours|timer)(?: de| pour| sur)? (?P<n>\d{1,3}|une?|deux|trois|cinq|dix) ?(?P<u>heures?|h|minutes?|min|mn|secondes?|s)(?: ?(?:et )?(?P<x>\d{1,2})(?: ?(?:minutes?|min|secondes?|s))?)?", _minuteur),
    (r"(?:annule|arrete|stoppe?|supprime|coupe)(?:-moi| moi)? (?:le |mon |les |mes |ce )?(?:minuteurs?|minuterie|timer|compte a rebours)", _minuteur_stop),
    (r"(?:j'ai|je viens de) (?:depense|depenser|paye|payer) (?P<n>\d{1,5}(?:[.,]\d{1,2})?) ?(?:euros?|€|e)(?: (?:au |a la |aux |a l'|chez |en |pour |de |d'|dans )(?P<l>(?!mon |ma |mes |hier|avant).{2,50}))?", _depense),
    (r"(?:non |euh |pardon |en fait |ah non )*(?:c'etait|c'est) (?:plutot )?(?P<n>\d{1,5}(?:[.,]\d{1,2})?) ?(?:euros?|€)(?: en fait| pas .{1,20})?", _depense_fix),
    (rf"(?P<w1>{EACH}) (?P<g1>.{{4,200}}?)|(?P<g2>.{{4,200}}?) (?P<w2>{EACH})", _routine),
    (rf"(?:combien (?:font|fait|valent|vaut) |convertis )(?P<s>\d[\d ]*(?:[.,]\d+)?) ?(?P<d1>{DEV}) en (?P<d2>{DEV})", _money),
    (r"(?:appelle|telephone a) (?P<qui>(?!moi\b|le |la |les |un |une |l'|ce |cette )[a-z][a-z' -]{1,30})", _call),
    (r"(?:(?:bon|ok|voila|allez|maintenant|jarvis),? )*(?:tu (?:peux|dois|pourrais) |peux-tu |je veux que tu |il faut )?(?:(?:coupes?|couper|eteins|eteindre|arretes?|arreter|desactives?|desactiver|fermes?|fermer|stoppes?|stopper) (?:tout de suite )?(?:ton |le |mon |l'|ta |les )?(?:micros?|microphones?|ecoute)|(?:arretes?|arreter|cesses?|cesser|stop) (?:de |d')(?:m'|nous |tout |me )?ecouter?|(?:ne |n'|m'|m )*ecoutes? plus)\b(?!.*\b(?:telephone|portable|casque|zoom|teams|discord|musique|chanson|audio)\b).{0,70}", _micro_coupe),
    (r"(?:(?:bon|ok|voila|allez|maintenant|jarvis),? )*(?:tu (?:peux|dois|pourrais) |peux-tu )?(?:(?:remets?|remettre|rallumes?|rallumer|reactives?|reactiver|actives?|activer|allumes?|allumer|rouvres?|rouvrir) (?:ton |le |mon |l'|ta )?(?:micros?|microphones?|ecoute)|(?:re)?ecoute-moi (?:a nouveau|de nouveau|encore)|recommences? a (?:m')?ecouter)\b(?!.*\b(?:telephone|portable|casque|musique)\b).{0,40}", _micro_remis),
    (r"(?:regle|ouvre le reglage du|teste|calibre) (?:le |mon |du )?micro", _mic),
    (r"(?:retiens|memorise|souviens-toi|souviens toi) (?:bien )?que (?P<note>.{5,200}?)", _remember),
    (r"coche (?:ma |mon |mes |la |le |l'habitude )(?:seance de |habitude )?(?P<h>[a-z' -]{3,30})", _habit),
    (r"mets (?:la )?(?:musique|spotify) (?:en|sur) pause|(?:remets|relance) la musique", _media("pause", "C'est fait, monsieur.")),
    (r"quel(?:le)? (?:jour|date) (?:serons[- ]nous|sera-t-on|on sera|ce sera|sera-ce|est-ce) dans (?P<n>\d{1,4}) (?P<u>jours?|semaines?)", _jour_dans),
    (r"(?:quel est |c'est quoi |c'est quand |quand est |dans combien de temps(?: est)? )?(?:mon|le) prochain rappel", _rappel_suivant),
    (r"(?:decale|deplace|reporte|repousse|avance|mets?|change|modifie)(?:-moi| moi)? (?:ce |le |mon |ce dernier |le dernier )rappel(?: (?:de |d'|pour )(?P<x>(?!\d|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|demain|apres-demain).{3,60}?))? (?P<p>a |au |pour |de |d')?(?P<w>(?:(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|demain|apres-demain)(?: prochain)?(?: (?:a |vers )?)?)?(?:\d{1,2} ?(?:h(?:eures?)?|:) ?(?:\d{2})?)?|\d+ (?:minutes?|heures?|jours?|semaines?))", _rappel_bouge),
    (r"(?:supprime|annule|enleve|efface|retire)(?:-moi| moi)? (?:ce|le dernier|ce dernier) rappel", _rappel_ce),
    (r"(?:supprime|annule|enleve|efface|retire)(?:-moi| moi)? (?:le |mon )rappel (?:de |d'|pour |intitule )?(?P<x>.{3,80})", _rappel_sup),
    (rf"(?:mets|met|ajoute|cree|programme|pose)(?:-moi| moi)? un rappel (?:pour )?(?:{WHEN}) (?:pour |de |d'|: ?)(?P<t1>.{{3,120}}?)", _remind),
    (rf"rappelle[- ]?moi (?:{WHEN}) (?:de |d'|que )?(?P<t1>.{{3,120}}?)", _remind),
    (r"(?:mes|les) rappels|(?:(?:quels|quelles) sont|liste|affiche|montre(?:-moi| moi)?|lis(?:-moi| moi)?|donne(?:-moi| moi)?) (?:moi )?(?:mes|les) rappels(?: en cours| a venir| prevus)?", _reminders),
    (r"(?:(?:quelles sont|liste|affiche|montre(?:-moi| moi)?|lis(?:-moi| moi)?|donne(?:-moi| moi)?) )?(?:mes|les) taches(?: en cours| a faire| du jour)?", _tasks),
    (r"(?:(?:fais|donne|lis|lance)(?:-moi| moi)? )?(?:le |mon )?(?:briefing|point du jour)(?: (?P<bm>du jour|du matin|du soir|pour demain))?|(?:fais|faites)(?:-moi| moi|-nous| nous)? (?:le|un) point(?: (?P<bm2>du jour|de la journee|du soir|pour demain))?|(?:(?:bonjour|bonsoir|salut|hello)(?: jarvis)? )?(?:quoi de (?:neuf|9)|quelles sont les nouvelles)(?: jarvis| aujourd'hui)?", _briefing),
    (r"qu'est-ce qui (?:prend|occupe)(?: autant| toute| tant)?(?: de)?(?: la)? place(?: sur (?:le |mon )?(?:disque|pc|ordinateur|ordi))?|(?:analyse|verifie) (?:le |mon )?disque|combien (?:il |me )?(?:reste-t-il|reste t-il|il reste|reste) (?:de place|d'espace)(?: sur (?:le |mon )?(?:disque|pc|ordinateur|ordi))?", _disk),
    (r"quelle heure (?:est-il|est il|il est|fait-il) (?:a|au) (?P<v>[a-z][a-z ]{2,20})", _clock),
    (r"(?:combien de (?:temps|kilometres|km)|quelle (?:distance|duree)|quel (?:trajet|itineraire)|itineraire|trajet|distance)(?: (?:pour aller|y a-t-il|y a t il|il y a|faut-il pour aller|faut il pour aller|en voiture))? (?:de |d'|entre |depuis )(?P<a>[a-z][a-z' -]{1,30}?) (?:a|et|jusqu'a|vers) (?P<b>[a-z][a-z' -]{1,30}?)(?: (?P<m>en voiture|en moto|a moto|en velo|a velo|a pied))?", _route),
    (r"(?:combien de (?:temps|kilometres|km)|quelle (?:distance|duree))(?: faut-il| il faut| ca prend| met-on)?(?: (?P<m2>en voiture|en moto|a moto|en velo|a velo|a pied))? (?:pour (?:aller|rejoindre)|jusqu')(?: a| en| au)? (?P<b>[a-z][a-z' -]{1,30}?)(?: (?P<m>en voiture|en moto|a moto|en velo|a velo|a pied))?", _route_ici),
    (rf"(?:quel est )?(?:le )?(?:cours|taux(?: de change)?) (?:de |du |de l')(?P<d1>{DEV})(?: (?:en|contre(?: le)?|par rapport au|/) (?P<d2>{DEV}))?", _taux),
    (r"(?:(?:donne|dis|lis|resume|montre)(?:-moi| moi)? )?(?:les |l'|mes )?(?:actualites?|actus?|infos?|informations|nouvelles|titres)(?: du jour| d'aujourd'hui| du matin)(?: en (?P<n>\d{1,2}|deux|trois|quatre|cinq|six|sept|huit|dix) (?:points?|titres?|lignes?|phrases?))?|(?:donne|dis|lis)(?:-moi| moi)? (?:les actualites|les actus|les infos|les nouvelles)|quoi de (?:neuf|9) dans (?:le monde|l'actualite)|(?:que |qu'est-ce qui |qu'est-ce qu'il )(?:s'est-il passe|s'est passe|se passe(?:-t-il)?)(?: dans le monde| en france)?(?: aujourd'hui)", _news),
    (r"(?:(?:resume|lis|montre|donne)(?:-moi| moi)?|que disent|quels sont|qu'est-ce que disent) (?:mes |les )(?:(?P<k>\d{1,2}|deux|trois|quatre|cinq|six|sept|huit|dix) )?derniers (?:e-?mails|mails|courriels)(?: recus)?", _last_mails),
    (r"(?:resume|lis|montre|donne)(?:-moi| moi)? (?:mes |les )(?:e-?mails|mails|courriels) non lus", _non_lus),
    (r"(?:(?:quels? (?:est|sont)|donne(?:-moi| moi)?|trouve(?:-moi| moi)?|cherche(?:-moi| moi)?|combien coute|ou (?:trouver|est)) )?(?:(?:le |les |l')?(?:prix|tarifs?) (?:du |de l'|de la |des |de |d'))?(?:le |la |l')?"
     r"(?P<c>(?:(?:sans[- ]plomb|sp) ?9[58](?:[- ]?e10)?|e10|e85|gazole|gasoil|diesel|gpl|essence|carburants?))(?: (?:le |la )?moins chere?)?(?: (?:a|vers|pres de|autour de) (?P<v>[a-z][a-z' -]{2,30}?))?(?: aujourd'hui| en ce moment| actuellement)?", _carburant),
    (r"(?:(?:quels?|qu'est-ce qui)(?: sont)?(?: les)? ?(?:films?|seances?)?|(?:les |des )?films?|(?:les )?seances|(?:quel est )?(?:le )?programme)(?: (?:passent?|qui passent|il y a|y a-t-il|a voir|sont diffuses))? (?:du |au |de )(?:cinemas?|cine)(?: a §V)?(?: ce soir| aujourd'hui)?(?: a §V)?", _cine),
    (r"(?:quels? (?:est|sont) )?(?:les? )?prochains? jours? feries?(?: en france)?|c'est quand le prochain jour ferie", _feries),
    (r"(?=.*\b(?:quels?|quelles?|dimensions?|tailles?|changer)\b)(?=.*\bpneus?\b)(?=.*(?:§M|\bma moto\b))(?!.*\b(?:pressions?|prix|coute|gonfl\w*|§A|quand|comment|us[ea]\w*)\b).{8,90}", _relu("pneus")),
    (r"(?=.*\bdrones?\b)(?=.*(?:250 ?g|mini|leger))(?=.*(?:regles?|droit|loi|reglementation|permis|enregistr|obligat|autoris))(?!.*(?:suisse|professionnel)).{12,140}", _relu("drone")),
    (r"(?=.*\b(?:planning|plan|programme|organise)\b)(?=.*\b(?:sommeil|dormir|siestes?)\b)(?=.*\bnuits?\b)(?!.*\b(?:bebe|enfant|roman|semaines)\b).{12,120}", lambda m: __import__("sommeil").dit(m)),
    (r"(?=.*\b(?:commence|prends mon poste|travaille|bosse|attaque)\b)(?=.*\b(?:1[7-9]|2[0-3]) ?h)(?=.*\b(?:dormir|sieste|coucher)\b)(?=.*\b(?:heures?|quand)\b).{12,120}", lambda m: __import__("sommeil").dit(m)),
    (r"(?=.*\b(?:paye|payee?s?|prime|primes|indemnite|gagne|touche|majoration)\b)(?=.*\b(?:31 decembre|1er janvier|nouvel an|reveillon|jours? feries?|ferie|dimanches?|noel)\b)(?=.*\b(?:travaill\w*|nuit|hopital|bosse\w*)\b)(?!.*\b(?:heures? supp\w*|suisse|taxi|prive)\b).{12,130}", _relu("prime_ferie")),
    (r"(?=.*(?:travaille? (?:de|la) nuit|apres (?:une|ma) nuit de travail|poste de nuit))(?=.*(?:sommeil|dormir|sieste|dors))(?=.*(?:comment|conseils?|organiser|mieux))(?!.*(?:bruit|bruyant|voisin)).{15,140}", _relu("sommeil")),
    (r"(?=.*\bssiap ?1\b)(?=.*(?:ssiap ?2|\bet (?:le )?2\b))(?=.*(?:difference|compar|passer d)).{12,110}", _relu("ssiap")),
    (r"(?:(?:peux-tu |tu peux )?(?:me )?(?:fais|faire|dessine|dessiner|cree|creer)(?:-moi)?|je veux) (?:un|le) (?:schema|logigramme|arbre de decision|organigramme)\b(?=.*\b(?:vendre|colis|sac|bagage|objet|paquet|valise|agressi\w+|violente?|feu|incendie|inconscient\w*|malaise|evanoui\w*|arret cardiaque)\b)(?!.*\b(?:avec|dont|puis|etapes? :|video|roman)\b).{10,110}", _schema),
    (r"(?=.*\b(?:porter|transporter|deplacer|soulever|evacuer|degager|relever)\b)(?=.*\b(?:personne|patient|victime|quelqu'un|homme|blesse\w*|inconscient\w*)\b)(?=.*\b(?:dos|inconscient\w*|seul|lourde?|danger|feu|fumee|blesse\w*)\b)(?!.*\b(?:respire (?:plus|pas)|plainte|voiture de|roman|histoire)\b).{15,130}", _relu("porter")),
    (r"(?=.*\b(?:proteger|eviter|empecher|securiser|antivols?|contre le vol)\b)(?=.*\b(?:moto|§M)\b)(?=.*\b(?:vols?|voler|volee?|antivols?|voleurs?)\b)(?!.*\b(?:prix|moins cher|acheter|suisse)\b).{12,110}", _relu("vol_moto")),
    (r"(?=.*\b(?:combien de temps|jusqu'a quand|duree|combien d'annees)\b)(?=.*\b(?:garder?|conserver?|conservation|jeter)\b)(?=.*\b(?:fiches? de paie|bulletins?|papiers|documents|impots?|releves?|factures?|quittances?)\b)(?!.*\b(?:entreprise|micro|suisse|clients?|employeur)\b).{15,120}", _relu("papiers")),
    (r"(?=.*\b(?:secousses?|vibrations?|stabilis\w+|tremble\w*|bouge)\b)(?=.*\b(?:video|camera|filme\w*|gopro|images?)\b)(?=.*\b(?:moto|guidon|casque)\b).{15,130}", _relu("video_moto")),
    (r"(?=.*\bechauffement\b)(?=.*\blutte\b)(?!.*\b(?:enfants?|petits|ans|jeunes|ados?|boxe|video|affiche|pdf|word|document|chrono)\b).{12,110}", _relu("echauffement")),
    (r"(?=.*\b(?:nettoyer|laver|entretenir|nettoyage|desinfecter)\b)(?=.*\bcasque\b)(?!.*\b(?:audio|bluetooth|ecouteurs?|jbl|sony|gants)\b).{10,90}", _relu("casque")),
    (r"(?=.*\b(?:visiteur|quelqu'un|personne|famille|accompagnant|patient|gens)\b.{0,25}\b(?:filme|filment|filmer|prend des photos|prend en photo|enregistre)\b)(?=.*\b(?:urgences?|hopital|service|salle d'attente|couloir)\b)(?!.*\b(?:drones?|je peux|puis-je|j'ai le droit|mon telephone|roman)\b).{15,130}", _relu("visiteur_filme")),
    (r"(?=.*\b(?:filmer|filme|enregistrer|photographier|prendre en photo)\b)(?=.*\b(?:patients?|agresseur|personne agressive|visiteurs?|agressi\w+)\b)(?=.*\b(?:puis|peux|peut|droit|legal|interdit|autorise|risque)\b)(?!.*\b(?:suisse|roman|scene)\b).{15,130}", _relu("filmer")),
    (r"(?=.*\b(?:tarifs?|prix|facturer|combien (?:demander|prendre))\b)(?=.*\b(?:coaching|coach|cours de lutte|seances?)\b)(?=.*\b(?:fixer|definir|choisir|calculer|etablir|facturer|demander|prendre)\b)(?!.*\b(?:suisse|payer|devis|facture|affiche|flyer|excel|tableau)\b).{12,130}", _relu("tarif_coaching")),
    (r"(?=.*\b(?:buee|condensation|humidite|eau)\b)(?=.*\b(?:phares?|optiques?|feux?)\b)(?!.*\b(?:plongee|gaz|cuisson|eteindre|incendie)\b).{10,120}", _relu("buee_phare")),
    (r"(?=.*\b(?:mail|message|lettre|courrier)\b)(?=.*\b(?:augmentation|revalorisation|mieux paye)\b)(?=.*\b(?:ecris|redige|fais|prepare|aide|modele)\b)(?!.*\b(?:loyer|prix|client|suisse)\b).{15,130}", _relu("mail_augmentation")),
    (r"(?:(?:ouvre|lance|montre|affiche|fais)(?:[ -]moi)? )?(?:le |un )?(?:guide|assistant|mode) (?:d'|de |des )?(?:urgences?|premiers secours|secours)(?: vitale?)?|(?:au secours|aide(?:[ -]moi)?|vite|urgence)[ ,!]*(?:(?:quelqu'un|il|elle|un homme|une femme|un patient|un visiteur|une personne) (?:est par terre|est inconscient\w*|s'etouffe|ne repond (?:pas|plus)|saigne(?: beaucoup)?|s'est brule\w*|ne reagit (?:pas|plus)))?", lambda m: __import__("urgence").direct(m.string) if re.search(r"guide|mode|assistant|par terre|inconscient|etouffe|repond|saigne|brule|reagit", m.string) else None),
    (r"(?=.*\b(?:malaise|evanoui\w*|inconscient\w*|perte de connaissance|perdu connaissance|arret cardiaque|massage cardiaque|respire (?:plus|pas)|etouffe\w*|avale de travers|hemorragie|saigne beaucoup|saignement (?:abondant|important)|brulures?|s'est brule\w*|me suis brule\w*|commotions?)\b)(?!.*(?:estomac|gastri|solaire|coup de soleil|pc|ordinateur|roman|chapitre|scene|video|ssiap|formation|exercice|affiche)).{6,110}", _sos),
    (r"(?=.*\bassurances?\b)(?=.*\b(?:moto|§M)\b)(?=.*\b(?:obligatoire|obligation|minimum|vignette|carte verte|faut)\b)(?!.*(?:prix|moins cher|comparer|suisse)).{12,110}", _relu("assurance")),
    (r"(?=.*(?:carte grise|code de cession|certificat d'immatriculation))(?=.*\b(?:papiers?|documents?|comment|refaire|mettre a mon nom|a mon nom|perdu|sans|faut)\b)(?!.*(?:suisse|moto|prix|combien|coute|duplicata|vole)).{12,120}", _relu("cartegrise")),
    (r"(?:ecris|redige|fais|prepare|cree)(?:-moi| moi)? (?:une |ma |la )?lettre de demission(?: (?:pour|de|a|du) (?:l'hopital|mon (?:poste|travail|employeur|boulot)))*", _demission),
    (r"(?=.*\bpreavis\b)(?=.*\b(?:hopital|fonction publique|chu|hospitalier\w*|mon poste)\b)(?!.*(?:logement|loyer|bail|suisse)).{12,120}", _relu("preavis")),
    (r"(?=.*\bvoisine?s?\b)(?=.*\b(?:bruit|bruyante?s?|tapage|musique|bruits)\b)(?=.*\b(?:que faire|droit|recours|comment|quoi faire|porter plainte|police)\b)(?!.*(?:lettre|courrier|ecris|suisse)).{12,150}", _relu("bruit")),
    (r"(?=.*\bbatterie\b)(?=.*\b(?:moto|§M)\b)(?=.*\b(?:hiver|recharg\w*|charger|chargeur|entretenir|hivernage)\b)(?!.*(?:combien de temps|combien d'heures|prix|acheter|telephone|risques?|danger\w*|explos\w*|gonfl\w*|trop)).{12,120}", _relu("batterie")),
    (r"(?:(?:quelles? sont|donne(?:-moi| moi)?|quoi de neuf|c'est quoi) )?(?:les |l')?(?:dernieres? |recentes? )?(?:nouvelles|actualites?|actus?|infos?)(?: locales?)?(?: du jour)? (?:a |sur )?(?P<v>ici|dans ma ville|(?<= a )[a-z' -]{3,25})", _news_ville),
    (r"(?=.*\b(?:temps|meteo|conditions?|puis-je|je peux|bon jour)\b)(?=.*\b(?:faire de la moto|rouler (?:en|a) moto|sortir la moto|prendre la moto|balade (?:en|a) moto)\b)(?!.*(?:permis|assurance|prix|combien)).{12,110}", _moto_temps),
    (r"(?=.*\b(?:clients?|eleves?)\b)(?=.*\b(?:coaching|coach|seances?)\b)(?=.*\b(?:trouver|attirer|decrocher|avoir|premiers?)\b)(?=.*\b(?:comment|ou|idees?|conseils?)\b)(?!.*\b(?:message|mail|annule|absent|suivi|tableau|tarif|prix)\b).{15,120}", _relu("clients_coaching")),
    (r"(?=.*\b(?:stress|trac|angoisse|nerveux|pression)\b)(?=.*\b(?:competition|combat|tournoi|match)\b)(?=.*\b(?:avant|gerer|calmer|reduire|enlever)\b)(?!.*\b(?:entretien|roman|scene|dormir)\b).{12,120}", _relu("stress_competition")),
    (r"(?=.*\b(?:visiteurs?|famille|proche|personne)\b)(?=.*\b(?:heures? de visite|hors des heures|apres les visites|visites? (?:terminees?|finies?))\b)(?!.*\b(?:mail|affiche|panneau|roman)\b).{15,140}", _relu("hors_visite")),
    (r"(?=.*\bmots?[ -]cles?\b)(?=.*\b(?:kdp|amazon|livre|roman|ebook)\b)(?=.*\b(?:choisir|comment|quels?|trouver|conseils?)\b)(?!.*\b(?:propose|donne|ecris|liste)\b).{12,120}", _relu("mots_cles_kdp")),
    (r"(?=.*\b(?:quand|moment|combien de temps avant|comment)\b)(?=.*\b(?:billets?|reserver)\b)(?=.*\b(?:trains?|tgv|sncf|ouigo)\b)(?=.*\b(?:cher|prix|acheter|reserver|economiser)\b)(?!.*\b(?:avion|bus|remboursement|annuler)\b).{12,120}", _relu("billet_train")),
    (r"(?=.*\bampoules?\b)(?=.*\b(?:pieds?|talon|orteils?|mains?|chaussures?|percer)\b)(?!.*\b(?:phare|led|voiture|moto|plafond)\b).{10,110}", _relu("ampoule_pied")),
    (r"(?=.*\b(?:combien|prix|coute|cout|tarif|frais|payer)\b)(?=.*\bpermis (?:de (?:travail|sejour)|[blg]\b))(?=.*\b(?:suisse|vaud|geneve|valais|permis [blg]\b))(?!.*\b(?:conduire|moto|voiture)\b).{12,120}", _relu("prix_permis_suisse")),
    (r"(?=.*(?:travail de nuit|de nuit|par nuit|nuits))(?=.*(?:duree|combien d'heures|heures? max\w*|combien de (?:jours de )?repos|temps de repos))(?=.*(?:travail|poste|hopital|service|semaine))(?!.*(?:suisse|geneve|vaud|bruit|voisin|drone|sommeil|dormir|prime|payee?s?|lutte|sport|bebe|enfant)).{15,120}", _relu("nuit")),
    (r"(?=.*\b(?:primes?|indemnites?|majoration)\b)(?=.*\b(?:de nuit|nuits?)\b)(?=.*\b(?:hopital|hospitali\w+|chu)\b)(?!.*(?:suisse|dimanche|taxi)).{15,120}", _relu("primenuit")),
    (r"(?=.*\b(?:fouill\w+|palp\w+|inspecter|ouvrir un sac)\b)(?=.*\b(?:agents?|vigile|securite|surete|j'ai le droit|ai-je le droit|puis-je|je peux)\b)(?!.*\b(?:suisse|geneve|vaud|police|policier|fichiers?|dossiers?|douane)\b).{15,130}", _relu("fouille")),
    (r"(?=.*\b(?:contester|contestation)\b)(?=.*\b(?:amendes?|pv|contraventions?)\b)(?=.*\b(?:delais?|combien de temps|combien de jours|jusqu'a quand|temps)\b)(?!.*\b(?:suisse|sncf|ratp|train|bus|metro|tram)\b).{12,110}", _relu("contester")),
    (r"(?=.*\beau\b)(?=.*\breservoir\b)(?=.*\b(?:moto|§M)\b)(?!.*(?:refroidissement|prix|liquide)).{12,110}", _relu("eau")),
    (r"(?=.*(?:assurance[ -]maladie|lamal|caisse[ -]maladie))(?=.*\b(?:suisse|vaud|lausanne)\b)(?=.*\b(?:combien|coute|cout|prix|primes?|tarifs?)\b)(?!.*\b(?:frontaliers?|enfants?|subsides?|geneve|valais|moins cher\w*|comparer?)\b).{15,120}", _relu("lamal")),
    (r"(?=.*\b(?:films?|cinema|cine)\b)(?=.*\b(?:sort\w*|nouveaut\w*)\b)(?=.*\b(?:semaine|mercredi|en ce moment|cinema)\b)(?!.*\b(?:prochaine?|date|netflix|streaming|quand|ce soir)\b).{10,80}", _sorties),
    (r"(?=.*\b(?:permis|passerelle|passer)\b)(?=.*\ba2\b)(?=.*\b(?:permis (?:moto )?a|au a|vers (?:le )?a|en a)\b)(?!.*\b(?:suisse|a1|b|tableau|compar\w*|differences?)\b).{10,120}", _relu("passerelle")),
    (r"(?=.*\b(?:moto|§M)\b)(?=.*\b(?:demarr\w*|allum\w*)\b)(?=.*\b(?:froid|hiver|gel|gele)\b)(?!.*\b(?:voiture|acheter)\b).{12,120}", _relu("froid")),
    (r"(?=.*\b(?:renforcer|ameliorer|travailler|muscler|exercices?)\b)(?=.*\b(?:la prise|ma prise|grip|la poigne|ma poigne|avant-bras)\b)(?!.*\b(?:masse|electrique|poids)\b).{12,110}", _relu("prise")),
    (r"(?=.*\b(?:idees?|que faire|quoi faire|sortir|sorties?|activites?)\b)(?=.*\b(?:§V|couple|copine|deux|amoureux)\b)(?=.*\b(?:§V|week-end|soir|sortie|sortir)\b)(?!.*\b(?:film|cinema|cadeau|repas|recette|restaurant|resto|voyage|paris|suisse|enfants?|plusieurs tours|demi-tours|anniversaire|rupture|dispute)\b).{12,110}", _sortie_deux),
    (r"(?=.*(?:€|\beuros?\b))(?=.*(?:%|pour ?cent))(?=.*\d ?ans?\b)(?=.*\b(?:place\w*|rapporte\w*|interets?|epargne\w*|investi\w*|livret|verse\w*)\b)(?!.*\b(?:pret|credit|emprunt\w*|mensualites?|rembours\w*|loyer|inflation|perds?|frais)\b).{15,130}", _placement),
    (r"(?=.*\b(?:calmer|gerer|apaiser|reagir|faire face|que faire|maitriser)\b)(?=.*\b(?:ivre|alcoolise\w*|saoule?|bourre\w*|sous l'alcool)\b)(?!.*\b(?:conduire|volant|ami|amie|copine|enfant|mere|pere)\b).{15,130}", _relu("ivre")),
    (r"(?=.*\b(?:double jambe|double leg|double jambes|ramassement de jambes|deux jambes)\b)(?=.*\b(?:explique\w*|comment|etapes?|technique|apprendre|faire|enseigner)\b)(?!.*\b(?:programme|seance|contre|contrer|defendre|defense|bloquer|video|muscler|prendre|garde|eviter|subis|encaisse)\b).{12,110}", _relu("double_jambe")),
    (r"(?=.*\b(?:importer|emmener|dedouaner|immatriculer|amener|importation)\b)(?=.*\b(?:voiture|auto|vehicule|§A)\b)(?=.*\bsuisse\b)(?!.*\b(?:acheter|achat|vendre|roman|assurance)\b).{15,120}", _relu("auto_suisse")),
    (r"(?=.*\bpetg\b)(?=.*\b(?:tenir|adher\w+|coller?|decoll\w+|plateau|accroch\w+|warping)\b)(?!.*\b(?:pla|abs|compar\w*|difference|acheter)\b).{12,120}", _relu("petg_plateau")),
    (r"(?=.*\b(?:quand|quel jour|quels jours|quelle heure|meilleure? (?:heure|jour|moment))\b)(?=.*\b(?:tiktok|poster|publier)\b)(?=.*\b(?:tiktok|instagram|reels?|videos?)\b)(?!.*\b(?:programme|rappel\w*|suisse)\b).{12,120}", _relu("tiktok_quand")),
    (r"(?=.*\b(?:trop cher\w*|trop eleve\w*|baisser (?:le|mon|mes) (?:prix|tarifs?)|negocie\w*)\b)(?=.*\bclients?\b)(?!.*\b(?:devis|vinted|leboncoin|voiture|moto|mail|lettre)\b).{15,130}", _relu("trop_cher")),
    (r"(?=.*\bssiap\b)(?=.*\bheures?\b)(?=.*\b(?:comptent|compte|valables?|1 ?607|recyclage|surete)\b)(?!.*\b(?:quiz|qcm|fiches?|combien d'heures dure)\b).{15,130}", _relu("ssiap_heures")),
    (r"(?=.*\blivret a\b)(?=.*\bassurances?[- ]vie\b)(?!.*\b(?:excel|word|pdf)\b).{15,120}", _relu("livret_av")),
    (r"(?=.*\brondes?\b)(?=.*\b(?:nuit|efficaces?|organiser|faire|securite)\b)(?=.*\b(?:comment|conseils?|organiser|etapes)\b)(?!.*\b(?:checklist|schema|planning|rapport|table)\b).{12,110}", _relu("ronde")),
    (r"(?=.*\bmoto\b)(?=.*\b(?:verifier|controler|verifications?|controles?|preparer)\b)(?=.*\b(?:trajet|voyage|route|road ?trip|balade|partir)\b)(?!.*\b(?:technique|police|occasion|acheter|checklist)\b).{15,120}", _relu("moto_trajet")),
    (r"(?=.*\b(?:se battent|se frappent|bagarre|se tapent|en viennent aux mains|rixe)\b)(?=.*\b(?:patients?|visiteurs?|personnes|hommes|salle d'attente|urgences|familles?|hopital)\b)(?!.*\b(?:rapport|compte rendu|rediger|schema|main courante|roman|scene|video)\b).{15,130}", _relu("bagarre")),
    (r"(?=.*\b(?:disput\w*|se battent|bagarre|altercation|s'insultent|s'engueulent)\b)(?=.*\b(?:patients?|visiteurs?|personnes|salle d'attente|urgences|familles?)\b)(?!.*\b(?:rapport|compte rendu|rediger|schema|main courante|roman|scene|video)\b).{15,130}", _relu("dispute")),
    (r"(?=.*\b(?:patients?|visiteurs?|personne|quelqu'un|famille)\b)(?=.*\b(?:ne (?:comprend|parle|comprennent|parlent) pas|barriere de la langue|parle pas)\b)(?=.*\b(?:francais|langue)\b)(?!.*\b(?:roman|scene|video)\b).{15,130}", _relu("langue")),
    (r"(?:(?:aide[ -]moi a |je veux |je voudrais )?(?:prepar\w*|planifi\w*|organis\w*|ouvre|montre|affiche|fais)(?:[ -]moi)? )?(?:la page (?:de )?|le |un |mon |ma )?(?:retroplanning |planning |calendrier |suivi |checklist )?(?:de |du |pour )?(?:mon |le |ma |un )?(?:depart|demenagement|installation|page de depart)(?: (?:en|pour la|vers la) suisse)", lambda m: __import__("depart").direct(m)),
    (r"(?:ou en est|ou en suis[ -]je (?:de|avec)) mon (?:depart|demenagement)(?: en suisse)?|(?:ouvre|montre)(?:[ -]moi)? (?:la page de )?mon depart", lambda m: __import__("depart").direct(m)),
    (r"(?=.*\b(?:panne|tombe en panne|creve|crevaison)\b)(?=.*\b(?:autoroute|voie rapide|bande d'arret)\b)(?!.*\b(?:suisse|moto|assurance|combien|prix|coute)\b).{12,120}", _relu("panne_autoroute")),
    (r"(?=.*\b(?:echauff\w*|chauffer les muscles)\b)(?=.*\b(?:moto|§M)\b)(?!.*\b(?:moteur|pneus?|huile)\b).{12,120}", _relu("echauffement_moto")),
    (r"(?:(?:ouvre|montre|affiche)(?:[ -]moi)? )(?:mon |le |mes |les )(?:calendrier (?:de publications?|editorial|des posts)|publications|planning (?:de publications?|tiktok|instagram))|(?:qu'est[ -]ce que |que )(?:je )?dois[ -]?(?:je )?(?:publier|poster) (?:aujourd'hui|cette semaine|demain)", lambda m: __import__("publications").direct(m)),
    (r"(?=.*\b(?:enfant|petit|eleve|gamin|fille|garcon)s?\b)(?=.*\b(?:pleur\w*|en larmes)\b)(?=.*\b(?:cours|seance|entrainement|lutte|tapis|coach\w*)\b)(?!.*\b(?:roman|scene|bebe|nuit)\b).{12,130}", _relu("enfant_pleure")),
    (r"(?=.*\baccident\b)(?=.*\b(?:moto|route|voiture|motard|circulation)\b)(?=.*\b(?:blesse\w*|temoin|premiers?|que faire|quoi faire|reagir)\b)(?!.*\b(?:assurance|constat|roman|scene|travail|indemni\w*|suisse|autoroute)\b).{12,130}", _relu("accident_route")),
    (r"(?=.*\b(?:detenus?|prisonniers?|gardes? a vue|escorte)\b)(?=.*\b(?:urgences|hopital|role|faire|surete)\b)(?!.*\b(?:roman|scene|film|livre)\b).{12,130}", _relu("detenu")),
    (r"(?=.*\b(?:mail|e-mail|sms|message)\b)(?=.*\b(?:banque|bancaire)\b)(?=.*\b(?:arnaque|faux|vrai|frauduleux|phishing|hameconnage|fiable)\b)(?!.*\b(?:ecris|redige|dernier|j'ai recu un)\b).{12,130}", _relu("mail_banque")),
    (r"(?=.*\b(?:steak|entrecote|bavette|faux-filet|piece de boeuf)\b)(?=.*\b(?:cuire|cuisson|cuit|a point|saignant)\b)(?!.*\b(?:proteines?|calories?|hache|four|barbecue|menu)\b).{10,110}", _relu("steak")),
    (r"(?=.*\bmoto\b|.*(?:§M))(?=.*\bcontroles? techniques?\b)(?!.*\b(?:suisse|voiture|acheter|vendre|vente)\b).{12,120}", _relu("ct_moto")),
    (r"(?=.*\b(?:perd\w*|vole\w*|vol)\b)(?=.*\b(?:papiers|portefeuille|passeport|carte d'identite|permis)\b)(?=.*\bsuisse\b).{12,120}", _relu("papiers_suisse")),
    (r"(?:(?:fais|fait|montre|donne|prepare|ouvre|affiche)(?:[ -]moi)? )?(?:le |mon |un |une |la |ma )?(?:bilan|retrospective|recap\w*|resume) (?:de (?:mon|l'|cette|notre) ?annee|(?:de )?(?:l'annee )?20\d\d)(?: 20\d\d)?(?: avec (?:toi|jarvis))?", lambda m: __import__("bilan_annee").dit(m)),
    (r"(?=.*\b(?:perd\w*|vole\w*|vol)\b)(?=.*\b(?:portefeuille|papiers|sac a main|sacoche)\b)(?=.*\b(?:que faire|quoi faire|faire|demarches?|j'ai|comment)\b)(?!.*\b(?:roman|scene|moto|voiture|patient|visiteur|poids|retrouve\w*)\b).{12,120}", _relu("portefeuille")),
    (r"(?=.*\b(?:allemand|suisse allemand)\b)(?=.*\b(?:apprendre|apprends|parler|niveau|besoin|obligatoire|faut-il)\b)(?=.*\b(?:suisse|travailler)\b)(?!.*\b(?:traduis|programme|planning|semaines)\b).{15,130}", _relu("allemand_suisse")),
    (r"(?=.*\bdrones?\b)(?=.*\b(?:hopital|urgences|heliport|helistation|helicoptere|etablissement)\b)(?!.*\b(?:roman|scene|livrer|acheter)\b).{12,140}", _relu("drone_hopital")),
    (r"(?=.*\brouill\w*)(?=.*\breservoirs?\b)(?!.*\b(?:prix|acheter|suisse)\b).{12,120}", _relu("rouille_reservoir")),
    (r"(?=.*\b(?:sac|affaires|emporter|prendre|apporter|liste)\b)(?=.*\b(?:competition|tournoi)\b)(?=.*\b(?:lutte|lutteur|grappling)\b)(?!.*\b(?:achete\w*|sac de lutte|poids|excel|pdf)\b).{12,120}", _relu("sac_competition")),
    (r"(?=.*\b(?:ebooks?|livre numerique|kindle|kdp)\b)(?=.*\b(?:prix|frais|commissions?|gagne\w*|rapporte\w*|redevances?|touche\w*|vendu)\b)(?=.*\b(?:fixer|combien|quel|quels|choisir|calcul\w*)\b)(?!.*\b(?:pub|publicite|ads|etsy|broche|papier|ce mois|cette semaine|j'ai|liseuse|abonnement)\b).{12,130}", _kdp),
    (r"(?:(?:aide|aidez)[ -]moi a (?:choisir|decider|trancher)|j'hesite|je n'arrive pas a (?:choisir|decider|trancher)|je dois choisir) entre .{6,130}", lambda m: __import__("choix").direct(m)),
    (r"(?:(?:fais|cree|prepare|donne)(?:[ -]moi)? )?(?:un |le )?(?:tableau|comparateur|comparatif|aide[ -]moi)? ?(?:pour |a |de )?(?:comparer?|choisir entre) (?:mes |ces |les |des )?(?:deux |trois |quatre |[234] )?(?:offres?(?: d'emploi)?|appartements|voitures|motos|studios|telephones|projets)", lambda m: __import__("choix").direct(m)),
    (r"(?=.*\bcalories?\b|.*\bkcal\b)(?=.*\b(?:brule\w*|depens\w*|perd\w*|combien)\b)(?=.*\b(?:lutte|grappling|judo|jujitsu|jjb|sac de (?:frappe|boxe)|boxe|sparring|mma|course|courir|footing|jogging)\b)(?!.*\b(?:mange\w*|manger|repas|par jour|semaine|programme)\b).{12,120}", _calories),
    (r"(?=.*\betsy\b)(?=.*\b(?:prix|reste\w*|gagne\w*|frais|commission|vendu|touche\w*)\b)(?=.*\b(?:calcul\w*|combien|fixer|choisir|quel|quels)\b)(?!.*\b(?:pub|publicite|ads|shopify|abonnement|cette semaine|ce mois|aujourd'hui|j'ai)\b).{12,130}", _etsy),
    (r"(?=.*\btrain\b|.*\btgv\b)(?=.*\bretard\b)(?=.*\b(?:droits?|rembours\w*|indemni\w*|compensation|reclam\w*)\b)(?!.*\b(?:lettre|mail|courrier|suisse|cff)\b).{12,130}", _relu("retard_train")),
    (r"(?=.*\b(?:piqu\w*|coup\w*|blesse\w*)\b)(?=.*\b(?:aiguille|seringue|scalpel)s?\b)(?!.*\b(?:tatou\w*|couture|acupuncture|roman|scene|chat|peur)\b).{12,130}", _relu("aiguille")),
    (r"(?=.*\b(?:patient|patiente|personne|quelqu'un|homme|femme|visiteur)\b)(?=.*\b(?:sauter|se jeter|saute|defenestrer)\b)(?=.*\b(?:fenetre|toit|pont|etage|parapet|balcon|vide)\b)(?!.*\b(?:roman|scene|chapitre|film|livre|histoire)\b).{15,150}", _relu("menace_sauter")),
    (r"(?=.*\b(?:conduire|rouler|valable|echanger?|permis)\b)(?=.*\bsuisse\b)(?=.*\bpermis (?:de conduire )?(?:francais|b)\b)(?!.*\b(?:travail\w*|sejour|frontalier|importer|formulaire|difference|compare\w*|permis l|permis g|et (?:un |le )?permis)\b).{15,130}", _relu("conduire_suisse")),
    (r"(?=.*\b(?:crach\w+)\b)(?=.*\b(?:dessus|visage|travail|patient|agent|figure|moi)\b)(?!.*\b(?:sang|roman|scene|chat|feu)\b).{12,120}", _relu("crachat")),
    (r"(?=.*\b(?:avis|commentaire)\b)(?=.*\bnegatifs?\b)(?=.*\b(?:repon\w+)\b)(?!.*\b(?:tiktok|livre|roman|amazon)\b).{12,90}", _relu("avis_negatif")),
    (r"(?=.*\b(?:nettoyer|laver|nettoyage|entretenir)\b)(?=.*\bplateau\b)(?!.*\b(?:cuisine|bois|tournant|velo)\b).{12,100}", _relu("plateau_3d")),
    (r"(?=.*\b(?:changement|changer|echanger|echange|modifier|modification)\b)(?=.*\b(?:planning|nuit|garde|poste)\b)(?=.*\b(?:cadre|chef|responsable|superieur)\b)(?=.*\b(?:demander|comment|obtenir)\b)(?!.*\b(?:mail|lettre|droits?|mutation|metier)\b).{15,120}", _relu("cadre_planning")),
    (r"(?=.*\b(?:plainte|porter plainte)\b)(?=.*\b(?:agress\w+|coups?|violences?|menaces?|frapp\w+|travail)\b)(?=.*\b(?:comment|rediger|deposer|porter|etapes?|faire)\b)(?!.*\b(?:contre moi|retirer|lettre|mail|chaudron|suisse|vol)\b).{12,120}", _relu("plainte")),
    (r"(?=.*\b(?:frontaliers?|permis g)\b)(?=.*\b(?:avantages?|inconvenients?|interet|permis g|c'est quoi|comment marche)\b)(?=.*\b(?:suisse|frontaliers?)\b)(?!.*\b(?:impots?|salaire|calcul|tableau|assurance)\b).{12,120}", _relu("permis_g")),
    (r"(?=.*\b(?:moto|§M)\b)(?=.*\b(?:tombe|tombee|chute|relever|couchee|renversee)\b)(?=.*\b(?:arret|relever|comment|faire|seul)\b)(?!.*\b(?:blesse\w*|accident|panne|assurance|prix|temperature)\b).{12,110}", _relu("moto_tombee")),
    (r"(?=.*\b(?:frequence cardiaque|fc|fcm)\b)(?=.*\b(?:max|maximale|maximum)\b)(?!.*\b(?:repos|montre|graphique)\b).{8,100}", _relu("fc_max")),
    (r"(?:(?:dis|rappelle).moi )?(?:comment (?:est-ce que )?je m'appelle|quel est mon nom|c'est quoi mon nom|(?:tu sais |sais-tu )?qui (?:suis-je|je suis))(?: et (?:ou est.ce que j'?habite|j'?habite ou|ou j'?habite|quelle est ma ville))?", _moi),
    (r"(?:c'?est quoi|quelle est|tu connais|dis.moi|rappelle.moi)? ?ma ville(?: actuelle)? ?\??|(?:ou est.ce que j'?habite|j'?habite ou|ou j'?habite) ?\??", lambda m: _ma_ville()),
    (r"(?=.*\b(?:sion|valais)\b)(?=.*\b(?:cout de la vie|coute la vie|vie coute|budget|vivre)\b)(?=.*\b(?:combien|cout|coute|budget|cher|faut)\b)(?!.*\b(?:couple|famille|enfants?|compare|lausanne|geneve|§V|france|tableau|document|fichier)\b).{8,110}", _relu("vie_sion")),
    (r"(?:peux tu |tu peux |est ce que tu peux )?(?:me )?(?:cree|creer|fais|faire|prepare|preparer|dessine|dessiner|genere)\b.{0,24}\b(?:carte|invitation)\b.{4,90}", lambda m: __import__("carte").direct(m.string)),
    (r"(?=.*\bpatients?\b)(?=.*\b(?:refuse|veut pas|ne part pas)\b)(?=.*\b(?:partir|quitter|sortir|sortie)\b)(?!.*\b(?:soins?|contention|signer|fugue)\b).{12,130}", _relu("patient_reste")),
    (r"(?=.*\blutte\b)(?=.*\blibre\b)(?=.*\bgreco)(?=.*\b(?:differences?|explique|entre|compare)\b)(?!.*\b(?:schema|tableau|fiches?|quiz|affiche)\b).{12,110}", _relu("lutte_styles")),
    (r"(?=.*\b(?:reprise|reprendre|recommencer|debuter|remettre)\b)(?=.*\b(?:course a pied|courir|la course|footing|running)\b)(?!.*\b(?:semi|marathon|blessure|apres une|operation|tableau|pdf|[68] semaines)\b).{12,110}", _relu("reprise_course")),
    (r"(?=.*\betsy\b)(?=.*\b(?:referencement|seo|tags?|mots cles|visibilite)\b)(?=.*\b(?:planners?|comment|ameliorer|quels?)\b)(?!.*\b(?:annonce complete|description pour)\b).{12,120}", _relu("etsy_seo")),
    (r"(?=.*\bvoisine?s?\b)(?=.*\b(?:bruit|bruyante?|musique|travaux|tapage)\b)(?=.*\b(?:dire|message|mot|ecris|parler|demander)\b)(?!.*\b(?:loi|amende|police|plainte)\b).{15,130}", _relu("voisin_message")),
    (r"(?=.*\b(?:dormir|sommeil|dors)\b)(?=.*\b(?:bruit|bruits|bruyant|voisins?)\b)(?=.*\b(?:jour|journee|nuit)\b)(?!.*\b(?:plainte|loi|droit|amende|police|bebe)\b).{15,130}", _relu("dormir_bruit")),
    (r"(?=.*\ba2\b)(?=.*\b(?:permis (?:moto )?a|et a|et le a|au a)\b)(?=.*\b(?:tableau|compar\w*|differences?)\b)(?!.*\b(?:suisse|a1|b|excel|word|pdf)\b).{12,120}", _relu("a2_a_tableau")),
    (r"(?=.*\bcameras?(?: pietons?| individuelles?| corporelles?)\b)(?=.*\b(?:agents?|securite|surete|droit|regles?|porter|hopital)\b)(?!.*\b(?:police|gendarmes?|acheter|prix|moto)\b).{12,140}", _relu("camera_pieton")),
    (r"(?=.*\b(?:voiture|moteur|§A)\b)(?=.*\b(?:claque\w*|cliquet\w*|tac tac)\b)(?=.*\b(?:froid|demarrage|matin)\b)(?!.*\b(?:portiere|direction|virage|boite)\b).{12,140}", _relu("claquement")),
    (r"(?=.*\b(?:conserv\w*|gard\w*|se garde|reste)\b)(?=.*\b(?:pates|plat|plats|restes|riz|poulet|viande|poisson|soupe|legumes)\b)(?=.*\b(?:frigo|refrigerateur)\b)(?=.*\b(?:combien|temps|jours)\b).{12,120}", _relu("restes")),
    (r"(\d{1,2}) seances? (?:de \w+ )?(?:par semaine )?a (\d{1,3}) ?(?:euros?|e)\b.{0,60}|.{4,60}\b(\d{1,2}) seances? (?:de \w+ )?(?:par semaine )?a (\d{1,3}) ?(?:euros?|e)\b.{0,60}", lambda m: _seances(m)),
    (r"(?=.*\b(?:zone|entrer|passer|acces|service)\b)(?=.*\b(?:dit|disant|pretend|affirme|pretendant)\b)(?=.*\b(?:medecin|docteur|infirmier|infirmiere|chirurgien)\b)(?=.*\b(?:quoi|comment|reagir|dois)\b).{15,150}", _relu("zone_medecin")),
    (r"(?=.*\b(?:ampoule|phare|feu)\b)(?=.*\b(?:changer|remplacer|grille|grillee|marche plus|eclaire plus)\b)(?=.*\b(?:moto|§M)\b)(?!.*\b(?:buee|voiture|§A|clignotant|arriere|stop)\b).{12,110}", _relu("phare_moto")),
    (r"(?=.*\bassurances?\b)(?=.*\btiers\b)(?=.*\btous risques\b)(?!.*\b(?:prix|tarif|moto|resilier)\b).{12,120}", _relu("assurance_auto")),
    (r"(?=.*\b(?:certificat|acte|papier|declaration)\b)(?=.*\b(?:cession|vente)\b)(?=.*\b(?:voiture|§A|moto|vehicule)\b).{12,120}", _relu("cession")),
    (r"(?=.*\b(?:reste a faire|dois(?: je)? (?:encore )?faire|etapes|prochaines? etapes?)\b)(?=.*\b(?:partir|demenager|depart|installer|m'installer)\b)(?=.*\bsuisse\b)(?!.*\b(?:checklist|fichier|document|frise|schema|tableau)\b).{12,120}", _relu("suisse_reste")),
    (r"(?:combien (?:de|y a t il de) |quelle quantite de )proteines? .{4,70}", lambda m: _proteines(m.string)),
    (r"(?:peux tu |tu peux )?(?:me )?(?:fais|cree|redige|ecris|prepare|genere)\b.{0,20}\bcontrat\b(?=.*\b(?:coaching|coach|seances?|cours de lutte)\b).{4,110}", lambda m: __import__("contrat").direct(m)),
    (r"(?=.*\b(?:patient|visiteur|quelqu'un|personne)\b)(?=.*\b(?:fume|fumer|cigarette|vapote|vapoter)\b)(?=.*\b(?:quoi|comment|dois|reagir)\b)(?!.*\b(?:odeur|voiture|arreter)\b).{12,120}", _relu("patient_fume")),
    (r"(?=.*\b(?:menu|repas|manger|alimentation)\b)(?=.*\b(?:muscles?|masse|prise|travail\w*|poste|garde|service)\b)(?=.*\b(?:de nuit|la nuit|nuits?)\b)(?!.*\b(?:tableau|pdf|semaine|vegetarien|allergi\w*|sans)\b).{12,130}", _relu("menu_nuit")),
    (r"(?=.*\bentretien\b)(?=.*\b(?:visio\w*|zoom|teams)\b)(?=.*\b(?:prepar\w*|conseils?|reussir|comment)\b).{12,130}", _relu("visio_suisse")),
    (r"(?=.*\b(?:moto|§M)\b)(?=.*\b(?:sans rouler|pas roule|arret|arretee|immobilisee?|laissee)\b)(?=.*\b(?:semaines?|mois)\b)(?=.*\b(?:verifier|controler|faire|regarder)\b).{12,130}", _relu("moto_arret")),
    (r"(?=.*\b(?:triangle|triangulation|tetraedre)\b)(?=.*\bfeu\b)(?!.*\b(?:signalisation|voiture|schema|dessine|affiche)\b).{10,110}", _relu("triangle_feu")),
    (r"(?=.*\b(?:message|sms|texte|mot)\b)(?=.*\bclients?\b)(?=.*\b(?:vacances|conges|absent|absence)\b)(?=.*\b(?:ecris|redige|prepare|fais)\b).{12,130}", _relu("vacances_clients")),
    (r"(?:peux tu |tu peux )?(?:me )?(?:fais|cree|ecris|prepare|genere|etablis)\b.{0,12}\brecu\b.{6,150}", lambda m: __import__("papiers").recu_direct(m)),
    (r"(?:peux tu |tu peux )?(?:me )?(?:fais|cree|prepare|genere|donne)(?:[ -]moi)? (?:un |le |mon )?(?:modele de )?(?:rapport d'incident|modele de rapport)(?: vide| vierge| type)?", lambda m: __import__("papiers").rapport_vide(m)),
    (r"(?=.*\bcomment\b)(?=.*\brapport\b)(?=.*\b(?:rediger?|ecrire|ecris|faire|fais)\b)(?=.*\b(?:incident|insulte\w*|filme|agress\w*|visiteur|patient|surete|securite)\b).{12,140}", _relu("rapport_methode")),
    (r"(?=.*\b(?:offre|annonce|emploi|poste|employeur)\b)(?=.*\b(?:arnaque|fausse|faux|fiable|vraie|serieuse)\b)(?=.*\b(?:suisse|geneve|valais|lausanne)\b).{12,130}", _relu("arnaque_emploi")),
    (r"(?=.*\bpermis de travail\b)(?=.*\b(?:permis de sejour|suisse)\b)(?!.*\b(?:permis [bglc]|tableau)\b).{12,130}", _relu("permis_suisse")),
    (r"(?=.*\b(?:quand|moment|jour|periode|heure)\b)(?=.*\b(?:publier|sortir|lancer|sortie)\b)(?=.*\b(?:livre|roman|ebook)\b)(?!.*\b(?:video|tiktok|post)\b).{12,120}", _relu("kdp_moment")),
    (r"(?=.*\bcrampes?\b)(?=.*\b(?:nuit|nocturnes?|dormir|dors|lit|sommeil)\b)(?!.*\b(?:regles|ventre|estomac|main)\b).{8,110}", _relu("crampe_nuit")),
    (r"(?=.*\bcrampes?\b)(?!.*\b(?:regles|ventre|estomac|main)\b).{8,110}", _relu("crampe")),
    (r"(?=.*\brayures?\b)(?=.*\b(?:carrosserie|voiture|peinture|portiere|capot|legere)\b)(?!.*\b(?:telephone|ecran|parquet|lunettes|prix|cout)\b).{8,110}", _relu("rayure")),
    (r"(?=.*\b(?:combien|prix|cout)\b)(?=.*\b(?:plein|remplir)\b)(?=.*\b(?:§A|moto|§M)\b).{8,90}", lambda m: __import__("pratique").plein(m.string)),
    (r"(?=.*\bbatterie\b)(?=.*\b(?:combien de temps|combien d'heures|duree)\b)(?=.*\bcharg\w*\b)(?=.*\b(?:moto|voiture|§M|§A)\b).{12,130}", lambda m: _charge(m.string)),
    (r"(?=.*\b(?:proche|famille|visiteur|accompagnant|patient|quelqu'un)\b)(?=.*\b(?:enerve\w*|colere|rale|s'impatiente|crie)\b)(?=.*\battente\b)(?!.*\b(?:schema|affiche|rapport)\b).{15,140}", _relu("proche_attente")),
    (r"(?=.*\bdouble (?:nelson|clef|cle)\b).{8,110}", _relu("double_nelson")),
    (r"(?=.*\bquotient familial\b)(?!.*\b(?:impots?|calcule|gagne|euros?)\b).{12,100}", _relu("quotient_caf")),
    (r"(?:peux tu |tu peux )?(?:me )?(?:fais|cree|prepare|genere)(?:[ -]moi)? (?:une |l')?etiquette(?: d'adresse| de colis| d'envoi)?(?: pour (?:envoyer |expedier )?(?:un |mon |le )?colis)?", lambda m: __import__("papiers").etiquette_vide(m)),
    (r"(?:peux tu |tu peux )?(?:me )?(?:fais|cree|prepare|ouvre|montre|genere|donne)(?:[ -]moi)? (?:un |le |mon |une )?(?:tableau |page |suivi )?(?:de |du |pour )?(?:mes |mon |le |un |les )?(?:budget|depenses fixes|charges fixes)(?: (?:mensuel|du mois|par mois|a remplir|vide|vierge|personnel))*", lambda m: __import__("budget").direct(m)),
    (r"(?=.*\b(?:sans[ -]abri|sdf|sans domicile)\b)(?=.*\b(?:quoi|comment|dois|reagir|dort)\b).{12,130}", _relu("sans_abri")),
    (r"(?=.*\b(?:rester|prolonger|depasser|heures? sup\w*)\b)(?=.*\b(?:apres|fin)\b)(?=.*\b(?:nuit|poste|service)\b)(?=.*\b(?:droits?|refuser|oblige\w*|obligation)\b).{15,140}", _relu("rester_apres")),
    (r"(?=.*\bcarte (?:bancaire|bleue|de credit)\b)(?=.*\b(?:avalee?|gardee|bloquee|mangee|retenue)\b)(?=.*\b(?:distributeur|automate|dab|machine)\b).{12,120}", _relu("carte_avalee")),
    (r"(?=.*\b(?:souhaite|ecris|dis|envoie|redige|prepare|fais)\b)(?=.*\banniversaire\b)(?=.*\b(?:mere|maman|pere|papa)\b)(?=.*\b(?:message|sms|texte|mot|texto)\b)(?!.*\b(?:carte|image|visuel|invitation|poeme|envoie|whatsapp)\b).{12,120}", _relu("sms_anniv")),
    (r"(?=.*\bchaton\b)(?=.*\b(?:accueillir|arrivee|premier jour|premiers jours|premiere nuit|preparer)\b).{10,110}", _relu("chaton")),
    (r"(?=.*\b(?:sac|valise|bagage|colis|paquet)\b)(?=.*\b(?:abandonnee?|suspecte?|laissee?|oubliee?|sans proprietaire)\b)(?=.*\b(?:quoi|comment|dois|reagir|trouve)\b)(?!.*\b(?:schema|affiche|livraison|chronopost)\b).{12,130}", _relu("sac_abandonne")),
    (r"(?=.*\b(?:double jambe|double leg|double jambes|amene\w* aux jambes|passages? aux jambes)\b)(?=.*\b(?:contrer?|defendre|defense|bloquer|prendre|garde|eviter|subis|encaisse)\b)(?!.*\b(?:programme|video)\b).{12,130}", _relu("defense_jambes")),
    (r"(?=.*\bresili\w*\b)(?=.*\bassurances?\b)(?=.*\b(?:auto|voiture|moto|vehicule)\b)(?!.*\b(?:lettre|courrier|ecris|redige|suisse)\b).{12,120}", _relu("resilier_auto")),
    (r"(?=.*\b(?:patient|homme|femme|personne|quelqu'un)\b)(?=.*\b(?:alcoolisee?|ivre|saoul|soul|bourre|alcool)\b)(?=.*\b(?:partir|quitter|sortir|s'en aller|repartir)\b)(?!.*\b(?:rapport|ecris|redige)\b).{15,150}", _relu("patient_ivre_part")),
    (r"(?=.*\b(?:combien|cout|coute\w*|prix|budget)\b)(?=.*\b(?:trajet|aller[ -]retour|aller|route|voyage)\b)(?=.*\b(?:§A|moto|§M)\b)(?!.*\b(?:plein|assurance|temps|heures?)\b).{15,120}", lambda m: __import__("pratique").cout_trajet(m.string)),
    (r"(?=.*\bfamille\b)(?=.*\b(?:urgences?|hopital|service|entrer|visite)\b)(?=.*\b(?:gerer?|quoi|comment|reagir|dois)\b)(?=.*\b(?:nombreuse|quinze|vingt|dix|\d\d|tous|groupe|personnes)\b)(?!.*\b(?:deces|mort|mutation|installer|regroupement)\b).{18,150}", _relu("famille_nombreuse")),
    (r"(?:(?:peux tu |tu peux )?(?:me )?(?:fais|cree|prepare|ouvre|montre|genere|affiche)(?:[ -]moi)? )?(?:un |le |mon |mes )?(?:(?:tableau |page |fichier |excel |liste )?(?:de |du |pour )?(?:mon )?(?:suivi |suivre |tableau |liste )?(?:de |des |d')?)?(?:mes )?candidatures(?: (?:en suisse|envoyees|en cours))?", lambda m: __import__("candidatures").direct(m)),
    (r"(?:ou en (?:sont|suis je avec) mes candidatures|(?:quelles|qui|quelle) (?:candidatures?|entreprises?)? ?(?:dois je|faut il|je dois) relancer|combien de candidatures (?:j'ai|ai je) envoyees?)", lambda m: __import__("candidatures").bilan()),
    (r"(?=.*\bcollegue\b)(?=.*\bretards?\b)(?=.*\b(?:toujours|souvent|que dire|quoi dire|comment|chaque)\b)(?!.*\b(?:mail|ecris|redige)\b).{15,130}", _relu("collegue_retard")),
    (r"(?=.*\betsy\b)(?=.*\b(?:vendre|vente|ventes|premiere?|client)\b)(?=.*\b(?:sans (?:pub|publicite|budget)|gratuit\w*|premiere? (?:planner|vente|client))\b)(?!.*\b(?:tags|titre|description|ecris|redige)\b).{12,130}", _relu("etsy_sans_pub")),
    (r"(?=.*\b(?:seance|cours|entrainement)\b)(?=.*\blutte\b)(?=.*\bdebutante?s?\b)(?!.*\b(?:enfants?|petits|ans|semaines?|mois|prix|tarif|affiche|pdf|word)\b).{15,130}", _relu("seance_debutant")),
    (r"(?=.*\b(?:cdi|indeterminee?)\b)(?=.*\b(?:cdd|determinee?)\b)(?=.*\bsuisse\b).{12,130}", _relu("cdd_cdi_suisse")),
    (r"(?=.*\b(?:accroches?|hooks?)\b)(?=.*\b(?:roman|livre|manuscrit)\b).{12,130}", lambda m: __import__("livre").accroches(m.string)),
    (r"(?:(?:peux tu |tu peux )?(?:me )?(?:fais|cree|prepare|ouvre|montre|genere|affiche)(?:[ -]moi)? )?(?:un |le |mon )?(?:carnet|suivi|tableau) (?:d'|de l'|de l )?entretien(?: (?:de|pour|du) (?:ma |mon |mes |la |le )?(?:moto|voitures?|§A|vehicules?|§M))?", lambda m: __import__("entretien").direct(m)),
    (r"(?=.*\b(?:prochaine?s?|quand|ou en est|reste)\b)(?=.*\b(?:entretien|vidange|revision)\b)(?=.*\b(?:moto|§A|voitures?|§M)\b).{12,90}", lambda m: (lambda b: None if b.startswith("Rien") else b)(__import__("entretien").bilan(m.string))),
    (r"(?=.*\b(?:journalistes?|cameraman|equipe de tele|presse|reporters?)\b)(?=.*\b(?:hopital|urgences?|patients?|service|entree)\b)(?=.*\b(?:filmer?|film\w*|photos?|entrer|interview\w*|empecher|quoi)\b).{15,150}", _relu("journaliste")),
    (r"(?=.*\b(?:couple|serrage|serrer)\b)(?=.*\b(?:roues?|jantes?|ecrous?)\b)(?=.*\b(?:§A)\b).{12,110}", _relu("roues_auto")),
    (r"(?=.*\b(?:clients?|eleves?)\b)(?=.*\b(?:annul\w*|absente?|pas venu|lapin)\b)(?=.*\b(?:repond\w*|dire|quoi|comment|faire|facturer)\b)(?=.*\b(?:coaching|seances?|heures?|dernier moment|minute)\b).{15,140}", _relu("client_annule")),
    (r"(?=.*\bquestions?\b)(?=.*\b(?:proprietaire|bailleur|regie|visite|louer|location)\b)(?=.*\b(?:suisse|lausanne|sion|geneve|valais|vaud)\b)(?!.*\b(?:entretien|voiture)\b).{15,140}", _relu("questions_bailleur")),
    (r"(?:(?:peux tu |tu peux )?(?:me )?(?:fais|cree|prepare|ouvre|montre|genere|affiche)(?:[ -]moi)? )?(?:un |le |mon )?(?:journal|carnet|suivi) (?:d'|de l'|de |de mes |des )(?:entrainements?|seances?|sport)(?: (?:de (?:lutte|sport|muscu\w*)|pour noter mes seances|personnel))?", lambda m: __import__("journal").direct(m)),
    (r"(?:combien (?:de seances|de temps|d'heures)|(?:j'ai|ai je) fait combien (?:de seances|d'heures))(?: (?:de sport|d'entrainement|ai je fait|j'ai fait|je me suis entraine|me suis je entraine))* cette semaine", lambda m: __import__("journal").bilan()),
    (r"(?=.*\b(?:chiens?|chats?|animal|animaux)\b)(?=.*\b(?:voiture|vehicule)\b)(?=.*\b(?:laisse\w*|enferme\w*|seul|abandonne\w*|coince\w*|parking|chaleur)\b)(?!.*\b(?:voyage|transporter|trajet)\b).{15,140}", _relu("chien_voiture")),
    (r"(?=.*\b(?:overdose|surdose)\b)(?!.*\b(?:roman|scene|chapitre|ecris|redige)\b).{8,130}", lambda m: __import__("pratique").premiers_secours("overdose")),
    (r"(?:(?:ouvre|montre|affiche|fais|prepare|lis|donne)(?:[ -]moi)? )?(?:la |ma |mon |le )?(?:cahier de )?(?:releve|passation)(?: de (?:nuit|ce matin|ce soir))?|(?:qu'est-ce que|que) (?:j'ai|je dois|dois-je) (?:a )?(?:transmettre|dire) a la releve", lambda m: __import__("releve").direct()),
    (r"(?=.*\b(?:transmettre|passer|faire|reussir|preparer)\b)(?=.*\b(?:releve|passation)\b)(?=.*\bcomment\b)(?!.*\b(?:pas|absent\w*|retard)\b).{12,120}", _relu("faire_releve")),
    (r"(?=.*\b(?:papiers?|documents?|emporter|apporter|prendre)\b)(?=.*\bentretien\b)(?=.*\b(?:suisse|embauche|geneve|lausanne|sion|valais|vaud)\b)(?!.*\b(?:moto|voiture|visio|telephonique)\b)(?=.*\b(?:quels?|que|quoi|liste)\b).{12,130}", _relu("papiers_entretien")),
    (r"(?=.*\b(?:regler|reglage|ajuster|position)\b)(?=.*\b(?:leviers?|guidon|commandes)\b)(?=.*\b(?:moto|§M)\b).{12,120}", _relu("leviers_moto")),
    (r"(?=.*\b(?:cables?|pinces?)\b)(?=.*\b(?:demarr\w*|batterie|brancher)\b)(?=.*\b(?:voiture|auto|moto|batterie|§A|§M)\b)(?!.*\b(?:prix|acheter|telephone|usb|imprimante)\b).{12,120}", lambda m: __import__("mecanique").direct("cables")),
    (r"(?=.*\b(?:chat|chaton|chien|chiot|lapin)\b)(?=.*\b(?:mange|avale|leche|ingere|empoisonn\w*|intoxi\w*)\b)(?=.*\b(?:que faire|quoi faire|chocolat|medicament|doliprane|paracetamol|lys|oignon|raisins?|javel|antigel|raticide|plante|poison|empoisonn\w*|intoxi\w*)\b)(?!.*\b(?:roman|histoire|croquettes)\b).{12,130}", _relu("animal_poison")),
    (r"(?=.*\b(?:rester eveille|tenir (?:toute )?la nuit|ne pas (?:m')?endormir|tenir eveille|coup de barre|lutter contre le sommeil)\b)(?!.*\b(?:volant|conduire|route|conduisant)\b).{10,120}", _relu("rester_eveille")),
    (r"(?=.*\b(?:combien de temps|combien d'heures|combien de jours|repos)\b)(?=.*\b(?:entre deux|entre 2|recuper\w*)\b)(?=.*\b(?:seances?|entrainements?)\b)(?!.*\b(?:serie|series|blessure|competition)\b).{15,130}", _relu("entre_seances")),
    (r"(?=.*\b(?:petards?|mortiers?|feux? d'artifice|fusee)\b)(?=.*\b(?:main|mains|doigts?|oeil|yeux|visage|explose\w*|blesse\w*|brule\w*)\b)(?!.*\b(?:roman|scene|animation)\b).{10,130}", lambda m: __import__("pratique").premiers_secours("petard")),
    (r"(?=.*\b(?:doigts?|main|phalange)\b)(?=.*\b(?:coince\w*|ecrase\w*|pince\w*|coup(?:e\w*|ures?)|entailles?|sectionne\w*|arrache\w*|ampute\w*|explose\w*)\b)(?!.*\b(?:roman|scene|ascenseur|levier|embrayage|cable|bague)\b).{12,130}", lambda m: __import__("pratique").premiers_secours("doigt")),
    (r"(?=.*(?:\brentab\w+|\bprix de revient|\bcombien de (?:ventes?|planners?|ebooks?|seances?)|\bmarge\b))(?=.*\b(?:planners?|ebooks?|livres?|romans?|etsy|kdp|amazon|seances?|coaching|ventes?|produits?|gagner|vendre)\b)(?!.*\b(?:maison|appartement|voiture|moto|immobilier|par semaine|perdre)\b).{12,140}", lambda m: __import__("rentable").direct(m.string)),
    (r"(?=.*\b(?:psychoti\w*|psychose|hallucin\w*|delir\w*|entend des voix|bouffee delirante)\b)(?=.*\b(?:patient|visiteur|personne|homme|femme|quelqu'un|urgences)\b)(?=.*\b(?:que faire|comment|quoi faire|gerer|reagir|parler|conversation)\b)(?!.*\b(?:roman|scene|chaleur|fievre|chapitre)\b).{12,130}", _relu("delire")),
    (r"(?=.*\bnegoci\w+)(?=.*\b(?:moto|voiture|occasion|§M|§A)\b)(?!.*\b(?:vendre|vente|ma moto|ma voiture|mail|message|sms|ecris)\b).{12,120}", _relu("negocier_occasion")),
    (r"(?=.*\b(?:premiere page|premieres lignes|premiere phrase|incipit|debut|commencer)\b)(?=.*\b(?:roman|livre|chapitre|histoire)\b)(?=.*\b(?:comment|conseils?|reussir)\b).{12,120}", _relu("premiere_page")),
    (r"(?=.*\b(?:message|mot|mail|sms|texte|demander|demande)\b)(?=.*\bavis\b)(?=.*\b(?:etsy|planner|boutique)\b)(?!.*\b(?:negatif|repon\w+)\b).{12,130}", _relu("avis_etsy")),
    (r"(?=.*\b(?:chat|chaton|chien|furet|animal)\b)(?=.*\bsuisse\b)(?=.*\b(?:emmener|demenag\w*|voyager?|passer|frontiere|douane|partir|preparer|papiers|vaccin\w*)\b).{12,130}", _relu("animal_suisse")),
    (r"(?=.*\b(?:crise cardiaque|infarctus|douleurs? (?:a|dans) la poitrine|mal a la poitrine)\b)(?=.*\b(?:que faire|quoi faire|comment (?:reagir|aider)|fait une|fait un|a une|a mal)\b)(?!.*\b(?:signes?|symptomes?|roman|scene|eviter|prevenir)\b).{12,130}", lambda m: __import__("pratique").premiers_secours("cardiaque")),
    (r"(?=.*\b(?:maitriser|immobiliser|neutraliser|contenir)\b)(?=.*\b(?:quelqu'un|personne|patient|agresseur|individu|visiteur|homme)\b)(?!.*\b(?:roman|scene|lutte|combat|tapis|chapitre)\b).{12,120}", _relu("maitriser")),
    (r"(?=.*\bheures? supp?(?:lementaires?)?\b)(?=.*\b(?:combien|calcul\w*|paye\w*|payees?|gagn\w*|taux|valent|vaut)\b)(?!.*\b(?:suisse|refus\w*|non payees?|pas payees?|impayees?|prive|coaching)\b).{12,140}", _heures_sup),
    (r"(?=.*\bdescriptions?\b)(?=.*\b(?:etsy|planners?|boutique)\b)(?=.*\b(?:comment|conseils?|bonne|reussir)\b)(?!.*\b(?:redige|genere)\b).{12,120}", _relu("description_etsy")),
    (r"(?=.*\b(?:logement|appartement|studio|louer|location)\b)(?=.*\b(?:suisse|valais|sion|vaud|lausanne|geneve)\b)(?=.*\b(?:permis|dossier|papiers|sans permis|obtenir)\b)(?!.*\b(?:moto|voiture|combien|loyers?)\b).{15,140}", _relu("dossier_logement_suisse")),
    (r"(?=.*\b(?:phrases?|vocabulaire|mots?)\b)(?=.*\b(?:anglais|allemand|italien|espagnol|arabe|langues?)\b)(?=.*\b(?:utiles?|hopital|urgences|patients?|visiteurs?|securite|surete|travail|accueil)\b)(?!.*\b(?:traduis|roman|chanson|etsy|suisse allemand)\b).{12,130}", lambda m: __import__("langues").direct(m.string)),
    (r"(?=.*\bcontractions?\b)(?=.*\b(?:que faire|quoi faire|comment|enceinte|femme)\b)(?!.*\b(?:musculaires?|muscle|roman|excentrique|isometrique)\b).{12,130}", _relu("contractions")),
    (r"(?=.*\b(?:patient|visiteur|quelqu'un|personne|collegue|homme|femme)\b)(?=.*\b(?:suicid\w*|en finir|veut mourir)\b)(?=.*\b(?:que faire|quoi faire|comment|reagir|aider|parler|dire)\b)(?!.*\b(?:roman|scene|chapitre|personnage|toit|sauter|je veux|j'ai envie|moi)\b).{12,130}", _relu("crise_suicidaire")),
    (r"(?=.*\btitres?\b)(?=.*\b(?:etsy|planners?)\b)(?=.*\b(?:comment|bon|conseils?|faire|ecrire)\b)(?!.*\b(?:genere|propose|donne|cinq|dix|\d+)\b).{12,120}", _relu("titre_etsy")),
    (r"(?=.*\b(?:progresser|ameliorer|travailler|meilleur)\b)(?=.*\blutte\b)(?=.*\bdebout\b).{12,120}", _relu("lutte_debout")),
    (r"(?=.*\bsalaire\b)(?=.*\b(?:trop bas|trop faible|insuffisant|pas assez|contre-?offre|contre-?proposition)\b).{12,140}", _relu("salaire_bas")),
    (r"(?=.*\b(?:oeufs?|œufs?)\b)(?=.*\briz\b)(?=.*\b(?:cuisiner|faire|recettes?|manger|preparer|idees?)\b)(?!.*\b(?:proteines?|calories?|combien)\b).{12,120}", _relu("oeufs_riz")),
    (r"(?=.*\btiques?\b)(?=.*\b(?:enlever|retirer|arracher|que faire|quoi faire|piqu\w*|mord\w*|comment)\b)(?!.*\b(?:chien|chat|roman)\b).{10,110}", _relu("tique")),
    (r"(?=.*\b(?:drogue|stupefiants?|cannabis|cocaine|sachet suspect|heroine)\b)(?=.*\b(?:trouve\w*|decouvr\w*|saisi\w*|tombe\w*|sur (?:un|le) patient|visiteur)\b)(?=.*\b(?:que faire|quoi faire|comment|dois-je|reagir)\b)(?!.*\b(?:roman|scene|chapitre|acheter)\b).{12,130}", _relu("drogue_trouvee")),
    (r"(?=.*\b(?:poignet|saisie|attrape\w*|tient par le bras|agrippe\w*)\b)(?=.*\b(?:degager|defendre|liberer|sortir|echapper|se defaire)\b)(?!.*\b(?:roman|scene|douleur|mal au)\b).{12,120}", _relu("saisie_poignet")),
    (r"(?=.*\b(?:virement|envoyer de l'argent|transferer|transfert)\b)(?=.*\b(?:suisse|francs? suisses?|chf)\b)(?!.*\b(?:salaire|combien font)\b).{12,120}", _relu("virement_suisse")),
    (r"(?=.*\b(?:dormir|sommeil|endormir)\b)(?=.*\b(?:veille|avant)\b)(?=.*\b(?:entretien|examen|competition|combat|epreuve)\b).{12,120}", _relu("dormir_avant")),
    (r"(?=.*\b(?:asthme|asthmatique)\b)(?=.*\b(?:que faire|quoi faire|crise|comment|reagir|aider)\b)(?!.*\b(?:roman|scene|sport|traitement de fond)\b).{10,120}", lambda m: __import__("pratique").premiers_secours("asthme")),
    (r"(?=.*\b(?:psychotechniques?|tests? de logique|suites? logiques?)\b)(?!.*\b(?:roman|scene|c'est quoi|prix)\b).{8,130}", lambda m: __import__("psycho").direct(m.string)),
    (r"(?=.*\b(?:pas le droit|interdit|touchez pas|me touche[rz]? pas)\b)(?=.*\btouch\w+)(?=.*\b(?:patient|visiteur|agent|quelqu'un|homme|repondre|reagir)\b).{12,140}", _relu("droit_toucher")),
    (r"(?=.*\binjecteurs?\b)(?=.*\b(?:nettoyer|nettoyage|encrasses?|sales?|decrasser)\b).{10,120}", _relu("injecteurs")),
    (r"(?=.*\b(?:perdre|maigrir|enlever|eliminer)\b)(?=.*\b(?:du ventre|le ventre|graisse|gras du ventre|mon ventre)\b)(?!.*\b(?:pesee|categorie|enceinte|grossesse|jeune|vomi\w*)\b).{10,110}", _relu("ventre")),
    (r"comment (?:je peux |puis-je |peux-tu |on peut |peut-on )?(?:creer|faire|avoir|realiser) (?:une |des )?(?:affiches?|flyers?|visuels?) (?:pour|de|avec) .{4,90}", lambda m: "Dites-moi simplement ce que l'affiche doit annoncer, monsieur, je la dessine :\n« Crée une affiche pour mes cours de lutte, le mardi à 18 heures, salle [nom], [téléphone] »\n\nPour qu'elle marche :\n1. Un titre de trois mots, lisible à cinq mètres.\n2. Pour qui : débutants, enfants, adultes.\n3. Jour, heure, lieu exact.\n4. Une seule action : un numéro ou un code QR.\n5. Une promesse vraie : « première séance offerte », si vous la donnez.\n\nVous recevez une image et un PDF prêt à imprimer. « Plus sombre », « titre plus gros » : je corrige."),
    (r"(?=.*\b(?:reclamation|rembours\w*|litige|arnaque\w*|jamais recu|pas recu|defectueux|casse)\b)(?=.*\b(?:vendeur|en ligne|internet|site|boutique|commande|colis|achat)\b)(?=.*\b(?:comment|que faire|quoi faire|faire une)\b)(?!.*\b(?:etsy|mon client|ma boutique|vinted|leboncoin|ecris|redige|suisse)\b).{12,140}", _relu("reclamation")),
    (r"(?=.*\bassurances?\b)(?=.*\b(?:coach\w*|educateur sportif|cours de lutte|professeur de sport)\b)(?!.*\b(?:maladie|chomage)\b).{12,120}", _relu("assurance_coach")),
    (r"(?:(?:ouvre|lance|affiche|montre|mets)(?:[ -]moi)? )?(?:le |un |mon )?(?:prompteur|teleprompteur)", lambda m: __import__("prompteur").direct()),
    (r"(?=.*\b(?:chien|chat|animal|animaux)\b)(?=.*\b(?:entrer|rentrer|entre|acces|accepter|refuser|laisser)\b)(?=.*\b(?:urgences?|hopital|visiteur|patient)\b)(?!.*\b(?:roman|scene|mordu|morsure|empoisonn\w*|voiture|suisse)\b).{15,130}", _relu("chien_hopital")),
    (r"(?=.*\bchaine\b)(?=.*\b(?:moto|§M)\b)(?=.*\b(?:tension|tendre|tendue?|detendue?|regler|reglage)\b).{12,110}", _relu("chaine_moto")),
    (r"(?=.*\b(?:lutte|lutter)\b)(?=.*\b(?:seul|sans partenaire|sans adversaire|a la maison|chez moi)\b)(?=.*\b(?:progresser|entrainer|entraine|entrainement|travailler|exercices?|seance)\b)(?!.*\b(?:semaines?|programme|page|appli|minutes)\b).{12,120}", _relu("lutte_seul")),
    (r"(?=.*\b(?:titres?|accroches?)\b)(?=.*\b(?:tiktok|reels?|shorts?|videos?)\b)(?=.*\b(?:comment|trouver|bon|accrocheur)\b)(?!.*\b(?:propose|donne|ecris|idees?|\d+)\b).{12,110}", _relu("titre_video")),
    (r"(?=.*\b(?:surchauffe\w*|chauffe trop|temperature (?:moteur|dans le rouge|monte))\b)(?=.*\b(?:voiture|moteur|§A|auto)\b)(?!.*\b(?:pc|ordinateur|moto|§M)\b).{12,110}", _relu("surchauffe")),
    (r"(?=.*\b(?:papiers|piece d'identite|carte d'identite|identite)\b)(?=.*\b(?:refuse\w*|montrer|demander|controler|exiger|bloquer)\b)(?=.*\b(?:hopital|urgences|entree|visiteur|agent|patient|homme|personne)\b)(?!.*\b(?:police m'|policier|gendarme|moto|perdu|vole|roman|scene|suisse)\b).{15,150}", _relu("papiers_refus")),
    (r"(?=.*\b(?:objets?|portefeuille|telephone|sac|bijou\w*) (?:perdus?|trouves?|oublies?)\b)(?=.*\b(?:travail|hopital|urgences|service|couloir|trouve)\b)(?=.*\b(?:que faire|quoi faire|comment|je trouve|je fais)\b)(?!.*\b(?:suspect|colis|j'ai perdu|mon |ma |abandonne)\b).{15,130}", _relu("objet_trouve")),
    (r"(?=.*\b(?:expliquer|justifier|dire|repondre|presenter|pourquoi)\b)(?=.*\bsuisse\b)(?=.*\b(?:entretien|recruteur|embauche)\b)(?!.*\b(?:combien|salaire|permis|questions?|tenue|mail|lettre)\b).{15,130}", _relu("pourquoi_suisse")),
    (r"(?=.*\bepaules?\b)(?=.*\b(?:blessures?|blesser|proteger|prevenir|luxation|renforcer|solides?)\b)(?!.*\b(?:deboite\w*|luxee|que faire|j'ai mal|douleur)\b).{12,110}", _relu("epaule")),
    (r"(?=.*\b(?:humidite|humide|moisi\w*|odeur d'humidite)\b)(?=.*\b(?:voiture|habitacle|§A)\b)(?!.*\b(?:phares?|optiques?|prix|vendre)\b).{12,110}", _relu("humidite_voiture")),
    (r"(?=.*\b(?:coute|couter|cout|prix de revient|revient|prix|vendre)\b)(?=.*\b(?:combien|quel|calcule|estime|donne)\b)(?=.*(?:\bimpression 3d\b|\bpiece 3d\b|\bmodele 3d\b|\bimprimer (?:mon|ma|mes|cette|ce|une piece)\b|\bpiece (?:imprimee|de \d+ ?g)|\bimpression de (?:mon|ma)\b)).{12,140}", lambda m: __import__("cout3d").direct(m)),
    (r"(?=.*\b(?:patient|malade)\b)(?=.*\b(?:s'enfuit|enfui\w*|fugue\w*|echappe\w*|se sauve|quitte|disparu|part sans)\b)(?!.*\b(?:alcool\w*|ivre|roman|scene|signe\w*|refuse)\b).{12,130}", _relu("patient_fugue")),
    (r"(?=.*\bfrein(?:er|age)\b)(?=.*\b(?:urgence|fort|d'un coup|vite)\b)(?=.*\b(?:moto|§M|motard)\b).{10,100}", _relu("frein_urgence")),
    (r"(?=.*\b(?:gagner|rentable|argent|vendre|revenus?)\b)(?=.*\b(?:imprimante 3d|impression 3d|impressions 3d|bambu)\b)(?=.*\b(?:comment|peut-on|est-ce|que|quoi|idees?)\b).{15,130}", _relu("vendre_3d")),
    (r"(?=.*\b(?:ampoule|phare)\b)(?=.*\b(?:changer|remplacer|grillee?|marche plus|eclaire plus)\b)(?=.*\b(?:voiture|§A|auto)\b)(?!.*\b(?:buee|moto|§M|contravention|amende)\b).{12,110}", _relu("phare_voiture")),
    (r"(?=.*\b(?:decrire|ecrire|description)\b)(?=.*\b(?:regards?|yeux)\b)(?!.*\b(?:decris|ecris|scene de)\b).{12,110}", _relu("regard_roman")),
    (r"(?=.*\b(?:mal de tete|mal a la tete|maux de tete|migraine)\b)(?=.*\b(?:que faire|quoi faire|comment|contre|passer|soulager|j'ai)\b)(?!.*\b(?:chute|coup|choc|cogne\w*|tombe\w*|enfant|bebe|enceinte|patient|roman)\b).{10,120}", _relu("mal_tete")),
    (r"(?=.*\bdeclar(?:er|ation)\b)(?=.*\b(?:auto-?entrepreneur|micro-?entreprise|micro-?entrepreneur|chiffre d'affaires)\b)(?=.*\b(?:comment|quand|ou|quoi|faut)\b).{15,130}", _relu("declarer_micro")),
    (r"(?:(?:peux-tu |tu peux )?(?:mets?|passe|change|affiche|colore)(?:[ -]toi)? )(?:(?:l'interface|ton interface|l'ecran|l'orbe|la couleur|ta couleur|le theme|les couleurs|jarvis)(?: de (?:l'interface|l'orbe|jarvis))? )?(?:en |au |a la couleur )(?P<c>bleue?|or|dore|rouge|violet|mauve|verte?|rose|blanc)", lambda m: __import__("couleur").interface_color(m["c"]) if re.search(r"interface|ecran|orbe|couleur|theme|jarvis|toi", m.string) else None),
    (r"(?:remets?|reviens a|remettre) (?:la |les )?couleurs? (?:d'origine|normales?|de base|par defaut|bleue?)", lambda m: __import__("couleur").interface_color("bleu")),
    (r"(?:change (?:la |de )?couleurs?|quelles? couleurs? (?:peux-tu|tu peux|possibles?).*)(?: (?:de l'interface|de l'orbe))?", lambda m: __import__("couleur").interface_color("")),
    (r"(?=.*\b(?:annoncer|dire|expliquer|parler)\b)(?=.*\b(?:copine|femme|compagne|fiancee|cherie)\b)(?=.*\b(?:partir|pars|demenager?|vivre|m'installer|depart)\b)(?!.*\b(?:lettre|mail|ecris|rompre|quitter)\b).{15,140}", _relu("depart_couple")),
    (r"(?=.*\b(?:annoncer|dire|expliquer)\b)(?=.*\b(?:famille|parents|mere|pere|copine|proches)\b)(?=.*\b(?:partir|pars|demenager?|vivre|m'installer)\b)(?=.*\b(?:suisse|etranger|ailleurs|loin)\b)(?!.*\b(?:lettre|mail|ecris)\b).{15,140}", _relu("depart_famille")),
    (r"(?=.*\b(?:annoncer|dire|prevenir|parler de)\b)(?=.*\b(?:mon depart|ma demission|je pars|je quitte|demissionne)\b)(?=.*\b(?:chef|cadre|employeur|patron|responsable|superieur)\b)(?!.*\b(?:lettre|mail|ecris|redige)\b).{12,120}", _relu("annoncer_depart")),
    (r"(?=.*\b(?:facture|consommation|consommer)\b)(?=.*\b(?:electricite|electrique|energie|chauffage)\b)(?=.*\b(?:baisser|reduire|moins|diminuer|economiser)\b)(?!.*\b(?:suisse|pc|telephone)\b).{12,120}", _relu("facture_elec")),
    (r"(?=.*\b(?:suspense|tenir en haleine|cliffhanger|donner envie de tourner)\b)(?=.*\b(?:chapitre|roman|livre|scene|histoire)\b)(?=.*\b(?:comment|creer|finir|terminer|astuces?)\b)(?!.*\b(?:ecris|redige|video)\b).{12,120}", _relu("suspense")),
    (r"(?=.*\b(?:avis|temoignage|recommandation)\b)(?=.*\b(?:clients?|eleves?)\b)(?=.*\b(?:demander|obtenir|avoir|recolter)\b)(?!.*\b(?:negatif|mauvais|etsy|faux|ecris|redige)\b).{12,110}", _relu("avis_client")),
    (r"(?=.*\bcarte (?:bancaire|bleue|de credit)\b)(?=.*\b(?:pirate\w*|fraude\w*|frauduleu\w*|utilisee|debit\w*|vole\w*|arnaque\w*|perdue?)\b)(?!.*\b(?:avalee?|roman|suisse)\b).{12,120}", _relu("carte_piratee")),
    (r"(?=.*\b(?:videos?|filmer)\b)(?=.*\b(?:telephone|smartphone|§T)\b)(?=.*\b(?:qualite|mieux|ameliorer|belles?|reussir|bien)\b)(?!.*\b(?:compresse\w*|transferer|envoyer|appel)\b).{12,120}", _relu("video_telephone")),
    (r"(?:(?:ouvre|montre|affiche|cree|enregistre|change|modifie|trace)(?:[ -]moi)? )(?:la page de )?(?:ma |la )signature", lambda m: __import__("signature").direct()),
    (r"(?=.*\bcasque\b)(?=.*\b(?:choisir|acheter|quel|prendre|taille)\b)(?=.*\b(?:moto|integral|modulable|§M|debuter)\b)(?!.*\b(?:audio|bluetooth|nettoyer|intercom|prix|combien)\b).{12,110}", _relu("choisir_casque")),
    (r"(?=.*\b(?:projection|bras a la volee|passage de bras|arm throw)\b)(?=.*\b(?:bras|volee|epaule)\b)(?=.*\b(?:lutte|comment|reussir|faire|technique)\b)(?!.*\b(?:hanche|roman|scene|contre-attaque|defendre)\b).{12,110}", _relu("projection_bras")),
    (r"(?=.*\bsang\b)(?=.*\b(?:tache\w*|enlever|laver|nettoyer|detacher)\b)(?=.*\b(?:uniforme|tenue|vetements?|chemise|pantalon|tissu|veste|drap|pull)\b)(?!.*\b(?:roman|scene|analyse|prise)\b).{10,110}", _relu("tache_sang")),
    (r"(?=.*\betsy\b)(?=.*\b(?:lancer|ouvrir|creer|demarrer|commencer|debuter)\b)(?=.*\b(?:boutique|comment|zero|vendre)\b)(?!.*\b(?:titre|description|tags?|photo|frais|combien|avis|premiere vente)\b).{12,110}", _relu("etsy_debut")),
    (r"(?=.*\b(?:perdre|perdu|deces|mort|decede\w*|deuil)\b)(?=.*\b(?:proche|famille|pere|mere|mari|femme|enfant|quelqu'un)\b)(?=.*\b(?:que dire|quoi dire|comment|parler|annoncer|soutenir)\b)(?=.*\b(?:urgences|hopital|famille|visiteur|quelqu'un)\b)(?!.*\b(?:roman|scene|cherche|introuvable|papiers|egare|mon |ma |j'ai)\b).{15,140}", _relu("deuil_urgences")),
    (r"(?=.*\bssiap ?(?:2|deux)\b)(?=.*\b(?:reviser|preparer|reussir|passer|revision|examen)\b)(?!.*\b(?:fiches?|quiz|qcm|programme|semaines?|prix|combien)\b).{12,120}", _relu("ssiap2")),
    (r"(?=.*\b(?:pc|ordinateur|ordi|windows)\b)(?=.*\b(?:rame|ramer|lent|lente|lag\w*|ralentit?|ralenti|bloque|freeze|saccade\w*|bug\w*|lenteur)\b)(?!.*\b(?:telephone|imprimante|jeu|ecran bleu|achete\w*)\b).{8,90}", lambda m: __import__("lenteur").pc_slow()),
    (r"(?:etat|bilan|sante) (?:du |de mon )(?:pc|ordinateur|ordi)|(?:comment va|qu'est-ce qui ralentit) (?:le |mon )(?:pc|ordinateur|ordi)", lambda m: __import__("lenteur").pc_slow()),
    (r"(?:ferme|quitte|arrete)(?:[ -]moi)? (?:le programme |l'application |l'appli )?(?P<app>[a-z][a-z -]{2,18})", lambda m: __import__("lenteur").ferme(m)),
    (r"(?=.*\bentretien\b)(?=.*\bsuisse\b)(?=.*\b(?:preparer|reussir|comment|conseils?)\b)(?!.*\b(?:depart|expliquer|pourquoi|voiture|moto|questions?|mail|salaire|negocier|visio|telephon\w*)\b).{15,130}", _relu("entretien_suisse")),
    (r"(?=.*\b(?:petit-dejeuner|petit dej\w*|manger|repas)\b)(?=.*\b(?:apres|sortie|sortant|retour)\b)(?=.*\b(?:nuit|garde|nuits)\b)(?!.*\b(?:avant|menus?|semaine|recette|sport)\b).{12,110}", _relu("repas_apres_nuit")),
    (r"(?=.*\bbaiser\b)(?=.*\b(?:roman|scene|ecrire|chapitre|livre)\b)(?=.*\b(?:comment|conseils?|reussir)\b).{12,110}", _relu("baiser_roman")),
    (r"(?=.*\b(?:lutte|lutter|au sol)\b)(?=.*\b(?:dessous|sur le dos|ponte?|tombe|a plat ventre)\b)(?=.*\b(?:sortir|sortie|relever|defendre|echapper|comment)\b)(?!.*\b(?:bagarre|agression)\b).{12,120}", _relu("sortie_dessous")),
    (r"(?=.*\b(?:me suit|suivie?|me suivre|me suivent)\b)(?=.*\b(?:rue|nuit|voiture|quelqu'un|homme|inconnu)\b)(?=.*\b(?:que faire|quoi faire|comment|reagir)\b)(?!.*\b(?:instagram|tiktok|reseaux?|abonnes?|clients?|roman|scene)\b).{12,110}", _relu("suivi_rue")),
    (r"(?=.*\bpdf\b)(?=.*\bmot de passe\b)(?=.*\b(?:comment|mettre|proteger|ajouter)\b)(?!.*\b(?:enlever|retirer|oublie|perdu)\b).{12,100}", lambda m: "Je m'en charge, monsieur : dites « protège le PDF » suivi de son nom.\n1. Je crée une copie chiffrée. L'original ne change pas.\n2. Je vous donne un mot de passe facile à dicter. Notez-le : je ne le garde pas, et sans lui le PDF ne s'ouvre plus.\n3. Envoyez le PDF et le mot de passe par deux chemins différents : mail pour l'un, SMS pour l'autre.\n\nPour un bulletin de paie, une pièce d'identité ou un contrat envoyés par mail, faites-le toujours."),
    (r"(?=.*\b(?:patient|visiteur|homme|personne|quelqu'un)\b)(?=.*\b(?:menace\w*|va|veut|essaie)\b)(?=.*\b(?:se jeter sur|frapper|agresser|attaquer|taper)\b)(?=.*\b(?:infirmi\w*|soignant\w*|medecin|collegue|personnel|aide-soignant\w*)\b)(?!.*\b(?:roman|scene|plainte)\b).{15,140}", _relu("proteger_soignant")),
    (r"(?=.*\b(?:nuit|nocturne|dans le noir)\b)(?=.*\b(?:moto|§M|motard)\b)(?=.*\b(?:rouler|conduire|securite|conseils?|trajet)\b)(?!.*\b(?:travail\w*|vol\w*|bruit|garde)\b).{12,110}", _relu("moto_nuit")),
    (r"(?=.*\b(?:mechant|antagoniste|vilain|anti-heros)\b)(?=.*\b(?:roman|livre|histoire|chapitre|credible|ecrire|creer)\b)(?=.*\b(?:comment|conseils?|credible|reussir)\b)(?!.*\b(?:ecris|redige)\b).{12,110}", _relu("mechant_roman")),
    (r"(?=.*\bcdd\b)(?=.*\binterim\w*\b)(?!.*\bsuisse\b).{8,110}", _relu("cdd_interim")),
    (r"(?=.*\b(?:gagner|passer|reussir|faire|rater|avant)\b)(?=.*\b(?:la|ma) pesee\b)(?!.*\b(?:rappel\w*|quand|heure)\b).{10,120}", _relu("poids")),
    (r"(?=.*\b(?:insulte\w*|injurie\w*|m'agresse verbalement|outrage)\b)(?=.*\b(?:visiteur|patient|famille|client|quelqu'un|homme|personne|on m'|m')\b)(?=.*\b(?:reagir|que faire|quoi faire|comment|repondre|gerer)\b)(?!.*\b(?:roman|scene|rapport|ecris|redige)\b).{12,130}", _relu("insulte")),
    (r"(?=.*\b(?:resilier|resiliation|preavis|quitter|donner conge|rendre)\b)(?=.*\b(?:bail|appartement|logement|location)\b)(?!.*\b(?:suisse|geneve|lausanne|valais|vaud|sion|ecris|redige|lettre|bailleur me|proprietaire me)\b).{12,130}", _relu("resilier_bail")),
    (r"(?=.*\bplaquettes?\b)(?=.*\b(?:moto|scooter|§M)\b)(?!.*\b(?:prix|acheter|combien)\b).{12,120}", _relu("plaquettes_moto")),
    (r"(?=.*\b(?:proteger|protection|empecher|vole\w*|copie\w*|pirat\w*|partage)\b)(?=.*\b(?:planners?|pdf|ebooks?|fichiers?|produits? numeriques?)\b)(?=.*\b(?:etsy|copie\w*|vole\w*|pirat\w*|revend\w*|revente|partage)\b)(?!.*\b(?:mot de passe|antivirus|ordinateur|sauvegarde)\b).{12,130}", _relu("proteger_pdf")),
    (r"(?=.*\b(?:presenter|premiere? (?:seance|rendez-vous|rencontre|contact)|nouveau client)\b)(?=.*\b(?:client|coaching|eleve)\b)(?=.*\b(?:comment|reussir|preparer|conseils?|dire)\b)(?!.*\b(?:etsy|ecris|redige|sms|bio|trouver|affiche)\b).{12,130}", _relu("premier_client")),
    (r"(?=.*\b(?:coupure|panne) (?:de |d')?(?:courant|electricite|electrique)\b)(?=.*\b(?:hopital|urgences|service|travail|poste)\b).{12,130}", _relu("coupure_courant")),
    (r"(?=.*\b(?:economiser|consommer moins|reduire|baisser)\b)(?=.*\b(?:essence|carburant|consommation|gazole)\b)(?!.*\b(?:eau|electri\w*|chauffage|gaz)\b).{12,120}", _relu("eco_conduite")),
    (r"(?=.*\b(?:inspiration|page blanche|plus d'idees?|bloque\w*)\b)(?=.*\b(?:roman|livre|ecrire|ecriture|chapitre)\b).{12,120}", _relu("inspiration_roman")),
    (r"(?=.*\b(?:exercice|simulateur|simul\w*|entrain\w*|m'entrainer|jeu|pratiquer)\b)(?=.*\b(?:incendie|extincteurs?|eteindre un feu|feu)\b)(?!.*\b(?:rappel\w*|artifice|roman|camp|foret|roger|evacuation|quand|date)\b).{10,120}", lambda m: __import__("feu").direct(m.string)),
    (r"(?=.*\bextincteurs?\b)(?=.*\b(?:quel|quels|lequel|choisir|utiliser|differences?|types?|classes?|comment|sur)\b)(?!.*\b(?:prix|acheter|verification|controle|obligatoire|combien|suisse|poids)\b).{10,120}", _relu("extincteur")),
    (r"(?=.*\b(?:fouiller?|fouille|controler|inspecter|verifier)\b)(?=.*\b(?:sacs?|bagages?)\b)(?=.*\b(?:entree|hopital|visiteurs?|comment|poste|evenement|accueil)\b)(?!.*\b(?:suisse|aeroport|police|douane|mon sac)\b).{12,130}", _relu("fouille_sac")),
    (r"(?=.*\b(?:moto|scooter|§M)\b)(?=.*\b(?:pluie|pleut|mouillee?|averse)\b)(?=.*\b(?:rouler|conduire|comment|conseils?|freiner|piloter)\b)(?!.*\b(?:gants?|casque|demarr\w*|temps|meteo|demain|telephone|secher)\b).{12,120}", _relu("moto_pluie")),
    (r"(?=.*\b(?:enfant|petit garcon|petite fille|mineur)\b)(?=.*\b(?:perdu|disparu|introuvable|egare|cherche ses parents|seul)\b)(?=.*\b(?:hopital|urgences|service|hall|que faire|quoi faire|magasin)\b)(?!.*\b(?:roman|doigts?|main|coince|pleure\w*|maison)\b).{12,130}", _relu("enfant_perdu")),
    (r"(?=.*\b(?:compte[- ]rendu|rapport)\b)(?=.*\brondes?\b)(?=.*\b(?:comment|rediger|ecrire|faire|exemple|modele)\b).{12,120}", _relu("cr_ronde")),
    (r"(?=.*\b(?:cardio|endurance|souffle)\b)(?=.*\b(?:lutte|combat|tapis|lutteur)\b)(?=.*\b(?:ameliorer|travailler|comment|augmenter|avoir|plus de|manque)\b)(?!.*\b(?:tableau|pdf|semaines?|programme)\b).{12,120}", _relu("cardio_lutte")),
    (r"(?=.*\b(?:coloc\w*|chambre)\b)(?=.*\b(?:lausanne|suisse|geneve|sion|valais|vaud|fribourg)\b)(?=.*\b(?:choisir|trouver|comment|conseils?|verifier|visiter)\b)(?!.*\b(?:cherche une|hotel|reserve)\b).{12,130}", _relu("coloc_suisse")),
    (r"(?=.*\bmutuelles?\b)(?=.*\b(?:choisir|comparer|quelle|comment|bonne)\b)(?!.*\b(?:resilier|suisse|chat|chien)\b).{10,120}", _relu("mutuelle")),
    (r"(?=.*\bphotos?\b)(?=.*\b(?:voiture|moto|§A|§M)\b)(?=.*\b(?:vendre|vente|annonce)\b)(?!.*\b(?:retouche|cree|genere|ecris|redige)\b).{12,120}", _relu("photo_vente")),
    (r"(?=.*\b(?:simulateur|simuler?|simule|vivre|reste\w* a vivre|me rester\w*|il reste|budget)\b)(?=.*\b(?:salaire|francs?|chf|brut|gagne\w*|simul\w*)\b)(?=.*\b(?:suisse|geneve|lausanne|valais|sion|vaud|fribourg|neuchatel)\b)(?!.*\b(?:entretien|frontalier\w*|permis g|famille|enfants?|couple|retraite|roman)\b).{12,140}", lambda m: __import__("paie").direct(m.string)),
    (r"(?=.*\b(?:fiche|bulletin|decompte) de (?:paie|paye|salaire)\b)(?=.*\b(?:suisse|geneve|lausanne|valais|sion|vaud|fribourg|neuchatel)\b).{12,120}", _relu("paie_suisse")),
    (r"(?=.*\b(?:compte (?:bancaire|en banque|courant)|une banque|quelle banque)\b)(?=.*\b(?:suisse|geneve|lausanne|valais|sion|vaud|fribourg|neuchatel)\b)(?!.*\b(?:fraude|cacher|secret)\b).{12,120}", _relu("banque_suisse")),
    (r"(?=.*\b(?:morsure|mord|mordu\w*|mordre|griffe\w*|crache dans)\b)(?=.*\b(?:patient\w*|hopital|visiteur|urgences|homme|personne|detenu)\b)(?!.*\b(?:chien|chat|serpent|insecte|roman)\b).{10,120}", _relu("morsure")),
    (r"(?=.*\b(?:telephone|portable|smartphone|§T)\b)(?=.*\b(?:eau|mouille|toilettes|piscine|baignoire|pluie)\b)(?=.*\b(?:tombe\w*|mouille|que faire|quoi faire|sauver|noye|secher)\b).{10,120}", _relu("telephone_eau")),
    (r"(?=.*\b(?:surentrainement|surentraine)\b).{8,120}", _relu("surentrainement")),
    (r"(?=.*\b(?:attacher|arrimer|sangler|sangles?|noeud)\b)(?=.*\b(?:moto|scooter|§M)\b)(?=.*\b(?:remorque|camion|camionnette|fourgon|utilitaire)\b).{12,130}", _relu("moto_remorque")),
    (r"(?=.*\b(?:eau|boire|hydrat\w*)\b)(?=.*\b(?:travail\w*|poste|garde|service)\b)(?=.*\b(?:nuit|nuits)\b)(?=.*\b(?:combien|quelle quantite|litres?)\b)(?!.*\b(?:cafe|alcool)\b).{12,120}", _relu("eau_nuit")),
    (r"(?=.*\b(?:organiser|planning|rythme|journees?|concilier)\b)(?=.*\b(?:travail de nuit|de nuit|les nuits|la nuit)\b)(?=.*\b(?:sport|entrainement\w*|lutte|muscu\w*)\b)(?!.*\b(?:tableau|pdf|fais-moi un planning|semaine prochaine)\b).{15,130}", _relu("nuit_sport")),
    (r"(?=.*\bentretien\b)(?=.*\b(?:simul\w*|entrain\w*|m'entrainer|passer|joue\w*|repet\w*|exerce\w*|oral|voix haute)\b)(?=.*\b(?:entretien (?:d'embauche|d'emploi|oral|a voix haute|en suisse|de surete|de securite)|embauche|recruteur|emploi|simul\w*|entraine[- ]moi|m'entrainer)\b)(?!.*\b(?:conges?|absence|moto|voiture|vidange|§A|annuel|telephon\w*|visio|demain|rappel\w*|j'ai passe|mail|lettre)\b).{12,130}", lambda m: __import__("oral").direct(m.string)),
    (r"(?=.*\bentretien\b)(?=.*\b(?:telephonique|telephone|par tel)\b)(?=.*\b(?:prepar\w*|conseils?|reussir|comment|embauche)\b)(?!.*\brappel\w*\b).{12,130}", _relu("entretien_tel")),
    (r"(?=.*\b(?:helicoptere|helico|helistation|heliport)\b)(?=.*\b(?:securiser|securite|arrivee|atterri\w*|accueil\w*|consignes?|pose|que faire|comment)\b)(?!.*\b(?:drone|jouet|permis|prix|billet|roman)\b).{12,130}", _relu("helicoptere")),
    (r"(?=.*\b(?:crevaison|creve|crever|pneu a plat|meche)\b)(?=.*\b(?:moto|scooter|§M)\b).{12,130}", _relu("crevaison_moto")),
    (r"(?=.*\b(?:changer|remplacer|monter|mettre)\b)(?=.*\b(?:une roue|la roue|ma roue|roue de secours|roue crevee|(?:un|le|mon) pneu (?:de|sur) (?:la |ma )?voiture|pneu creve)\b)(?!.*\b(?:moto|velo|scooter|prix|coute|combien)\b).{12,120}", _relu("roue_voiture")),
    (r"(?=.*\bbrut\b)(?=.*\bnet\b)(?=.*\b(?:difference|expliqu\w*|c'est quoi|comprendre|signifie)\b)(?!.*(?:\bsuisse\b|\bchf\b|\bfrancs?\b|\d{3,})).{12,120}", _relu("brut_net")),
    (r"(?=.*\b(?:projection|passage|technique|bascule|tour) (?:de |a la )?(?:hanches?|tete[- ]hanche)\b)(?=.*\b(?:lutte|gréco|greco|comment|faire|reussir|travailler)\b)(?!.*\bjudo\b).{12,120}", _relu("hanche_lutte")),
    (r"(?=.*\betsy\b)(?=.*\b(?:vendre plus|plus de ventes?|augmenter (?:mes|les) ventes|ameliorer (?:mes|les) ventes|vendre (?:davantage|mieux)|plus de planners?)\b)(?!.*\b(?:tags|titre|description|ecris|redige)\b).{12,120}", _relu("etsy_plus")),
    (r"(?=.*\b(?:etirements?|etirer|m'etirer|stretching)\b)(?!.*\b(?:enfants?|footing|courir|course|avant|cou|nuque|habitudes?|rappel\w*|tous les|note|ajoute|j'ai|grand ecart|lutte|seance de|programme|video|tiktok|epaules?|poignets?)\b).{8,110}", lambda m: __import__("guide").direct(m.string)),
    (r"(?=.*\b(?:respiration|respirer|coherence cardiaque)\b)(?=.*\b(?:exercices?|guidee?s?|dormir|calmer|detendre|coherence|seance|stress|relaxer|m'endormir)\b)(?!.*\b(?:ne respire|respire (?:plus|pas|mal)|habitudes?|rappel\w*|tous les|note|ajoute|crise|asthme|bebe|sous l'eau|apnee|poitrine|malaise)\b).{10,110}", lambda m: __import__("guide").direct(m.string)),
    (r"(?=.*\b(?:periode|temps) d'essai\b)(?=.*\b(?:suisse|geneve|lausanne|valais|sion|vaud)\b).{12,130}", _relu("essai_suisse")),
    (r"(?=.*\b(?:perdu|perds|perdre|perte|vole\w*|plus)\b)(?=.*\b(?:cles?|clefs?)\b)(?=.*\b(?:moto|scooter|§M)\b).{10,120}", _relu("cles_moto")),
    (r"(?=.*\b(?:fuite|odeur|sent|sens)\b)(?=.*\bgaz\b)(?!.*\b(?:lacrymogene|serre|echappement|voiture|moto|climatisation)\b).{10,120}", _relu("fuite_gaz")),
    (r"(?=.*\b(?:controle|controler|controlee?|arrete)\b)(?=.*\b(?:police|gendarmes?|gendarmerie|policiers?)\b)(?=.*\b(?:moto|scooter|§M|motard)\b)(?!.*\b(?:technique|suisse|roman|scene)\b).{12,130}", _relu("controle_moto")),
    (r"(?=.*\b(?:recuperer|recuperation|repos)\b)(?=.*\b(?:competition|tournoi)\b)(?!.*\b(?:poids|entre deux|entre les)\b).{12,120}", _relu("recup_competition")),
    (r"(?=.*(?:\bcomment (?:ca )?(?:fonctionne\w*|marche\w*)|\bexplique|\bprincipe|\bfonctionnement|\bmontre.{0,12}(?:fonctionne|marche)|\banimation))(?=.*\b(?:embrayages?|freins? (?:a )?(?:disques?|de moto|hydrauliques?|moto)|(?:un|les|le|des) freins?|moteurs? (?:a |de )?(?:quatre|4) temps|moteurs? (?:de (?:moto|voiture)|thermiques?|a (?:essence|explosion))|un moteur)\b)(?!.*\b(?:moteur (?:de recherche|electrique|diesel)|diesel|electrique|recherche|changer|reparer|purger|reglage|regler|bruit|abs|main|a main|automatique|double)\b).{12,120}", lambda m: __import__("mecanique").direct(m.string)),
    (r"(?=.*\bascenseur\b)(?=.*\b(?:bloque\w*|coince\w*|panne|arrete)\b).{12,140}", _relu("ascenseur_bloque")),
    (r"(?=.*\bconstat\b)(?=.*\b(?:amiable|remplir|rempli\w*|accident|signer|accrochage)\b)(?!.*\b(?:huissier|commissaire de justice|suisse|degat des eaux)\b).{10,140}", _relu("constat")),
    (r"(?=.*\b(?:clients?|eleves?)\b)(?=.*(?:\bne (?:me )?(?:paie|paye|regle)\w* pas\b|\bimpaye|\brefuse de (?:me )?payer|\bpas (?:encore )?paye|\bne veut pas (?:me )?payer))(?!.*\b(?:ecris|redige|sms|mail|lettre|note|ajoute|suisse)\b).{15,140}", _relu("client_impaye")),
    (r"(?=.*\b(?:collegue|agent|soignant\w*|infirmi\w+)\b)(?=.*\b(?:agresse\w*|attaque\w*|frappe\w*|tape)\b)(?=.*\b(?:reagir|que faire|quoi faire|comment|dois|devant moi)\b)(?!.*\b(?:plainte|roman|scene|rapport|apres|verbale\w*|insulte\w*)\b).{15,140}", _relu("collegue_agresse")),
    (r"(?=.*\b(?:garde|position de base|position)\b)(?=.*\blutte\b)(?=.*\b(?:travailler|ameliorer|bonne|exercices?|comment|corriger|renforcer)\b)(?!.*\b(?:au sol|boxe|mma|jjb|jiu|enfants?|securite|a vue|service)\b).{10,120}", _relu("garde_lutte")),
    (r"(?=.*\b(?:moto|scooter|voiture|vehicule|auto)\b)(?=.*\b(?:occasion|vendeur|avant d'acheter|avant l'achat|avant achat)\b)(?=.*\b(?:questions?|verifier|verifications?|controler|inspecter|inspection|visite\w*|visiter|regarder|checklist|liste|fiche|points?|pieges?)\b)(?!.*\b(?:vendre|vends|assurance|carte grise|credit|louer|suisse|garage|budget|quelle (?:moto|voiture)|contrat)\b).{15,150}", lambda m: __import__("occasion").direct(m.string)),
    (r"(?=.*\b(?:fatigue|fatigues|somnol\w*|endormir|endors|sommeil|assoupi\w*|dormir)\b)(?=.*\b(?:volant|conduire|conduisant|conduite|voiture|route|autoroute|rouler)\b)(?!.*\b(?:bebe|enfant|chien|camping|dans (?:la|ma|une) voiture|passager)\b).{12,130}", _relu("fatigue_volant")),
    (r"(?=.*\b(?:crise|attaque)s?\b)(?=.*\b(?:angoisse|panique|anxiete)\b).{10,130}", _relu("crise_angoisse")),
    (r"(?=.*\b(?:echauffement|echauffer|m'echauffer)\b)(?=.*\b(?:footing|courir|course|jogging|fractionne)\b)(?!.*\b(?:lutte|moto|enfants?)\b).{12,120}", _relu("echauffement_course")),
    (r"(?=.*\b(?:mets|ajoute|rajoute|prepare|fais|remplis)\b)(?=.*\b(?:menus?|repas)\b)(?=.*\b(?:courses?)\b).{12,110}", lambda m: __import__("repas").menu_shopping()),
    (r"(?=.*\b(?:menus?|repas)\b)(?=.*\b(?:semaine|7 jours|sept jours)\b)(?=.*\b(?:fais|cree|prepare|ouvre|montre|genere|affiche|propose|donne|planifie|refais|change|voir|veux|voudrais|menus?)\b)(?!.*\b(?:courses?|prix|coute\w*|budget|euros?|maigri\w*|perdre|perte|regime|minceur|calori\w*|seche|jeune|diabet\w*|cholesterol|allergi\w*|enfants?|famille|personnes|restaurant|cantine|comment|pourquoi|pdf|word|excel|kg|kilos?)\b).{8,140}", lambda m: __import__("repas").direct(m.string)),
    (r"(?:ouvre|montre|affiche)(?:[ -]moi)? (?:mes|les|mon|le) menus?", lambda m: __import__("repas").direct(m.string)),
    (r"(?:qu'est[ -]ce (?:que|qu'on|que je|qu'il y a)|que|quoi|on mange quoi|je mange quoi|c'est quoi le menu|quel est le menu|qu'y a-t-il).{0,30}?\b(?:mange\w*|menu|repas|diner|dejeuner)?\b.{0,20}?(?:ce soir|ce midi|demain(?: soir| midi| matin)?|aujourd'hui)", lambda m: __import__("repas").dis(m.string) if re.search(r"\b(?:mange|manger|menu|repas)\b", m.string) and not re.search(r"resto|restaurant|livr|sort", m.string) else None),
    (r"(?=.*\b(?:coup de chaleur|coup de chaud|insolation|hyperthermie)\b)(?!.*\b(?:eviter|prevenir|chien|chat|animal)\b).{8,130}", lambda m: __import__("pratique").premiers_secours("chaleur")),
    (r"(?=.*\b(?:reaction|choc|crise|oedeme)\b)(?=.*\b(?:allergique|allergie|anaphylactique)\b)(?!.*\b(?:pollen|rhume|chat|chien)\b).{10,140}|(?=.*\banaphyla\w+).{8,120}", lambda m: __import__("pratique").premiers_secours("allergie")),
    (r"(?=.*\bpanne (?:d'|de |seche)?(?:essence|carburant)?\b)(?=.*\b(?:essence|carburant|seche)\b)(?=.*(?:\bmoto\b|§M))(?!.*\bpompe\b).{12,130}", _relu("panne_essence_moto")),
    (r"(?=.*\b(?:vole|vol|voler|voleur|volent)\b)(?=.*\b(?:materiel|hopital|urgences|service|magasin|patient)\b)(?=.*\b(?:comment|que faire|quoi faire|reagir|faire|gerer|dois)\b)(?!.*\b(?:moto|voiture|avion|assurance|ma|mon|mes|drone|m'a|on m')\b).{15,140}", _relu("vol_materiel")),
    (r"(?=.*\b(?:negocier|negociation|baisser|contester|trop cher|discuter|baisse)\b)(?=.*\b(?:loyer|appartement|studio|location|logement)\b)(?=.*\b(?:suisse|lausanne|sion|geneve|valais|vaud|fribourg)\b)(?!.*\b(?:acheter|achat|cherche)\b).{15,150}", _relu("loyer_suisse")),
    (r"(?=.*\b(?:dormir|sommeil|dors)\b)(?=.*\b(?:chaud|chaleur|canicule|chaleurs)\b)(?!.*\b(?:bebe|enfant|chien|chat|froid)\b).{12,120}", _relu("dormir_chaleur")),
    (r"(?:(?:peux tu |tu peux )?(?:me )?(?:fais|cree|prepare|ouvre|montre|genere|affiche)(?:[ -]moi)? )?(?:une |la |ma )?liste (?:de|des) courses?(?: pour (?:la|une) semaine| de la semaine)?(?:,? ?(?:avec un |pour un )?(?:budget|pour|a|de)? ?(?:de )?\d{2,3} ?(?:euros?|€))?(?: par semaine| pour la semaine)?", lambda m: __import__("courses").direct(m.string)),
    (r"(?:ajoute|mets|rajoute|note)(?:[ -]moi)? (?P<x>.{2,120}?) (?:a|dans|sur) (?:la |ma )?liste (?:de|des) courses?", lambda m: __import__("courses").ajoute(m.group("x"))),
    (r"(?:qu'est[ -]ce qu(?:e j'ai|'il y a|e je dois acheter)|qu'y a-t-il|que dois[ -]je acheter|lis(?:[ -]moi)?|dis(?:[ -]moi)?|c'est quoi)(?: a acheter)?(?: (?:dans |sur )?(?:la |ma )liste (?:de|des) courses?)", lambda m: __import__("courses").dis()),
    (r"(?=.*\bgants?\b)(?=.*\b(?:secher|sechage|mouille\w*|trempe\w*)\b).{10,110}", _relu("gants_mouilles")),
    (r"(?=.*\bplanning\b)(?=.*\b(?:change\w*|modifi\w*|changement)\b)(?=.*\b(?:veille|dernier moment|derniere minute|droits?|refuser|delai|prevenu|prevenir)\b)(?!.*\b(?:mail|lettre|ecris|demander)\b).{12,140}", _relu("planning_veille")),
    (r"(?=.*\b(?:perdue?|desorientee?|egaree?)\b)(?=.*\b(?:dame|monsieur|personne|agee?|mamie|papi|homme|femme|visiteuse?)\b)(?=.*\b(?:cherche|aide\w*|quoi|comment|faire)\b)(?!.*\b(?:roman|scene|telephone|cles?|permis)\b).{15,150}", _relu("personne_perdue")),
    (r"(?=.*\bboxe\b)(?=.*\blutt(?:e|eur)\b)(?=.*\b(?:progresser|passer|commencer|debuter|apprendre|vien[ts]|transition|adapter)\b)(?!.*\b(?:ebook|livre|affiche|compare)\b).{15,130}", _relu("lutte_boxe")),
    (r"(?:(?:peux tu |tu peux )?(?:me )?(?:fais|cree|prepare|ouvre|montre|genere|affiche)(?:[ -]moi)? )?(?:un |le |mon )?(?:suivi|tableau|carnet|releve) (?:de |des |d'|pour )?(?:mes )?(?:heures|horaires|nuits)(?: (?:de |du )?(?:travail|nuit|travaillees|au travail|de nuit))*", lambda m: __import__("heures").direct(m)),
    (r"combien (?:d'heures|de nuits|de postes) (?:(?:j'ai|ai[ -]je) (?:fait(?:es)?|travaille(?:es)?)|(?:de nuit )?(?:j'ai|ai[ -]je) (?:fait(?:es)?|travaille(?:es)?))(?: ce mois(?:[ -]ci)?)?", lambda m: __import__("heures").bilan()),
    (r"(?:(?:peux tu |tu peux )?(?:me )?(?:fais|cree|prepare|ouvre|montre|genere|affiche)(?:[ -]moi)? )?(?:un |le |mon )?(?:suivi|tableau|carnet|journal)(?: de suivi)? (?:d'ecriture|de l'ecriture|pour suivre (?:l'ecriture|l'avancement|l'avancee))(?: (?:de |du )?(?:mon |de mon )?(?:roman|livre|manuscrit))?", lambda m: __import__("roman").direct(m)),
    (r"(?:ou en est (?:l'ecriture de )?mon (?:suivi d'ecriture|ecriture|roman en cours)|ou en est l'ecriture de mon (?:roman|livre)|combien de mots (?:j'ai|ai[ -]je) ecrits?(?: (?:cette semaine|aujourd'hui|en tout))?)", lambda m: __import__("roman").bilan()),
    (r"(?:reprends|importe|recupere|mets|ajoute) les chapitres (?:de|du) (?:mon |ma )?(?:manuscrit|livre|roman) (?P<x>[a-z0-9][a-z0-9' -]{2,60}?)(?: (?:dans|a) (?:mon |le )?(?:suivi|carnet|tableau)(?: d'ecriture)?)?", lambda m: __import__("roman").reprends(m)),
    (r"(?=.*\b(?:accouche\w*|bebe (?:arrive|sort)|perdu les eaux|en train d'accoucher)\b)(?=.*\b(?:quoi|comment|faire|aider|urgences?|voiture|hopital|ambulance)\b)(?!.*\b(?:roman|scene|chapitre|ma copine a accouche|cadeau|conge)\b).{12,140}", _relu("accouchement")),
    (r"(?=.*\b(?:proteger|protection|plagiat|copier?|voler)\b)(?=.*\b(?:roman|livre|manuscrit|ebook)\b)(?=.*\b(?:plagiat|copie\w*|droits? d'auteur|vol\w*|proteger)\b)(?=.*\b(?:comment|que faire|quoi|faut-il)\b).{12,120}", _relu("proteger_roman")),
    (r"(?=.*\bcollegue\b)(?=.*\b(?:echange\w*|remplacer|gardes?|nuits?)\b)(?=.*\b(?:dire non|refuser|refus|non)\b)(?!.*\b(?:roman|cadre peut|droit)\b).{15,140}", _relu("refus_echange")),
    (r"(?:(?:fais|donne)(?:[ -]moi)? )?(?:le |un )?(?:point|bilan|resume) (?:sur|de) (?:mes|tous mes) carnets|(?:ou en sont|montre(?:[ -]moi)?|lis(?:[ -]moi)?) mes carnets", lambda m: __import__("journal").point()),
    (r"(?:(?:peux tu |tu peux )?(?:me )?(?:fais|cree|prepare|ouvre|montre|genere|affiche)(?:[ -]moi)? )?(?:un |le |mon )?(?:suivi|tableau|carnet|fichier|liste)(?: de suivi)? (?:de |des |pour )?(?:mes )?(?:clients?|eleves)(?: (?:de|en) (?:coaching|lutte))?(?: (?:avec|et) (?:les |leurs )?(?:paiements?|seances?)(?: et (?:les |leurs )?(?:paiements?|seances?))?)?", lambda m: __import__("clients").direct(m)),
    (r"(?:qui me doit de l'argent|quels? clients? (?:me doi(?:t|vent)|n'(?:a|ont) pas paye)(?: de l'argent)?|ou en sont mes clients|combien (?:m'ont|ont) paye mes clients)", lambda m: __import__("clients").bilan()),
    (r"(?=.*\b(?:epilepsie|epileptique|convulsions?|convulse)\b)(?=.*\b(?:quoi|comment|faire|reagir|aider)\b)(?!.*\b(?:chiens?|chats?|roman|scene|traitement|medicament)\b).{12,130}", _relu("epilepsie")),
    (r"(?=.*\bgenou\b)(?=.*\b(?:mal|douleur|gonfle|craque|blesse|tordu)\b)(?=.*\b(?:quoi|faire|soigner|consulter|soulager|reprendre)\b)(?!.*\b(?:roman|scene|proteger|exercices? pour)\b).{12,120}", _relu("genou")),
    (r"(?=.*\bpneus?\b)(?=.*\b(?:moto|§M)\b)(?=.*\b(?:combien de temps|quand|changer|duree|garder|durent?|age|user?|usure)\b)(?!.*\b(?:pression|prix|taille|dimensions?|gonfler|quels? pneus?)\b).{12,110}", _relu("pneus_moto")),
    (r"(?=.*\breste\w*\b)(?=.*\bconges?\b)(?=.*\b(?:combien|solde|nombre)\b).{12,100}", _relu("conges_reste")),
    (r"(?:(?:ouvre|montre|affiche|donne)(?:[ -]moi)? )(?:la page (?:de |des )?)?(?:mes |les )?objectifs(?: (?:de l'annee|\d{4}|pour \d{4}|personnels))?|ou en sont mes objectifs", lambda m: __import__("annee").direct(m)),
    (r"(?=.*\bcreatine\b)(?=.*\b(?:quand|moment|heure|dose|combien|comment|prendre|avant|apres)\b)(?!.*\b(?:acheter|prix|marque|analyse|taux|sang|rein\w*)\b).{10,110}", _relu("creatine")),
    (r"(?=.*\b(?:fiches?|flashcards?|memoriser)\b)(?=.*\bssiap ?[12]?\b)(?!.*(?:ssiap ?3|\b(?:quiz|qcm|word|video|ouvre|ouvrir|montre)\b)).{10,110}", lambda m: __import__("fiches").ssiap(m)),
    (r"(?=.*\b(?:suivi|tirelire|page|tableau de bord)\b)(?=.*\b(?:epargne\w*|economi\w+|objectif|mettre de cote)\b)(?=.*\d)(?!.*\b(?:excel|word|pdf|credit|emprunt)\b).{15,130}", lambda m: __import__("objectif").suivi(m)),
    (r"(?=.*\b(?:economiser|mettre de cote|epargner)\b)(?=.*(?:€|\beuros?\b|\bfrancs?\b|\bchf\b))(?=.*\b(?:semaines?|mois|ans?)\b)(?!.*(?:%|interet|livret|excel|suivi|taux|place)).{15,120}", lambda m: __import__("objectif").conseil(m)),
    (r"(?=.*\bpermis\b)(?=.*\bl\b)(?=.*\bb\b)(?=.*\bsuisse\b)(?=.*\btableau\b)(?!.*\b(?:conduire|excel|word|pdf)\b).{12,110}", _relu("permis_lb_tableau")),
    (r"(?=.*\b(?:permis|autorisation)\b)(?=.*\bl\b)(?=.*\bb\b)(?=.*\b(?:suisse|difference|sejour)\b)(?!.*\b(?:conduire|moto|a2|remorque)\b).{12,110}", _relu("permis_lb")),
    (r"(?=.*\b(?:renforcer|muscler|exercices?|travailler)\b)(?=.*\b(?:le|mon|du) (?:cou|nuque)\b|.*\bcervicales\b)(?!.*\b(?:mal|douleur|etirer|etirement|massage|hernie)\b).{12,110}", _relu("cou")),
    (r"(?=.*\bmain courante\b)(?=.*\b(?:comment|remplir|rediger|ecrire|tenir|exemple|modele)\b)(?!.*\b(?:police|commissariat|gendarmerie|deposer|porter|plainte|application|appli)\b).{12,110}", _relu("main_courante")),
    (r"(?=.*\b(?:releve|remplacant)\b)(?=.*\b(?:collegue|agent|personne)\b)(?=.*\b(?:pas|absent\w*|retard)\b)(?!.*\b(?:toujours|souvent|que dire|mail|message|ecris|redige)\b).{12,120}", _relu("releve")),
    (r"(?:(?:lance|mets|demarre|affiche|fais|prepare|ouvre|cree|donne)(?:-moi| moi)? )?(?:une? |le |mon )?(?:chrono(?:metre)?|minuteur|timer)\b(?=.*(?:rounds?|reprises?|series?|tours?|tabata| x |\d ?x ?\d)).{0,110}", _chrono),
    (r"(?:(?:lance|mets|demarre|affiche|fais|prepare)(?:-moi| moi)? )?(?:une? |le |mon )?tabata(?: de \d+ (?:tours?|rounds?|series?))?", _chrono),
    (r"(?:lance|mets|demarre)(?:-moi| moi)? \d+ (?:rounds?|reprises?) de .{4,80}", _chrono),
    (r"(?=.*\b(?:seance|cours|entrainement|programme)\b)(?=.*\blutte\b)(?=.*\b(?:enfants?|petits|eveil|[6-9] ans|10 ans)\b)(?!.*\b(?:semaines?|mois|prix|tarif|combien|assurance|chute|pleur\w*|calmer|peur|blesse\w*|refuse|timide|ados?|affiche|flyer|pdf|word|document)\b).{15,120}", _relu("seance_enfants")),
    (r"(?=.*\b(?:lausanne|vaud)\b)(?=.*\b(?:sion|valais)\b)(?=.*\bgeneve\b)(?=.*\b(?:compar\w*|tableau|mieux|choisir|entre|difference|vivre)\b)(?!.*\b(?:train|trajet|route|distance|km)\b).{15,140}", _relu("trois_villes_suisses")),
    (r"(?:(?:peux tu|tu peux) )?(?:me )?(?:cree|creer|fais|faire|prepare|fabrique|genere|dessine|imprime)(?:[ -]moi)? (?:une |l'|un |le )?(?:affiche|flyer|poster)(?: a4)? (?:pour |de |des |d'|sur )(?:mes |des |les |mon |un |le )?(?:cours|seances?|activite|coaching)\b(?=.*\b(?:lutte|boxe|mma|coach\w*|sport\w*)\b)(?!.*\b(?:tournoi|gala|combat du|modifie|change)\b).{0,150}", lambda m: __import__("affiche").dit(m)),
    (r"(?=.*\bgeneve\b)(?=.*\b(?:lausanne|vaud)\b)(?=.*\b(?:compar\w*|difference|mieux|choisir|plutot|ou|entre)\b)(?=.*\b(?:securite|surete|vie|vivre|travailler|installer|salaire|agent)\b)(?!.*\b(?:train|trajet|route|distance|km|heures?|\d{3,})\b).{15,120}", _relu("geneve_lausanne")),
    (r"(?=.*\bintercoms?\b)(?=.*\b(?:choisir|meilleur|conseil\w*|quel|lequel|recommand\w*|acheter)\b)(?!.*\b(?:[2-9]\d\d|installer|reparer|appairer|connecter|prix)\b).{12,110}", _relu("intercom")),
    (r"(?=.*\b(?:arme a feu|pistolet|fusil|revolver|coups? de feu|tireur|tirs?|fusillade)\b)(?=.*\b(?:que faire|quoi faire|comment|reagir|reagis|dois-je|je fais)\b)(?!.*\b(?:film|histoire|chapitre|roman|jeu|port d'arme|loi|scene)\b).{12,130}", _relu("arme_feu")),
    (r"(?=.*\b(?:couteau|arme blanche|arme|cutter|machette)\b)(?=.*\b(?:patient|urgences|hopital|menace\w*|agresseur|visiteur)\b)(?=.*\b(?:que faire|quoi faire|comment|reagir|reagis|dois-je|je fais)\b)(?!.*\b(?:film|histoire|chapitre|roman|jeu|port d'arme|loi)\b).{15,130}", _relu("arme")),
    (r"(?=.*\b(?:prouver|preuve|reclamer|recuperer|non payees?|impayees?|pas payees?)\b)(?=.*\bheures?\b)(?=.*\b(?:nuits?|supp\w*|travail|payees?|impayees?)\b)(?!.*\b(?:suisse|mail|lettre|courrier|ecris|redige)\b).{15,130}", _relu("heures")),
    (r"(?=.*\b(?:papiers?|demarches?|documents?|formalites?|que faire|etapes?)\b)(?=.*\blausanne\b)(?=.*\b(?:install\w*|emmenag\w*|arriv\w*|habiter|vivre|demenag\w*)\b)(?!.*\b(?:etudiant|geneve|enfants?)\b).{15,130}", _relu("lausanne")),
    (r"(?=.*\bproteines?\b)(?=.*\b(?:combien|quantite|besoin)\b)(?=.*\b80 ?(?:kg|kilos?)\b)(?!.*\b(?:poulet|oeufs?|whey|shaker)\b).{12,110}", _relu("proteines")),
    (r"(?=.*\b(?:perdre|perte|descendre|cutting|secher|faire le poids)\b)(?=.*\b(?:poids|kilos?|kg|categorie|cutting)\b)(?=.*\b(?:competition|combat|pesee|tournoi|championnat)\b)(?!.*\b(?:boxe|enfant|fille|fils|elev\w*)\b).{12,130}", _relu("poids")),
    (r"(?=.*\b(?:vendre|vente|vends)\b)(?=.*\bsans (?:le |un )?(?:controle technique|ct)\b).{12,130}", _relu("vente_sans_ct")),
    (r"(?=.*\b(?:vendre|vente|vends)\b)(?=.*\b(?:papiers?|documents?|demarches?|formalites?|faut-il)\b)(?=.*\b(?:voiture|§A|auto)\b)(?!.*\b(?:moto|suisse|garage|casse|epave|prix|combien|annonce|acheteur)\b).{12,130}", _relu("vente_auto")),
    (r"(?=.*\btva\b)(?=.*\b(?:auto-?entrepreneur|micro-?entrep\w+|auto entrepreneur|micro entrep\w+|micro)\b)(?=.*\b(?:seuils?|plafonds?|a partir|quand|facturer|combien|dois-je|depass\w*)\b)(?!.*\b(?:recuper\w*|suisse|intracommunautaire|etranger)\b).{12,130}", _relu("tva")),
    (r"(?=.*\b(?:loyer|prix|coute|combien|louer)\b)(?=.*\bstudio\b)(?=.*\blausanne\b)(?!.*\b(?:acheter|achat|trouve\w*|cherche|hotel|nuit|enregistrement|photo)\b).{12,110}", _relu("studio_lausanne")),
    (r"combien (?:d'habitants?|y a-t-il d'habitants?|il y a d'habitants?|de personnes habitent)(?: y a-t-il| il y a| compte)? (?:a |au |aux )?([a-z][a-z' -]{1,35})|(?:quelle est |donne(?:-moi| moi)? )?(?:la )?(?:population|nombre d'habitants) (?:de |d'|du |a )(?:la ville de )?([a-z][a-z' -]{1,35})", _habitants),
    (r"(?=.*\b(?:calculer|estimer|mesurer|connaitre|formule)\b)(?=.*\b(?:masse grasse|masse graisseuse|taux de graisse)\b)(?!.*\d).{12,90}", _relu("graisse")),
    (r"(?=.*\b(?:magasins?|commerces?|supermarches?|centres? commercia\w+)\b)(?=.*\bouverts?\b)(?=.*\bdimanche\b)(?!.*(?:suisse|geneve|lausanne|loi|code du travail)).{15,110}", _dimanche),
    (r"(?=.*\b(?:vidange|huile)\b)(?=.*\b(?:§A)\b)(?=.*\b(?:quand|quelle|combien|frequence|intervalle|tous les)\b)(?!.*(?:prix|coute|boite)).{12,120}", _relu("vidange")),
    (r"(?=.*\btiktok\b)(?=.*\bcompte\b)(?=.*\b(?:pro|professionnel|entreprise|business)\b)(?=.*\b(?:comment|creer|passer|ouvrir|faire)\b).{15,110}", _relu("tiktok")),
    (r"(?:mais )?(?:qu'est-ce que tu (?:sais|peux) faire|que (?:sais|peux)-tu faire|tu (?:sais|peux) faire quoi|quelles sont tes (?:capacites|fonctions)|a quoi tu sers|aide)(?: pour moi)?", _relu("capacites")),
    (r"(?=.*\bmal (?:au|de) dos\b)(?=.*\b(?:que faire|quoi faire|comment|soulager|conseils?|j'ai)\b)(?!.*(?:exercices?|seance|video|roman|poitrine|jambe|fievre)).{10,120}", _relu("dos")),
    (r"(?=.*\b(?:autorisations?|carte|conditions?|permis|papiers?|diplomes?|faut-il)\b)(?=.*\b(?:securite|surete)\b)(?=.*\b(?:geneve|lausanne|vaud|valais|sion|fribourg|neuchatel|jura|suisse(?: romande)?)\b)(?=.*\b(?:travailler|agent|exercer|bosser|metier)\b)(?!.*(?:sociale|salaire|lettre|mail|offres?)).{20,140}", _relu("securite_ge")),
    (r"(?:(?:est-ce qu'|est-ce que )?(?:il y a|y a-t-il|y a t il|y a)|quels? (?:sont les |est le )?|c'est quoi les |les |donne(?:-moi| moi)? les )? ?(?:un |des |du |les )?(?:matche?s?|foot)(?: de foot(?:ball)?)?(?: (?:a la tele|importants?))? ?(?P<j>ce soir|aujourd'hui|demain soir|demain|du jour)", _matchs_jour),
    (r"(?=.*\b(?:control\w+|oubli\w+|police|gendarme\w*)\b)(?=.*\b(?:sans (?:mon |le )?permis|oublie (?:mon |le )?permis|permis (?:oublie|sur moi|chez moi))\b)(?!.*(?:suspendu|annule|retire|jamais eu|pas le permis|travail|sejour)).{15,130}", _relu("permis_oubli")),
    (r"(?:(?:quels?|quelles?) (?:sont (?:les |mes )?)?(?:(?:plus )?gros|lourds) (?:fichiers?|dossiers?)|(?:qu'est-ce qui|ce qui|quoi)) (?:me )?(?:prend|prennent|occupent?|mange(?:nt)?) (?:de la |le plus de |toute la |tant de )place(?: (?:sur|dans) (?:le |mon )?(?:pc|disque|ordinateur))?|(?:quels sont )?(?:les |mes )plus gros (?:fichiers|dossiers)(?: du pc| sur le pc)?", _gros),
    (r"(?=.*\bdeclarer\b)(?=.*\b(?:revenus?|recettes|chiffre d'affaires|argent|gains)\b)(?=.*\bcoach\w*)(?!.*(?:suisse|geneve|lausanne)).{15,120}", _relu("revenus")),
    (r"(?=.*\bnegoci\w+)(?=.*\bsalaire\b)(?=.*\b(?:suisse|geneve|lausanne|vaud|valais)\b)(?!.*\b\d{4,}\b)(?!.*(?:mail|lettre|message)).{15,130}", _relu("negocier")),
    (r"(?=.*\b(?:manteau|parapluie|m'habiller|gants|veste)\b)(?!.*\b(?:secher|laver|entretenir|acheter|choisir|taille|mouille\w*|trempe\w*|moto|boxe|reparer|nettoyer)\b)(?=.*\b(?:dois-je|faut-il|est-ce que|besoin|comment|je prends|quoi)\b).{8,110}", _manteau),
    (r"(?:(?:trouve|cherche|montre)(?:-moi| moi)?|je cherche|y a-t-il|il y a) (?:un |une |des |les )?(?:appartements?|apparts?|logements?|studios?)(?: (?:de )?\d(?:[.,]5)? pieces?)?(?: a louer| en location| libres?)? (?:a|sur|vers) (?P<v>[a-z' -]{3,20}?)(?:,? (?:a |pour |de )?(?:moins de|maximum|max|jusqu'a|sous)? ?\d[\d ']{2,6} ?(?:francs?|chf|fr)(?: (?:max(?:imum)?|par mois))?)?", _appart),
    (r"(?:supprime|annule|enleve|efface|retire)(?:-moi| moi)? (?:la |ma )derniere depense", _depense_sup),
    (r"(?:cree|ajoute|commence|suis|note)(?:-moi| moi)? (?:une |la |l')?(?:nouvelle )?habitude ?(?:: ?|de |d')?(?P<x>[a-z][a-z' -]{2,40}?)(?: (?:tous les|chaque) (?:jours?|soirs?|matins?))?", _habitude),
    (r"(?:(?:raconte(?:-moi| moi)?|dis(?:-moi| moi)?|resume(?:-moi| moi)?) )?(?:quels? (?:documents?|fichiers?)|qu'est-ce que|quoi|ce que)(?: est-ce que)? (?:as-tu|tu as) (?:crees?|faits?|fait comme fichiers?)(?: pour moi)?(?: aujourd'hui)", _crees),
    (rf"combien de jours (?:y a-t-il |il y a |se sont ecoules |sont passes )?(?:entre|depuis) (?:le )?(?P<j1>\d{{1,2}})(?:er)? (?P<m1>[a-z]{{3,9}})(?: (?P<a1>20\d\d))?(?: et (?:aujourd'hui|maintenant|(?:le )?(?P<j2>\d{{1,2}})(?:er)? (?P<m2>[a-z]{{3,9}})(?: (?P<a2>20\d\d))?))?", _jours_entre),
    (r"(?:(?:quels? sont|c'est quoi|donne(?:-moi| moi)?|comment (?:reconnaitre|savoir)|reconnaitre|que faire)(?: en cas (?:de |d')| devant )? ?(?:les |des |un |une )?)?(?:(?:signes?|symptomes?)(?: d'alerte)? ?(?:de l'|d'un |d'une |de la |d'|du )?)?(?:avc|accident vasculaire cerebral|infarctus(?: du myocarde)?|crise cardiaque)", _signes),
    (r"(?=.*\b\d{1,3} ans\b)(?=.*\b(?:quelle annee|annee de naissance)\b)(?=.*\b(?:suis-je ne|je suis ne|naissance|est-ce que je suis ne)\b).{15,160}", _naissance),
    (r"(?:combien (?:de jours )?(?:de |d')?|(?:quel est|c'est quoi) (?:le nombre de |mon droit (?:a|aux) (?:des )?)?(?:jours de )?)conges? (?:payes?|annuels?)(?: (?:ai-je|a-t-on|par an|en france|dans le prive|a l'hopital|dans la fonction publique|ai-je droit))*", _conges),
    (r"(?=.*\bcombien\b)(?=.*\b(?:jours?|semaines?)\b)(?=.*\b(?:conges?|vacances)\b)(?=.*\b(?:droit|ai-je|j'ai|par an)\b)(?!.*\b(?:reste\w*|suisse|naissance|paternite|maternite|maladie|scolaires?|avant|poses?|pris)\b).{15,110}", _conges),
    (r"(?=.*\b(?:tele|television|tnt|tf1|tfx|tmc|m6|w9|arte|gulli|canal\+?|france ?[2345]|6ter|cstar|l'equipe)(?!\w))(?:(?:quel est |c'est quoi |donne(?:-moi| moi)? )?(?:le )?programmes?(?: de la| du)? |(?:qu'est-ce qu'il y a|qu'est-ce qui passe|il y a quoi|qu'y a-t-il|que regarder|quoi regarder|quel film(?: y a-t-il| passe)?)(?: de bien)? ).{2,50}", _tele),
    (r"(?:(?:quand|c'est quand)(?: est-ce qu'on| est| a lieu| change-t-on| on change)? ?(?:le |d'|l')?(?:prochain )?(?:changement d'heure|change d'heure|changer d'heure|passe a l'heure d'(?:ete|hiver)|heure)|(?:prochain )?changement d'heure)(?: en (?:20\d\d|france))?", _heure_change),
    (r"(?:(?:est-ce qu'il )?y a(?:-t-il| t il)? (?:des |du |beaucoup de )?|(?:quel est |comment est )(?:l'etat du |le )|etat du |info )(?:bouchons?|embouteillages?|trafic|circulation|monde sur la route)(?: (?:routier|en ce moment|maintenant))?(?: (?:a|vers|sur) (?P<v>[a-z][a-z' -]{2,25}?))?(?: en ce moment| maintenant| ce soir)?", _bouchons),
    (r"(?:(?:quelles? sont|montre(?:-moi| moi)?|donne(?:-moi| moi)?) )?mes depenses(?: du mois| de ce mois| ce mois-ci| ce mois| mensuelles)?|combien (?:est-ce que )?(?:j'ai|ai-je) depense(?: ce mois-ci| ce mois| en tout)?", _depenses),
    (r"(?:(?:trouve|cherche|montre|lis|donne)(?:-moi| moi)?|quel est) (?:le |mon )?(?:dernier (?:e-?mail|mail|courriel) (?:de |du |d')(?:la |l')?(?P<x>[a-z0-9][a-z0-9 .@-]{2,40})|(?:e-?mail|mail|courriel) (?:de |du |d')(?:la |l')?(?P<x2>[a-z0-9][a-z0-9 .@-]{2,40}?) le plus recent)", lambda m: _mail_de(m) if m.group("x") else _google(lambda g: g.last_from_say(m.group("x2").strip()))),
    (r"(?:(?:quelle est|quel est|combien)(?: il reste de| reste-t-il de| de)? )?(?:la |le niveau de )?batterie (?:de |du |sur |de la |sur le )(?:mon |le )?(?:telephone|portable|§T)|(?:mon |le )?telephone est charge a combien", _batterie_tel),
    (r"(?:(?:donne|genere|cree|propose|fais)(?:-moi| moi)?|il me faut|je veux) (?:un |une )?(?:nouveau |nouvelle )?(?:mot|phrase) de passe(?: (?:solide|fort|forte|securise|securisee|complexe|aleatoire))?", _mdp),
    (r"(?:(?:quels? sont|montre(?:-moi| moi)?|donne(?:-moi| moi)?|affiche) )?(?:mes rendez-vous|mon agenda|mon planning) (?:de |pour )?la semaine prochaine|(?:qu'est-ce que j'ai|j'ai quoi|qu'ai-je)(?: de prevu)? la semaine prochaine", _agenda_prochaine),
    (r"ou en (?:est|sont|suis-je (?:de|avec|dans)) (?P<p>(?:mon |ma |mes |le |la |l'|les )?.{3,50})", _ou_en_est),
    (r"(?=.*\b(?:micro|auto)-?(?: ?entreprise|entrepreneur)\b)(?=.*\b(?:charges|cotisations?|urssaf)\b)(?=.*\d ?(?:€|euros?))[^?]{15,140}", _micro),
    (r"(?:(?:quels? (?:est|sont)|montre(?:-moi| moi)?|trouve(?:-moi| moi)?) )?(?:les? )?plus (?:gros|grands?|lourds?|volumineux) fichiers?(?: (?:sur|de|du) (?:mon |le )?(?:pc|ordinateur|ordi|disque))?|quels? fichiers? prend(?:nent)? le plus de place", _gros_fichiers),
    (r"(?:combien de temps|quelle duree|combien d'heures)(?: (?:pour|faut-il pour|il faut pour))?(?: aller| rejoindre)?(?: de (?P<a2>[a-z][a-z' -]{1,25}?))? (?:a|jusqu'a) (?P<b>[a-z][a-z' -]{1,25}?) en train(?: (?:depuis|de) (?P<a>[a-z][a-z' -]{1,25}))?", _duree_train),
    (r"(?=.*\bnet\b)(?=.*\bbrut\b)(?=.*(?:chf|francs?))(?!.*(?:france|euros?))[^?]{12,120}", _salaire),
    (r"(?:(?:quels? sont|ou en sont|liste(?:-moi| moi)?|montre(?:-moi| moi)?|donne(?:-moi| moi)?|rappelle(?:-moi| moi)?) )?(?:tous )?mes projets(?: en cours| actuels)?", _projets),
    (r"(?:.{0,60} )?(?:avale|bu|ingere|mange) (?:.{0,30} )?(?:javel|deboucheur|detergent|lessive|produit (?:menager|toxique|chimique)|(?:des |trop de |mes |ses |les )medicaments|pile bouton|une pile|antigel|essence|white[- ]spirit|champignon toxique)(?: .{0,60})?", _avale),
    (rf"(?:est-ce qu'il |il |va-t-il |est-ce que ca |ca )?(?:va |risque de )?(?:pleuvoir|pleuvra(?:-t-il)?)(?: a (?P<v>(?!ce |cet)[a-z][a-z' -]{{2,30}}?))?(?: (?P<q>{QUAND}))?(?: a (?P<v2>[a-z][a-z' -]{{2,30}}?))?", _pluie),
    (r"(?:quel jour (?:de la semaine )?)(?:tombe|sera|est|etait|on sera|c'etait|ce sera) (?:le )?(?P<j>\d{1,2})(?:er)? (?P<mo>[a-z]{3,9})(?: (?P<an>(?:19|20)\d\d))?", _quel_jour),
    (r"(?:(?:convertis|combien (?:font|fait)|ca fait combien|c'est combien) )?(?P<n>\d[\d ]*(?:[.,]\d+)?) ?(?P<de>[a-z]{2,11}) (?:en|vers) (?P<vers>[a-z]{1,11}(?:/h)?)", _unites),
    (r"(?:(?:quel(?:s)? (?:est|sont)|c'est quoi|donne(?:-moi| moi)?) )?(?:le |les |un )?numeros? (?:de telephone )?(?:d'urgence|de secours|(?:du |de la |des |de l'|pour (?:le |la |les )?|d')?(?:centre )?(?:anti-?poison|samu(?: social)?|pompiers?|police|gendarmerie|ambulances?|violences? conjugales?|enfance en danger|prevention du suicide))s?(?: .{2,30})?", _secours),
    (r"(?:il reste )?combien de jours (?:reste-t-il |il reste |y a-t-il |encore )?(?:avant|jusqu'a|jusqu'au)(?: le| la| l')? ?(?P<d>[a-z0-9' -]{2,30})|dans combien de jours (?:est |on est |c'est |sommes-nous )?(?:le |la |l')?(?P<d2>[a-z0-9' -]{2,30})", _rebours),
    (r"(?:(?:resume|lis|montre|donne)(?:-moi| moi)?|(?:quel|c'est quoi|qu'y a-t-il dans)(?: est)?) (?:mon|le) dernier (?:e-?mail|mail|courriel)(?: recu)?", _last_mail),
    (r"(?:combien (?:coute|vaut)|(?:(?:quel est|trouve(?:-moi| moi)?|donne(?:-moi| moi)?|cherche(?:-moi| moi)?) )?le (?:meilleur )?prix (?:de |du |d'))(?: ?(?:un |une |le |la |l'))?"
     r"(?P<x>(?=[a-z' -]*\d)(?!.*(?:chf|franc|dollar|litre|heure|euros))[a-z0-9][a-z0-9' +-]{4,45})", _prix),   # un modèle précis a un chiffre
    (r"(?:(?:qui a gagne|(?:quel|c'est quoi)(?: est| a ete| etait)?(?: le (?:score|resultat)(?: du| de))?|donne(?:-moi| moi)?(?: le (?:score|resultat) du)?|quand (?:est|joue|a lieu)|(?:score|resultat) du) )?(?:le |du )?(?P<d>dernier|prochain) match (?:de |du |de l'|des |d')(?:la |les )?(?P<e>[a-z][a-z' -]{1,30})", _match),
    (r"(?:a )?quelle heure (?:est-ce que )?(?:se (?:leve|couche) le soleil|le soleil se (?:leve|couche))(?: (?P<j>(?!a )[a-z' -]{3,20}?))?(?: a (?P<v>[a-z][a-z' -]{1,30}))?", _soleil),
    (r"(?:qu'est-ce que j'ai|qu'ai-je|j'ai quoi|qu'est-ce qu'il y a)(?: de prevu)? a faire(?: (?P<j>[a-z' -]{3,20}))?", _journee),
    (r"(?:est-ce que )?(?:tu as|t'as|as-tu)(?: bien)? fait (?:une|la|ta|ma) sauvegarde.{0,25}|(?:(?:de )?quand (?:date|est|remonte)|quelle est)? ?(?:la |ta |ma )?derniere sauvegarde", _sauvegarde),
    (r"(?:(?:quels?|montre(?:-moi| moi)?|liste|c'est quoi)(?: sont)? )?(?:mes |les )?derniers (?:telechargements|fichiers telecharges)|quels? fichiers? (?:est-ce que )?(?:j'ai|ai-je) telecharges?(?: recemment| aujourd'hui| dernierement)?|qu'est-ce que j'ai telecharge(?: recemment)?", _telecharge),
    (r"(?:(?:quelles? (?:sont|est)|y a-t-il|il y a|trouve(?:-moi| moi)?|cherche(?:-moi| moi)?|montre(?:-moi| moi)?|donne(?:-moi| moi)?) )?(?:les |des |une |la )?(?:nouvelles |dernieres )?offres? (?:d'emploi )?(?:(?:de |d'|comme |pour )?(?P<k>[a-z' -]{3,50}?) )?(?:a|en|au|dans le|sur) (?P<v>[a-z' -]{4,30})", _offres),
    (r"combien de temps (?:est-ce que )?(?:ai-je passe|j'ai passe|je passe|j'ai ete) (?:sur|devant) (?:le |mon |l')(?:pc|ordinateur|ordi|ecran)(?: aujourd'hui| cette semaine)?", _temps_pc),
    (r"oublie (?:absolument |completement )?tout (?:ce que tu sais )?(?:sur|de|a propos de) (?P<x>.{3,60})|oublie (?P<y>.{3,60}?) (?:partout|completement|definitivement)", _oublie_tout),
    (r"oublie (?:que |ce que je t'ai dit sur |la note )(?P<x>.{4,160})", _oublie),
    (r"ou en (?:est|suis-je (?:dans|de)) (?:mon |le |ma )?(?:livre|roman|manuscrit|bouquin) (?P<t>.{3,60})", _livre),
    (r"(?:resume|raconte|que se passe-t-il dans|de quoi parle)(?:-moi| moi)?(?: en (?P<n>\d{1,2}|deux|trois|quatre|cinq|six) (?P<u>points?|phrases?|lignes?))? (?:le |l')?(?P<c>chapitre \d{1,3}|prologue|epilogue)(?: en (?P<n2>\d{1,2}|deux|trois|quatre|cinq|six) (?P<u2>points?|phrases?|lignes?))? (?:de |du )(?:mon |ma )?(?:livre|roman|manuscrit|bouquin)(?: (?P<t>.{3,60}))?", _mon_chapitre),
    (r"(?:resume|raconte)(?:-moi| moi)? (?:le |l')?(?P<c>chapitre \d{1,3}|prologue|epilogue) (?:de |du |d')(?:mon |ma )?(?:livre |roman |manuscrit )?(?P<t>.{3,60})", _chapitre),
    (r"(?:quels? (?:est le |sont les )?|(?:un |des |les )|trouve(?:-moi| moi)? (?:un |des )?)?(?P<x>restaurants?|bars?|supermarches?|boulangeries?|garages?|magasins?|cafes?|snacks?|kebabs?) (?:qui (?:est|sont) |(?:est|sont) )?(?:encore )?ouverte?s?"
     r"(?: maintenant| ce soir| cette nuit| aujourd'hui| demain| dimanche| en ce moment| tard)?(?: (?:a|vers|pres de) (?P<v>[a-z][a-z' -]{2,30}?))?(?: maintenant| ce soir| cette nuit| aujourd'hui| demain| dimanche| en ce moment)?", _ouvert),
    (r"(?:.{0,40} )?pharmacies? de garde(?: .{0,40})?", _garde),
    (r"(?:(?:(?:quels?|a quelle heure)(?: sont| est)?|donne(?:-moi| moi)?|cherche(?:-moi| moi)?|trouve(?:-moi| moi)?) )?(?:les |le |des |un |mes )?(?:horaires?(?: (?:de|des|du))? |prochains? )?trains?"
     r" (?:de |depuis |entre )?(?P<a>[a-z][a-z'-]+(?: [a-z][a-z'-]+)*?)(?: (?:a|vers|pour|et|jusqu'a) | - | )(?P<b>[a-z][a-z'-]+(?:(?<!demain)(?<!matin) (?!demain|ce |cet |aujourd|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|apres|vers|a )[a-z][a-z'-]+)*)"
     r"(?: (?P<q>(?:aujourd'hui|ce|cet|demain|apres-demain|apres demain|lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|vers|a partir|apres).{0,30}))?", _train),
    (r"(?:cherche|trouve|retrouve|recherche)(?:-moi| moi)? (?:dans mes (?:fichiers|dossiers|documents)|sur (?:le|mon) (?:pc|ordinateur|ordi)) (?P<f>.{2,60}?)"
     r"|(?:cherche|trouve|retrouve|recherche)(?:-moi| moi)? (?P<f2>.{2,60}?) (?:dans mes (?:fichiers|dossiers|documents)|sur (?:le|mon) (?:pc|ordinateur|ordi))", _files),
    (r"(?:supprime|efface|enleve|retire) (?:la|ma) tache (?P<t>.{3,120}?)", _task_del),
    (rf"combien (?:de mails non lus (?:ai-je|ai je|j'ai|est-ce que j'ai)|(?:ai-je|ai je|j'ai|est-ce que j'ai) de mails non lus)(?: recus?)?(?P<d1> {RECENT})?|(?:j'ai |ai-je |est-ce que j'ai )?(?:des )?(?:nouveaux mails|mails non lus)(?P<d2> {RECENT})?", _mails),
    (rf"(?:(?:quel est|affiche|montre(?:-moi| moi)?|lis(?:-moi| moi)?|donne(?:-moi| moi)?) )?mon agenda(?: (?:d'|de |pour )?(?P<q1>{JOUR}))?|(?:qu'est-ce que j'ai|qu'ai-je|j'ai quoi)(?: de prevu)? (?P<q2>{JOUR})", _agenda),
    (r"(?:(?:combien|ca) (?:font|fait|vaut)|calcule|c'est combien) (?P<e>[\d(][^a-wyz]*(?:(?:fois|plus|moins|multiplie par|divise par|de|sur)[^a-wyz]+)*)", _calc),
    (rf"(?:quel temps (?:fait-il|fait il|il fait|fera-t-il|fera t-il|fera t il|il fera|va-t-il faire|il va faire)|(?:quelle (?:est|sera) |donne(?:-moi| moi)? )?la meteo|meteo)(?: (?:pour |de )?(?P<q>{QUAND}))?(?: (?:a|vers|pour) (?P<h>minuit|midi|(?P<n>\d{{1,2}}) ?(?:h|heures?)(?: ?00)?))(?: (?P<q2>{QUAND}))?(?: a (?P<v>(?!minuit|midi|ce |la |le |les )[a-z][a-z' -]{{2,30}}?))?", _meteo_heure),
    (r"(?:quel temps (?:fait-il|fait il|il fait)|(?:quelle est )?la meteo|meteo)(?: aujourd'hui| du jour)?", _weather),
    (rf"(?:quel temps (?:fait-il|fait il|il fait|fera-t-il|fera t-il|fera t il|il fera)|(?:quelle est )?la meteo|meteo)"
     rf" a (?P<v>(?!ce |cet|la |le |les |l')[a-z][a-z' -]{{2,30}}?) (?P<q>{QUAND})", _weather),
    (rf"(?:quel temps (?:fait-il|fait il|il fait|fera-t-il|fera t-il|fera t il|il fera|va-t-il faire|il va faire)|(?:quelle est |donne(?:-moi| moi)? )?la meteo|meteo)"
     rf"(?: (?:de |du |pour )?(?P<q>{QUAND}))?(?: a (?P<v>(?!{DAYS}\b|ce |cet|la |le |les |l')[a-z][a-z' -]{{2,30}}?))?", _weather),
]]
SIMPLE = RULES[:11]   # réglages sans ambiguïté, seuls permis dans un ordre double
# même rappel dans l'autre ordre : « rappelle-moi d'appeler le garage demain à 9h »
RULES.append((re.compile("^" + PRE + r"rappelle[- ]?moi (?:de |d'|que )(?P<t2>.{3,120}?) (?:" + WHEN + ")" + POST + "$"), _remind))


def _regle(p):
    m0 = _norm(p)
    return any(rx.match(m0) for rx, _ in RULES)


def answer(message):
    if (r := __import__("pdftools").proteger_demande(message)):
        return r
    if (r := __import__("signature").demande(message)):
        return r
    if (r := __import__("montage").demande(message)):
        return r
    if (r := __import__("offre_louche").demande(message)):
        return r
    if (r := __import__("calendrier").demande(message)):
        return r
    if (r := __import__("collage").demande(message)):
        return r
    if (r := __import__("compare").demande(message)):
        return r
    if (r := __import__("prompteur").dictee(message)):
        return r
    if (r := __import__("releve").dictee(message)):
        return r
    if len(message) > 220:
        return None
    # « mets un rappel demain à 9 h pour X, puis dis-moi mes rappels » : le second ordre partait dans le texte du rappel
    suite = re.split(r",? (?:et )?(?:puis|ensuite) |,? et (?=(?:dis|montre|donne|lis|affiche)(?:-| )moi )", message)
    if len(suite) > 1:
        suite = [re.sub(r"^dis[- ]moi (?=mes |les |le |la |quel)", "", x.strip(" ,.")) for x in suite]
        if not all(_regle(x) for x in suite):
            return None if re.search(r"rappel", message, re.I) else _seul(message)
        rs = [_seul(x) for x in suite]
        return "\n".join(r or f"Je n'ai pas su faire la suite : {x}." for r, x in zip(rs, suite)) if any(rs) else None
    return _seul(message)


def _seul(message):
    SOURCE.t = re.sub(r"^\s*\[[^\]]*\]\s*", "", message)
    m0 = _norm(message)
    parts = re.split(r" (?:et|puis|et puis|ensuite) ", re.sub("^" + PRE, "", m0))
    if len(parts) in (2, 3):   # « baisse la luminosité à 30 et verrouille le PC » : seulement si CHAQUE ordre est un réglage reconnu
        todo = [next(((f, m) for rx, f in SIMPLE for m in [rx.match(p)] if m), None) for p in parts]
        if all(todo):
            return " ".join(str(f(m)) for f, m in todo)
    for rx, f in RULES:
        m = rx.match(m0)
        if m:
            _RAW[0] = message
            r = f(m)
            if r:
                return r
    return None
