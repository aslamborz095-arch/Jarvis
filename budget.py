"""Budget mensuel : revenus, dépenses fixes, ce qui reste. Page unique dans Applis, données gardées sur le PC. L'IA rendait un tableau figé avec des échéances inventées (28/12)."""
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mon budget</title><style>
body{padding:24px 20px 60px}main{max-width:820px}h1{font-size:clamp(24px,4vw,30px);margin-bottom:18px}h2{font-size:18px;margin:26px 0 6px}
.gros{font:600 clamp(38px,9vw,60px)/1.05 var(--titre);letter-spacing:-.02em;font-variant-numeric:tabular-nums}.gros.moins{color:var(--rouge)}.dit{color:var(--doux);margin:8px 0 14px}.dit b{color:var(--encre);font-weight:600}
.part{display:flex;height:12px;border-radius:9px;overflow:hidden;background:var(--trait);margin-bottom:8px}.part i{height:100%;transition:width .3s}.leg{display:flex;flex-wrap:wrap;gap:4px 20px;font-size:14px;color:var(--doux)}.leg i{display:inline-block;width:9px;height:9px;border-radius:3px;margin-right:7px}
.l{display:grid;grid-template-columns:44px minmax(0,1fr) 122px 92px 44px;gap:8px;align-items:center;padding:7px 0;border-top:1px solid var(--trait)}.l.r{grid-template-columns:minmax(0,1fr) 122px 44px}.tete{border:0;padding-bottom:2px;font-size:13px;color:var(--doux)}
.l input{min-height:42px}.l input.m,.l input.j{text-align:right;font-variant-numeric:tabular-nums}.l input[type=checkbox]{width:22px;min-height:22px;justify-self:center;padding:0;accent-color:var(--accent)}.l.ok .p,.l.ok .m{opacity:.5}.l button{min-height:40px;padding:0;border:0;background:none;color:var(--doux);font-size:20px}.l button:hover{color:var(--rouge)}
.aj{margin-top:10px}@media(max-width:560px){.tete{font-size:12px;white-space:nowrap}.l{grid-template-columns:28px minmax(0,1fr) 76px 46px 24px;gap:6px}.l input{font-size:15px}.l.r{grid-template-columns:minmax(0,1fr) 76px 24px}.l input{padding:8px}}
</style></head><body data-theme="nuit"><main><h1>Mon budget du mois</h1><div class="gros" id="reste"></div><p class="dit" id="dit"></p><div class="part" id="part"></div><div class="leg" id="leg"></div>
<h2>Ce qui rentre</h2><div id="rev"></div><button class="aj" id="ar">Ajouter un revenu</button><h2>Dépenses fixes</h2><div id="fix"></div><button class="aj" id="af">Ajouter une dépense</button></main><script>
const $=s=>document.querySelector(s),M=Kit.auj().slice(0,7),J=+Kit.auj().slice(8),P=["Loyer ou crédit","Électricité et gaz","Internet","Téléphone","Assurance voiture","Assurance moto","Mutuelle","Abonnements"];
const d=Kit.memo("budget",{r:[{n:"Salaire",m:""}],f:P.map(n=>({n,m:"",j:"",p:""}))}),v=x=>parseFloat(String(x).replace(/\\s/g,"").replace(",","."))||0,E=Kit.euro,mk=(t,o)=>Object.assign(document.createElement(t),o);
function bilan(){const R=d.v.r.reduce((a,x)=>a+v(x.m),0),F=d.v.f.reduce((a,x)=>a+v(x.m),0),du=d.v.f.filter(x=>x.p!==M).reduce((a,x)=>a+v(x.m),0),r=R-F,n=new Date(+M.slice(0,4),+M.slice(5),0).getDate();
 $("#reste").textContent=E(r);$("#reste").classList.toggle("moins",r<0);const D=$("#dit");D.replaceChildren();const b=t=>mk("b",{textContent:t});
 if(!R)D.append("Entrez votre salaire net, puis vos dépenses. Tout se calcule et se garde.");else if(r<0)D.append("Les dépenses fixes dépassent les revenus de ",b(E(-r)),".");else D.append("Reste après les dépenses fixes, soit ",b(E(Math.floor(r/n*7)))," par semaine. Encore à payer ce mois-ci : ",b(E(du)),".");
 const T=Math.max(R,F)||1,c=[["Dépenses fixes",F,"var(--second)"],["Reste",Math.max(0,r),"var(--accent)"]];$("#part").innerHTML=c.map(x=>`<i style="width:${x[1]/T*100}%;background:${x[2]}"></i>`).join("");
 $("#leg").innerHTML=R?c.map(x=>`<span><i style="background:${x[2]}"></i>${x[0]} ${E(x[1])}, ${Math.round(x[1]/T*100)} %</span>`).join(""):""}
const champ=(x,k,o)=>{const i=mk("input",{value:x[k]??"",...o});i.oninput=()=>{x[k]=i.value;d.garder();bilan()};return i};
const oter=(k,x)=>{const b=mk("button",{textContent:"×",type:"button"});b.setAttribute("aria-label","Retirer "+(x.n||"la ligne"));b.onclick=()=>{const a=d.v[k];d.v[k]=a.filter(y=>y!==x);d.garder();dessine();Kit.mot("Retiré","Annuler",()=>{d.v[k]=a;d.garder();dessine()})};return b};
const lig=(c,...e)=>{const l=mk("div",{className:"l "+c});l.append(...e);return l},sp=t=>mk("span",{textContent:t});
function dessine(){$("#rev").replaceChildren(...d.v.r.map(x=>lig("r",champ(x,"n",{className:"p",maxLength:50,ariaLabel:"Revenu"}),champ(x,"m",{className:"m",inputMode:"decimal",placeholder:"0 €",ariaLabel:"Montant"}),oter("r",x))));
 const f=[...d.v.f].sort((a,b)=>(+a.j||99)-(+b.j||99));$("#fix").replaceChildren(lig("tete",sp("Payé"),sp("Dépense"),sp("Par mois"),sp("Le"),sp("")),...f.map(x=>{const c=mk("input",{type:"checkbox",checked:x.p===M,ariaLabel:"Payé ce mois-ci"}),l=lig(x.p===M?"ok":"",c,champ(x,"n",{className:"p",maxLength:50,ariaLabel:"Dépense"}),champ(x,"m",{className:"m",inputMode:"decimal",placeholder:"0 €",ariaLabel:"Montant"}),champ(x,"j",{className:"j",inputMode:"numeric",maxLength:2,placeholder:"jour",ariaLabel:"Jour du prélèvement"}),oter("f",x));
  c.onchange=()=>{x.p=c.checked?M:"";d.garder();l.classList.toggle("ok",c.checked);bilan()};return l}));bilan()}
const aj=(k,o,z)=>()=>{d.v[k]=[...d.v[k],o()];d.garder();dessine();[...document.querySelectorAll(z+" .p")].at(-1)?.focus()};$("#ar").onclick=aj("r",()=>({n:"",m:""}),"#rev");$("#af").onclick=aj("f",()=>({n:"",m:"",j:"",p:""}),"#fix");dessine();
</script></body></html>"""


def create_budget():
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / "Mon-budget.html"      # une seule page : les montants déjà entrés sont retrouvés
    p.write_text(studio.avec_kit(PAGE), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[budget] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def direct(m):
    import brain
    r = create_budget()
    brain._cartes("create_budget", r)
    return "Votre budget est ouvert, monsieur. Remplissez votre salaire et les montants : le reste à vivre se calcule. Tout est gardé sur ce PC."


SPECS = [("create_budget", "Ouvre la page de budget mensuel de l'utilisateur : revenus, dépenses fixes à remplir, reste à vivre, ce qui est déjà payé. Pour toute demande de tableau de budget ou de dépenses à remplir.", {"type": "object", "properties": {}, "required": []})]
FUNCS = {"create_budget": create_budget}
DANGEROUS = set()
