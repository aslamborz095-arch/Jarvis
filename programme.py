"""Programme sur plusieurs semaines (révision, course, écriture, travaux) : séances datées à cocher, avance ou retard. « Sur 3 semaines » ne donnait que la première (29/12)."""
import datetime, html, json, re

JOURS = "lundi mardi mercredi jeudi vendredi samedi dimanche".split()
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__T__</title><style>
body{padding:24px 20px 60px}main{max-width:820px}h1{font-size:clamp(24px,4vw,30px);line-height:1.2;margin-bottom:16px}.etat-g{font:600 clamp(30px,7vw,44px)/1.1 var(--titre);letter-spacing:-.02em;font-variant-numeric:tabular-nums}.dit{color:var(--doux);margin:6px 0 14px}.dit b{color:var(--encre);font-weight:600}
.jauge{height:10px;margin-bottom:14px}.dep{display:flex;align-items:center;gap:12px;color:var(--doux);font-size:15px}.dep input{width:auto}h2{font-size:19px;margin:30px 0 2px}h2+p{color:var(--doux);font-size:15px;margin-bottom:6px}
.s{font-weight:400;font-size:16px;color:var(--encre);display:grid;grid-template-columns:34px 108px minmax(0,1fr) auto;gap:4px 12px;align-items:start;padding:13px 0;border-top:1px solid var(--trait);cursor:pointer}.s input{width:22px;min-height:22px;height:22px;padding:0;margin:1px 0 0;accent-color:var(--accent);cursor:pointer}.s time{color:var(--doux);font-size:15px;line-height:24px}.s b{font-weight:600}.s p{color:var(--doux);font-size:15px}.s .du{color:var(--doux);font-size:14px;line-height:24px;white-space:nowrap}
.s.ok b,.s.ok p{opacity:.5;text-decoration:line-through}.s.auj time{color:var(--accent);font-weight:600}.s.tard time{color:var(--second)}@media(max-width:560px){.s{grid-template-columns:30px minmax(0,1fr) auto}.s time{grid-column:2/4}.s>div{grid-column:2}.s .du{grid-column:3}}@media print{.dep{display:none}h2{break-after:avoid}.s{break-inside:avoid}}
</style></head><body data-theme="nuit"><main><h1>__T__</h1><div class="etat-g" id="n"></div><p class="dit" id="d"></p><div class="jauge"><i id="j"></i></div><label class="dep">Début <input type="date" id="q"></label><div id="v"></div></main><script>
const S=__S__,d=Kit.memo("programme",{q:"__Q__",f:[]}),$=s=>document.querySelector(s),J=864e5,t0=x=>Math.round(new Date(x+"T12:00").getTime()/J),el=(t,x,c)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;if(c)e.className=c;return e};
const lundi=q=>{const u=new Date(q+"T12:00");return t0(q)-(u.getDay()+6)%7},jour=(s,x)=>lundi(d.v.q)+s*7+x.j,T=S.flatMap((w,s)=>w.x.map((x,i)=>({x,s,k:s+"-"+i})));
const date=n=>new Date(n*J).toLocaleDateString("fr-FR",{weekday:"short",day:"numeric",month:"short"});
function montre(){const h=t0(Kit.auj()),F=new Set(d.v.f),n=T.filter(t=>F.has(t.k)).length,du=T.filter(t=>jour(t.s,t.x)<h&&!F.has(t.k)).length,pro=T.find(t=>!F.has(t.k));
 $("#n").textContent=n+" séance"+(n>1?"s":"")+" sur "+T.length;$("#j").style.width=n/T.length*100+"%";const D=$("#d");D.replaceChildren();
 if(!pro)D.append(el("b","Programme terminé. Bravo."));else{D.append(du?el("b",du+" en retard. "):"Dans les temps. ","Prochaine : ",el("b",pro.x.t),", "+date(jour(pro.s,pro.x)).replace(/\.?$/,"."))}
 $("#v").replaceChildren(...S.flatMap((w,s)=>{const b=[el("h2","Semaine "+(s+1)+(w.t?" : "+w.t:"")),el("p",w.o||"")];if(!w.o)b.pop();return[...b,...w.x.map((x,i)=>{const k=s+"-"+i,z=jour(s,x),l=el("label",null,"s"+(F.has(k)?" ok":"")+(z===h?" auj":z<h&&!F.has(k)?" tard":"")),c=el("input"),q=el("div");c.type="checkbox";c.checked=F.has(k);c.onchange=()=>{d.v.f=c.checked?[...d.v.f,k]:d.v.f.filter(y=>y!==k);d.garder();montre()};q.append(el("b",x.t));if(x.e)q.append(el("p",x.e));l.append(c,el("time",z===h?"Aujourd'hui":date(z)),q,el("span",x.m?(x.m<60?x.m+" min":Math.floor(x.m/60)+" h"+(x.m%60?" "+String(x.m%60).padStart(2,"0"):"")):"","du"));return l})]}))}
$("#q").value=d.v.q;$("#q").onchange=e=>{if(e.target.value){d.v.q=e.target.value;d.garder();montre()}};montre();
</script></body></html>"""


def lit(weeks):
    from toolbox import plain
    if isinstance(weeks, str):
        try:
            weeks = json.loads(weeks)
        except ValueError:
            return "Semaines illisibles : liste d'objets attendue."
    t = lambda x, n: re.sub(r"\s+", " ", re.sub(r"\*\*", "", str(x or ""))).strip()[:n]
    out = []
    for w in weeks or []:
        xs = []
        for x in (w or {}).get("sessions") or []:
            j = next((i for i, n in enumerate(JOURS) if plain(str(x.get("jour", ""))).strip().startswith(n[:3])), None)
            if j is None or not t(x.get("titre"), 90):
                return "Chaque séance a un jour (lundi à dimanche) et un titre."
            m = re.search(r"\d+", str(x.get("minutes") or ""))
            xs.append({"j": j, "t": t(x["titre"], 90), "e": re.sub(r"\s*\(\d+ ?(?:min|minutes|h)\)", "", t(x.get("detail"), 200)), "m": min(480, int(m[0])) if m else 0})
        if xs:
            out.append({"t": t(w.get("theme"), 70), "o": t(w.get("objectif"), 140), "x": sorted(xs, key=lambda x: x["j"])})
    return out if out else "Il faut au moins une semaine avec des séances."


def voulu(message):
    """« sur 3 semaines », « en deux mois » → nombre de semaines, ou 0."""
    from instant import digits
    from toolbox import plain
    q = digits(plain(message or ""))
    m = re.search(r"\b(\d{1,2}|un|une|deux|trois|quatre|six|huit|dix|douze) (semaines|mois)\b", q)
    if not m:
        return 0
    n = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "six": 6, "huit": 8, "dix": 10, "douze": 12}.get(m[1]) or int(m[1])
    return n * 4 if m[2] == "mois" else n


def create_program(title: str, weeks: list, start: str = ""):
    import creator, mentale, studio, time
    from toolbox import plain
    w = lit(weeks)
    if isinstance(w, str):
        return w
    n = voulu(getattr(creator.CONNU, "q", "") if getattr(creator.CONNU, "t", "") else "")
    if n and n <= 16 and len(w) < n:
        return f"Refusé : l'utilisateur veut {n} semaines, il y en a {len(w)}. Écris-les toutes et rappelle l'outil."
    if (faute := mentale.accents(title + " " + " ".join(x["t"] + " " + x["e"] for s in w for x in s["x"]))):
        return faute
    a = datetime.date.today()
    try:
        q = datetime.date.fromisoformat(str(start)[:10])
        if q < a - datetime.timedelta(7) or getattr(creator.CONNU, "t", "") and not re.search(r"\b(?:lundi|mardi|mercredi|jeudi|vendredi|samedi|dimanche|demain|aujourd|debut|commen|partir|janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre)", plain(creator.CONNU.q)):      # l'IA donnait le 5 janvier de l'année passée (29/12)
            raise ValueError
    except ValueError:
        q = a + datetime.timedelta((7 - a.weekday()) % 7)      # lundi prochain, ou aujourd'hui si c'est lundi
    titre = title.strip()[:90] or "Mon programme"
    page = PAGE.replace("__T__", html.escape(titre)).replace("__Q__", str(q)).replace("__S__", json.dumps(w, ensure_ascii=False).replace("<", "\\u003c"))
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / f"{creator._slug('Programme ' + titre)[:55]}-{time.strftime('%Y%m%d-%H%M%S')}.html"
    p.write_text(studio.avec_kit(page), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[programme] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}\nDébut le {q.day}/{q.month:02d}, modifiable dans la page. Cochez chaque séance faite."


S = {"type": "string"}
SPECS = [("create_program", "Crée un programme sur plusieurs semaines, séances datées à cocher, avec avance ou retard : révisions, reprise du sport, écriture, projet. À utiliser dès que la demande couvre deux semaines ou plus. Toutes les semaines demandées, avec une progression réelle. Séances courtes et précises : ce qu'on fait et combien (« 20 questions sur le classement des ERP », « 25 min en aisance »), jamais « Module 1 » ni « révisions ciblées ». "
          "Travail de nuit : au plus 4 ou 5 séances par semaine, au moins deux jours sans rien. Révision : relire les erreurs, puis un examen blanc à la fin. Sport : jamais deux séances dures de suite. Pas de programme de régime ou de poids.",
          {"type": "object", "properties": {"title": S, "start": {"type": "string", "description": "AAAA-MM-JJ, seulement si l'utilisateur donne une date"}, "weeks": {"type": "array", "items": {"type": "object", "properties": {"theme": S, "objectif": S,
              "sessions": {"type": "array", "items": {"type": "object", "properties": {"jour": S, "titre": S, "detail": S, "minutes": {"type": "integer"}}, "required": ["jour", "titre", "minutes"]}}}, "required": ["theme", "sessions"]}}}, "required": ["title", "weeks"]})]
FUNCS = {"create_program": create_program}
DANGEROUS = set()
