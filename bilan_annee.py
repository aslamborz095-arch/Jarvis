"""Bilan de l'année : tout est compté dans les vraies données de Jarvis, rien n'est estimé ni écrit par une IA (31/12)."""
import datetime, html, pathlib, re

MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
NOMS = {"document": ("document", "documents"), "image": ("image", "images"), "video": ("vidéo", "vidéos"), "audio": ("fichier audio", "fichiers audio"), "3d": ("pièce 3D", "pièces 3D"), "page": ("page ou appli", "pages et applis")}


def compte(annee):
    """→ dictionnaire de nombres réels ; une source illisible est absente, pas à zéro."""
    import studio
    r, a = {"annee": annee, "mois": [0] * 12, "genres": {}, "derniers": []}, str(annee)
    try:
        import memindex
        c = memindex._conn()
        try:
            for m, n in c.execute("SELECT substr(t, 6, 2), count(*) FROM conv WHERE kind='echange' AND t LIKE ? GROUP BY 1", (a + "%",)):
                if m.isdigit() and 1 <= int(m) <= 12:
                    r["mois"][int(m) - 1] = n
            r["jours"] = c.execute("SELECT count(DISTINCT substr(t, 1, 10)) FROM conv WHERE kind='echange' AND t LIKE ?", (a + "%",)).fetchone()[0]
        finally:
            c.close()
        r["echanges"] = sum(r["mois"])
    except Exception as x:
        print(f"[bilan] conversations : {type(x).__name__}", flush=True)
    F = []
    for d in [studio.ROOT] + ([x for x in studio.ROOT.iterdir() if x.is_dir() and not x.name.startswith(".") and x.name not in ("Photos", "Recus", "Sauvegardes")] if studio.ROOT.is_dir() else []):
        for f in d.iterdir() if d.is_dir() else []:
            g = "page" if f.suffix.lower() in (".html", ".htm") else studio.GENRE.get(f.suffix.lower().strip("."))
            if g and f.is_file() and datetime.datetime.fromtimestamp(f.stat().st_mtime).year == annee:
                F.append((f.stat().st_mtime, f, g))
    vus = set()      # une affiche en PNG et en PDF compte une fois
    for t, f, g in sorted(F, key=lambda x: (-x[0], x[1].suffix)):
        if (f.parent, f.stem) not in vus:
            vus.add((f.parent, f.stem)); r["genres"][g] = r["genres"].get(g, 0) + 1
            if len(r["derniers"]) < 6:
                r["derniers"].append(re.sub(r"[-_]\d{8}-\d{6}$", "", f.stem).replace("-", " ").replace("_", " ")[:60])
    r["creations"] = sum(r["genres"].values())
    try:
        import money
        r["depenses"] = round(sum(i["amount"] for i in money._load()["items"] if i["date"][:4] == a), 2)
    except Exception:
        pass
    try:
        import journal
        r["carnets"] = [(c["nom"], c["texte"]) for c in journal.carnets() if not re.match(r"Rien|Compteurs|Dépenses fixes", c["texte"])]
    except Exception:
        r["carnets"] = []
    return r


def page(r):
    import studio
    e, n = html.escape, lambda x: f"{x:,}".replace(",", "\u202f")
    gros = [(r[k], t) for k, t in (("echanges", "demandes à Jarvis"), ("creations", "créations"), ("jours", "jours actifs")) if r.get(k)]
    mx = max(r["mois"]) or 1
    barres = "".join(f'<li style="--h:{max(1, round(100 * v / mx)) if v else 0}%;--i:{i}"><b>{n(v) if v else ""}</b><i></i><span>{'janv févr mars avr mai juin juil août sept oct nov déc'.split()[i]}</span></li>' for i, v in enumerate(r["mois"]))
    G = sorted(r["genres"].items(), key=lambda x: -x[1])
    H = f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Bilan {r['annee']}</title><style>
body{{padding:28px 22px 70px}}main{{max-width:900px;margin:0 auto}}h1{{font-size:clamp(52px,14vw,128px);line-height:.95;font-weight:300;letter-spacing:-.03em;font-variant-numeric:tabular-nums;margin-bottom:22px}}
.g{{display:flex;flex-wrap:wrap;gap:18px 46px;margin-bottom:44px}}.g p{{color:var(--doux)}}.g b{{display:block;font-size:clamp(34px,7vw,54px);font-weight:400;color:var(--encre,inherit);line-height:1.05;font-variant-numeric:tabular-nums}}h2{{font-size:20px;font-weight:600;margin:0 0 14px}}section{{margin-bottom:42px}}
.m{{list-style:none;padding:0;display:grid;grid-template-columns:repeat(12,1fr);gap:6px;height:210px}}.m li{{display:flex;flex-direction:column;justify-content:flex-end;align-items:center;min-width:0}}.m i{{width:100%;height:calc(var(--h)*.72);background:var(--accent);border-radius:4px 4px 0 0;transform-origin:bottom;animation:p .7s cubic-bezier(.2,.8,.2,1) both;animation-delay:calc(var(--i)*45ms)}}.m b{{font-size:12px;font-weight:500;margin-bottom:4px}}.m span{{font-size:12px;color:var(--doux);padding-top:7px;border-top:1px solid color-mix(in srgb,var(--doux) 40%,transparent);width:100%;text-align:center}}
@keyframes p{{from{{transform:scaleY(0)}}}}@media(prefers-reduced-motion:reduce){{.m i{{animation:none}}}}.l{{list-style:none;padding:0;margin:0}}.l li{{padding:10px 0;border-top:1px solid color-mix(in srgb,var(--doux) 26%,transparent);display:flex;gap:16px;line-height:1.45}}.l b{{flex:0 0 clamp(92px,22vw,190px);font-weight:600}}.l span{{overflow-wrap:anywhere}}.n{{color:var(--doux);font-size:14px;line-height:1.5}}
</style></head><body data-theme="nuit"><main><h1>{r['annee']}</h1><div class="g">{''.join(f'<p><b data-v="{v}">{n(v)}</b>{t}</p>' for v, t in gros) or '<p>Aucune activité trouvée pour cette année.</p>'}</div>
{f'<section><h2>Mois par mois</h2><ol class="m">{barres}</ol></section>' if r.get('echanges') else ''}
{'<section><h2>Ce que nous avons créé</h2><ul class="l">' + ''.join(f'<li><b>{n(v)}</b><span>{NOMS[g][v > 1]}</span></li>' for g, v in G) + '</ul></section>' if G else ''}
{'<section><h2>Les dernières</h2><ul class="l">' + ''.join(f'<li><span>{e(x)}</span></li>' for x in r['derniers']) + '</ul></section>' if r['derniers'] else ''}
{'<section><h2>Vos carnets aujourd’hui</h2><ul class="l">' + ''.join(f'<li><b>{e(a)}</b><span>{e(b)}</span></li>' for a, b in r['carnets']) + '</ul></section>' if r['carnets'] else ''}
{f"<section><h2>Dépenses notées</h2><p>{n(round(r['depenses']))} €, seulement celles que vous m’avez dites.</p></section>" if r.get('depenses') else ''}
<p class="n">Compté dans les fichiers et les conversations gardés sur ce PC. Ce qui a été supprimé n'y est plus.</p></main><script>
if(!matchMedia("(prefers-reduced-motion:reduce)").matches)for(const b of document.querySelectorAll("[data-v]")){{const v=+b.dataset.v,t0=performance.now(),f=t=>{{const k=Math.min(1,(t-t0)/1100);b.textContent=Math.round(v*(1-Math.pow(1-k,3))).toLocaleString("fr-FR");k<1&&requestAnimationFrame(f)}};requestAnimationFrame(f)}}
</script></body></html>"""
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / f"Bilan {r['annee']}.html"
    p.write_text(studio.avec_kit(H), encoding="utf-8")
    return p


def year_review(year: int = 0):
    t = datetime.date.today()
    a = int(year or (t.year - 1 if t.month == 1 else t.year))
    r = compte(a)
    if not r.get("echanges") and not r["creations"]:
        return f"Je n'ai aucune trace pour {a}, monsieur."
    n, p = lambda x: f"{x:,}".replace(",", " "), page(r)
    L = []
    if r.get("echanges"):
        i = r["mois"].index(max(r["mois"]))
        L.append(f"- {n(r['echanges'])} demandes, sur {r['jours']} jours. Mois le plus actif : {MOIS[i]}.")
    if r["creations"]:
        G = sorted(r["genres"].items(), key=lambda x: -x[1])[:4]
        L.append(f"- {n(r['creations'])} créations : " + ", ".join(f"{n(v)} {NOMS[g][v > 1]}" for g, v in G) + ".")
    L += [f"- {a_} : {b.split(chr(10))[0]}" for a_, b in r["carnets"][:5]]
    return f"Page créée : {p}\nVotre année {a} avec moi :\n" + "\n".join(L)


def dit(m):
    x = re.search(r"20\d\d", m.group(0))
    r = year_review(int(x[0]) if x else 0)
    if r.startswith("Page créée : "):
        import brain
        brain._cartes("year_review", r)
        return r.split("\n", 1)[1]
    return r


SPECS = [("year_review", "Bilan de l'année de l'utilisateur avec Jarvis : demandes, créations, carnets, comptés dans les vraies données.", {"type": "object", "properties": {"year": {"type": "integer"}}, "required": []})]
FUNCS = {"year_review": year_review}
DANGEROUS = set()
