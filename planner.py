"""Planner PDF pour travailleurs de nuit, prêt à imprimer ou à vendre : A4 et Letter, mise en page calculée, sans IA (31/12)."""
import html, re

COULEURS = {"bleu": "#2f5d8a", "vert": "#3e6f5c", "violet": "#65528f", "rose": "#b0586f", "orange": "#b5652b", "rouge": "#a23b3b", "gris": "#4a5058", "noir": "#1d1f22", "turquoise": "#23757c", "bordeaux": "#7a2f42"}
JOURS = "Lundi Mardi Mercredi Jeudi Vendredi Samedi Dimanche".split()
TAILLE = {"A4": ("210mm", "297mm"), "Letter": ("215.9mm", "279.4mm")}


def lignes(n, c=""):
    return f'<div class="lg {c}">' + "<i></i>" * n + "</div>"


def champ(t, n=1):
    return f'<div class="ch"><h3>{t}</h3>{lignes(n)}</div>'


def table(tetes, n, larg=None, prem=None):
    cols = "".join(f'<col style="width:{w}%">' for w in larg) if larg else ""
    return f"<table><colgroup>{cols}</colgroup><tr>" + "".join(f"<th>{t}</th>" for t in tetes) + "</tr>" + "".join(
        "<tr>" + "".join(f"<td>{prem[i] if prem and k == 0 else ''}</td>" for k in range(len(tetes))) + "</tr>" for i in range(n)) + "</table>"


def pages(titre, public):
    e = html.escape
    H18 = [(18 + i) % 24 for i in range(24)]
    P = [("", f'<div class="couv"><div class="lune"></div><h1>{e(titre)}</h1><p>{e(public)}</p><div class="nom"><span>Nom</span><span>Année</span></div></div>')]
    P += [
        ("Mode d'emploi", '<ol class="mode"><li><b>Imprimez la page « Mon mois » une fois par mois</b>, « Ma semaine » une fois par semaine, « Ma nuit » pour chaque garde.</li><li><b>La semaine commence le soir.</b> Une nuit du lundi au mardi s\'écrit dans la case lundi, jusqu\'au bout.</li>'
         "<li><b>Coloriez votre sommeil</b> sur la grille de 18 h à 18 h. En deux semaines, vous voyez ce qui vous repose.</li><li><b>Deux minutes par page.</b> Une case vide n'est pas un échec, passez à la suivante.</li>"
         "<li><b>Papier ordinaire, taille réelle, 100 %.</b> La marge de gauche laisse la place des trous.</li></ol><h3>Mes codes</h3>" + table(["Signe", "Ce qu'il veut dire"], 8, (18, 82), ["N", "R", "C", "F"] + [""] * 4) + '<p class="aide">N : nuit. R : repos. C : congé. F : férié. À vous pour la suite.</p>'),
        ("Mon mois", '<div class="tete"><span>Mois</span><span>Nuits prévues</span><span>Heures</span></div><table class="mois"><tr>' + "".join(f"<th>{j}</th>" for j in JOURS) + "</tr>" + ("<tr>" + "<td><b></b></td>" * 7 + "</tr>") * 6 + "</table><div class=\"deux\">" + champ("À ne pas oublier", 4) + champ("Pour moi, ce mois-ci", 4) + "</div>"),
        ("Ma semaine", '<div class="tete"><span>Du</span><span>Au</span><span>Nuits</span></div><table class="sem"><colgroup><col style="width:15%"><col style="width:17%"><col><col style="width:22%"></colgroup><tr><th>Soir du</th><th>Horaires</th><th>À faire avant ou après</th><th>Sommeil prévu</th></tr>'
         + "".join(f"<tr><td><b>{j}</b></td><td></td><td></td><td></td></tr>" for j in JOURS) + "</table><div class=\"deux\">" + champ("Les trois choses qui comptent", 3) + champ("Repas à préparer", 3) + "</div>"),
        ("Ma nuit", '<div class="tete"><span>Date</span><span>De</span><span>À</span></div><div class="deux nuit"><div>' + table(["Heure", "Ce qui se passe"], 14, (22, 78), [f"{h} h" for h in (18, 19, 20, 21, 22, 23, 0, 1, 2, 3, 4, 5, 6, 7)]) + "</div><div>" + champ("À transmettre", 9) + champ("Matériel, consignes", 6) + '<h3>Avant de partir</h3><ul class="cases"><li>Relève faite</li><li>Rien laissé dans les poches</li><li>Repos suffisant pour conduire</li></ul>'
         '<h3>Énergie</h3><div class="ech"><i>1</i><i>2</i><i>3</i><i>4</i><i>5</i></div></div></div>'),
        ("Mon sommeil", '<p class="aide">Coloriez les heures dormies. La grille va de 18 h à 18 h : votre sommeil du matin tient d\'un seul bloc.</p><table class="gr"><tr><th></th>' + "".join(f"<th>{h}</th>" for h in H18) + "<th>Total</th></tr>" + "".join(f"<tr><th>{i}</th>" + "<td></td>" * 25 + "</tr>" for i in range(1, 32)) + "</table>"),
        ("Mes repas de nuit", table(["Soir", "Avant de partir", "Pendant la garde", "Au retour"], 7, (16, 28, 28, 28), JOURS) .replace("<table>", '<table class="haut">', 1) + "<div class=\"deux\">" + champ("Ce qui se prépare d'avance", 5) + champ("Dans mon sac", 5) + "</div>"),
        ("Mes courses", '<div class="trois">' + "".join(f'<div><h3>{t}</h3><ul class="cases l">' + "<li></li>" * 14 + "</ul></div>" for t in ("Frais", "Placard", "Fruits et légumes")) + '</div><div class="trois">' + "".join(f'<div><h3>{t}</h3><ul class="cases l">' + "<li></li>" * 11 + "</ul></div>" for t in ("Surgelés", "Maison", "Autre")) + "</div>"),
        ("Mon budget", '<div class="tete"><span>Mois</span><span>Salaire</span><span>Primes</span></div>' + table(["Dépense fixe", "Prévu", "Payé"], 9, (56, 22, 22)) + "<br>" + table(["Date", "Dépense", "Montant"], 14, (16, 60, 24)) + '<div class="tete bas"><span>Reste à vivre</span><span>Mis de côté</span></div>'),
        ("Mes habitudes", '<table class="gr hab"><tr><th></th>' + "".join(f"<th>{i}</th>" for i in range(1, 32)) + "</tr>" + ("<tr><th></th>" + "<td></td>" * 31 + "</tr>") * 14 + '</table><p class="aide">Une ligne par habitude, une case par jour. Trois habitudes suffisent pour commencer.</p>' + champ("Ce que je veux garder le mois prochain", 6)),
        ("Mes objectifs", "".join(f'<div class="obj"><h3>Objectif {i}</h3>{lignes(1)}<div class="deux"><div><h4>Premier pas, quinze minutes</h4>{lignes(3)}</div><div><h4>Je saurai que c\'est fait quand</h4>{lignes(3)}</div></div><h4>Étapes</h4><ul class="cases l">' + "<li></li>" * 3 + "</ul></div>" for i in (1, 2, 3))),
        ("Notes", '<div class="long">' + lignes(26) + "</div>"),
        ("Page à points", '<div class="pts"></div>'),
        ("Conditions d'usage", '<ol class="mode"><li><b>Usage personnel.</b> Imprimez ces pages autant de fois que vous voulez, pour vous.</li><li><b>Pas de revente ni de partage du fichier</b>, gratuit ou payant, entier ou en partie.</li><li><b>Fichier numérique.</b> Aucun objet n\'est envoyé par la poste.</li>'
         "<li><b>Couleurs.</b> Elles changent un peu selon l'écran et l'imprimante.</li></ol>" + '<p class="aide">Une question ? Écrivez à la boutique, par la messagerie de votre commande.</p>')]
    return P


def en_html(titre, public, couleur, format="A4", ecran=False):
    w, h = TAILLE[format]
    P = pages(titre, public)
    corps = "".join(f'<section class="p{" c" if i == 0 else ""}">' + (f"<header><h2>{t}</h2></header>" if t else "") + f'<div class="k">{c}</div>' + (f"<footer>{html.escape(titre)}<span>{i + 1}</span></footer>" if i else "") + "</section>" for i, (t, c) in enumerate(P))
    vu = "body{background:#23272c;padding:24px 0}.p{margin:0 auto 24px;box-shadow:0 8px 30px #0007}@media print{body{background:none;padding:0}.p{margin:0;box-shadow:none}}" if ecran else ""
    return f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=880"><title>{html.escape(titre)}</title><style>
@page{{size:{w} {h};margin:0}}*{{box-sizing:border-box;margin:0;padding:0}}body{{font:10.5pt/1.45 "Segoe UI","Helvetica Neue",Arial,sans-serif;color:#24272b;-webkit-print-color-adjust:exact;print-color-adjust:exact;--c:{couleur};--l:#c3c8ce}}{vu}
.p{{width:{w};height:{h};background:#fff;padding:13mm 11mm 11mm 18mm;display:flex;flex-direction:column;overflow:hidden;break-after:page;position:relative}}.p:last-of-type{{break-after:auto}}
header h2{{font-size:25pt;font-weight:300;color:var(--c);letter-spacing:-.01em;line-height:1.1;margin-bottom:6mm}}.k{{flex:1;min-height:0;display:flex;flex-direction:column;gap:5mm}}footer{{display:flex;justify-content:space-between;font-size:8pt;color:#8a9097;padding-top:4mm}}
.cases+h3{{margin-top:3mm}}h3{{font-size:10.5pt;font-weight:600;color:var(--c);margin-bottom:1mm}}h4{{margin-top:1.5mm;font-size:9pt;font-weight:400;color:#686e75}}.lg i{{display:block;height:7.4mm;border-bottom:.25mm solid var(--l)}}.long i{{height:8.4mm}}.aide{{color:#686e75;font-size:9.5pt}}
.deux{{display:grid;grid-template-columns:1fr 1fr;gap:4mm 8mm}}.trois{{display:grid;grid-template-columns:repeat(3,1fr);gap:7mm}}.tete{{display:flex;gap:8mm}}.tete span{{flex:1;border-bottom:.25mm solid var(--l);padding-bottom:1mm;color:#686e75;font-size:9.5pt;height:8mm;display:flex;align-items:flex-end}}
table{{border-collapse:collapse;width:100%;table-layout:fixed}}th{{font-weight:600;color:var(--c);text-align:left;font-size:9.5pt;padding:1.2mm 2mm}}td{{border:.25mm solid var(--l);height:7.6mm;padding:0 2mm;font-size:9.5pt;vertical-align:middle}}
.mois td{{height:27mm}}.mois th{{font-size:9pt}}.sem td{{height:23.5mm;vertical-align:top;padding-top:2mm}}.haut td{{height:22mm;vertical-align:top;padding-top:2mm}}
.nuit td{{height:14mm;vertical-align:top;padding-top:1.5mm}}.gr th{{font-size:7pt;padding:0;text-align:center;font-weight:400;color:#686e75}}.gr td{{height:6.4mm;padding:0}}.gr th:first-child{{width:7mm}}.gr th:last-child{{width:12mm}}.hab th:first-child{{width:38mm;border-bottom:.25mm solid var(--l)}}.hab th:last-child{{width:auto}}.hab td{{height:10mm}}
.cases{{list-style:none}}.cases li{{padding:1.4mm 0 1.4mm 6.5mm;position:relative}}.cases li::before{{content:"";position:absolute;left:0;top:2.1mm;width:3.6mm;height:3.6mm;border:.35mm solid var(--c);border-radius:.8mm}}.cases.l li{{height:7.6mm;border-bottom:.25mm solid var(--l)}}
.ech{{display:flex;gap:4mm;margin-top:1mm}}.ech i{{width:8.5mm;height:8.5mm;border:.35mm solid var(--c);border-radius:50%;display:grid;place-items:center;font-style:normal;font-size:9pt}}.ch{{margin-bottom:3mm}}.obj{{flex:1}}
.mode{{padding-left:6mm;display:grid;gap:4mm;max-width:160mm}}.mode li::marker{{color:var(--c);font-weight:600}}.pts{{flex:1;background:radial-gradient(circle,#a9afb6 .28mm,transparent .32mm) 0 0/5mm 5mm}}.bas{{margin-top:auto}}
.c{{background:var(--c);color:#fff;padding:22mm 20mm}}.couv{{flex:1;display:flex;flex-direction:column}}.lune{{width:62mm;height:62mm;border-radius:50%;box-shadow:-13mm 9mm 0 0 #fff;margin:6mm 0 auto 26mm;transform:rotate(14deg)}}.couv h1{{font-size:44pt;font-weight:300;line-height:1.06;letter-spacing:-.02em;text-wrap:balance;overflow-wrap:anywhere}}.couv p{{font-size:16pt;margin:6mm 0 24mm;opacity:.88}}.nom{{display:flex;gap:10mm}}.nom span{{flex:2;border-top:.3mm solid #fff9;padding-top:2mm;font-size:10pt;opacity:.85}}.nom span+span{{flex:1}}
</style></head><body>{corps}</body></html>"""


def photos(titre, public, couleur):
    """Six images de vente 4:3 (1500 × 1125, sorties en double) ; les vraies pages du planner, aucune photo ni avis inventé."""
    e, P = html.escape, pages(titre, public)
    css = re.search(r"<style>(.*?)</style>", en_html(titre, public, couleur), re.S)[1].replace("@page{size:210mm 297mm;margin:0}", "")

    def feuille(i, h, style="", c=None):
        t, k = P[i]
        k = c or k
        z = h / 1122.5
        return (f'<div class="f" style="width:{793.7 * z:.0f}px;height:{h}px;{style}"><section class="p{" c" if i == 0 else ""}" style="transform:scale({z:.4f});transform-origin:0 0">' + (f"<header><h2>{t}</h2></header>" if t else "")
                + f'<div class="k">{k}</div>' + (f"<footer>{e(titre)}<span>{i + 1}</span></footer>" if i else "") + "</section></div>")
    # exemple rempli : quatre nuits de 19 h à 7 h, sommeil du matin, puis retour au rythme de jour
    ok = {j: range(14, 21) for j in (2, 3, 4, 9, 10, 11, 16, 17, 18, 23, 24, 25, 30, 31)}
    n = [0]

    def ligne(m):
        n[0] += 1
        r = ok.get(n[0], range(5, 13))
        return f"<tr><th>{n[0]}</th>" + "".join(f'<td{" class=x" if h in r else ""}></td>' for h in range(24)) + f"<td class=t>{len(r)} h</td></tr>"
    dodo = re.sub(r"<tr><th>\d+</th>(?:<td></td>){25}</tr>", ligne, P[5][1])
    ecrit = ["19 h à 7 h", "19 h à 7 h", "19 h à 7 h", "Repos", "Repos", "Sport, 18 h", "Repos"], ["Sieste à 15 h", "Lessive au réveil", "Courses en rentrant", "Dormir tôt", "Rendez-vous banque, 10 h", "Dîner chez Paul", "Préparer les repas"], ["8 h 15 à 15 h", "8 h 15 à 15 h", "8 h à 12 h", "22 h 30 à 7 h", "23 h à 7 h", "0 h à 8 h", "23 h à 8 h"]
    it = [iter(x) for x in ecrit]
    sem = re.sub(r"(<tr><td><b>\w+</b></td>)<td></td><td></td><td></td>", lambda m: m[1] + "".join(f"<td class=m>{next(i)}</td>" for i in it), P[3][1])
    V = [
        f'<div class="t1"><h1>{e(titre)}</h1><p>{e(public)}</p><b>{len(P)} pages à imprimer, sans date</b></div>' + feuille(3, 800, "right:338px;top:230px;rotate:-5deg", sem) + feuille(0, 890, "right:70px;top:110px;rotate:4deg"),
        '<h1 class="h">La semaine commence le soir</h1>' + feuille(3, 1240, "left:312px;top:176px", sem) + '<p class="etq">Exemple rempli</p>',
        '<h1 class="h">Votre sommeil du matin, d\'un seul bloc</h1>' + feuille(5, 1240, "left:312px;top:176px", dodo) + '<p class="etq">Exemple rempli</p>',
        f'<h1 class="h">{len(P)} pages utiles</h1><div class="gr6">' + "".join(feuille(i, 350, "position:relative") for i in (2, 3, 4, 5, 6, 7, 8, 9, 10, 11)) + "</div>",
        '<h1 class="h">Une fiche pour chaque garde</h1>' + feuille(4, 880, "left:96px;top:190px") + '<ul class="pt"><li>Heure par heure, de 18&nbsp;h à 7&nbsp;h</li><li>Ce qu\'il faut transmettre</li><li>Matériel et consignes</li><li>Votre énergie, de 1 à 5</li></ul>',
        '<h1 class="h">Ce que vous recevez</h1><div class="rec"><div>' + feuille(0, 560, "position:relative") + '<b>PDF A4</b></div><div>' + feuille(2, 528, "position:relative") + '<b>PDF Letter</b></div><ul class="pt r"><li>Fichiers à télécharger, aucun envoi postal</li><li>Imprimez autant de fois que vous voulez, pour vous</li><li>Sans date : commencez quand vous voulez</li><li>Peu d\'encre, marge pour les trous</li></ul></div>',
    ]
    return [f"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><style>{css}
html,body{{width:1500px;height:1125px;overflow:hidden;margin:0}}body{{position:relative;background:color-mix(in srgb,var(--c) {100 if i == 0 else 11}%,#fff);--c:{couleur}}}.f{{position:absolute;overflow:hidden;background:#fff;box-shadow:0 24px 60px #0000003d}}.f .p{{margin:0}}
{'.f .c{background:color-mix(in srgb,var(--c) 76%,#000)}' if i == 0 else ''}
.t1{{position:absolute;left:84px;top:0;bottom:0;width:455px;display:flex;flex-direction:column;justify-content:center;color:#fff}}.t1 h1{{font-size:76px;font-weight:300;line-height:1.03;letter-spacing:-.02em;text-wrap:balance}}.t1 p{{font-size:33px;line-height:1.3;margin:28px 0 44px;opacity:.9}}.t1 b{{font-size:29px;font-weight:600;line-height:1.3}}
.h{{position:absolute;left:84px;right:84px;top:58px;font-size:66px;font-weight:300;letter-spacing:-.02em;color:var(--c);text-align:center;line-height:1.1}}.etq{{position:absolute;right:0;bottom:44px;font-size:28px;background:var(--c);color:#fff;padding:12px 32px;border-radius:30px 0 0 30px}}
.x{{background:var(--c)}}.t{{font-size:7pt!important;text-align:center}}.m{{font:italic 12.5pt "Segoe Print","Bradley Hand","Comic Sans MS",cursive;color:#27406b;line-height:1.35}}
.gr6{{position:absolute;left:84px;right:84px;top:230px;display:grid;grid-template-columns:repeat(5,auto);justify-content:space-between;gap:44px 0}}.gr6 .f{{box-shadow:0 10px 26px #00000026}}
.pt{{position:absolute;left:800px;top:330px;width:610px;list-style:none;font-size:40px;line-height:1.25;color:#24272b}}.pt li{{padding:24px 0 24px 58px;position:relative}}.pt li::before{{content:"";position:absolute;left:0;top:33px;width:30px;height:15px;border:solid var(--c);border-width:0 0 6px 6px;rotate:-45deg}}
.rec{{position:absolute;left:84px;top:250px;display:flex;gap:36px;align-items:flex-end}}.rec b{{display:block;font-size:32px;color:var(--c);margin-top:22px;font-weight:600}}.pt.r{{left:880px;top:20px;width:470px;font-size:31px}}.pt.r li{{padding:16px 0 16px 52px}}.pt.r li::before{{top:23px}}
</style></head><body>{v}</body></html>""" for i, v in enumerate(V)]


def create_planner(title: str = "", audience: str = "", color: str = "bleu"):
    import docmaker, studio, threading
    titre, public = (title or "Mon planner de nuit").strip()[:48], (audience or "Pour celles et ceux qui travaillent la nuit").strip()[:70]
    c = COULEURS.get((color or "bleu").lower().strip(), "")
    if not c:
        return "Couleurs possibles : " + ", ".join(COULEURS) + "."
    nom = re.sub(r'[\\/:*?"<>|]+', " ", titre).strip() or "Planner"
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / f"{nom}.html"
    p.write_text(en_html(titre, public, c, ecran=True), encoding="utf-8")

    def suite():
        d = studio.ROOT / "PDF"
        d.mkdir(parents=True, exist_ok=True)
        for f in TAILLE:
            for _ in range(3):
                try:
                    if docmaker.imprime(en_html(titre, public, c, f), d / f"{nom} {f}.pdf"):
                        break
                except Exception as x:
                    print(f"[planner] PDF {f} : {type(x).__name__}", flush=True)
        try:
            studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
        except Exception as x:
            print(f"[planner] vignette : {type(x).__name__}", flush=True)
    threading.Thread(target=suite, daemon=True).start()
    n = len(pages(titre, public))
    return (f"Page créée : {p}\nPlanner de {n} pages, sans date, vendable toute l'année :\n- Mois, semaine qui commence le soir, fiche de nuit, sommeil de 18 h à 18 h.\n- Repas, courses, budget, habitudes, objectifs, notes, conditions d'usage.\n"
            "- Les deux PDF, A4 et Letter américain, arrivent dans quelques minutes dans le dossier PDF de Jarvis.\n- Autre version : « crée un planner de nuit pour infirmières en vert ».\nImprimez-le et servez-vous-en une semaine avant de le vendre.")


def planner_photos(title: str = "", audience: str = "", color: str = ""):
    """Six images de vente d'après la page du planner déjà créé, sinon les réglages donnés."""
    import studio, threading, visuel
    L = [p for p in studio.APPS.glob("*.html") if 'class="couv"' in p.read_text(encoding="utf-8", errors="replace")[:9000]] if studio.APPS.is_dir() else []
    p = next((x for x in L if title and x.stem.lower() == title.lower()), None) or (max(L, key=lambda x: x.stat().st_mtime) if L and not title else None)
    if not p and not title:
        return "Créez d'abord le planner : « crée un planner de nuit », puis redemandez les photos."
    t = p.read_text(encoding="utf-8") if p else ""
    c = re.search(r"--c:(#[0-9a-f]{6})", t)
    a = re.search(r'class="couv"><div class="lune"></div><h1>(.*?)</h1><p>(.*?)</p>', t)
    titre, public = (html.unescape(a[1]), html.unescape(a[2])) if a else (title[:48], audience[:70] or "Pour celles et ceux qui travaillent la nuit")
    couleur = COULEURS.get(color) or (c[1] if c else COULEURS["bleu"])
    nom = re.sub(r'[\\/:*?"<>|]+', " ", titre).strip()
    H, d = photos(titre, public, couleur), studio.ROOT / "Visuels"
    d.mkdir(parents=True, exist_ok=True)
    NOTE["etat"] = "en cours"

    def suite():
        from PIL import Image
        n = 0
        for i, h in enumerate(H, 1):
            q = d / f"{nom} vente {i}.png"
            for _ in range(2):
                if visuel.photo(h, "_vente", q):
                    Image.open(q).convert("RGB").save(q.with_suffix(".jpg"), quality=88, optimize=True)
                    q.unlink()
                    n += 1
                    break
        NOTE["etat"] = f"{n} sur {len(H)}"
        print(f"[planner] images de vente : {n} sur {len(H)}", flush=True)
        try:
            import wake
            wake.push("notice", text=f"Images de vente : {n} sur {len(H)} prêtes, dans Visuels.")
        except Exception:
            pass
    threading.Thread(target=suite, name="suite-photos", daemon=True).start()
    return (f"Je prépare six images de vente pour « {titre} », 3000 × 2250, format Etsy. Comptez quelques minutes, dossier Visuels de Jarvis.\n1. Couverture et semaine.\n2. Semaine remplie en exemple.\n3. Sommeil colorié en exemple.\n4. Dix pages d'un coup.\n5. Fiche de nuit.\n6. Ce que l'acheteur reçoit.\n"
            "Ajoutez une vraie photo de la page imprimée sur une table : c'est la plus convaincante.")


NOTE = {}
TAGS = ["planner de nuit", "travail de nuit", "agenda imprimable", "planning infirmière", "planner sans date", "suivi du sommeil", "planning 3x8", "planner PDF A4", "aide soignante", "budget mensuel", "repas de nuit", "organisation garde", "cadeau infirmière"]


def annonce(public="", prix=""):
    """Annonce Etsy complète, relue à la main : titre court, treize tags de vingt caractères au plus, description sans promesse inventée."""
    n, pour = len(pages("x", "x")), re.sub(r"(?i)^pour ", "", public or "").strip() or "celles et ceux qui travaillent la nuit"
    return (f"Annonce Etsy à copier :\n\n**Titre**\nPlanner de nuit à imprimer, PDF A4 et Letter, sans date, sommeil et gardes\n\n**Tags**\n" + ", ".join(TAGS) + "\n\n**Description**\n"
            f"Un planner pensé pour {pour}. La semaine commence le soir, et le sommeil du matin tient d'un seul bloc.\n\nCe que contiennent les {n} pages :\n- Mon mois, avec les nuits prévues\n- Ma semaine, du soir au matin\n- Ma nuit, heure par heure de 18 h à 7 h\n- Mon sommeil, une grille de 18 h à 18 h\n- Repas de nuit et courses\n- Budget, habitudes, objectifs\n- Notes et page à points\n\n"
            "Ce que vous recevez :\n- Un PDF au format A4\n- Un PDF au format Letter américain\n- Téléchargement immédiat après le paiement, aucun envoi postal\n\nPour l'imprimer : papier ordinaire, taille réelle, 100 %. La marge de gauche laisse la place des trous. Réimprimez les pages autant de fois que vous voulez.\n\n"
            "Usage personnel uniquement. Pas de revente ni de partage du fichier. Les couleurs changent un peu selon l'écran et l'imprimante.\n\nUne question ? Écrivez-moi, je réponds.\n\n"
            f"**Réglages de l'annonce**\n- Type : téléchargement numérique, créé par vous.\n- Prix conseillé : {prix or '6,90 €'}, et jamais sous 4 € à cause des frais.\n- Images : la couverture en premier, la photo du planner imprimé en deuxième.\n- Rétractation : Etsy la gère pour les fichiers, laissez leur texte.\n- Créé avec l'aide d'une IA : cochez-le si le formulaire le demande.")


def planner_listing(audience: str = "", price: str = ""):
    return annonce(audience, price)


def dit(m):
    from toolbox import plain
    q = plain(m.string)
    c = next((x for x in COULEURS if re.search(rf"\b{x}s?\b", q)), "bleu")
    import instant
    src = getattr(instant.SOURCE, "t", "") or m.string
    x = re.search(r"\bpour (?:les |des |un |une )?([^,.;:!?]{3,40}?)(?: en | de couleur| couleur |, |$|[.!?])", re.sub(r"(?i)\bpour (?:etsy|moi|ma boutique|vendre)\b", "", src), re.I)
    t = re.search(r"[«\"“]\s*([^»\"”]{3,48}?)\s*[»\"”]", src)
    r = create_planner(t[1] if t else "", "Pour " + x[1].strip() if x else "", c)
    import brain
    brain._cartes("create_planner", r)
    return r.split("\n", 1)[1]


SPECS = [("planner_listing", "Annonce Etsy complète et relue du planner de nuit : titre, tags, description.", {"type": "object", "properties": {"audience": {"type": "string"}, "price": {"type": "string"}}, "required": []}),
         ("planner_photos", "Six images de vente Etsy (3000 × 2250) du dernier planner de nuit créé.", {"type": "object", "properties": {"title": {"type": "string"}}, "required": []}),
         ("create_planner", "Planner PDF de nuit sans date, 14 pages, A4 et Letter, prêt à imprimer ou à vendre sur Etsy. title = titre de couverture, audience = public visé, color = " + ", ".join(COULEURS) + ".",
          {"type": "object", "properties": {"title": {"type": "string"}, "audience": {"type": "string"}, "color": {"type": "string", "enum": list(COULEURS)}}, "required": []})]
FUNCS = {"planner_listing": planner_listing, "create_planner": create_planner, "planner_photos": planner_photos}
DANGEROUS = set()
