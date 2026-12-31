"""Balade à moto en boucle : vraie route calculée, carte dessinée, étapes, essence, fichier GPX et lien Google Maps (31/12).
Avant, l'IA citait trois noms sans distance ni durée. Boucles préférées de l'utilisateur : clé « balades » de data/perso.json."""
import datetime, html, json, math, random, re, urllib.parse
import perso

NOM = "Ma-balade.html"
CAP = {"nord": 90, "sud": 270, "est": 0, "ouest": 180}
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__T__</title><style>
body{padding:26px 20px 60px}main{max-width:980px;width:100%;margin:0 auto;display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:22px 40px;align-items:start}h1{grid-column:1/-1;font-size:clamp(24px,5vw,36px);font-weight:500;line-height:1.15}
#c svg{display:block;width:100%;height:auto}#c .r{fill:none;stroke:var(--accent);stroke-width:4;stroke-linejoin:round;stroke-linecap:round;stroke-dasharray:1;stroke-dashoffset:1;animation:t 3.2s .2s ease-in-out forwards}@keyframes t{to{stroke-dashoffset:0}}#c circle{fill:var(--fond);stroke:var(--accent);stroke-width:3}#c .d{fill:var(--second);stroke:var(--second)}#c text{font:500 17px var(--texte);fill:var(--encre);paint-order:stroke;stroke:var(--fond);stroke-width:5px}
ol{list-style:none;padding:0;margin:0 0 20px}li{display:flex;justify-content:space-between;gap:14px;padding:11px 0;border-top:1px solid var(--trait)}li:first-child{border-top:0}li span{color:var(--doux);font-variant-numeric:tabular-nums;white-space:nowrap}.act{display:flex;flex-wrap:wrap;gap:10px;margin:4px 0 18px}.p{color:var(--doux);line-height:1.5}
@media(max-width:720px){main{grid-template-columns:minmax(0,1fr)}}@media(prefers-reduced-motion:reduce){#c .r{animation:none;stroke-dashoffset:0}}</style></head><body data-theme="nuit"><main><h1>__T__</h1><div id="c"></div><div><div id="n"></div><ol id="l"></ol><div class="act"><a class="bouton fort" id="g" target="_blank" rel="noopener">Ouvrir dans Google Maps</a><button id="x">Fichier GPX</button></div><p class="p">__N__</p></div></main><script>
const D=__D__,$=Kit.$,W=innerWidth<720?480:700,P=D.trace,la=P.map(p=>p[0]),lo=P.map(p=>p[1]),k=Math.cos((Math.min(...la)+Math.max(...la))/2*Math.PI/180),x0=Math.min(...lo),y1=Math.max(...la),l=(Math.max(...lo)-x0)*k||.01,h=y1-Math.min(...la)||.01,e=Math.min((W-270)/l,520/h),H=h*e+90,X=o=>(W-l*e)/2+(o-x0)*k*e,Y=a=>45+(y1-a)*e;
$("#c").innerHTML=`<svg viewBox="0 0 ${W} ${H.toFixed(0)}" role="img" aria-label="Tracé de la balade"><path class="r" pathLength="1" d="M${P.map(p=>X(p[1]).toFixed(1)+" "+Y(p[0]).toFixed(1)).join("L")}"/>${D.lieux.map((s,i)=>{const x=X(s[2]),y=Y(s[1]),g=x<W/2;return`<circle class="${i?"":"d"}" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="6"/><text x="${(x+(g?-13:13)).toFixed(1)}" y="${(y+6).toFixed(1)}" text-anchor="${g?"end":"start"}">${Kit.esc(s[0])}</text>`}).join("")}</svg>`;
Kit.chiffres("#n",D.chiffres);$("#l").replaceChildren(...D.etapes.map(s=>{const q=Kit.el("<li><b></b><span></span></li>");q.children[0].textContent=s[0];q.children[1].textContent=s[1];return q}));$("#g").href=D.maps;
$("#x").onclick=()=>Kit.telecharger("balade.gpx",'<?xml version="1.0" encoding="UTF-8"?>\\n<gpx version="1.1" creator="Jarvis" xmlns="http://www.topografix.com/GPX/1/1">\\n'+D.lieux.map(s=>`<wpt lat="${s[1]}" lon="${s[2]}"><name>${Kit.esc(s[0])}</name></wpt>`).join("\\n")+"\\n<trk><name>"+Kit.esc(document.title)+"</name><trkseg>"+P.map(p=>`<trkpt lat="${p[0]}" lon="${p[1]}"/>`).join("")+"</trkseg></trk>\\n</gpx>","application/gpx+xml");
// l'orbe de Jarvis dessine le même tracé
if(parent!==window)parent.postMessage({trace:P.filter((_,i)=>i%Math.ceil(P.length/160)===0).map(p=>[+((p[1]-x0)*k/Math.max(l,h)).toFixed(4),+((y1-p[0])/Math.max(l,h)).toFixed(4)])},"*");
</script></body></html>"""


def _d(s):
    m = round(s / 60)
    return f"{m // 60} h {m % 60:02d}" if m >= 60 else f"{m} min"


def boucle(lat, lon, km, cap=None):
    """Quatre communes sur un cercle qui passe par la maison (geo.api.gouv.fr)."""
    import pratique
    a, r, L = math.radians(random.choice([0, 60, 120, 180, 240, 300]) if cap is None else cap), km / 1.3 / 6.2832, []
    for t in (1.1, 2.4, 3.9, 5.2):      # angle parcouru sur le cercle depuis la maison
        x, y = r * (math.cos(a) - math.cos(a + t)), r * (math.sin(a) - math.sin(a + t))
        try:
            c = pratique._get("https://geo.api.gouv.fr/communes", lat=round(lat + y / 111.2, 4), lon=round(lon + x / 111.2 / math.cos(math.radians(lat)), 4), fields="nom,centre").json()
        except Exception:
            c = []
        if c and c[0]["nom"] not in [l[0] for l in L]:
            o, n = c[0]["centre"]["coordinates"]
            L.append([c[0]["nom"], n, o])
    return L


def ride_page(stops=None, km=0, direction="", vehicle="moto"):
    import httpx, pratique, proactive, routes, studio, threading
    dep = [proactive.CITY, float(proactive.LAT), float(proactive.LON)]
    titre, km = "", float(km or 0)
    km = min(500, max(40, km)) if km else 0
    if stops:
        L = []
        for s in stops[:8]:
            try:
                a, o, _ = routes._geo(str(s))
            except Exception:
                return f"Lieu introuvable : {s}. Précisez la commune."
            L.append([str(s).strip()[:40], a, o])
    else:
        fav = [b for b in perso.get("balades", []) if len(b.get("etapes", [])) >= 2]
        if fav and not km and not direction:
            b = random.choice(fav); titre, L = b["nom"], [list(e) for e in b["etapes"]]
        else:
            L = boucle(dep[1], dep[2], km or 170, CAP.get(direction))
    if not L:
        return "Je n'ai pas trouvé d'étapes. Donnez-moi deux ou trois villes à traverser."
    lieux = [dep] + L
    x = routes.sans_autoroute([(a, o) for _, a, o in lieux + [dep]])
    if x:
        T = x["trace"]; pas = max(1, len(T) // 900)
        r = {"legs": x["legs"], "distance": x["distance"], "duration": x["duration"] / 1.1}
        trace = [[round(a, 5), round(o, 5)] for a, o in T[::pas] + T[-1:]]
        auto = ["prévue"] if x["autoroute"] else []
    pts = "" if x else ";".join(f"{o},{a}" for _, a, o in lieux + [dep])
    try:
        r = r if x else httpx.get(routes.OSRM["driving"] + pts, params={"overview": "simplified", "geometries": "geojson", "steps": "true"}, headers=routes.UA, timeout=25).json()["routes"][0]
    except Exception as e:
        return f"Calcul de la balade indisponible ({type(e).__name__}). Réessayez dans un moment."
    trace = trace if x else [[round(a, 5), round(o, 5)] for o, a in r["geometry"]["coordinates"]]
    auto = auto if x else sorted({s.get("ref", "").split(";")[0].strip() for g in r["legs"] for s in g["steps"] if re.match(r"A ?\d", s.get("ref") or "") and s["distance"] > 1500})
    total, roule = r["distance"] / 1000, r["duration"] * 1.1
    v = pratique.vehicule(vehicle) or pratique.vehicule("moto")
    f = lambda x, n=0: f"{x:.{n}f}".replace(".", ",")
    hiver = datetime.date.today().month in (11, 12, 1, 2)
    h0 = 9.5 if hiver else 10
    fin = h0 + roule / 3600 + 1.75
    hh = lambda x: f"{int(x)} h {int(x % 1 * 60) // 15 * 15:02d}"
    noms = [l[0] for l in lieux]
    et = [[f"{a} → {b}", f"{g['distance'] / 1000:.0f} km, {_d(g['duration'] * (1 if x else 1.1))}"] for a, b, g in zip(noms, noms[1:] + [dep[0]], r["legs"])]
    titre = titre or "Boucle par " + ", ".join(noms[1:-1]) + (" et " if len(noms) > 2 else "") + noms[-1]
    ch = [["kilomètres", f"{total:.0f}"], ["de route", _d(roule)]] + ([["litres d'essence", f(total * v[2] / 100, 1)]] if v else [])
    N = [f"Départ {hh(h0)}, retour vers {hh(fin)} avec 1 h 45 de pauses."]
    if v and total > v[1] / v[2] * 100 * .8:
        N.append("Un plein ne suffit pas : prévoyez une station à mi-chemin.")
    if hiver:
        N.append("En hiver, visez un retour avant 17 h : verglas possible à l'ombre et nuit tôt." if fin <= 17 else "Trop long pour une journée d'hiver : la nuit tombe vers 17 h. Demandez une boucle de 100 km.")
    if auto:
        N.append("Un passage prend l'autoroute" + ("" if x else " " + ", ".join(auto)) + " : activez « éviter les autoroutes » dans Google Maps.")
    else:
        N.append("Calculée sans autoroute. Activez aussi « éviter les autoroutes » dans Google Maps, sinon il peut changer le trajet.")
    maps = "https://www.google.com/maps/dir/?api=1&" + urllib.parse.urlencode({"origin": dep[0], "destination": dep[0], "waypoints": "|".join(noms[1:]), "travelmode": "driving"})
    D = {"trace": trace, "lieux": lieux, "etapes": et, "chiffres": ch, "maps": maps}
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__T__", html.escape(titre)).replace("__N__", html.escape(" ".join(N))).replace("__D__", json.dumps(D, ensure_ascii=False).replace("</", "<\\/"))), encoding="utf-8")
    threading.Thread(target=lambda: studio.vignette(p, studio.APERCUS / f"{p.stem}.png"), daemon=True).start()
    return (f"Page créée : {p}\n{titre} : {total:.0f} km, {_d(roule)} de route.\n" + "\n".join(f"{i}. {a} : {b}" for i, (a, b) in enumerate(et, 1)) + "\n" + "\n".join("- " + n for n in N)
            + "\nLa carte est à l'écran, avec le lien Google Maps et le fichier GPX. Vérifiez la météo du jour avant de partir.")


def dit(m):
    import brain, instant
    q = m.string
    dit = str(getattr(instant.SOURCE, "t", "") or q)      # la phrase telle qu'écrite : ses virgules séparent les villes
    x = re.search(r"\b(?:par|via)\s+(?!jour|semaine|le |la |les |une? )(.+?)[ .!?]*$", dit, re.I)
    S = [s.strip(" .!?") for s in re.split(r",| et | puis ", re.sub(r"\s(?:en|d'une?|sur|à|dans|avec|au départ|samedi|dimanche|demain)\s.*", "", x[1], flags=re.I)) if len(s.strip()) > 2] if x else []
    k = re.search(r"\b(\d{2,3}) ?(?:km|kilometres)\b", q)
    if k:
        S = [s for s in S if not re.search(r"\d", s)]
    d = re.search(r"\b(?:au|vers le|vers l'|cote|plein|direction) ?(nord|sud|est|ouest)\b", q)
    r = ride_page([] if d else S, int(k[1]) if k else 90 if re.search(r"demi[ -]journee|matinee|apres-midi|courte|petite", q) else 0, d[1] if d else "")
    if r.startswith("Page créée : "):
        brain._cartes("ride_page", r)
        return r.split("\n", 1)[1]
    return r


SPECS = [("ride_page", "Prépare une balade à moto en boucle depuis chez lui : carte, étapes, kilomètres, durée, essence, GPX, lien Google Maps. Sans étapes données, Jarvis les choisit.",
          {"type": "object", "properties": {"stops": {"type": "array", "items": {"type": "string"}, "description": "Villes à traverser, seulement s'il les a dites"}, "km": {"type": "number"}, "direction": {"type": "string", "enum": list(CAP)}}, "required": []})]
FUNCS = {"ride_page": ride_page}
DANGEROUS = set()
