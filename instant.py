"""Commandes instantanées sans IA (hors ligne, 0 quota) : son, écran, musique, rappels, calcul, météo du jour.

Règle : la phrase ENTIÈRE doit correspondre. Au moindre mot en trop, None → l'IA s'en charge.
"""
import ast, operator, re
import toolbox

PRE = r"(?:(?:hey |eh |ok )?jarvis[ ,]*)?(?:s'il te plait |stp |tu peux |peux-tu |peux tu |est-ce que tu peux )?"
POST = r"(?: s'il te plait| stp| jarvis| merci)?"


def _norm(s):
    s = re.sub(r"^\s*\[[^\]]*\]\s*", "", s)
    s = toolbox.plain(s).replace(" pour cent", "%")
    s = re.sub(r"[,!?;]+(?=\s|$)|\.+$", " ", s)
    return re.sub(r"\s+", " ", s).strip()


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


WHEN = (r"(?:dans (?P<n>\d{1,3}) ?(?P<u>minutes?|min|mn|heures?|h)(?: ?(?P<x>\d{1,2}|et demie)(?: ?(?:minutes?|min))?)?"
        r"|(?P<dem>demain )?a (?P<hh>\d{1,2}) ?(?:h|:|heures?) ?(?P<mm>\d{2})?(?P<dem2> demain)?)")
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
        dt = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
        if g["dem"] or g["dem2"] or dt <= now:
            dt += datetime.timedelta(days=1)
    return proactive.remind(_orig(m, text), dt.isoformat(timespec="minutes"))


_RAW = [""]


def _orig(m, text):
    """Texte du rappel avec ses accents d'origine."""
    raw = re.sub(r"\s+", " ", re.sub(r"[,!?;]+(?=\s|$)|\.+$", " ", _RAW[0]))
    i = toolbox.plain(raw).find(text)
    return raw[i:i + len(text)] if i >= 0 and len(toolbox.plain(raw)) == len(raw) else text


def _weather(m):
    import proactive
    return proactive.weather() or None


def _reminders(m):
    import proactive
    return proactive.reminders_list()


SON = r"(?:le |du )?(?:son|volume)"
RULES = [(re.compile("^" + PRE + r"(?:" + rx + ")" + POST + "$"), f) for rx, f in [
    (rf"(?:(?:mets|met|regle|baisse|monte|passe) )?{SON}(?: du pc)? (?:a |sur )?(?P<n>\d{{1,3}}) ?%?", _pc("volume", "n")),
    (rf"(?:monte|augmente)(?: un peu)? {SON}(?: un peu)?|plus fort", _media("volume+", "Volume augmenté.")),
    (rf"(?:baisse|diminue)(?: un peu)? {SON}(?: un peu)?|moins fort", _media("volume-", "Volume baissé.")),
    (rf"coupe {SON}|mets en muet|muet", _pc("muet")),
    (rf"(?:remets|remet|retablis|reactive) {SON}", _pc("son")),
    (r"(?:mets |met |regle )?(?:la )?luminosite (?:a |sur )?(?P<n>\d{1,3}) ?%?", _pc("luminosite", "n")),
    (r"verrouille (?:le pc|l'ordinateur|l'ordi|la session)", _pc("verrouiller")),
    (r"eteins l'ecran", _pc("ecran_off")),
    (r"annule l'(?:arret|extinction)(?: du pc)?", _pc("annuler")),
    (r"(?:musique|chanson|morceau|titre) suivante?|(?:passe|mets) (?:a )?la (?:musique|chanson) suivante", _media("suivant", "Morceau suivant.")),
    (r"(?:musique|chanson|morceau|titre) precedente?", _media("precedent", "Morceau précédent.")),
    (r"mets (?:la )?(?:musique|spotify) (?:en|sur) pause|(?:remets|relance) la musique", _media("pause", "C'est fait, monsieur.")),
    (rf"rappelle[- ]?moi (?:{WHEN}) (?:de |d'|que )?(?P<t1>.{{3,120}}?)", _remind),
    (r"(?:mes|les) rappels|(?:quels sont|liste) (?:mes|les) rappels", _reminders),
    (r"(?:(?:combien|ca) (?:font|fait|vaut)|calcule|c'est combien) (?P<e>[\d(][^a-wyz]*(?:(?:fois|plus|moins|multiplie par|divise par|de|sur)[^a-wyz]+)*)", _calc),
    (r"(?:quel temps (?:fait-il|fait il|il fait)|(?:quelle est )?la meteo|meteo)(?: aujourd'hui| du jour)?", _weather),
]]
# même rappel dans l'autre ordre : « rappelle-moi d'appeler le garage demain à 9h »
RULES.append((re.compile("^" + PRE + r"rappelle[- ]?moi (?:de |d'|que )(?P<t2>.{3,120}?) (?:" + WHEN + ")" + POST + "$"), _remind))


def answer(message):
    if len(message) > 220:
        return None
    m0 = _norm(message)
    for rx, f in RULES:
        m = rx.match(m0)
        if m:
            _RAW[0] = message
            r = f(m)
            if r:
                return r
    return None
