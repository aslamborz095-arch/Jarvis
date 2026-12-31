"""Affiche de cours de sport (lutte, boxe, coaching) : composition calculée, prête en quelques secondes ; avant, l'IA y passait quatre minutes (31/12).
Rien d'inventé : ce qui n'est pas dit devient un repère entre crochets."""
import html, math, re, time

# fond, encre, vif, second
TONS = {"lutte": ("#13233f", "#ffffff", "#e8432e", "#f2b632"), "boxe": ("#1b1b1d", "#ffffff", "#e0362c", "#d9d4c8"), "coaching": ("#0f3d3a", "#ffffff", "#ffb347", "#8fe0c4"), "mma": ("#201a2b", "#ffffff", "#ff5a36", "#b9a7e8")}
NOMS = {"lutte": "Lutte", "boxe": "Boxe", "coaching": "Coaching sportif", "mma": "MMA"}


def motif(s, vif, sec, carre):
    H = 1000 if carre else 1414
    if s in ("lutte", "mma"):      # le tapis vu d'en haut : cercle de combat, zone rouge, cercle central
        cx, cy, r = 690, 250 if carre else 330, 470 if carre else 560
        return (f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#fff" opacity=".06"/><circle cx="{cx}" cy="{cy}" r="{r * .82:.0f}" fill="none" stroke="{vif}" stroke-width="{r * .15:.0f}"/><circle cx="{cx}" cy="{cy}" r="{r * .72:.0f}" fill="{sec}"/>'
                f'<circle cx="{cx}" cy="{cy}" r="{r * .17:.0f}" fill="none" stroke="{vif}" stroke-width="{r * .035:.0f}"/><path d="M{cx - r * .17:.0f} {cy}h{r * .34:.0f}" stroke="{vif}" stroke-width="{r * .02:.0f}"/>')
    if s == "boxe":      # trois cordes tendues et le coin du ring
        return (f'<path d="M700 -20V{H}" stroke="{vif}" stroke-width="92"/>' + "".join(f'<path d="M-20 {y}L700 {y + 70}L1020 {y - 30}" fill="none" stroke="{c}" stroke-width="24"/>' for y, c in ((130, "#fff"), (270, vif), (410, sec)))
                + "".join(f'<rect x="654" y="{y + 44}" width="92" height="52" rx="6" fill="{sec}"/>' for y in (130, 270, 410)))
    return "".join(f'<path d="M{-40} {520 + i * 62}C420 {520 + i * 62} 520 {60 + i * 44} 1040 {-60 + i * 62}" fill="none" stroke="{vif if i % 2 else sec}" stroke-width="{30 if i % 2 else 14}" opacity="{1 - i * .1:.2f}"/>' for i in range(6))


def page(sport, titre, lignes, contact, carre=False):
    e, (fond, encre, vif, sec) = html.escape, TONS[sport]
    m = lambda x: re.sub(r"(\[[^\]]{2,40}\])", r"<mark>\1</mark>", e(x))
    L, H = 1080 if carre else 1000, 1080 if carre else 1414
    mots = titre.split()
    corps = min(230 if len(titre) < 12 else 190, 880 / (max(len(w) for w in mots) * .54))
    corps = min(corps, (380 if carre else 520) / max(1, math.ceil(len(titre) * .54 * corps / 880)) / .95)
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><title>{e(titre)}</title><style>
*{{box-sizing:border-box;margin:0;padding:0}}body{{width:{L}px;height:{H}px;overflow:hidden;position:relative;background:{fond};color:{encre};font-family:"Segoe UI",Inter,Arial,sans-serif;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
svg{{position:absolute;inset:0;width:100%;height:100%}}main{{position:absolute;left:0;right:0;bottom:0;background:{fond};{f'border-top:16px solid {sec};' if sport == 'boxe' else ''}padding:{40 if carre else 52}px 60px {50 if carre else 62}px}}h1{{font-size:{corps:.0f}px;font-weight:900;line-height:.92;letter-spacing:-.035em;text-wrap:balance;margin-bottom:{26 if carre else 38}px}}
ul{{list-style:none;font-size:{30 if carre else 36}px;font-weight:500;line-height:1.3;display:grid;gap:{8 if carre else 12}px}}li{{display:flex;gap:18px;align-items:baseline}}li::before{{content:"";flex:none;width:20px;height:6px;background:{vif};translate:0 -9px}}
.tel{{margin-top:{28 if carre else 42}px;padding-top:{22 if carre else 30}px;border-top:4px solid {vif};font-size:{52 if carre else 64}px;font-weight:800;letter-spacing:-.01em;display:flex;flex-wrap:wrap;align-items:baseline;gap:6px 26px}}.tel small{{font-size:{27 if carre else 31}px;font-weight:500;letter-spacing:0}}mark{{background:{sec};color:#14161a;padding:0 .14em}}
</style></head><body><svg viewBox="0 0 {1000} {1000 if carre else 1414}" preserveAspectRatio="xMidYMin slice" aria-hidden="true">{motif(sport, vif, sec, carre)}</svg><main><h1>{e(titre).replace(' à ', ' à&nbsp;')}</h1><ul>{"".join(f"<li><span>{m(x)}</span></li>" for x in lignes)}</ul><div class="tel"><span>{m(contact)}</span><small>Appelez ou écrivez-moi.</small></div></main></body></html>"""


def poster_course(sport: str = "lutte", title: str = "", lines: list = None, phone: str = ""):
    """Affiche A4 (image et PDF) et carré pour les réseaux."""
    import billing, creator, studio, visuel
    from toolbox import plain
    q = plain(sport)
    s = "mma" if "mma" in q else "boxe" if "box" in q else "lutte" if "lutt" in q else "coaching"
    chez = "domicile" in plain(" ".join([title, *(lines or []), sport]))
    titre = (title or {"lutte": "Cours de lutte", "boxe": "Cours de boxe", "mma": "Cours de MMA", "coaching": "Coach sportif"}[s] + (" à domicile" if chez else "")).strip()[:46]
    ls = [re.sub(r"\s+", " ", x).strip()[:64] for x in (lines or []) if x and x.strip()][:5] or ["[jours et heures]", "[ville]", "[tarif]"]
    tel = phone.strip()[:20] or billing._lit("emetteur.json", {}).get("phone") or "[téléphone]"
    base = f"Affiche-{creator._slug(titre)[:36]}-{time.strftime('%Y%m%d-%H%M%S')}"
    png, pdf, car = visuel.SORTIE / f"{base}.png", visuel.SORTIE / f"{base}.pdf", visuel.SORTIE / f"{base}-carre.png"
    h = page(s, titre, ls, tel)
    if not visuel.photo(h, "affiche", png, pdf):
        return "Affiche impossible : ni Edge ni Chrome n'a pu la photographier."
    visuel.photo(page(s, titre, ls, tel, True), "carre", car)
    visuel.SOURCES.mkdir(parents=True, exist_ok=True); studio.APERCUS.mkdir(parents=True, exist_ok=True)
    (visuel.SOURCES / f"{base}.affiche.html").write_text(h, encoding="utf-8")
    (studio.APERCUS / f"{base}.titre").write_text(titre, encoding="utf-8")
    vides = sorted(set(re.findall(r"\[([^\]]{2,40})\]", " ".join(ls + [tel]))))
    return f"Visuel créé : {png}\nPour imprimer (A4) : {pdf}\nPour les réseaux (carré) : {car}" + (f"\nÀ compléter : {', '.join(vides)}. Dites-les-moi dans la demande, je la refais." if vides else "")


def lignes_dites(q):
    """Ce que la phrase contient vraiment : public, jours, heures, lieu, prix."""
    L = []
    if re.search(r"\bdomicile\b", q, re.I):
        L.append("À votre domicile")
    if x := re.search(r"\b(?:pour (?:les |des )?)(débutants?|enfants?|adultes?|ados?|femmes?|hommes?|tous niveaux)\b", q, re.I):
        L.append(x[1][0].upper() + x[1][1:].lower().rstrip("s") + ("s" if x[1].lower() != "tous niveaux" else ""))
    j = "lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche"
    jours = re.findall(rf"\b({j})s?\b", q, re.I)
    h = re.search(r"\b(?:de |à )?(\d{1,2}) ?h ?(\d{2})?(?: ?(?:à|-) ?(\d{1,2}) ?h ?(\d{2})?)?", q)
    if jours or h:
        t = lambda a, b: f"{a} h" + (f" {b}" if b else "")
        L.append(" et ".join(dict.fromkeys(x.capitalize() if i == 0 else x.lower() for i, x in enumerate(jours))) + (", " if jours and h else "") + ((t(h[1], h[2]) + (f" à {t(h[3], h[4])}" if h[3] else "")) if h else ""))
    if x := re.search(r"\bà ([A-ZÀ-Ý][\wà-ÿ-]+(?:[ -][A-ZÀ-Ý][\wà-ÿ-]+)*)", q):
        L.append(x[1])
    if x := re.search(r"\b(\d{1,3}(?:[.,]\d{1,2})?) ?(?:€|euros?)(?: (?:la séance|de l'heure|par séance|l'heure))?", q, re.I):
        L.append(f"{x[1].replace('.', ',')} € " + ("de l'heure" if "heure" in x[0] else "la séance"))
    return L


def dit(m):
    import instant
    src = getattr(instant.SOURCE, "t", "") or m.string
    s = next((x for x in ("mma", "boxe", "lutte") if x in m.string), "coaching")
    L = lignes_dites(src)
    tel = re.search(r"\b0\d(?:[ .]?\d\d){4}\b", src)
    if not any(re.search(r"\d ?h|di\b|dimanche", x) for x in L):
        L.append("[jours et heures]")
    if not any("€" in x for x in L):
        L.append("[tarif]")
    if not re.search(r"\bà [A-ZÀ-Ý]", src):
        L.append("[ville]")
    r = poster_course(s + (" à domicile" if "domicile" in m.string else ""), "", [x for x in L if x != "À votre domicile"], tel[0] if tel else "")
    if r.startswith("Visuel créé : "):
        import brain
        brain._cartes("poster_course", r)
        v = re.search(r"À compléter : (.+)", r)
        return "L'affiche est prête, monsieur : A4 à imprimer, et un carré pour les réseaux, dans Visuels." + (f"\nIl manque : {v[1]}" if v else "")
    return r


S = {"type": "string"}
SPECS = [("poster_course", "Affiche de cours de sport (lutte, boxe, MMA, coaching) en quelques secondes : A4, PDF et carré. lines = seulement ce que l'utilisateur a dit (public, jours, lieu, prix).",
          {"type": "object", "properties": {"sport": S, "title": S, "lines": {"type": "array", "items": S}, "phone": S}, "required": ["sport"]})]
FUNCS = {"poster_course": poster_course}
DANGEROUS = set()
