"""Plan de sommeil autour des nuits de travail : quand dormir, sieste, dernier café. Calculé, sans IA (31/12). Repères généraux, pas un avis médical."""
import datetime, html, re

J, D = "lundi mardi mercredi jeudi vendredi samedi dimanche".split(), datetime.timedelta
CHIF = {"une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6}


def _h(t):
    return f"{t.hour} h" + (f" {t.minute:02d}" if t.minute else "")


def plan(jour, debut, fin, nuits):
    """→ [(genre, début, fin)] ; genres : sommeil, sieste, travail, cafe (instant)"""
    B = []
    for i in range(nuits):
        a = datetime.datetime.combine(jour + D(days=i), debut)
        b = datetime.datetime.combine(jour + D(days=i + (fin <= debut)), fin)
        # avant la première nuit : longue sieste finie 2 h 30 avant ; entre deux nuits : vingt-cinq minutes suffisent
        s = a - D(hours=2, minutes=30)
        B += [("sieste", s - (D(minutes=90) if i == 0 else D(minutes=25)), s), ("travail", a, b), ("cafe", b - D(hours=6), b - D(hours=6))]
        couche = b + D(minutes=75)
        B.append(("sommeil", couche, couche + (D(hours=7) if i < nuits - 1 else D(hours=4))))
    der = datetime.datetime.combine(B[-1][2].date(), datetime.time(22, 30))
    return B + [("sommeil", der, der + D(hours=9))]


def page(B, titre):
    import studio
    q, z = {}, lambda t: t.hour * 60 + t.minute
    for g, a, b in B:
        j = a.date()
        while j <= b.date():
            d = z(a) if j == a.date() else 0
            f = z(b) if j == b.date() else 1440
            if f > d or g == "cafe":
                q.setdefault(j, []).append((g, d, f, a, b))
            j += D(days=1)
    NOM = {"sommeil": "Sommeil", "sieste": "Sieste", "travail": "Travail", "cafe": "Dernier café"}
    R = "".join(f'<section><h2>{J[j.weekday()].capitalize()} {j.day}</h2><div class="r">' + "".join(
        f'<i class="{g}" style="left:{d / 14.4:.2f}%;' + (f'width:{(f - d) / 14.4:.2f}%"' if g != "cafe" else '"') + f' title="{html.escape(NOM[g])}"></i>' for g, d, f, _, _ in L) + "</div><ul>"
        + "".join(f"<li class=\"{g}\"><b>{_h(a)}{'' if g == 'cafe' else ' à ' + _h(b)}</b>{NOM[g]}</li>" for g, _, _, a, b in L if a.date() == j) + "</ul></section>" for j, L in sorted(q.items()))
    H = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{html.escape(titre)}</title><style>
body{{padding:28px 20px 60px}}main{{max-width:860px;width:100%;margin:0 auto}}h1{{font-size:clamp(28px,6vw,42px);font-weight:400;margin-bottom:26px}}section{{margin-bottom:30px}}h2{{font-size:18px;font-weight:500;margin-bottom:8px}}
.r{{position:relative;height:34px;border-radius:7px;background:repeating-linear-gradient(90deg,transparent 0 calc(25% - 1px),color-mix(in srgb,var(--doux) 34%,transparent) calc(25% - 1px) 25%),color-mix(in srgb,var(--doux) 13%,transparent);overflow:hidden}}
.r i{{position:absolute;top:0;bottom:0}}.r .sommeil{{background:#5c8dff}}.r .sieste{{background:#9fc0ff}}.r .travail{{background:#e59a4c}}.r .cafe{{width:3px;background:#fff}}
ul{{list-style:none;padding:0;margin:10px 0 0;display:flex;flex-wrap:wrap;gap:6px 26px}}li{{display:flex;gap:9px;align-items:center;font-variant-numeric:tabular-nums}}li::before{{content:"";width:9px;height:9px;border-radius:50%;background:#fff}}li.sommeil::before{{background:#5c8dff}}li.sieste::before{{background:#9fc0ff}}li.travail::before{{background:#e59a4c}}li b{{font-weight:600}}.n{{color:var(--doux);max-width:62ch}}
</style></head><body data-theme="nuit"><main><h1>{html.escape(titre)}</h1>{R}<p class="n">Chaque barre va de minuit à minuit, un trait toutes les six heures. Repères généraux : gardez ce qui vous réussit. Fatigue qui dure ou somnolence au volant : parlez-en au médecin du travail.</p></main></body></html>"""
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / "Mon sommeil.html"
    p.write_text(studio.avec_kit(H), encoding="utf-8")
    return p


def sleep_plan(start: str = "19:00", end: str = "07:00", nights: int = 1, first_day: str = ""):
    def t(v, d):
        m = re.search(r"(\d{1,2})(?:\s*[h:]\s*(\d{2})?)?", str(v or ""))
        return datetime.time(int(m[1]) % 24, int(m[2] or 0) % 60) if m else d
    a, b, n = t(start, datetime.time(19)), t(end, datetime.time(7)), max(1, min(7, int(nights or 1)))
    if not (a.hour >= 17 or a.hour <= 1) or not 3 <= b.hour <= 11:
        return "Ce plan est fait pour les nuits : début entre 17 h et 1 h, fin entre 3 h et 11 h."
    try:
        j = datetime.date.fromisoformat(first_day)
    except (ValueError, TypeError):
        j = datetime.date.today()
    B = plan(j, a, b, n)
    p = page(B, f"Mon sommeil, {n} nuit" + ("s" if n > 1 else ""))
    s, w, c, d = B[:4]
    L = [f"Pour une nuit de {_h(a)} à {_h(b)}, {J[j.weekday()]} :" if n == 1 else f"Pour {n} nuits de {_h(a)} à {_h(b)}, à partir de {J[j.weekday()]} :",
         f"1. Avant la première : levez-vous tard si vous pouvez, puis sieste de {_h(s[1])} à {_h(s[2])}.",
         f"2. Dernier café à {_h(c[1])}. Après, il mange le sommeil du matin."]
    if n > 1:
        k = [x for x in B if x[0] == "sieste"][1]
        L.append(f"3. Entre deux nuits : dormez de {_h(d[1])} à {_h(d[2])}, noir complet, téléphone coupé, puis 25 minutes vers {_h(k[1])}.")
    f = B[-2]
    L.append(f"{len(L)}. Après la dernière : seulement de {_h(f[1])} à {_h(f[2])}, puis au lit à 22 h 30. Vous retrouvez le rythme du jour plus vite.")
    L.append(f"{len(L)}. Lunettes de soleil sur le retour, petit repas léger, pas d'écran au lit. Trop fatigué pour conduire : 20 minutes de sieste avant de partir.")
    return f"Page créée : {p}\n" + "\n".join(L)


def dit(m):
    import instant, proactive
    q = m.string
    n = re.search(r"\b(\d|" + "|".join(CHIF) + r")(?: prochaines)? nuits?\b", q)
    h = re.findall(r"\b(\d{1,2}) ?h ?(\d{2})?\b", q)
    H = [f"{a}:{b or '00'}" for a, b in h if int(a) < 24]
    H = ["19:00", "07:00"] if not H else H + ["07:00"] if len(H) == 1 else H
    x = proactive._date_dite(q) or (datetime.date.today() + D(days=1) if re.search(r"\bdemain\b", q) else None)
    if not x and (d := re.search(r"\b(" + "|".join(J) + r")\b", q)):
        t = datetime.date.today(); x = t + D(days=(J.index(d[1]) - t.weekday()) % 7)
    r = sleep_plan(H[0], H[1], (CHIF.get(n[1]) or int(n[1])) if n else 1, x.isoformat() if x else "")
    if r.startswith("Page créée : "):
        import brain
        brain._cartes("sleep_plan", r)
        sup = "" if h else "\nHeures non dites : j'ai pris 19 h à 7 h."
        return r.split("\n", 1)[1] + sup
    return r


SPECS = [("sleep_plan", "Plan de sommeil autour de nuits de travail : sieste, heures de sommeil, dernier café, retour au rythme de jour. start et end = heures dites par l'utilisateur, first_day AAAA-MM-JJ.",
          {"type": "object", "properties": {"start": {"type": "string"}, "end": {"type": "string"}, "nights": {"type": "integer"}, "first_day": {"type": "string"}}, "required": ["start", "end"]})]
FUNCS = {"sleep_plan": sleep_plan}
DANGEROUS = set()
