"""Simulateur de vie en Suisse : du brut au reste à vivre, avec curseurs. Retenues calculées, dépenses en repères à corriger (30/12).
Taux sociaux 2026 (pratique.salaire_suisse), primes maladie 2027 d'après l'OFSP et le canton du Valais ; loyers, impôt et dépenses : ordres de grandeur."""
import json, re

NOM = "Salaire-suisse.html"
# canton : loyer d'un studio, prime maladie adulte moyenne, impôt à la source en %, en repères
CANTONS = {"Valais": (1000, 460, 9), "Vaud": (1300, 545, 12), "Genève": (1450, 580, 11), "Fribourg": (1000, 475, 11), "Neuchâtel": (900, 540, 12), "Jura": (800, 500, 11)}
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Vivre en Suisse avec ce salaire</title><style>
body{padding:22px 20px 50px}main{max-width:960px;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.05fr);gap:10px 48px;align-items:start}h1{grid-column:1/3;font-size:clamp(20px,3.4vw,25px);margin-bottom:8px}
.res{position:sticky;top:12px}.res p{color:var(--doux)}#r{font:600 clamp(46px,9vw,76px)/1 var(--titre);letter-spacing:-.03em;font-variant-numeric:tabular-nums;margin:4px 0 8px}#r.non{color:var(--rouge)}#e{min-height:3em;line-height:1.45;margin-bottom:16px}
.cas{display:grid;gap:3px}.cas div{display:grid;grid-template-columns:118px minmax(0,1fr) 62px;gap:12px;align-items:center;font-size:15px;min-height:27px}.cas span{color:var(--doux);white-space:nowrap}.cas em{font-style:normal;text-align:right;font-variant-numeric:tabular-nums}.cas i{display:block;height:15px;border-radius:4px;position:relative}.cas i::before{content:"";position:absolute;inset:0;left:var(--g);width:var(--l);background:var(--k);border-radius:4px;transition:left .35s cubic-bezier(.2,.8,.2,1),width .35s cubic-bezier(.2,.8,.2,1)}
label{display:block;padding:9px 0}label>span{display:flex;justify-content:space-between;gap:12px;font-weight:500}label output{font-variant-numeric:tabular-nums;color:var(--accent)}input[type=range]{width:100%;accent-color:var(--accent);height:30px;padding:0;margin:0}h2{font-size:15px;font-weight:600;color:var(--doux);margin:14px 0 2px;border-top:1px solid var(--trait);padding-top:14px}h2:first-child{border:0;margin-top:0;padding-top:0}select{width:100%;margin-top:6px}.ch{display:flex;align-items:center;gap:10px;font-weight:500}.ch input{width:22px;height:22px;min-height:22px;padding:0;accent-color:var(--accent)}
.note{grid-column:1/3;color:var(--doux);font-size:14px;line-height:1.5;margin-top:18px;max-width:80ch}@media(max-width:720px){main{grid-template-columns:minmax(0,1fr)}h1,.note{grid-column:1}.res{top:0;z-index:2;background:var(--fond);padding:8px 0 14px;border-bottom:1px solid var(--trait)}.cas div{min-height:22px;font-size:14px}.cas i{height:11px}#e{min-height:0;margin-bottom:10px}}
</style></head><body data-theme="nuit"><main><h1>Vivre en Suisse avec ce salaire</h1><div class="res"><p>Il reste chaque mois</p><div id="r"></div><p id="e"></p><div class="cas" id="c"></div></div><div id="f"></div><p class="note">Retenues sociales : taux 2026, deuxième pilier au minimum légal ; votre employeur peut prélever plus. Primes maladie : moyennes adultes 2027. Loyer, impôt et dépenses sont des repères : remplacez-les par une vraie annonce, un devis et le barème du canton. Personne seule, permis B, logée en Suisse. Au départ, prévoyez aussi jusqu'à trois mois de loyer en garantie.</p></main><script>
const K=__K__,D=__D__,EUR=__E__,$=Kit.$,el=Kit.el,n0=new Intl.NumberFormat("fr-CH",{maximumFractionDigits:0}),F=x=>n0.format(Math.round(x)).replace(/[’']/g,"\\u202f"),d=Kit.memo("paie",{});if(D.neuf||!d.v.brut){d.v={...{brut:5000,canton:"Valais",age:26,treize:false,loyer:1000,sante:460,impot:9,courses:450,transport:90,divers:150,sorties:200,epargne:300},...d.v,...D.v};if(D.v.canton||!d.v.loyer)canton(d.v.canton)}
function canton(c){[d.v.loyer,d.v.sante,d.v.impot]=K[c];d.v.canton=c}
const R=[["Salaire"],["brut","Brut par mois",3000,10000,50,"francs"],["age","Âge",20,64,1,"ans"],["Fixe"],["loyer","Loyer, charges comprises",400,3000,10,"francs"],["sante","Assurance maladie",250,800,5,"francs"],["impot","Impôt à la source",0,25,.5,"%"],["Le reste"],["courses","Courses",200,1200,10,"francs"],["transport","Transport",0,800,10,"francs"],["divers","Téléphone, assurances, radio-télé",0,600,10,"francs"],["sorties","Sorties et imprévus",0,1500,10,"francs"],["epargne","Épargne voulue",0,2500,50,"francs"]];
function calcul(){const v=d.v,b=v.brut,an=b*(v.treize?13:12),t=v.age<25?0:v.age<35?7:v.age<45?10:v.age<55?15:18,co=an>=22680?Math.max(3780,Math.min(an,90720)-26460):0,m=an/12,soc=m*.053+Math.min(m,12350)*(.011+.015)+co*t/200/12,imp=m*v.impot/100;
 return[["Brut",m,"var(--accent)"],["Cotisations",-soc,"var(--doux)"],["Impôt",-imp,"var(--doux)"],["Loyer",-v.loyer,"var(--second)"],["Santé",-v.sante,"var(--second)"],["Courses",-v.courses,"var(--second)"],["Transport",-v.transport,"var(--second)"],["Divers",-v.divers,"var(--second)"],["Sorties",-v.sorties,"var(--second)"],["Épargne",-v.epargne,"var(--vert)"]]}
function montre(){const L=calcul(),m=L[0][1];let s=0;$("#c").replaceChildren(...L.map(([n,x,k],i)=>{const g=i?Math.max(0,s+x):0,l=i?Math.max(0,s)-g:x;s+=x;const o=$("#c").children[i]||el("<div><span></span><i></i><em></em></div>");o.children[0].textContent=n;o.children[1].style.cssText=`--g:${g/m*100}%;--l:${Math.max(0,l/m*100)}%;--k:${k}`;o.children[2].textContent=(x<0?"\\u2212":"")+F(Math.abs(x));return o}));
 const net=m+L[1][1]+L[2][1],part=d.v.loyer/m;$("#r").textContent=F(s)+" CHF";$("#r").classList.toggle("non",s<0);$("#e").textContent=(EUR&&s>0?"Environ "+F(s*EUR)+" €. ":"")+"Sur le compte : "+F(net)+" francs."+(s<0?" Il manque de l'argent : baissez le loyer ou l'épargne.":part>.34?" Loyer au-dessus du tiers du brut : beaucoup de régies refusent.":"");d.garder()}
const f=$("#f");for(const r of R){if(r.length===1){f.append(el(`<h2>${r[0]}</h2>`));if(r[0]==="Salaire"){const w=el(`<label><span>Canton</span><select>${Object.keys(K).map(c=>`<option ${c===d.v.canton?"selected":""}>${c}</option>`).join("")}</select></label>`);w.querySelector("select").onchange=e=>{canton(e.target.value);pose();montre()};f.append(w)}continue}
 const[k,n,a,b,p,u]=r,w=el(`<label><span>${n}<output></output></span><input type="range" min="${a}" max="${b}" step="${p}"></label>`),i=w.querySelector("input");i.id="i-"+k;i.oninput=()=>{d.v[k]=+i.value;ecrit(k,u);montre()};f.append(w);if(k==="brut"){const t=el('<label class="ch"><input type="checkbox">Treizième salaire, réparti sur l\\'année</label>');t.firstChild.checked=d.v.treize;t.firstChild.onchange=e=>{d.v.treize=e.target.checked;montre()};f.append(t)}}
function ecrit(k,u){$("#i-"+k).parentNode.querySelector("output").textContent=(u==="%"?String(d.v[k]).replace(".",","):F(d.v[k]))+" "+u}function pose(){for(const r of R)if(r.length>1){$("#i-"+r[0]).value=d.v[r[0]];ecrit(r[0],r[5])}}pose();montre();
</script></body></html>"""


def _cours():
    try:
        import money
        m = re.search(r"([\d   ]+(?:[.,]\d+)?) ?(?:EUR|€|euros?)", str(money.currency_convert(1000, "CHF", "EUR")).split("=")[1])
        v = float(re.sub(r"[^\d.]", "", m[1].replace(",", "."))) / 1000 if m else 0
        return round(v, 4) if .7 < v < 1.6 else 0
    except Exception as e:
        print(f"[paie] cours : {type(e).__name__}", flush=True)
        return 0


def swiss_budget(gross=0, canton="", age=0):
    """Ouvre le simulateur."""
    import studio
    from toolbox import plain
    v = {}
    g = float(gross or 0)
    if g > 20000:
        g /= 12
    if 2000 <= g <= 20000:
        v["brut"] = round(max(3000, min(10000, g)) / 50) * 50
    c = next((k for k in CANTONS if plain(k) == plain(str(canton or ""))), None)
    if c:
        v["canton"] = c
    if age and 18 <= int(age) <= 64:
        v["age"] = max(20, int(age))
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p, j = studio.APPS / NOM, lambda x: json.dumps(x, ensure_ascii=False)
    p.write_text(studio.avec_kit(PAGE.replace("__K__", j(CANTONS)).replace("__D__", j({"neuf": bool(v), "v": v})).replace("__E__", j(_cours()))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[paie] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


VILLES = (("Valais", "valais|sion|sierre|martigny|monthey|viege|brigue"), ("Vaud", "vaud|lausanne|nyon|montreux|vevey|yverdon|morges|renens"), ("Genève", "geneve"), ("Fribourg", "fribourg|bulle"), ("Neuchâtel", "neuchatel|chaux-de-fonds"), ("Jura", "jura|delemont"))


def direct(q):
    import brain
    m = re.search(r"\b(\d{1,3}(?: \d{3})|\d{4,6}) ?(?:chf|francs?|fr\b|brut)?", q)
    g = float(m[1].replace(" ", "")) if m else 0
    c = next((n for n, r in VILLES if re.search(rf"\b(?:{r})\b", q)), "")
    brain._cartes("swiss_budget", swiss_budget(g, c))
    return ("Le simulateur est ouvert, monsieur : du salaire brut à ce qui reste chaque mois.\n- Bougez les curseurs : salaire, loyer, assurance maladie, impôt, courses, épargne.\n- Changer de canton change les repères de loyer, de santé et d'impôt.\n"
            "- Les barres montrent où part l'argent.\nLoyer, impôt et dépenses sont des repères : remplacez-les par une vraie annonce et un devis.")


SPECS = [("swiss_budget", "Ouvre un simulateur à curseurs : du salaire brut suisse au reste à vivre (retenues, impôt, loyer, assurance maladie, dépenses).",
          {"type": "object", "properties": {"gross": {"type": "number", "description": "Brut mensuel en francs, s'il l'a dit"}, "canton": {"type": "string", "enum": list(CANTONS)}, "age": {"type": "integer"}}, "required": []})]
FUNCS = {"swiss_budget": swiss_budget}
DANGEROUS = set()
