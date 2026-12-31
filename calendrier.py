"""Calendrier d'une année sur une page : jours fériés, vacances scolaires, roulement de nuits calculé. PNG et PDF, sans IA (31/12)."""
import datetime as dt, html, re

D = dt.date
MOIS = "Janvier Février Mars Avril Mai Juin Juillet Août Septembre Octobre Novembre Décembre".split()
# premier jour sans classe → veille de la reprise ; service-public.gouv.fr (2026-2027), relu le 31/12/2026. À compléter chaque année
VACANCES = {2027: {z: [(D(2027, 1, 1), D(2027, 1, 3)), h, p, (D(2027, 7, 3), D(2027, 9, 1)), (D(2027, 10, 23), D(2027, 11, 7)), (D(2027, 12, 18), D(2027, 12, 31))] for z, h, p in (
    ("A", (D(2027, 2, 13), D(2027, 2, 28)), (D(2027, 4, 10), D(2027, 4, 25))), ("B", (D(2027, 2, 20), D(2027, 3, 7)), (D(2027, 4, 17), D(2027, 5, 2))), ("C", (D(2027, 2, 6), D(2027, 2, 21)), (D(2027, 4, 3), D(2027, 4, 18))))}}
CLAIR = {"fond": "#ffffff", "encre": "#16222a", "doux": "#5d6d77", "we": "#eef2f4", "trait": "#d9e0e4", "nuit": "#24476b", "surnuit": "#ffffff", "fete": "#b3361f", "vac": "#e2a72e"}
SOMBRE = {"fond": "#0a1218", "encre": "#e8f1f5", "doux": "#8fa5b1", "we": "#121e26", "trait": "#1e2d37", "nuit": "#2f6ea3", "surnuit": "#ffffff", "fete": "#ff9076", "vac": "#e2a72e"}
COURT = {"Assomption": "15 août", "Jour de l'an": "Nouvel an", "Fête du Travail": "Travail", "Victoire de 1945": "8 mai", "Fête nationale": "Nationale", "Lundi de Pâques": "Pâques", "Lundi de Pentecôte": "Pentecôte"}


def nuits(annee, travail, repos, debut):
    """Jours où une nuit commence, d'après le roulement ; il vaut aussi avant la date de départ."""
    j, out = D(annee, 1, 1), set()
    while j.year == annee:
        if travail and (j - debut).days % (travail + repos) < travail:
            out.add(j)
        j += dt.timedelta(days=1)
    return out


def page(annee, zone, N, note, t):
    import pratique
    F, V, e = dict(pratique.feries(annee)), VACANCES.get(annee, {}).get(zone, []), html.escape
    cols = []
    for m in range(1, 13):
        L, j = [], D(annee, m, 1)
        while j.month == m and j.year == annee:
            c = [k for k, v in (("we", j.weekday() > 4), ("f", j in F), ("n", j in N), ("v", any(a <= j <= b for a, b in V))) if v]
            L.append(f'<li class="{" ".join(c)}"><i>{"LMMJVSD"[j.weekday()]}</i><b>{j.day}</b><span>{e(COURT.get(F[j], F[j])) if j in F else ""}</span></li>')
            j += dt.timedelta(days=1)
        cols.append(f"<section><h2>{MOIS[m - 1]}</h2><ol>{''.join(L)}</ol></section>")
    leg = ('<p><u class="kn"></u>Nuit travaillée</p>' if N else "") + '<p><u class="kf"></u>Jour férié</p>' + (f'<p><u class="kv"></u>Vacances scolaires, zone {zone}</p>' if V else "") + (f"<p>{e(note)}</p>" if note else "")
    return f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>Calendrier {annee}</title><style>
@page{{size:A4 landscape;margin:8mm}}*{{box-sizing:border-box;margin:0;padding:0}}html{{scrollbar-width:thin;scrollbar-color:#3a5563 {t['fond']};-webkit-print-color-adjust:exact;print-color-adjust:exact}}
body{{background:{t['fond']};color:{t['encre']};font:12px/1 "Segoe UI",system-ui,sans-serif;padding:16px;width:1090px;max-width:100%;margin:0 auto}}
h1{{font-size:25px;font-weight:650;line-height:30px;margin-bottom:8px;font-variant-numeric:tabular-nums}}main{{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:0 5px}}h2{{font-size:13px;font-weight:600;line-height:22px;padding-left:4px}}ol{{list-style:none;border-top:1px solid {t['trait']}}}
li{{display:grid;grid-template-columns:11px 17px 1fr;align-items:center;height:20px;border-bottom:1px solid {t['trait']};padding-left:4px;position:relative;overflow:hidden}}i{{font-style:normal;font-size:10px;color:{t['doux']}}}b{{font-weight:500;font-variant-numeric:tabular-nums}}span{{font-size:9px;white-space:nowrap}}
.we{{background:{t['we']}}}.f b,.f span{{color:{t['fete']};font-weight:650}}.n{{background:{t['nuit']}}}.n i,.n b,.n span{{color:{t['surnuit']}}}.n.f b,.n.f span{{text-decoration:underline;text-underline-offset:2px}}.v::after{{content:"";position:absolute;right:0;top:0;bottom:0;width:4px;background:{t['vac']}}}
footer{{display:flex;flex-wrap:wrap;gap:6px 22px;margin-top:9px;color:{t['doux']};line-height:16px}}footer p{{display:flex;align-items:center;gap:7px}}u{{width:14px;height:12px;border-radius:2px;background:{t['nuit']}}}.kf{{background:none;border:2px solid {t['fete']}}}.kv{{width:4px;height:14px;background:{t['vac']}}}
@media print{{body{{padding:0;width:auto}}}}@media screen and (max-width:900px){{main{{grid-template-columns:repeat(auto-fill,minmax(148px,1fr));gap:18px 12px}}li{{height:24px;font-size:13px}}span{{font-size:11px}}}}
</style></head><body><h1>{annee}</h1><main>{"".join(cols)}</main><footer>{leg}</footer></body></html>"""


def _pose(annee, claire):
    """La page s'affiche tout de suite ; PDF et vignette se font derrière (Edge a dépassé 45 s sur le PC chargé, 31/12)."""
    import docmaker, studio, threading
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / f"Calendrier {annee}.html"
    p.write_text(claire, encoding="utf-8")

    def suite():
        d = studio.ROOT / "PDF"
        d.mkdir(parents=True, exist_ok=True)
        for essai in range(3):
            try:
                if docmaker.imprime(claire, d / f"Calendrier {annee}.pdf"):
                    break
            except Exception as x:
                print(f"[calendrier] PDF, essai {essai + 1} : {type(x).__name__}", flush=True)
        try:
            studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
        except Exception as x:
            print(f"[calendrier] vignette : {type(x).__name__}", flush=True)
    threading.Thread(target=suite, daemon=True).start()
    return p


def create_calendar(year=0, nights=0, rest=0, start="", zone="B"):
    import pratique
    t = D.today()
    a = int(year or (t.year + 1 if t.month > 10 else t.year))
    if not 2000 <= a <= 2100:
        return "Erreur : année non comprise."
    n, r, zone = int(nights or 0), int(rest or 0), (str(zone or "B").upper().strip()[-1:] or "B")
    N, note = set(), ""
    if n or r:
        if not (0 < n <= 14 and 0 < r <= 21):
            return "Erreur : donne le nombre de nuits et le nombre de repos du roulement."
        try:
            d = D.fromisoformat(str(start))
        except ValueError:
            return "Erreur : donne la date de la première nuit d'un cycle, sinon le roulement serait faux."
        N = nuits(a, n, r, d)
        note = f"Roulement : {n} nuit{'s' if n > 1 else ''}, {r} repos, depuis le {'1er' if d.day == 1 else d.day} {MOIS[d.month - 1].lower()} {d.year}"
    p = _pose(a, page(a, zone, N, note, CLAIR))
    bilan = [f"Calendrier {a} sur une page A4 : jours fériés" + (f", vacances de la zone {zone}." if a in VACANCES else ". Vacances scolaires non affichées : dates pas encore relues.")]
    if N:
        fer = [x for j, x in pratique.feries(a) if j in N]
        sd = [D(a, 1, 1) + dt.timedelta(days=k) for k in range(365)]
        libres = sum(1 for j in sd if j.weekday() == 5 and not {j, j + dt.timedelta(days=1), j - dt.timedelta(days=1)} & N)
        bilan += [f"- {len(N)} nuits dans l'année, congés non déduits.", f"- Week-ends entièrement libres, vendredi soir compris : {libres}.", f"- Jours fériés où une nuit commence : {', '.join(fer) if fer else 'aucun'}."]
    return f"Page créée : {p}\n" + "\n".join(bilan + ["Le PDF à imprimer arrive dans une minute, dans le dossier PDF de Jarvis."])


def demande(message):
    """« Fais mon calendrier 2027 avec 3 nuits et 4 repos à partir du 4 janvier, zone B. »"""
    from toolbox import plain
    q = re.sub(r"[^a-z0-9/' ]+", " ", plain(re.sub(r"^\s*\[[^\]]*\]\s*", "", message or "")))
    q = re.sub(r"\s+", " ", q).strip()
    m = re.fullmatch(r"(?:jarvis )?(?:(?:peux tu|tu peux) )?(?:me )?(?:fais|faire|cree|creer|prepare|preparer|imprime|genere)(?: moi)? (?:un |le |mon |ton )?calendrier(?: annuel)?(?: (?:de|pour|de l'annee|pour l'annee))?(?: (20\d\d))?(?: a imprimer| imprimable| en pdf)?"
                     r"(?: (?:avec|pour)?(?: un| mon)?(?: roulement)?(?: de)? ?(\d+|une|deux|trois|quatre|cinq|six|sept) nuits?(?: travaillees?| de travail)? (?:et |puis |sur )?(\d+|un|deux|trois|quatre|cinq|six|sept) (?:jours? de |nuits? de )?repos)?"
                     r"(?: (?:a partir|a compter|depuis|en commencant|en partant|qui commence)(?: du| le)? (\d{1,2})(?:er)? (janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)(?: (20\d\d))?)?(?: (?:en |pour la )?zone ([abc]))?(?: s'il te plait| stp)?", q)
    if not m:
        return None
    nb = dict(zip("un une deux trois quatre cinq six sept".split(), (1, 1, 2, 3, 4, 5, 6, 7)))
    v = lambda x: nb.get(x) or int(x or 0)
    a = int(m[1] or 0) or (D.today().year + (D.today().month > 10))
    if m[2] and not m[4]:
        return "Quelle est la date de la première nuit d'un cycle ? Dites par exemple : « fais mon calendrier " + f"{a} avec {v(m[2])} nuits et {v(m[3])} repos à partir du 4 janvier »."
    deb = ""
    if m[4]:
        try:
            deb = D(int(m[6] or a), [plain(x) for x in MOIS].index(m[5]) + 1, int(m[4])).isoformat()
        except ValueError:
            return "Cette date n'existe pas, monsieur."
    r = create_calendar(a, v(m[2]), v(m[3]), deb, m[7] or "B")
    if r.startswith("Erreur : "):
        return r[9:10].upper() + r[10:]
    import brain
    brain._cartes("create_calendar", r)
    return r.split("\n", 1)[1]


S, I = {"type": "string"}, {"type": "integer"}
SPECS = [("create_calendar", "Calendrier d'une année entière sur une page A4 (image et PDF) : jours fériés, vacances scolaires, roulement de nuits. nights, rest et start (AAAA-MM-JJ, première nuit d'un cycle) seulement si l'utilisateur les a dits. Pas pour l'agenda.",
          {"type": "object", "properties": {"year": I, "nights": I, "rest": I, "start": S, "zone": {"type": "string", "enum": ["A", "B", "C"]}}, "required": ["year"]})]
FUNCS = {"create_calendar": create_calendar}
DANGEROUS = set()
