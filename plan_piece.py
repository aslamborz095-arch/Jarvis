"""Plan d'une pièce à l'échelle : meubles aux vraies tailles, à glisser ; signale ce qui se chevauche, bloque la porte ou reste inaccessible (01/01/2027).
Placement calculé dans la page, sans IA. Une page par pièce, jamais écrasée."""
import json, re

# nom: (largeur, profondeur en cm, genre) ; genre : h = haut (pas devant la fenêtre), s = siège qui se pousse, t = posé au sol
CAT = {"Lit 90": (90, 190, ""), "Lit 140": (140, 190, ""), "Lit 160": (160, 200, ""), "Canapé": (200, 90, ""), "Canapé-lit": (190, 95, ""), "Fauteuil": (80, 80, ""), "Table": (120, 75, ""), "Petite table": (70, 70, ""), "Table basse": (90, 50, ""),
       "Chaise": (45, 45, "s"), "Bureau": (120, 60, ""), "Armoire": (120, 60, "h"), "Commode": (80, 45, ""), "Étagère": (80, 30, "h"), "Meuble télé": (140, 40, ""), "Chevet": (40, 40, ""), "Frigo": (60, 65, "h"), "Cuisine": (180, 60, ""),
       "Lave-linge": (60, 60, ""), "Imprimante 3D": (50, 50, ""), "Arbre à chat": (50, 50, "h"), "Tapis": (160, 230, "t"), "Tapis d'entraînement": (200, 200, "t")}
MOTS = [(r"lits? (?:de )?160|lits? queen", "Lit 160"), (r"lits? (?:de )?90|lits? simples?|lits? une place", "Lit 90"), (r"canapes?[- ]lits?|clic[- ]clac|bz", "Canapé-lit"), (r"lits?", "Lit 140"), (r"canapes?|sofas?", "Canapé"), (r"fauteuils?", "Fauteuil"),
        (r"tables? basses?", "Table basse"), (r"tables? de (?:chevet|nuit)|chevets?", "Chevet"), (r"petites? tables?", "Petite table"), (r"tables?", "Table"), (r"chaises?", "Chaise"), (r"bureaux?", "Bureau"), (r"armoires?|penderies?|dressings?", "Armoire"),
        (r"commodes?", "Commode"), (r"etageres?|bibliotheques?", "Étagère"), (r"meubles? (?:de )?(?:tele|tv)|teles?|tv", "Meuble télé"), (r"frigos?|refrigerateurs?", "Frigo"), (r"cuisines?|kitchenettes?", "Cuisine"), (r"lave[- ]linges?|machines? a laver", "Lave-linge"),
        (r"imprimantes? 3d", "Imprimante 3D"), (r"arbres? a chats?", "Arbre à chat"), (r"tapis (?:de |d')(?:lutte|sport|entrainement|combat)", "Tapis d'entraînement"), (r"tapis", "Tapis")]
NB = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6}
PIECES = {"studio": "Studio", "chambre": "Chambre", "salon": "Salon", "sejour": "Séjour", "garage": "Garage", "cuisine": "Cuisine", "bureau": "Bureau", "piece": "Pièce", "appartement": "Appartement"}

PAGE = r"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__T__</title><style>
body{padding:22px 20px 50px}main{max-width:1060px;display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:16px 34px;align-items:start}.haut{grid-column:1/-1;display:flex;flex-wrap:wrap;gap:10px 20px;align-items:center;justify-content:space-between}.haut h1{font-size:28px}
#s svg{display:block;width:100%;height:auto;max-height:76vh;touch-action:none;user-select:none;-webkit-user-select:none}.sol{fill:var(--carte)}.mur{fill:none;stroke:var(--encre);stroke-width:10}.gr{stroke:var(--trait);stroke-width:1}
.o{cursor:grab;outline:none}.o rect{fill:color-mix(in srgb,var(--accent) 17%,var(--carte));stroke:var(--accent);stroke-width:2.5;transition:fill .2s,stroke .2s}.o.t rect{fill:color-mix(in srgb,var(--second) 9%,transparent);stroke:var(--second);stroke-dasharray:8 7}.o.ko rect{fill:color-mix(in srgb,var(--rouge) 26%,var(--carte));stroke:var(--rouge)}.o.ch rect{stroke-width:6}.o.pris{cursor:grabbing}
svg text{fill:var(--encre);font-family:var(--texte);text-anchor:middle;dominant-baseline:central;pointer-events:none}.cote{stroke:var(--second);stroke-width:2}svg .ct{fill:var(--second);font-weight:600;paint-order:stroke;stroke:var(--fond);stroke-width:6}.pte{fill:none;stroke:var(--doux);stroke-width:2.5;stroke-dasharray:6 6}.ouv{stroke:var(--fond);stroke-width:12}.vit{stroke:var(--accent);stroke-width:5}
#a{display:grid;gap:8px;margin-bottom:20px;list-style:none;padding:0}#a li{padding-left:22px;position:relative;line-height:1.4}#a li::before{content:"";position:absolute;left:0;top:.45em;width:10px;height:10px;border-radius:50%;background:var(--vert)}#a li.ko::before{background:var(--rouge)}#a li.mi::before{background:var(--second)}
#c{margin-bottom:22px;min-height:96px}#c h2{margin-bottom:2px}#c p{color:var(--doux);margin-bottom:10px}.cat{display:flex;flex-wrap:wrap;gap:8px}.cat button{min-height:40px;padding:0 13px;font-weight:500}details summary{cursor:pointer;font-weight:600;margin-bottom:12px}
@media(max-width:800px){main{grid-template-columns:minmax(0,1fr)}}@media print{.cat,details,#c{display:none}}</style></head><body data-theme="nuit"><main>
<div class="haut"><h1 id="t"></h1><div class="rang"><button class="fort" id="auto">Placer pour moi</button><button id="piece">La pièce</button><button class="nu" id="imp">Imprimer</button></div></div>
<div id="s"></div><div><ul id="a" aria-live="polite"></ul><div id="c"></div><details open><summary>Ajouter un meuble</summary><div class="cat" id="cat"></div></details></div></main><script>
const DEP=__D__,CAT=__C__,d=Kit.memo("plan",DEP),$=Kit.$,el=Kit.el,e=Kit.esc,P=60;let ch=-1,tire=null;
const m=v=>(v/100).toLocaleString("fr-FR",{maximumFractionDigits:2})+" m",dim=o=>o.r%2?[o.p,o.l]:[o.l,o.p],boite=o=>{const[a,b]=dim(o);return[o.x,o.y,o.x+a,o.y+b]},coupe=(a,b)=>a[0]<b[2]-1&&b[0]<a[2]-1&&a[1]<b[3]-1&&b[1]<a[3]-1;
const mur=(o)=>{const{l,h}=d.v;return o.m==="bas"?[o.x,h,o.x+o.w,h]:o.m==="haut"?[o.x,0,o.x+o.w,0]:o.m==="gauche"?[0,o.x,0,o.x+o.w]:[l,o.x,l,o.x+o.w]};
const zone=(o,p)=>{const{l,h}=d.v,w=o.w;return o.m==="bas"?[o.x,h-p,o.x+w,h]:o.m==="haut"?[o.x,0,o.x+w,p]:o.m==="gauche"?[0,o.x,p,o.x+w]:[l-p,o.x,l,o.x+w]};
// Ce qu'une personne de 60 cm de large peut atteindre depuis la porte, sur une grille de 10 cm
function acces(O){const{l,h,porte}=d.v,X=Math.ceil(l/10),Y=Math.ceil(h/10),q=P/2,vu=new Uint8Array(X*Y),B=O.filter(o=>!o.g||o.g==="h").map(boite),libre=(x,y)=>x>=q-5&&y>=q-5&&x<=l-q+5&&y<=h-q+5&&!B.some(b=>x>b[0]-q+4&&x<b[2]+q-4&&y>b[1]-q+4&&y<b[3]+q-4);
 const z=zone(porte,70),F=[];for(let j=0;j<Y;j++)for(let i=0;i<X;i++){const x=i*10+5,y=j*10+5;if(x>z[0]&&x<z[2]&&y>z[1]&&y<z[3]&&libre(x,y)){vu[j*X+i]=1;F.push([i,j])}}
 while(F.length){const[i,j]=F.pop();for(const[a,b]of[[1,0],[-1,0],[0,1],[0,-1]]){const u=i+a,v=j+b;if(u<0||v<0||u>=X||v>=Y||vu[v*X+u])continue;if(libre(u*10+5,v*10+5)){vu[v*X+u]=1;F.push([u,v])}}}
 return o=>{if(o.g==="t")return true;const b=boite(o),k=q+14;for(let j=Math.max(0,(b[1]-k)/10|0);j<Math.min(Y,(b[3]+k)/10);j++)for(let i=Math.max(0,(b[0]-k)/10|0);i<Math.min(X,(b[2]+k)/10);i++)if(vu[j*X+i])return true;return false}}
function controle(){const{l,h,o:O,porte,fen}=d.v,ko=new Set,A=[],pt=zone(porte,porte.w),fe=fen.w?zone(fen,35):null;
 O.forEach((a,i)=>{if(a.g==="t")return;const A1=boite(a);O.forEach((b,j)=>{if(j<=i||b.g==="t"||a.g==="s"&&b.n.includes("able")||b.g==="s"&&a.n.includes("able")||a.g==="s"&&b.n==="Bureau"||b.g==="s"&&a.n==="Bureau")return;if(coupe(A1,boite(b))){ko.add(i).add(j);A.push(["ko",`${a.n} et ${b.n.toLowerCase()} se chevauchent.`])}})
  if(coupe(A1,pt)){ko.add(i);A.push(["ko",`${a.n} : gêne l'ouverture de la porte.`])}else if(fe&&a.g==="h"&&coupe(A1,fe))A.push(["mi",`${a.n} : devant la fenêtre.`])});
 if(A.filter(x=>x[1].includes("chevauchent")).length>3)A.splice(0,A.length,["ko","Trop de meubles pour cette pièce : retirez-en un ou deux, ou agrandissez-la."]);
 const ok=acces(O);O.forEach((o,i)=>{if(!ko.has(i)&&!ok(o)){ko.add(i);A.push(["ko",`${o.n} : inaccessible, il manque un passage de 60 cm.`])}});
 const s=O.filter(o=>o.g!=="t").reduce((a,o)=>a+o.l*o.p,0)/1e4,S=l*h/1e4;if(O.length&&!A.length)A.push(["",`Tout tient, avec des passages d'au moins 60 cm.`]);
 A.push([s/S>.5?"mi":"",`${S.toLocaleString("fr-FR",{maximumFractionDigits:1})} m² au sol, dont ${Math.round(s/S*100)} % occupés par les meubles.`]);return{ko,A}}
function dessin(){const{l,h,o:O,porte,fen}=d.v,{ko,A}=controle(),M=44,T=Math.max(13,Math.min(24,l/24));let g="";for(let x=100;x<l;x+=100)g+=`<line class="gr" x1="${x}" x2="${x}" y1="0" y2="${h}"/>`;for(let y=100;y<h;y+=100)g+=`<line class="gr" x1="0" x2="${l}" y1="${y}" y2="${y}"/>`;
 const q=mur(porte),w=porte.w,arc={bas:`M${q[0]} ${h}V${h-w}A${w} ${w} 0 0 1 ${q[2]} ${h}`,haut:`M${q[0]} 0V${w}A${w} ${w} 0 0 0 ${q[2]} 0`,gauche:`M0 ${q[1]}H${w}A${w} ${w} 0 0 1 0 ${q[3]}`,droite:`M${l} ${q[1]}H${l-w}A${w} ${w} 0 0 0 ${l} ${q[3]}`}[porte.m],L=(k,c)=>`<line class="${c}" x1="${k[0]}" y1="${k[1]}" x2="${k[2]}" y2="${k[3]}"/>`;
 const ordre=O.map((o,i)=>i).sort((a,b)=>(O[b].g==="t")-(O[a].g==="t")||(a===ch)-(b===ch));
 const M2=ordre.map(i=>{const o=O[i],[a,b]=dim(o),n=o.n,t=Math.max(9,Math.min(T,Math.max(a,b)*1.7/n.length,Math.min(a,b)*.55)),tour=b>a*1.25;return`<g class="o ${o.g==="t"?"t":""} ${ko.has(i)?"ko":""} ${i===ch?"ch":""}" data-i="${i}" tabindex="0" role="button" aria-label="${e(n)}, ${m(a)} sur ${m(b)}"><rect x="${o.x}" y="${o.y}" width="${a}" height="${b}" rx="6"/><text font-size="${t}" x="${o.x+a/2}" y="${o.y+(o.g==="t"?Math.min(20,b/2):b/2)}" ${tour&&o.g!=="t"?`transform="rotate(-90 ${o.x+a/2} ${o.y+b/2})"`:""}>${e(n)}</text></g>`}).join("");
 let C="";const o=O[ch];if(o){const b=boite(o),cx=(b[0]+b[2])/2,cy=(b[1]+b[3])/2,c=(x1,y1,x2,y2,v)=>v<15?"":`<line class="cote" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"/><text class="ct" font-size="${T*.95}" x="${(x1+x2)/2}" y="${(y1+y2)/2}">${Math.round(v)}</text>`;C=c(0,cy,b[0],cy,b[0])+c(b[2],cy,l,cy,l-b[2])+c(cx,0,cx,b[1],b[1])+c(cx,b[3],cx,h,h-b[3])}
 $("#s").innerHTML=`<svg viewBox="${-M} ${-M} ${l+2*M} ${h+2*M}" role="group" aria-label="Plan de la pièce"><rect class="sol" width="${l}" height="${h}"/>${g}<rect class="mur" x="-5" y="-5" width="${l+10}" height="${h+10}"/>${L(q.map((v,i)=>v+(porte.m==="bas"&&i%2?5:porte.m==="haut"&&i%2?-5:porte.m==="gauche"&&!(i%2)?-5:porte.m==="droite"&&!(i%2)?5:0)),"ouv")}<path class="pte" d="${arc}"/>${M2}${fen.w?L(mur(fen).map((v,i)=>v+(fen.m==="bas"&&i%2?5:fen.m==="haut"&&i%2?-5:fen.m==="gauche"&&!(i%2)?-5:fen.m==="droite"&&!(i%2)?5:0)),"vit"):""}${C}<text font-size="${T}" x="${l/2}" y="-28">${m(l)}</text><text font-size="${T}" x="-28" y="${h/2}" transform="rotate(-90 -28 ${h/2})">${m(h)}</text></svg>`;
 $("#t").textContent=d.v.t;$("#a").replaceChildren(...A.slice(0,7).map(([k,t])=>el(`<li class="${k}">${e(t)}</li>`)));$("#auto").hidden=!O.length}
function choisi(){const o=d.v.o[ch],c=$("#c");if(!o)return c.replaceChildren(el(`<p>${d.v.o.length?"Touchez un meuble pour le tourner, le régler ou voir ses distances aux murs, en centimètres.":"Pièce vide. Ajoutez vos meubles, puis « Placer pour moi »."}</p>`));
 c.replaceChildren(el(`<h2>${e(o.n)}</h2>`),el(`<p>${m(o.l)} sur ${m(o.p)}</p>`));const r=el('<div class="rang"><button>Tourner</button><button>Modifier</button><button class="nu">Retirer</button></div>');r.children[0].onclick=()=>{o.r=(o.r+1)%2;borne(o);tout()};
 r.children[1].onclick=()=>Kit.fiche("Modifier",[{nom:"n",label:"Nom",requis:1},{nom:"l",label:"Largeur (cm)",type:"number",requis:1,demi:1},{nom:"p",label:"Profondeur (cm)",type:"number",requis:1,demi:1}],o,v=>{Object.assign(o,{n:v.n,l:taille(v.l,10,600),p:taille(v.p,10,600)});borne(o);tout()});
 r.children[2].onclick=()=>{const i=ch;d.v.o.splice(i,1);ch=-1;tout();Kit.mot(o.n+" retiré","Annuler",()=>{d.v.o.splice(i,0,o);tout()})};c.append(r)}
const taille=(v,a,b)=>Math.min(b,Math.max(a,+v||a)),borne=o=>{const[a,b]=dim(o);o.x=Math.round(Math.max(0,Math.min(d.v.l-a,o.x)));o.y=Math.round(Math.max(0,Math.min(d.v.h-b,o.y)))},tout=()=>{d.garder();dessin();choisi()};
const pt=ev=>{const s=$("#s svg"),p=new DOMPoint(ev.clientX,ev.clientY).matrixTransform(s.getScreenCTM().inverse());return[p.x,p.y]};
$("#s").addEventListener("pointerdown",ev=>{const g=ev.target.closest(".o"),n=g?+g.dataset.i:-1;if(n!==ch){ch=n;dessin();choisi()}if(g){const o=d.v.o[n],[x,y]=pt(ev);tire={o,dx:x-o.x,dy:y-o.y};ev.preventDefault()}});
addEventListener("pointermove",ev=>{if(!tire)return;const[x,y]=pt(ev),o=tire.o,[a,b]=dim(o),X=[0,d.v.l-a],Y=[0,d.v.h-b];o.x=x-tire.dx;o.y=y-tire.dy;for(const q of d.v.o)if(q!==o&&q.g!=="t"&&o.g!=="t"){const k=boite(q);X.push(k[2],k[0]-a,k[0],k[2]-a);Y.push(k[3],k[1]-b,k[1],k[3]-b)}for(const v of X)if(Math.abs(o.x-v)<8){o.x=v;break}for(const v of Y)if(Math.abs(o.y-v)<8){o.y=v;break}borne(o);dessin()});
for(const n of["pointerup","pointercancel"])addEventListener(n,()=>{if(tire){tire=null;tout()}});
addEventListener("keydown",ev=>{const g=ev.target.closest?.(".o");if(!g)return;ch=+g.dataset.i;const o=d.v.o[ch],k={ArrowLeft:[-5,0],ArrowRight:[5,0],ArrowUp:[0,-5],ArrowDown:[0,5]}[ev.key];if(k){o.x+=k[0];o.y+=k[1]}else if(ev.key==="r"||ev.key==="Enter")o.r=(o.r+1)%2;else return;ev.preventDefault();borne(o);tout();$(`#s [data-i="${ch}"]`)?.focus()});
// Placement : du plus grand au plus petit, contre les murs, porte libre et tout accessible
function place(){const{l,h,porte,fen}=d.v,pte=zone(porte,porte.w+5),fe=fen.w?zone(fen,35):null,fixes=[],rate=[],ordre=[...d.v.o].sort((a,b)=>(a.g==="s")-(b.g==="s")||(a.g==="t")-(b.g==="t")||b.l*b.p-a.l*a.p);
 for(const o of ordre){let best=null;const essai=(x,y,r,pen)=>{const c={...o,x,y,r},b=boite(c);if(b[0]<0||b[1]<0||b[2]>l||b[3]>h)return;if(o.g!=="t"){if(coupe(b,pte)||fixes.some(f=>f.g!=="t"&&coupe(b,boite(f))))return;if(o.g==="h"&&fe&&coupe(b,fe))return}
   let s=pen;const coin=(b[0]<1||b[2]>l-1)+(b[1]<1||b[3]>h-1);s-=coin*12;for(const f of fixes){const k=boite(f);if(f.g!=="t"&&(Math.abs(b[0]-k[2])<1||Math.abs(b[2]-k[0])<1)&&b[1]<k[3]&&k[1]<b[3])s-=6;if(f.g!=="t"&&(Math.abs(b[1]-k[3])<1||Math.abs(b[3]-k[1])<1)&&b[0]<k[2]&&k[0]<b[2])s-=6}
   if(o.n==="Bureau"&&fen.w){const q=mur(fen);s+=Math.hypot((b[0]+b[2]-q[0]-q[2])/2,(b[1]+b[3]-q[1]-q[3])/2)/14}s-=Math.hypot((b[0]+b[2])/2-(pte[0]+pte[2])/2,(b[1]+b[3])/2-(pte[1]+pte[3])/2)/(o.n.startsWith("Lit")?16:45);
   const pr={Chevet:"Lit",Frigo:"Cuisine"}[o.n],v=pr&&fixes.find(f=>f.n.startsWith(pr));if(v){const k=boite(v);if(fixes.some(f=>f.n===o.n&&Math.hypot(f.x-x,f.y-y)<100))s+=60;s+=(Math.max(0,k[0]-b[2],b[0]-k[2])+Math.max(0,k[1]-b[3],b[1]-k[3]))/3+Math.min(b[0],b[1],l-b[2],h-b[3])/4}
   if(best&&s>=best.s)return;if(o.g!=="t"&&o.g!=="s"){const T=[...fixes,c],ok=acces(T);if(!T.every(ok))return}best={s,x,y,r}};
  if(o.g==="t"){const[a,b]=[o.l,o.p];essai((l-a)/2,(h-b)/2,0,0);essai((l-b)/2,(h-a)/2,1,1)}
  else if(o.g==="s"){const T=fixes.filter(f=>/able$|Bureau/.test(f.n)&&!/basse|chevet/.test(f.n));for(const t of T){const k=boite(t);for(const[x,y]of[[(k[0]+k[2]-o.l)/2,k[3]],[(k[0]+k[2]-o.l)/2,k[1]-o.p],[k[2],(k[1]+k[3]-o.p)/2],[k[0]-o.l,(k[1]+k[3]-o.p)/2],[k[0]+5,k[3]],[k[2]-o.l-5,k[3]],[k[0]+5,k[1]-o.p],[k[2]-o.l-5,k[1]-o.p]])essai(x,y,0,t.n==="Bureau"?(fixes.some(f=>f.g==="s"&&Math.hypot(f.x-x,f.y-y)<130)?40:-60):0)}}
  if(!best)for(const r of[0,1]){const[a,b]=dim({...o,r});for(let x=0;x<=l-a;x+=10){essai(x,0,r,r?30:0);essai(x,h-b,r,r?30:0)}for(let y=0;y<=h-b;y+=10){essai(0,y,r,r?0:30);essai(l-a,y,r,r?0:30)}essai(l-a,h-b,r,0);essai(l-a,0,r,0);essai(0,h-b,r,0)}
  if(!best&&o.g!=="h")for(const r of[0,1])for(let x=0;x<=l;x+=20)for(let y=0;y<=h;y+=20)essai(x,y,r,60);
  if(best){Object.assign(o,{x:best.x,y:best.y,r:best.r});fixes.push(o)}else rate.push(o)}
 return rate}
function auto(){const av=JSON.stringify(d.v.o),r=place();r.forEach(borne);ch=-1;tout();Kit.mot(r.length?"Ne rentre pas bien : "+r.map(o=>o.n.toLowerCase()).join(", "):"Meubles placés","Annuler",()=>{d.v.o=JSON.parse(av);tout()})}
$("#auto").onclick=auto;$("#imp").onclick=()=>print();
$("#piece").onclick=()=>{const v=d.v,M=[["bas","En bas"],["haut","En haut"],["gauche","À gauche"],["droite","À droite"]];Kit.fiche("La pièce",[{nom:"t",label:"Nom",requis:1},{nom:"l",label:"Largeur (cm)",type:"number",requis:1,demi:1},{nom:"h",label:"Longueur (cm)",type:"number",requis:1,demi:1},{nom:"pm",label:"Mur de la porte",options:M,demi:1},{nom:"px",label:"Distance au coin (cm)",type:"number",demi:1},{nom:"fm",label:"Mur de la fenêtre",options:M,demi:1},{nom:"fx",label:"Distance au coin (cm)",type:"number",demi:1},{nom:"fw",label:"Largeur de la fenêtre (cm), 0 si aucune",type:"number"}],{t:v.t,l:v.l,h:v.h,pm:v.porte.m,px:v.porte.x,fm:v.fen.m,fx:v.fen.x,fw:v.fen.w},x=>{v.t=x.t;v.l=taille(x.l,120,1500);v.h=taille(x.h,120,1500);const L=k=>k==="bas"||k==="haut"?v.l:v.h;v.porte={m:x.pm,w:v.porte.w,x:taille(x.px||0,0,L(x.pm)-v.porte.w)};v.fen={m:x.fm,w:Math.min(L(x.fm),Math.max(0,+x.fw||0)),x:0};v.fen.x=taille(x.fx||0,0,L(x.fm)-v.fen.w);v.o.forEach(borne);tout()})};
$("#cat").replaceChildren(...Object.entries(CAT).map(([n,[l,p,g]])=>{const b=el(`<button>${e(n)}</button>`);b.title=l+" × "+p+" cm";b.onclick=()=>{const o={n,l,p,g,r:0,x:(d.v.l-l)/2,y:(d.v.h-p)/2};borne(o);d.v.o.push(o);ch=d.v.o.length-1;tout()};return b}));
if(d.v.neuf){delete d.v.neuf;if(d.v.o.length){place().forEach(borne)}}tout();
</script></body></html>"""


def _meubles(q):
    """Meubles cités, avec leur nombre."""
    L, q = [], " " + q + " "
    for rx, nom in MOTS:
        for m in list(re.finditer(rf"(?:\b(\d|{'|'.join(NB)}) )?\b(?:petite? |grande? )?(?:{rx})\b(?! ?(?:de )?\d+ ?m)", q)):
            n = m[1]
            L += [nom] * min(6, int(n) if n and n.isdigit() else NB.get(n, 1))
            q = q[:m.start()] + " " + "_" * (m.end() - m.start() - 1) + q[m.end():]
    return L[:16]


def _mesures(q):
    """(largeur, longueur) en cm, et ce qui a été supposé."""
    q = re.sub(r"(?<=\d),(?=\d)", ".", q)
    m = re.search(r"(\d+(?:\.\d+)?) ?(?:m|metres?)? ?(?:sur|par|x|×|\*) ?(\d+(?:\.\d+)?) ?(m|metres?|cm)?\b", q)
    if m:
        k = 1 if m[3] == "cm" or float(m[1]) >= 100 else 100
        return float(m[1]) * k, float(m[2]) * k, ""
    m = re.search(r"(\d+(?:\.\d+)?) ?(?:m2|m²|metres? carres?)", q)
    if m:
        s = float(m[1]) * 1e4
        l = round((s * .8) ** .5 / 5) * 5
        return l, round(s / l / 5) * 5, f"Je n'ai que la surface : j'ai supposé {l / 100:.2f} m sur {s / l / 100:.2f} m. ".replace(".", ",", 2)
    return 350, 450, "Dimensions non dites : j'ai mis 3,50 m sur 4,50 m. "


def room_plan(title="", width_cm=0, length_cm=0, furniture=None):
    import studio, threading
    try:
        l, h = float(width_cm or 350), float(length_cm or 450)
    except (TypeError, ValueError):
        return "Refusé : width_cm et length_cm sont des nombres, en centimètres."
    if not (120 <= l <= 1500 and 120 <= h <= 1500):
        return "Refusé : une pièce mesure entre 1,20 m et 15 m de côté, en centimètres."
    l, h = round(l), round(h)
    if isinstance(furniture, str):
        furniture = re.split(r"[,;\n]", furniture)
    from toolbox import plain
    noms = []
    for x in furniture or []:
        x = str(x).strip()
        noms += [x] if x in CAT else _meubles(plain(x))
    O = [{"n": n, "l": CAT[n][0], "p": CAT[n][1], "g": CAT[n][2], "r": 0, "x": 0, "y": 0} for n in noms[:16]]
    t = re.sub(r'[\\/:*?"<>|]', " ", (title or "Pièce")).strip()[:40] or "Pièce"
    D = {"t": t, "l": l, "h": h, "porte": {"m": "bas", "x": max(0, min(20, l - 80)), "w": 80}, "fen": {"m": "haut", "x": max(0, round((l - min(120, l * .5)) / 2)), "w": round(min(120, l * .5))}, "o": O, "neuf": 1}
    studio.APPS.mkdir(parents=True, exist_ok=True)
    n, p = 1, studio.APPS / f"Plan - {t}.html"
    while p.exists():
        n += 1
        p = studio.APPS / f"Plan - {t} {n}.html"
    js = lambda v: json.dumps(v, ensure_ascii=False).replace("<", "\\u003c")
    import html
    p.write_text(studio.avec_kit(PAGE.replace("__T__", html.escape(f"Plan - {t}")).replace("__C__", js(CAT)).replace("__D__", js(D))), encoding="utf-8")
    threading.Thread(target=lambda: studio.vignette(p, studio.APERCUS / f"{p.stem}.png"), daemon=True).start()
    f = lambda v: f"{v / 100:.2f}".replace(".", ",")
    return f"Page créée : {p}\nPlan « {t} » à l'échelle, {f(l)} m sur {f(h)} m" + (f", avec {len(O)} meuble{'s' if len(O) > 1 else ''} déjà placé{'s' if len(O) > 1 else ''}" if O else ", vide") + ".\nPorte en bas et fenêtre en haut par défaut : réglez-les dans « La pièce ». Tailles de meubles courantes, à corriger avec les vôtres."


def dit(m):
    import brain
    from toolbox import plain
    q = plain(m.string)
    l, h, note = _mesures(q)
    nom = next((v for k, v in PIECES.items() if re.search(rf"\b(?:plan|mon|ma|mes|un|une|le|la|du|futur|future) (?:futur |future |petit |petite )?{k}\b", q)), "Pièce")
    x = re.split(r"\b(?:avec|contenant|je veux y mettre|j'ai|et y mettre|meubles?)\b", q, maxsplit=1)
    r = room_plan(nom, l, h, _meubles(x[1]) if len(x) > 1 else [])
    if r.startswith("Refusé"):
        return r[9:].capitalize()
    brain._cartes("room_plan", r)
    return note + r.split("\n", 1)[1]


SPECS = [("room_plan", "Plan d'une pièce à l'échelle avec ses meubles, à déplacer : vérifie que tout tient. furniture = noms parmi : " + ", ".join(CAT) + ". Seulement ceux qu'il cite.",
          {"type": "object", "properties": {"title": {"type": "string"}, "width_cm": {"type": "number"}, "length_cm": {"type": "number"}, "furniture": {"type": "array", "items": {"type": "string"}}}, "required": ["width_cm", "length_cm"]})]
FUNCS = {"room_plan": room_plan}
DANGEROUS = set()
