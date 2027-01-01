"""Revenus possibles sur l'année : salaire, séances, ventes, mois par mois. Calculé, sans IA (01/01/2027).
Avant, l'IA rendait un tableau vide, coupé au mois de juin."""
import datetime, json, re

NOM = "Mes-revenus-possibles.html"
# clé, nom, unité, ce qui reste par unité (net de frais et d'environ 25 % de cotisations), début, décembre
SRC = [["salaire", "Salaire net", "par mois", 0, 1, 1], ["seances", "Coaching", "séances par mois", 26, 8, 26], ["planner", "Planners sur Etsy", "ventes par mois", 3.9, 2, 20], ["ebook", "Ebooks", "ventes par mois", 2.4, 3, 15]]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Revenus possibles __A__</title><style>
body{padding:24px 20px 60px}main{max-width:1000px;width:100%;margin:0 auto}h1{font-size:clamp(20px,3.6vw,26px);font-weight:500;color:var(--doux);margin-bottom:4px}#t{font:600 clamp(44px,10vw,76px)/1 var(--titre);letter-spacing:-.03em;font-variant-numeric:tabular-nums}#s{color:var(--doux);line-height:1.5;margin:10px 0 20px;max-width:62ch}
#g svg{display:block;width:100%;height:auto;overflow:visible}#g text{font:500 13px var(--texte);fill:var(--doux);font-variant-numeric:tabular-nums}#g rect{transition:y .35s,height .35s}.leg{display:flex;flex-wrap:wrap;gap:6px 20px;margin:12px 0 26px;font-size:15px}.leg i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:7px}.leg b{font-variant-numeric:tabular-nums;font-weight:600}
.l{display:grid;grid-template-columns:minmax(130px,1.2fr) repeat(3,minmax(0,1fr));gap:6px 14px;align-items:end;padding:14px 0;border-top:1px solid var(--trait)}.l strong{font-weight:500;align-self:center}.l small{display:block;color:var(--doux);font-size:13px}.l label{font-size:13px;color:var(--doux)}.l input{width:100%;margin-top:4px;font-variant-numeric:tabular-nums}.p{color:var(--doux);line-height:1.5;margin-top:18px}
@media(max-width:620px){.l{grid-template-columns:repeat(3,minmax(0,1fr))}.l strong{grid-column:1/-1}}@media(prefers-reduced-motion:reduce){#g rect{transition:none}}</style></head><body data-theme="nuit"><main><h1>Revenus possibles en __A__</h1><div id="t" role="status"></div><p id="s"></p><div id="g"></div><div class="leg" id="l"></div><div id="f"></div>
<p class="p">Ce sont vos hypothèses, pas une promesse. Coaching et ventes : montants après frais et environ 25 % de cotisations, avant impôt et trajets. Changez chaque chiffre, tout se recalcule et reste enregistré.</p></main><script>
const A=__A__,M="janv. févr. mars avr. mai juin juil. août sept. oct. nov. déc.".split(" "),COUL=["#3987e5","#199e70","#d95926","#c98500"],$=Kit.$,el=Kit.el,d=Kit.memo("revenus-"+A,{}),E=x=>Math.round(x).toLocaleString("fr-FR")+" €";d.v.s??=__S__;
const val=(s,m)=>s[3]*(s[0]==="salaire"?1:Math.round(s[4]+(s[5]-s[4])*m/11));
const N=innerWidth<620,P=N?33:61,LB=N?25:44;$("#g").innerHTML=`<svg viewBox="0 0 ${N?400:760} 270" role="img" aria-label="Revenus mois par mois">`+M.map((m,i)=>`<g>${d.v.s.map((_,k)=>`<rect data-m="${i}" data-k="${k}" x="${(N?4:20)+i*P}" width="${LB}" rx="3" fill="${COUL[k]}"><title></title></rect>`).join("")}<text x="${(N?4:20)+LB/2+i*P}" y="262" text-anchor="middle">${N?m[0].toUpperCase():m}</text><text class="v" x="${(N?4:20)+LB/2+i*P}" text-anchor="middle"></text></g>`).join("")+"</svg>";
function montre(){const S=d.v.s,T=M.map((_,m)=>S.reduce((a,s)=>a+val(s,m),0)),an=T.reduce((a,b)=>a+b,0),mx=Math.max(...T,1),par=S.map(s=>M.reduce((a,_,m)=>a+val(s,m),0)),pro=an-par[0];
 $("#t").textContent=E(an);$("#s").textContent=(par[0]?`Dont ${E(pro)} grâce à vos projets, soit ${E(pro/12)} par mois en moyenne. `:"Salaire pas encore rempli : seuls vos projets comptent. ")+`En décembre, vos projets rapportent ${E(T[11]-val(S[0],11))} par mois.`;
 M.forEach((_,m)=>{let y=240;S.forEach((s,k)=>{const h=val(s,m)/mx*205,r=$(`rect[data-m="${m}"][data-k="${k}"]`);y-=h;r.setAttribute("y",y.toFixed(1));r.setAttribute("height",Math.max(0,h-(h>3?2:0)).toFixed(1));r.firstChild.textContent=`${s[1]}, ${M[m]} : ${E(val(s,m))}`});const v=document.querySelectorAll("#g .v")[m];v.setAttribute("y",(y-7).toFixed(1));v.textContent=N&&m%11?"":Math.round(T[m]).toLocaleString("fr-FR")});
 $("#l").replaceChildren(...S.map((s,k)=>{const q=el("<span><i></i><b></b></span>");q.firstChild.style.background=COUL[k];q.lastChild.textContent=E(par[k]);q.lastChild.before(s[1]+" : ");return q}))}
$("#f").replaceChildren(...d.v.s.map((s,k)=>{const sal=s[0]==="salaire",q=el(`<div class="l"><strong>${Kit.esc(s[1])}<small>${Kit.esc(sal?"ce qui arrive sur le compte":s[2])}</small></strong></div>`),ch=(n,i,pas)=>{const l=el(`<label>${n}<input type="number" inputmode="decimal" min="0" step="${pas}"></label>`),x=l.querySelector("input");x.value=s[i];x.oninput=()=>{s[i]=Math.max(0,+x.value||0);d.garder();montre()};return l};
 q.append(...(sal?[ch("€ par mois",3,10)]:[ch("Reste par unité, €",3,.1),ch("En janvier",4,1),ch("En décembre",5,1)]));return q}));montre();
</script></body></html>"""


def _an(s):
    return sum(s[3] * (1 if s[0] == "salaire" else round(s[4] + (s[5] - s[4]) * m / 11)) for m in range(12))


def income_plan(salary=0, session_price=0):
    import studio, threading
    S = [list(s) for s in SRC]
    if 0 < float(salary or 0) < 100000:
        S[0][3] = round(float(salary))
    if 0 < float(session_price or 0) < 1000:
        S[1][3] = round(float(session_price) * .742, 1)
    a = datetime.date.today().year
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__A__", str(a)).replace("__S__", json.dumps(S, ensure_ascii=False))), encoding="utf-8")
    threading.Thread(target=lambda: studio.vignette(p, studio.APERCUS / f"{p.stem}.png"), daemon=True).start()
    f = lambda x: f"{x:,.0f}".replace(",", " ")
    L = [s for s in S if s[3]]
    return (f"Page créée : {p}\nRevenus possibles en {a}, hypothèses de départ à corriger dans la page :\n| Source | Janvier | Décembre | Sur l'année |\n| --- | --- | --- | --- |\n"
            + "\n".join(f"| {s[1]} | {f(s[3] * s[4])} € | {f(s[3] * s[5])} € | {f(_an(s))} € |" for s in L) + f"\n| Total | {f(sum(s[3] * s[4] for s in L))} € | {f(sum(s[3] * s[5] for s in L))} € | {f(sum(map(_an, L)))} € |\n\n"
            + ("" if S[0][3] else "Ajoutez votre salaire net dans la page : je ne le connais pas.\n") + "Coaching et ventes : après frais et environ 25 % de cotisations, avant impôt. Ce sont des hypothèses, pas une promesse.")


def dit(m):
    import brain
    q = m.string
    s = re.search(r"\bsalaire (?:net )?(?:de )?(\d{3,5})\b", q)
    p = re.search(r"\bseances? (?:a|de) (\d{2,3}) ?(?:€|euros?)", q)
    r = income_plan(int(s[1]) if s else 0, int(p[1]) if p else 0)
    brain._cartes("income_plan", r)
    return r.split("\n", 1)[1]


SPECS = [("income_plan", "Simule ses revenus possibles sur l'année, mois par mois : salaire, coaching, planners, ebooks. Montants modifiables dans la page.", {"type": "object", "properties": {"salary": {"type": "number", "description": "Salaire net mensuel, seulement s'il l'a dit"}, "session_price": {"type": "number", "description": "Prix d'une séance, seulement s'il l'a dit"}}, "required": []})]
FUNCS = {"income_plan": income_plan}
DANGEROUS = set()
