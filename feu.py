"""Exercice incendie : choisir le bon moyen, puis éteindre en visant la base des flammes. Simulation dessinée, sans IA (30/12).
Pour réviser le SSIAP 1 ; ne remplace pas la formation ni un exercice sur feu réel."""
import json, re

NOM = "Exercice-incendie.html"
# clé : titre, situation, moyens justes, puis ce qui se passe avec chaque moyen (moyen : [effet, explication]) ; effet : ok, rate, danger, avant (à faire d'abord)
CAS = [
    ["corbeille", "Corbeille à papier", "Bureau vide, papier et carton en flammes. Classe A : des solides, avec des braises.", {
        "eau": ["ok", "L'eau avec additif refroidit et pénètre les braises."], "poudre": ["ok", "La poudre ABC éteint, mais salit tout et gêne la respiration. L'eau est préférable ici."],
        "co2": ["rate", "Le CO2 souffle les flammes, puis les braises repartent. Il ne refroidit pas un solide."], "cuisine": ["ok", "L'eau avec additif pour classe F convient aussi à la classe A."], "couper": ["rate", "Rien à couper ici : le feu grandit pendant ce temps."]}],
    ["armoire", "Tableau électrique", "Local technique, tableau sous tension, fumée et flammes. Feu d'origine électrique.", {
        "co2": ["ok", "Le CO2 ne conduit pas et ne laisse rien. Restez à un mètre au moins, ne tenez pas le tromblon à pleine main : il gèle."], "couper": ["avant", "Bon réflexe : courant coupé, le feu devient un feu ordinaire. Il faut maintenant l'éteindre."],
        "eau": ["danger", "Sous tension, jamais d'eau en jet plein. L'eau pulvérisée n'est permise que si l'étiquette l'indique, sous 1 000 volts et à plus d'un mètre. Prenez le CO2."], "cuisine": ["danger", "Même règle que pour l'eau : pas sur un tableau sous tension."], "poudre": ["ok", "La poudre éteint, mais détruit le matériel électrique. Le CO2 est préférable."]}],
    ["friteuse", "Friteuse en feu", "Cuisine du personnel, huile enflammée. Classe F : huiles et graisses de cuisson.", {
        "cuisine": ["ok", "L'extincteur classe F, ou la couverture anti-feu, étouffe et refroidit l'huile."], "eau": ["danger", "Sans la mention F sur l'étiquette, l'eau se vaporise sous l'huile et la projette en boule de feu. Ne déplacez jamais la friteuse."],
        "couper": ["avant", "Oui : coupez d'abord la chauffe, sinon l'huile se rallume."], "co2": ["rate", "Le souffle peut projeter l'huile, et elle se rallume dès que le gaz se dissipe."], "poudre": ["rate", "La poudre ABC ne refroidit pas l'huile : elle repart."]}],
    ["flaque", "Flaque de solvant", "Atelier, bidon renversé, liquide en flammes. Classe B : liquides.", {
        "eau": ["ok", "L'additif forme un film qui isole le liquide de l'air. Appliquez en douceur, sans éparpiller."], "poudre": ["ok", "Très efficace sur les liquides. Attention à la reprise."], "co2": ["ok", "Efficace sur une petite flaque, de près. Sans vent."],
        "cuisine": ["ok", "Vérifiez que l'étiquette porte aussi la lettre B."], "couper": ["rate", "Rien à couper : le liquide brûle et s'étale."]}],
    ["gaz", "Fuite de gaz enflammée", "Tuyau de gaz percé, flamme en chalumeau. Classe C.", {
        "couper": ["fin", "C'est le seul bon geste : gaz fermé, la flamme meurt d'elle-même. On protège les alentours, on n'éteint pas."], "poudre": ["danger", "Flamme éteinte, mais le gaz continue de sortir : il s'accumule et explose. La poudre sert seulement à atteindre la vanne."],
        "eau": ["danger", "Même danger : ne soufflez jamais la flamme avant d'avoir fermé le gaz."], "co2": ["danger", "Même danger : ne soufflez jamais la flamme avant d'avoir fermé le gaz."], "cuisine": ["danger", "Même danger : fermez d'abord le gaz."]}]]
MOYENS = {"eau": "Eau avec additif", "co2": "CO2", "poudre": "Poudre ABC", "cuisine": "Classe F ou couverture", "couper": "Couper l'énergie"}
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Exercice incendie</title><style>
body{padding:16px 20px 40px}main{max-width:900px}.h{display:flex;justify-content:space-between;align-items:baseline;gap:14px;margin-bottom:8px}h1{font-size:clamp(21px,3.6vw,27px)}.h span{color:var(--doux);font-variant-numeric:tabular-nums;flex:none}
canvas{display:block;width:100%;aspect-ratio:16/8.6;border-radius:14px;background:#0a0e13;touch-action:none;cursor:crosshair}#s{font-size:17px;line-height:1.5;margin:14px 0 12px;min-height:3em;max-width:70ch}#s b{display:block;font-size:20px}#s.non b{color:var(--rouge)}#s.oui b{color:var(--vert)}
.b{display:flex;flex-wrap:wrap;gap:8px}.b button{min-height:48px}.jauge{margin:10px 0 0}.jauge[hidden]{display:block!important;visibility:hidden}.note{color:var(--doux);font-size:14px;margin-top:20px;max-width:70ch}@media(max-width:560px){body{padding:12px 14px 40px}canvas{aspect-ratio:4/2.9}}
</style></head><body data-theme="nuit"><main><div class="h"><h1 id="t"></h1><span id="k"></span></div><canvas id="c" aria-label="Scène de l'incendie. Maintenez appuyé et visez la base des flammes."></canvas><div class="jauge" id="j" hidden><i></i></div><p id="s" role="status"></p><div class="b" id="b"></div><p class="note">Dans la réalité, avant tout : alarme, alerte, personne en danger mise à l'abri. N'attaquez qu'un feu naissant, une sortie dans le dos. Fumée épaisse ou extincteur vide : sortez et fermez la porte.</p></main><script>
const C=__C__,M=__M__,$=Kit.$,el=Kit.el,cv=$("#c"),x=cv.getContext("2d"),d=Kit.memo("feu",{r:{}}),CALME=matchMedia("(prefers-reduced-motion:reduce)").matches,DUREE={eau:26,co2:11,poudre:11,cuisine:24};
let i=0,feu=[],P=[],J=[],phase="choix",outil="",reste=0,tire=false,vise=[0,0],coupe=false,W=900,H=480,boum=0,avant=0,fautes=0,av=0;
function taille(){const r=cv.getBoundingClientRect(),k=Math.min(2,devicePixelRatio||1);W=900;H=W*r.height/r.width;cv.width=r.width*k;cv.height=r.height*k;x.setTransform(cv.width/W,0,0,cv.height/H,0,0)}addEventListener("resize",taille);
const sol=()=>H-54,Z={corbeille:[560,84,96],armoire:[560,130,150],friteuse:[570,110,118],flaque:[540,250,10],gaz:[560,60,96]},base=()=>sol()-Z[C[i][0]][2],bouton=(n,c,f)=>{const b=el(`<button class="${c}">${n}</button>`);b.onclick=f;return b};
function dis(t,p,c=""){const s=$("#s");s.className=c;s.innerHTML=(t?`<b>${Kit.esc(t)}</b>`:"")+Kit.esc(p)}
function charge(n){i=n;coupe=false;fautes=0;P=[];J=[];boum=0;feu=Array(9).fill(.75);phase="choix";$("#t").textContent=C[i][1];const ok=C.filter(c=>d.v.r[c[0]]===2).length;$("#k").textContent="Feu "+(i+1)+" sur "+C.length+(ok?", "+ok+" réussi"+(ok>1?"s":"")+" sans faute":"");dis("",C[i][2]);$("#j").hidden=true;choix()}
function choix(){$("#b").replaceChildren(...Object.entries(M).filter(([k])=>!(k==="couper"&&coupe)).map(([k,n])=>bouton(n,"",()=>agir(k))))}
function agir(k){const[e,p]=C[i][3][k];if(e==="danger"){fautes++;boum=1;feu=feu.map(()=>1.35);Kit.son(90,420,"sawtooth",.1);dis("Dangereux",p,"non");return}if(e==="rate"){fautes++;feu=feu.map(f=>Math.min(1.3,f+.2));dis("Mauvais choix",p,"non");return}
 if(e==="fin"){coupe=true;phase="meurt";dis("Bon geste",p,"oui");$("#b").replaceChildren();return}if(e==="avant"){coupe=true;dis("Énergie coupée",p,"oui");return choix()}
 outil=k;reste=DUREE[k];phase="attaque";$("#j").hidden=false;dis(M[k],p+" Maintenez appuyé, visez la base des flammes et balayez.","oui");$("#b").replaceChildren(bouton("Changer de moyen","nu",()=>{phase="choix";tire=false;$("#j").hidden=true;dis("",C[i][2]);choix()}))}
function fini(ok){phase="fini";tire=false;$("#j").hidden=true;const s=C[i],note=ok?(fautes?1:2):0;d.v.r[s[0]]=Math.max(d.v.r[s[0]]||0,note);d.garder();if(ok){Kit.son(660,160);setTimeout(()=>Kit.son(880,240),150)}
 dis(ok?(fautes?"Éteint, avec "+fautes+" erreur"+(fautes>1?"s":""):"Éteint, sans faute"):"Extincteur vide",ok?(s[0]==="gaz"?"Aérez, interdisez la zone, prévenez le service du gaz et les pompiers.":"Reculez sans tourner le dos, surveillez la reprise, aérez, et faites passer les pompiers. Extincteur utilisé : à recharger."):"Le feu a gagné. Sortez, fermez la porte, attendez les pompiers dehors. Visez plus bas la prochaine fois : la base, pas les flammes.",ok?"oui":"non");
 $("#b").replaceChildren(bouton(i<C.length-1?"Feu suivant":"Revoir depuis le début","fort",()=>charge((i+1)%C.length)),bouton("Recommencer celui-ci","",()=>charge(i)))}
const ou=e=>{const r=cv.getBoundingClientRect();vise=[(e.clientX-r.left)/r.width*W,(e.clientY-r.top)/r.height*H]};cv.onpointermove=ou;cv.onpointerdown=e=>{ou(e);tire=phase==="attaque";try{cv.setPointerCapture(e.pointerId)}catch{}};cv.onpointerup=cv.onpointercancel=()=>tire=false;
function decor(){const s=sol(),k=C[i][0],[cx]=Z[k];const g=x.createLinearGradient(0,0,0,s);g.addColorStop(0,"#0d141b");g.addColorStop(1,"#18222b");x.fillStyle=g;x.fillRect(0,0,W,s);const v=feu.reduce((a,b)=>a+b,0)/9,l=x.createRadialGradient(cx,base()-40,10,cx,base()-40,430);l.addColorStop(0,`rgba(255,140,50,${.34*v})`);l.addColorStop(1,"rgba(255,120,40,0)");x.fillStyle="#222d36";x.fillRect(0,s,W,H-s);x.fillStyle=l;x.fillRect(0,0,W,H);
 x.fillStyle="#46545f";const R=(a,b,c,d,r=4)=>{x.beginPath();x.roundRect(a,b,c,d,r);x.fill()};
 if(k==="corbeille"){x.beginPath();x.moveTo(cx-48,s-96);x.lineTo(cx+48,s-96);x.lineTo(cx+36,s);x.lineTo(cx-36,s);x.fill();x.strokeStyle="#2f3a43";x.lineWidth=3;for(let q=-2;q<3;q++){x.beginPath();x.moveTo(cx+q*18,s-90);x.lineTo(cx+q*14,s-4);x.stroke()}}
 if(k==="armoire"){R(cx-76,s-150-118,152,268,6);x.fillStyle="#2f3a43";R(cx-62,s-250,124,92);R(cx-62,s-138,124,120);x.fillStyle=coupe?"#5a2a2a":"#6fe3a8";for(let q=0;q<4;q++)R(cx-46+q*26,s-120,12,12,6);x.fillStyle="#f2c14e";x.beginPath();x.moveTo(cx,s-90);x.lineTo(cx+20,s-54);x.lineTo(cx-20,s-54);x.fill()}
 if(k==="friteuse"){R(cx-120,s-62,240,62,4);x.fillStyle="#6b7a86";R(cx-62,s-118,124,58,6);x.fillStyle="#2f3a43";R(cx-46,s-40,14,14,7);R(cx+30,s-40,14,14,7);if(!coupe){x.fillStyle="#ff6a4a";R(cx-58,s-63,116,4,2)}}
 if(k==="flaque"){x.fillStyle="#3a4a40";x.beginPath();x.ellipse(cx,s+8,150,15,0,0,7);x.fill();x.save();x.translate(cx+190,s-6);x.rotate(1.35);x.fillStyle="#7a4a34";x.beginPath();x.roundRect(-22,-34,44,68,6);x.fill();x.restore()}
 if(k==="gaz"){R(cx-8,s-96,16,96);R(cx-8,s-20,330,16);x.fillStyle=coupe?"#6fe3a8":"#d8a531";x.save();x.translate(cx+240,s-12);x.rotate(coupe?Math.PI/2:0);R(-34,-6,68,12,6);x.restore()}
 const bx=118,by=s-6;x.fillStyle="#c23b36";R(bx-22,by-104,44,104,14);x.fillStyle="#1b2229";R(bx-12,by-122,24,20,4);if(phase==="attaque"){const a=Math.atan2(vise[1]-(by-108),vise[0]-(bx+44));x.strokeStyle="#1b2229";x.lineWidth=9;x.lineCap="round";x.beginPath();x.moveTo(bx,by-112);x.quadraticCurveTo(bx+30,by-150,bx+44,by-108);x.lineTo(bx+44+Math.cos(a)*44,by-108+Math.sin(a)*44);x.stroke()}}
function pas(t){const[cx,l]=Z[C[i][0]],b=base(),n=CALME?1:3;if(phase==="meurt"){feu=feu.map(f=>Math.max(0,f-t*.55));if(feu.every(f=>f<.02))fini(true)}
 for(let q=0;q<n;q++){const c=Math.floor(Math.random()*9),f=feu[c];if(Math.random()<f*1.05)P.push([cx+(c-4)*l/9+(Math.random()-.5)*l/7,b+4,(Math.random()-.5)*16,-(70+Math.random()*110)*(C[i][0]==="gaz"?1.7:1),0,.55+Math.random()*.5,(13+Math.random()*17)*(.6+f*.6)])}
 if(phase==="attaque"){if(tire&&reste>0){reste=Math.max(0,reste-t);const s=sol(),ox=162,oy=s-114,a=Math.atan2(vise[1]-oy,vise[0]-ox);for(let q=0;q<4;q++){const e=a+(Math.random()-.5)*.13,v=640+Math.random()*160;J.push([ox+Math.cos(a)*44,oy+Math.sin(a)*44,Math.cos(e)*v,Math.sin(e)*v,0,vise[0]+(Math.random()-.5)*34,vise[1]])}}
  feu=feu.map((f,c)=>f>.03?Math.min(1.25,f+t*.03+(feu[c-1]>.3||feu[c+1]>.3?t*.035:0)):(feu[c-1]>.45||feu[c+1]>.45)&&Math.random()<t*.25?.12:0);$("#j i").style.width=reste/DUREE[outil]*100+"%";if(feu.every(f=>f<=.03)){feu.fill(0);fini(true)}else if(reste<=0&&!J.length)fini(false)}
 for(const p of J){p[0]+=p[2]*t;p[1]+=p[3]*t;p[3]+=30*t;p[4]+=t;if(p[0]>=p[5]){p[4]=9;if(Math.abs(p[5]-cx)>l/2+18||p[6]<b-34||p[6]>b+36)continue;const c=Math.max(0,Math.min(8,Math.round((p[5]-cx)/(l/9)+4)));for(const[k,w]of[[c,1],[c-1,.4],[c+1,.4]])if(feu[k]>0)feu[k]=Math.max(0,feu[k]-w*.013)}else if(p[1]>sol()+26)p[4]=9}J=J.filter(p=>p[4]<1.2&&p[0]<W+20);
 for(const p of P){p[0]+=p[2]*t+Math.sin(p[4]*9+p[0])*.4;p[1]+=p[3]*t;p[4]+=t}P=P.filter(p=>p[4]<p[5]);if(boum>0)boum=Math.max(0,boum-t*1.1)}
function flamme(){x.globalCompositeOperation="lighter";for(const p of P){const k=p[4]/p[5],r=p[6]*(1-k*.65),g=x.createRadialGradient(p[0],p[1],0,p[0],p[1],r),a=(1-k)*.55,gz=C[i][0]==="gaz";g.addColorStop(0,gz?`rgba(150,200,255,${a})`:`rgba(255,${225-k*120|0},${120-k*110|0},${a})`);g.addColorStop(1,gz?"rgba(60,110,255,0)":"rgba(255,70,10,0)");x.fillStyle=g;x.beginPath();x.arc(p[0],p[1],r,0,7);x.fill()}x.globalCompositeOperation="source-over";
 for(const p of J){const co=outil==="poudre"?"236,232,214":outil==="co2"?"226,240,248":"120,200,240",r=outil==="eau"||outil==="cuisine"?3+p[4]*8:5+p[4]*26;x.fillStyle=`rgba(${co},${outil==="eau"||outil==="cuisine"?.6:.2})`;x.beginPath();x.arc(p[0],p[1],r,0,7);x.fill()}
 if(phase==="attaque"){x.strokeStyle="rgba(255,255,255,.7)";x.lineWidth=2;x.beginPath();x.arc(vise[0],vise[1],14,0,7);x.moveTo(vise[0]-20,vise[1]);x.lineTo(vise[0]+20,vise[1]);x.moveTo(vise[0],vise[1]-20);x.lineTo(vise[0],vise[1]+20);x.stroke()}
 if(boum){const[cx]=Z[C[i][0]],r=(1-boum)*520+60,g=x.createRadialGradient(cx,base()-60,0,cx,base()-60,r);g.addColorStop(0,`rgba(255,220,140,${boum*.9})`);g.addColorStop(.5,`rgba(255,110,30,${boum*.6})`);g.addColorStop(1,"rgba(255,60,0,0)");x.fillStyle=g;x.fillRect(0,0,W,H)}}
function tour(n){requestAnimationFrame(tour);if(document.hidden||n-avant<30)return;const t=Math.min(.06,(n-avant)/1000);avant=n;pas(t);decor();flamme()}taille();vise=[560,300];charge(Math.max(0,C.findIndex(c=>c[0]==="__D__")));requestAnimationFrame(tour);
</script></body></html>"""


def fire_drill(fire=""):
    """Ouvre l'exercice incendie."""
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p, j = studio.APPS / NOM, lambda x: json.dumps(x, ensure_ascii=False)
    p.write_text(studio.avec_kit(PAGE.replace("__C__", j(CAS)).replace("__M__", j(MOYENS)).replace("__D__", fire if fire in [c[0] for c in CAS] else "corbeille")), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[feu] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def direct(q):
    import brain
    k = "armoire" if re.search(r"electri", q) else "friteuse" if re.search(r"huile|friteuse|cuisine", q) else "gaz" if re.search(r"\bgaz\b", q) else "flaque" if re.search(r"essence|liquide|solvant", q) else ""
    brain._cartes("fire_drill", fire_drill(k))
    return "L'exercice incendie est ouvert, monsieur : cinq feux.\n1. Choisissez le moyen : le mauvais montre ce qu'il provoque.\n2. Maintenez appuyé, visez la base des flammes, balayez.\n3. L'extincteur se vide : le CO2 et la poudre durent environ dix secondes.\nObjectif : les cinq sans faute. Cela ne remplace pas l'exercice sur feu réel."


SPECS = [("fire_drill", "Ouvre l'exercice incendie simulé : choisir le bon extincteur et éteindre le feu. Pour réviser la sécurité incendie ou le SSIAP.",
          {"type": "object", "properties": {"fire": {"type": "string", "enum": [c[0] for c in CAS]}}, "required": []})]
FUNCS = {"fire_drill": fire_drill}
DANGEROUS = set()
