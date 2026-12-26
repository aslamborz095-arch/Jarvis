"""Budget et argent du quotidien.

expense_add : note une dépense (ou une rentrée avec un montant négatif / type=rentree) par catégorie.
budget_report : bilan du mois (ou d'une période) par catégorie, comparaison au mois précédent, budget mensuel facultatif.
budget_set : plafond mensuel par catégorie (alerte quand on approche).
currency_convert : conversion de devises au taux du jour (BCE, gratuit), ex. 100 CHF en euros pour la Suisse.
Données locales : data/budget.json (rien n'est envoyé).
"""
import datetime, json, pathlib, re

FILE = pathlib.Path(__file__).parent / "data" / "budget.json"
CATS = {"courses": "courses supermarché alimentation leclerc carrefour lidl auchan intermarché", "essence": "essence carburant gasoil station plein",
        "resto": "restaurant resto mcdo burger kebab sushi café bar uber eats deliveroo", "moto/voiture": "moto voiture garage pneus entretien péage parking assurance auto",
        "abonnements": "abonnement netflix spotify forfait internet box téléphone claude", "logement": "loyer électricité edf eau charges",
        "santé": "pharmacie médecin mutuelle dentiste", "sport": "salle sport équipement protéine", "shopping": "vêtements aliexpress amazon temu shein",
        "sorties": "cinéma sortie soirée concert", "cadeaux": "cadeau anniversaire noël", "projets": "imprimante filament shopify etsy domaine pub"}


def _load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {"items": [], "limits": {}}


def _save(d):
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _cat(label, cat):
    if cat:
        return cat.lower()
    # mots entiers (pluriel accepté) : « eau » ne doit pas se déclencher sur « cadeau »
    words = {w for x in re.findall(r"\w+", label.lower()) for w in (x, x.rstrip("s"))}
    return next((c for c, kw in CATS.items() if words & {w for k in kw.split() for w in (k, k.rstrip("s"))}), "divers")


def expense_add(amount: float, label: str = "", category: str = "", date: str = "", kind: str = "depense"):
    amt = abs(float(str(amount).replace(",", ".")))
    d = _load()
    import habits
    day = habits.parse_day(date)
    if not day:
        return f"Date non comprise : « {date} » (exemples : hier, 21/12)."
    rentree = kind.lower().startswith(("rent", "rev", "gain", "income")) or float(str(amount).replace(",", ".")) < 0
    c = "rentrée" if rentree else _cat(label, category)
    d["items"].append({"date": day, "amount": amt if not rentree else -amt, "label": label, "cat": c, "cree": datetime.datetime.now().isoformat(timespec="seconds")})
    _save(d)
    msg = f"{'Rentrée' if rentree else 'Dépense'} notée : {amt:.2f} € — {label or c} ({c})."
    lim = d["limits"].get(c)
    if lim and not rentree:
        spent = sum(i["amount"] for i in d["items"] if i["cat"] == c and i["date"][:7] == day[:7] and i["amount"] > 0)
        if spent >= lim * 0.8:
            msg += f" Attention : {spent:.0f} € sur {lim:.0f} € de budget {c} ce mois-ci."
    return msg


def expense_fix(amount):
    """« Non, c'était 15 euros » : corrige la dépense notée il y a moins de 15 minutes."""
    d = _load()
    lim = (datetime.datetime.now() - datetime.timedelta(minutes=15)).isoformat(timespec="seconds")
    if not d["items"] or (d["items"][-1].get("cree") or "") < lim:
        return None
    x = d["items"][-1]
    avant, x["amount"] = abs(x["amount"]), float(str(amount).replace(",", ".")) * (-1 if x["amount"] < 0 else 1)
    _save(d)
    return f"Corrigé : {abs(x['amount']):.2f} € au lieu de {avant:.2f} € — {x['label'] or x['cat']}."


def expense_remove():
    """Retire la dernière dépense notée."""
    d = _load()
    if not d["items"]:
        return "Aucune dépense à retirer."
    x = d["items"].pop()
    _save(d)
    return f"Dernière dépense retirée : {abs(x['amount']):.2f} € — {x['label'] or x['cat']} ({x['date'][8:10]}/{x['date'][5:7]})."


def budget_set(category: str, monthly: float):
    d = _load()
    d["limits"][category.lower()] = float(monthly)
    _save(d)
    return f"Budget {category} : {float(monthly):.0f} € par mois."


def budget_report(month: str = ""):
    d = _load()
    m = month or datetime.date.today().isoformat()[:7]
    if re.fullmatch(r"\d{1,2}/\d{4}", m):
        mm, yy = m.split("/")
        m = f"{yy}-{int(mm):02d}"
    prev = (datetime.date(int(m[:4]), int(m[5:7]), 1) - datetime.timedelta(days=1)).isoformat()[:7]

    def tot(month_):
        out = {}
        for i in d["items"]:
            if i["date"][:7] == month_:
                out[i["cat"]] = out.get(i["cat"], 0) + i["amount"]
        return out
    cur, old = tot(m), tot(prev)
    if not cur:
        return f"Aucune dépense notée pour {m}."
    spent = sum(v for k, v in cur.items() if k != "rentrée")
    lines = [f"Bilan {m} : {spent:.2f} € dépensés" + (f", {-cur['rentrée']:.2f} € de rentrées, solde {-cur['rentrée'] - spent:+.2f} €" if "rentrée" in cur else "")]
    for k, v in sorted(cur.items(), key=lambda x: -x[1]):
        if k == "rentrée":
            continue
        diff = v - old.get(k, 0)
        lim = d["limits"].get(k)
        lines.append(f"- {k} : {v:.2f} €" + (f" ({diff:+.0f} € vs mois précédent)" if k in old else "") + (f" / budget {lim:.0f} €" if lim else ""))
    return "\n".join(lines)


def currency_convert(amount: float, frm: str = "EUR", to: str = "CHF"):
    import httpx
    alias = {"euro": "EUR", "euros": "EUR", "€": "EUR", "franc": "CHF", "francs": "CHF", "chf": "CHF", "dollar": "USD", "dollars": "USD", "$": "USD",
             "livre": "GBP", "livres": "GBP", "rouble": "RUB", "yuan": "CNY", "yen": "JPY", "dirham": "MAD", "lire": "TRY"}
    f, t = alias.get(frm.lower().strip(), frm.upper().strip()), alias.get(to.lower().strip(), to.upper().strip())
    for url in (f"https://api.frankfurter.dev/v1/latest?base={f}&symbols={t}", f"https://api.frankfurter.app/latest?from={f}&to={t}"):
        try:
            j = httpx.get(url, timeout=12).json()
            rate = j["rates"][t]
            return f"{float(amount):.2f} {f} = {float(amount) * rate:.2f} {t} (taux BCE du {j.get('date', '?')} : 1 {f} = {rate:.4f} {t})."
        except Exception:
            continue
    return "Taux indisponible (hors ligne, ou devise non couverte par la BCE)."


S = {"type": "string"}
N = {"type": "number"}
SPECS = [
    ("expense_add", "Note une dépense (catégorie devinée : courses, essence, resto, moto/voiture, abonnements…) ou une rentrée (kind=rentree).",
     {"type": "object", "properties": {"amount": N, "label": S, "category": S, "date": S, "kind": S}, "required": ["amount"]}),
    ("budget_report", "Bilan des dépenses du mois (month = AAAA-MM ou MM/AAAA) par catégorie, avec comparaison au mois précédent.",
     {"type": "object", "properties": {"month": S}}),
    ("budget_set", "Fixe un budget mensuel pour une catégorie (alerte à 80 %).",
     {"type": "object", "properties": {"category": S, "monthly": N}, "required": ["category", "monthly"]}),
    ("currency_convert", "Convertit une somme entre devises au taux du jour (EUR, CHF, USD, GBP…).",
     {"type": "object", "properties": {"amount": N, "frm": S, "to": S}, "required": ["amount"]}),
]
FUNCS = {"expense_add": expense_add, "budget_report": budget_report, "budget_set": budget_set, "currency_convert": currency_convert}
DANGEROUS = set()
