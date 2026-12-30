"""Rentabilité d'un produit numérique ou d'une séance : ce qui reste par vente, ventes à faire, mois avant d'être remboursé (30/12).
Frais Etsy France depuis le 22/06/2026, redevances KDP depuis le 07/07/2026 : mêmes calculs que instant._etsy et instant._kdp. À relire en 2027."""
import json, re

NOM = "Rentabilite.html"
GENRES = {"planner": ("Planner PDF sur Etsy", 7, 20), "ebook": ("Ebook sur Amazon", 4.99, 80), "seance": ("Séance de coaching", 40, 10)}
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Est-ce rentable ?</title><style>
body{padding:22px 20px 50px}main{max-width:980px;display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:8px 48px;align-items:start}h1{grid-column:1/3;font-size:clamp(20px,3.4vw,25px);margin-bottom:6px}.res{position:sticky;top:12px}
#r{font:600 clamp(36px,7vw,58px)/1.04 var(--titre);letter-spacing:-.03em;text-wrap:balance}#r.non{color:var(--second)}#e{color:var(--doux);line-height:1.5;margin:10px 0 14px;min-height:4.4em}svg{width:100%;display:block;overflow:visible}svg text{font:500 12.5px var(--texte);fill:var(--doux);font-variant-numeric:tabular-nums}
.part{display:flex;height:34px;border-radius:9px;overflow:hidden;gap:2px;margin:16px 0 8px}.part i{display:block;transition:flex-grow .35s cubic-bezier(.2,.8,.2,1);min-width:0}.leg{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:14px;color:var(--doux);font-variant-numeric:tabular-nums}.leg b{color:var(--encre);font-weight:600}.leg span::before{content:"";display:inline-block;width:10px;height:10px;border-radius:3px;background:var(--k);margin-right:7px}
label{display:block;padding:8px 0}label>span{display:flex;justify-content:space-between;gap:12px;font-weight:500}output{font-variant-numeric:tabular-nums;color:var(--accent)}input[type=range]{width:100%;accent-color:var(--accent);height:30px;padding:0;margin:0}select{width:100%;margin-top:6px}.note{grid-column:1/3;color:var(--doux);font-size:14px;line-height:1.5;margin-top:18px;max-width:80ch}
@media(max-width:720px){main{grid-template-columns:minmax(0,1fr)}h1,.note{grid-column:1}.res{position:static}#e{min-height:0}}
</style></head><body data-theme="nuit"><main><h1>Est-ce rentable ?</h1><div class="res"><div id="r" role="status"></div><p id="e"></p><div id="g"></div><div class="part" id="p"></div><div class="leg" id="l"></div></div><div id="f"></div><p class="note">Etsy, France : commission 6,5 %, paiement 4 % + 0,30 €, frais réglementaires 1,14 %, annonce 0,20 dollar, plus 20 % de TVA sur ces frais. Amazon : 70 % entre 2,69 et 12,99 €, 35 % ailleurs. Cotisations : le taux dépend de la catégorie déclarée à l'Urssaf, vérifiez le vôtre. Les ventes par mois sont votre estimation, pas une prévision.</p></main><script>
const G=__G__,D=__D__,$=Kit.$,el=Kit.el,CALME=matchMedia("(prefers-reduced-motion:reduce)").matches,d=Kit.memo("rentable",{}),n1=new Intl.NumberFormat("fr-FR",{maximumFractionDigits:2}),E=x=>new Intl.NumberFormat("fr-FR",{style:"currency",currency:"EUR",minimumFractionDigits:Math.abs(x)<100&&x%1?2:0,maximumFractionDigits:Math.abs(x)<100?2:0}).format(x);
d.v={...{genre:"planner",prix:7,ventes:15,heures:20,taux:15,pub:0,cot:22,but:300},...d.v,...D};
const R=[["prix","Prix de vente",1,120,.5,"€"],["ventes","Ventes par mois, selon vous",0,300,1,""],["heures","Heures de création",0,200,1,"h"],["taux","Valeur de votre heure",0,60,1,"€"],["pub","Publicité par mois",0,300,5,"€"],["cot","Cotisations et impôt",0,40,.5,"%"],["but","Ce que vous voulez gagner par mois",50,3000,50,"€"]];
const frais=(g,p)=>g==="planner"?(p*.1164+.48)*1.2:g==="ebook"?p-(p>=2.69&&p<=12.99?.7*(p/1.055-.12):.35*p/1.055):0;
function montre(){const v=d.v,f=Math.min(v.prix,frais(v.genre,v.prix)),c=(v.genre==="ebook"?v.prix-f:v.prix)*v.cot/100,net=v.prix-f-c,mise=v.heures*v.taux,mois=net*v.ventes-v.pub,faut=net>0?Math.ceil((v.but+v.pub)/net):0,t=mois>0?mise/mois:Infinity,s=$("#r");
 s.className=mois<=0||t>24?"non":"";s.textContent=net<=0?"Vous perdez à chaque vente":mois<=0?(v.ventes?"La publicité mange tout":"Pas encore de vente"):mise===0?E(mois)+" par mois":t>60?"Plus de cinq ans avant d'être payé":t<1?"Remboursé le premier mois":"Remboursé en "+Math.ceil(t)+" mois";
 $("#e").textContent=net<=0?"Montez le prix : les frais dépassent ce qui vous revient.":`Il vous reste ${E(net)} par vente, soit ${E(mois)} par mois. Pour ${E(v.but)} par mois, il faut ${n1.format(faut)} ventes`+(faut>v.ventes&&v.ventes?`, ${n1.format(Math.round(faut/v.ventes*10)/10)} fois plus.`:".")+(mise?` Votre temps vaut ${E(mise)}.`:"");
 const L=[["Plateforme",f,"var(--doux)"],["Cotisations",c,"var(--second)"],["Pour vous",Math.max(0,net),"var(--accent)"]];if(!$("#p").children.length)$("#p").append(...L.map(x=>el(`<i style="background:${x[2]}"></i>`)));L.forEach((x,i)=>$("#p").children[i].style.flexGrow=Math.max(0,x[1]/v.prix));$("#l").innerHTML=L.map(x=>`<span style="--k:${x[2]}">${x[0]} <b>${E(x[1])}</b></span>`).join("");
 const W=440,H=190,N=24,Y=[...Array(N+1)].map((_,i)=>-mise+mois*i),a=Math.min(0,...Y),b=Math.max(1,...Y),y=q=>14+(b-q)/(b-a||1)*(H-44),x=i=>4+i*(W-8)/N,z=y(0),pt=Y.map((q,i)=>x(i)+" "+y(q)),k=t<=N?x(t):null;
 $("#g").innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Résultat cumulé sur deux ans"><defs><clipPath id="ha"><rect x="0" y="0" width="${W}" height="${z}"/></clipPath><clipPath id="ba"><rect x="0" y="${z}" width="${W}" height="${H}"/></clipPath></defs><path d="M${x(0)} ${z}L${pt.join("L")}L${x(N)} ${z}Z" fill="var(--vert)" opacity=".2" clip-path="url(#ha)"/><path d="M${x(0)} ${z}L${pt.join("L")}L${x(N)} ${z}Z" fill="var(--second)" opacity=".2" clip-path="url(#ba)"/><path d="M0 ${z}H${W}" stroke="var(--trait)" stroke-width="1.500"/><path d="M${pt.join("L")}" fill="none" stroke="var(--vert)" stroke-width="3" stroke-linecap="round" clip-path="url(#ha)"/><path d="M${pt.join("L")}" fill="none" stroke="var(--second)" stroke-width="3" stroke-linecap="round" clip-path="url(#ba)"/>${k!==null&&mise?`<circle cx="${k}" cy="${z}" r="6" fill="var(--encre)"/>`:""}<text x="4" y="${H-4}">Aujourd'hui</text><text x="${W/2}" y="${H-4}" text-anchor="middle">1 an</text><text x="${W-4}" y="${H-4}" text-anchor="end">2 ans</text><text x="${W-4}" y="${Math.max(12,Math.min(H-34,y(Y[N])-(mois>=0?-38:8)))}" text-anchor="end" style="fill:var(--encre);font-weight:600">${E(Y[N])}</text></svg>`;d.garder()}
const f=$("#f"),w=el(`<label><span>Ce que vous vendez</span><select>${Object.entries(G).map(([k,x])=>`<option value="${k}" ${k===d.v.genre?"selected":""}>${x[0]}</option>`).join("")}</select></label>`);w.querySelector("select").onchange=e=>{const g=e.target.value;Object.assign(d.v,{genre:g,prix:G[g][1],heures:G[g][2]});pose();montre()};f.append(w);
for(const[k,n,a,b,p,u]of R){const q=el(`<label><span>${n}<output></output></span><input id="i-${k}" type="range" min="${a}" max="${b}" step="${p}"></label>`);q.querySelector("input").oninput=e=>{d.v[k]=+e.target.value;ecrit(k,u);montre()};f.append(q)}
function ecrit(k,u){$("#i-"+k).parentNode.querySelector("output").textContent=u==="€"?E(d.v[k]):n1.format(d.v[k])+(u?" "+u:"")}function pose(){for(const r of R){$("#i-"+r[0]).value=d.v[r[0]];ecrit(r[0],r[5])}}pose();montre();
</script></body></html>"""


def net(genre, prix, cot=22):
    """Ce qui reste par vente : plateforme, puis cotisations."""
    if genre == "planner":
        r = prix - (prix * .1164 + .48) * 1.2
        return r - prix * cot / 100
    r = (.7 * (prix / 1.055 - .12) if 2.69 <= prix <= 12.99 else .35 * prix / 1.055) if genre == "ebook" else prix
    return r * (1 - cot / 100)


def profit_page(kind: str = "", price: float = 0, goal: float = 0):
    """Ouvre le calculateur de rentabilité."""
    import studio
    k = kind if kind in GENRES else ""
    d = {"genre": k, "prix": GENRES[k][1], "heures": GENRES[k][2]} if k else {}
    if price and 1 <= float(price) <= 120:
        d["prix"] = float(price)
    if goal:
        d["but"] = max(50, min(3000, float(goal)))
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__G__", json.dumps(GENRES, ensure_ascii=False)).replace("__D__", json.dumps(d))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[rentable] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def direct(q):
    import brain, math
    k = "ebook" if re.search(r"\b(?:ebooks?|livres?|romans?|kdp|amazon)\b", q) else "seance" if re.search(r"\b(?:seances?|coaching|cours)\b", q) else "planner"
    b = re.search(r"(\d[\d ]*)(?:[.,]\d+)? ?(?:€|euros?) (?:par|au|chaque) mois", q)
    but = float(b[1].replace(" ", "")) if b else 0
    a = [float(x.replace(",", ".")) for x in re.findall(r"(\d+(?:[.,]\d+)?) ?(?:€|euros?)(?! (?:par|au|chaque) mois)", q)]
    prix = next((x for x in a if 1 <= x <= 120), 0) or GENRES[k][1]
    brain._cartes("profit_page", profit_page(k, prix, but))
    f = lambda v: f"{v:.2f}".replace(".", ",").replace(",00", "") + " €"
    n, but = net(k, prix), but or 300
    if n < prix * .15:
        return f"À {f(prix)}, les frais mangent presque tout, monsieur. Montez le prix : le calculateur est ouvert."
    return (f"{GENRES[k][0]} à {f(prix)} : il vous reste environ {f(n)} par vente, frais et 22 % de cotisations retirés.\n"
            f"- Pour {f(but)} par mois : {math.ceil(but / n)} ventes.\n- Création, {GENRES[k][2]} heures à 15 € : remboursée après {math.ceil(GENRES[k][2] * 15 / n)} ventes.\n"
            "Le calculateur est ouvert : bougez le prix, les ventes et votre temps. Le taux de cotisations dépend de la catégorie déclarée à l'Urssaf.")


SPECS = [("profit_page", "Ouvre le calculateur de rentabilité : reste par vente, ventes à faire pour un revenu voulu, mois avant d'être remboursé. Planner Etsy, ebook Amazon ou séance de coaching.",
          {"type": "object", "properties": {"kind": {"type": "string", "enum": list(GENRES)}, "price": {"type": "number", "description": "prix de vente, seulement s'il le dit"}, "goal": {"type": "number", "description": "revenu voulu par mois, seulement s'il le dit"}}, "required": []})]
FUNCS = {"profit_page": profit_page}
DANGEROUS = set()
