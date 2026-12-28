"""Suivi d'objectif chiffré (épargne, pages écrites, kilomètres, ventes) : page fixe, données gardées, rythme calculé. Sans code écrit par l'IA."""
import datetime, html, json, re

UNITES = {"euro": "€", "euros": "€", "eur": "€", "€": "€", "franc": "CHF", "francs": "CHF", "chf": "CHF"}

PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__T__</title><style>
body{padding:24px 20px 60px}main{max-width:760px}h1{font-size:clamp(22px,4vw,28px);line-height:1.25;margin-bottom:18px}.gros{font:600 clamp(38px,9vw,60px)/1.05 var(--titre);letter-spacing:-.02em;font-variant-numeric:tabular-nums}.gros small{font:400 18px var(--texte);letter-spacing:0;margin-left:8px}
.jauge{margin:16px 0 8px;height:10px}.dit{margin-bottom:24px;color:var(--doux)}.dit b{color:var(--encre);font-weight:600}.faits{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:16px 24px;margin-bottom:24px}.faits b{display:block;font:600 21px/1.3 var(--titre);font-variant-numeric:tabular-nums}.faits span{color:var(--doux);font-size:14px}
form{display:grid;grid-template-columns:1fr 1fr 1.4fr auto;gap:10px;margin-bottom:26px}form input{min-width:0}@media(max-width:560px){form{grid-template-columns:1fr 1fr}form .note,form button{grid-column:1/-1}}
svg{display:block;width:100%;height:auto;margin-bottom:22px}svg text{font:13px var(--texte);fill:var(--doux)}.v{list-style:none;padding:0}.v li{display:flex;gap:14px;align-items:center;border-top:1px solid var(--trait);min-height:48px}.v li:first-child{border-top:0}.v b{font-weight:600;font-variant-numeric:tabular-nums;min-width:92px}.v span{flex:1;min-width:0}.v time{color:var(--doux);font-size:14px}.v button{padding:0 10px;min-height:40px}
</style></head><body data-theme="nuit"><main><h1>__T__</h1><div class="gros"><span id="s"></span><small id="b"></small></div><div class="jauge"><i id="j"></i></div><p class="dit" id="d"></p><div class="faits" id="f"></div>
<form><input id="m" inputmode="decimal" required placeholder="Montant" aria-label="Montant"><input id="q" type="date" required aria-label="Date"><input id="n" class="note" maxlength="60" placeholder="Note" aria-label="Note"><button class="fort">Ajouter</button></form><div id="g"></div><ul class="v" id="v"></ul></main><script>
const C=__C__,d=Kit.memo("objectif",{v:[]}),$=s=>document.querySelector(s),J=864e5,jour=x=>Math.round(new Date(x+"T12:00").getTime()/J),auj=()=>Kit.auj(),el=(t,x)=>{const e=document.createElement(t);if(x!=null)e.textContent=x;return e};
const F=C.u==="€"||C.u==="CHF"?"À mettre":"À faire";const nb=x=>x.toLocaleString("fr-FR",{maximumFractionDigits:Math.abs(x)<100&&x%1?2:0})+" "+C.u,court=x=>new Date(x*J).toLocaleDateString("fr-FR",{day:"numeric",month:"short"});$("#q").value=auj();if(C.u!=="€"&&C.u!=="CHF")$("#m").placeholder="Nombre";
function montre(){const V=[...d.v.v].sort((a,b)=>a.q<b.q?-1:1),s=V.reduce((a,x)=>a+x.m,0),r=Math.max(0,C.t-s),a=jour(C.a),z=jour(C.z),h=jour(auj()),reste=Math.max(0,z-h),prevu=C.t*Math.min(1,Math.max(0,(h-a)/(z-a))),e=s-prevu;
 $("#s").textContent=nb(s);$("#b").textContent="sur "+nb(C.t);$("#j").style.width=Math.min(100,Math.max(0,s/C.t*100))+"%";
 const D=$("#d");D.replaceChildren();if(!r)D.append(el("b","Objectif atteint."));else if(!reste)D.append("Échéance passée. Il manque ",el("b",nb(r)),".");else if(Math.abs(e)<C.t*.01)D.append("Vous êtes dans les temps.");else D.append(e>0?"En avance de ":"En retard de ",el("b",nb(Math.abs(e)))," sur le rythme prévu.");
 $("#f").replaceChildren(...[["Reste",nb(r)],[F+" par semaine",r&&reste?nb(Math.ceil(r/Math.max(1,reste/7))):"–"],[F+" par mois",r&&reste?nb(Math.ceil(r/Math.max(1,(M=>M(z)-M(h))(x=>{const y=new Date(x*J);return y.getUTCFullYear()*12+y.getUTCMonth()+y.getUTCDate()/30.4}))-1e-6)):"–"],["Échéance",new Date(C.z+"T12:00").toLocaleDateString("fr-FR",{day:"numeric",month:"long",year:"numeric"})]].map(([k,v])=>{const x=el("div");x.append(el("b",v),el("span",k));return x}));
 const W=700,H=210,X=q=>8+(Math.min(z,Math.max(a,q))-a)/(z-a)*(W-16),Y=v=>H-30-Math.max(0,v)/Math.max(C.t,s)*(H-56);let c=0,p=`M${X(a)} ${Y(0)}`;V.forEach(x=>{const u=X(jour(x.q));p+=`L${u} ${Y(c)}`;c+=x.m;p+=`L${u} ${Y(c)}`});p+=`L${X(h)} ${Y(c)}`;
 $("#g").innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Progression et rythme prévu"><path d="M8 ${Y(0)}H${W-8}" stroke="var(--trait)"/><path d="M${X(a)} ${Y(0)}L${X(z)} ${Y(C.t)}" stroke="var(--doux)" stroke-dasharray="5 6" fill="none" stroke-width="1.5"/><path d="${p}" stroke="var(--accent)" stroke-width="2.5" fill="none" stroke-linejoin="round"/><circle cx="${X(h)}" cy="${Y(c)}" r="5" fill="var(--accent)"/><text x="8" y="${H-8}">${court(a)}</text><text x="${W-8}" y="${H-8}" text-anchor="end">${court(z)}</text><text x="${W-8}" y="${Y(C.t)-9}" text-anchor="end">Rythme prévu</text></svg>`;
 $("#v").replaceChildren(...V.reverse().map(x=>{const l=el("li"),b=el("button","Retirer");b.className="nu";b.onclick=()=>{const o=d.v.v;d.v.v=o.filter(y=>y!==x);d.garder();montre();Kit.mot("Retiré","Annuler",()=>{d.v.v=o;d.garder();montre()})};l.append(el("b",(x.m>0?"+ ":"− ")+nb(Math.abs(x.m))),el("span",x.n||""),el("time",court(jour(x.q))),b);return l}))}
$("form").onsubmit=e=>{e.preventDefault();const m=parseFloat($("#m").value.replace(/\\s/g,"").replace(",","."));if(!m||!isFinite(m)){Kit.mot("Montant illisible");return}d.v.v=[...d.v.v,{m,q:$("#q").value||auj(),n:$("#n").value.trim()}];d.garder();$("#m").value=$("#n").value="";montre();$("#m").focus({preventScroll:true})};montre();
</script></body></html>"""


def mois(d, n):
    a, m = divmod(d.month - 1 + n, 12)
    for j in (d.day, 30, 29, 28):
        try:
            return d.replace(year=d.year + a, month=m + 1, day=j)
        except ValueError:
            pass


def create_goal(title: str, target: float, unit: str = "€", deadline: str = "", start: float = 0):
    import creator, mentale, studio, time
    try:
        t, s, z = float(target), float(start or 0), datetime.date.fromisoformat(str(deadline)[:10])
    except (TypeError, ValueError):
        return "Illisible : objectif en nombre, échéance au format AAAA-MM-JJ. Demande ce qui manque."
    a = datetime.date.today()
    if t <= 0 or s >= t or not 6 < (z - a).days < 3660:
        return "L'objectif doit dépasser le départ, et l'échéance être dans une semaine à dix ans."
    if (faute := mentale.accents(title)):
        return faute
    titre, u = title.strip()[:80] or "Mon objectif", UNITES.get(str(unit).strip().lower(), str(unit).strip()[:14] or "€")
    page = PAGE.replace("__T__", html.escape(titre)).replace("__C__", json.dumps({"t": t, "u": u, "a": str(a), "z": str(z)}, ensure_ascii=False).replace("<", "\\u003c"))
    if s:
        page = page.replace('"objectif",{v:[]}', '"objectif",{v:[{m:%s,q:"%s",n:"Départ"}]}' % (json.dumps(s), a))
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / f"{creator._slug('Objectif ' + titre)[:55]}-{time.strftime('%Y%m%d-%H%M%S')}.html"
    p.write_text(studio.avec_kit(page), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[objectif] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def lit(q):
    """« économiser 3000 euros en six mois » → (3000, '€', échéance, 'six mois')."""
    mots = dict(zip("deux trois quatre cinq six sept huit neuf dix onze douze quinze dix-huit vingt-quatre".split(), (2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 18, 24)))
    q = re.sub(r"\b(" + "|".join(sorted(mots, key=len, reverse=True)) + r")(?= (?:semaines|mois|ans)\b)", lambda m: str(mots[m[1]]), q)
    q = re.sub(r"(?<=\d)[ \u202f\xa0](?=\d{3}\b)", "", q)
    m = re.search(r"\b(\d+(?:[.,]\d+)?) ?(€|euros?|eur|francs?|chf)(?![a-z])", q)
    n = re.search(r"\b(?:en|dans|sur|d'ici) (\d+|un|une) (semaines?|mois|ans?)\b", q)
    if not m or not n:
        return None
    v, k, a = float(m[1].replace(",", ".")), 1 if n[1] in ("un", "une") else int(n[1]), datetime.date.today()
    if not (10 <= v <= 1e7 and 1 <= k <= 120):
        return None
    z = a + datetime.timedelta(weeks=k) if n[2].startswith("sem") else mois(a, k * (12 if n[2].startswith("an") else 1))
    return v, UNITES[m[2]], z, f"{k} {n[2]}"


def _n(x):
    return f"{x:,.0f}".replace(",", " ")


def conseil(m):
    """Le calcul d'abord, puis une méthode qui tient."""
    x = lit(m.string)
    if not x:
        return None
    v, u, z, duree = x
    j = (z - datetime.date.today()).days
    if j < 14:
        return None
    a = datetime.date.today()
    nm = (z.year - a.year) * 12 + z.month - a.month + (z.day - a.day) / 30.4
    par_mois, par_sem = -(-v // nm), -(-v // (j / 7))
    return (f"{_n(v)} {u} en {duree} : {_n(par_mois)} {u} par mois, soit {_n(par_sem)} {u} par semaine.\n1. Virement automatique de {_n(par_mois)} {u} le lendemain de la paie, vers un livret séparé. Le reste seulement est à dépenser.\n"
            f"2. Relevez vos trois derniers mois de compte : abonnements oubliés, livraisons, achats en ligne. Coupez d'abord les dépenses répétées.\n3. Renégociez ou comparez assurance, téléphone et internet : effet dès le mois suivant.\n"
            f"4. Heures en plus, ventes d'objets : tout va directement sur le livret.\n5. Gardez une petite réserve pour l'imprévu, sinon le livret sert de découvert.\n6. Trop élevé ? Doublez la durée : {_n(-(-v // (nm * 2)))} {u} par mois.\n\nDites « fais un suivi d'épargne de {_n(v)} {'euros' if u == '€' else 'francs'} en {duree} » : je crée la page avec votre avance ou votre retard.")


def suivi(m):
    x = lit(m.string)
    if not x:
        return None
    import brain
    r = create_goal(f"Épargner {_n(x[0])} {x[1]}", x[0], x[1], str(x[2]))
    brain._cartes("create_goal", r)
    f = brain.fichier_cree(r)
    return f + " Ajoutez chaque versement, le rythme se recalcule." if f else r


S = {"type": "string"}
SPECS = [("create_goal", "Crée le suivi d'un objectif chiffré avec échéance (épargne, pages d'un roman, kilomètres, ventes, séances) : progression, avance ou retard, rythme à tenir, historique. Jamais pour le poids, l'alimentation ou le corps. Objectif et échéance donnés par l'utilisateur, sinon demande-les.",
          {"type": "object", "properties": {"title": S, "target": {"type": "number"}, "unit": {"type": "string", "description": "€, CHF, pages, km, ventes…"}, "deadline": {"type": "string", "description": "AAAA-MM-JJ"}, "start": {"type": "number", "description": "Déjà fait, 0 si non dit"}}, "required": ["title", "target", "unit", "deadline"]})]
FUNCS = {"create_goal": create_goal}
DANGEROUS = set()
