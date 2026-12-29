"""Mécanismes animés : moteur à quatre temps, embrayage de moto, frein à disque. Dessins calculés, à manipuler dans la scène.
Avant (29/12) : cinq phrases à lire, avec l'embrayage d'une voiture décrit pour une moto."""
import re

STYLE = """body{padding:22px 20px 50px}main{max-width:860px;display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:8px 34px;align-items:start}h1{grid-column:1/3;font-size:clamp(23px,4vw,30px);margin-bottom:4px}
svg.vue{width:100%;max-height:74vh;display:block}svg text{font:500 13px var(--texte);fill:var(--doux)}.cadre{position:sticky;top:8px}
#e{font:600 clamp(24px,4vw,32px)/1.15 var(--titre);letter-spacing:-.01em;margin:10px 0 8px}#x{color:var(--doux);min-height:6.4em;line-height:1.5}label.g{display:block;margin:18px 0 6px;font-weight:500}label.g span{color:var(--doux);font-weight:400;font-variant-numeric:tabular-nums;float:right}input[type=range]{width:100%;accent-color:var(--accent);height:34px;padding:0}
.b{display:flex;flex-wrap:wrap;gap:8px;margin-top:14px}.b button.on{background:var(--accent);color:var(--sur);border-color:var(--accent)}ul.s{padding:0;list-style:none;margin-top:22px}ul.s li{border-top:1px solid var(--trait);padding:11px 0;color:var(--doux);line-height:1.45}ul.s b{color:var(--encre);font-weight:600}
@media(max-width:700px){main{grid-template-columns:minmax(0,1fr)}h1{grid-column:1}.cadre{position:static}svg.vue{max-height:52vh}#x{min-height:5em}}"""
GABARIT = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__T__</title><style>""" + STYLE + """</style></head><body data-theme="nuit"><main><h1>__T__</h1><div class="cadre">__SVG__</div><div><p id="e" role="status"></p><p id="x"></p>__REG__<ul class="s">__SAVOIR__</ul></div></main><script>
const $=Kit.$,CALME=matchMedia("(prefers-reduced-motion:reduce)").matches,A=(s,o)=>{const n=$(s);for(const k in o)n.setAttribute(k,o[k])},dire=(t,x)=>{if($("#e").textContent!==t){$("#e").textContent=t;$("#x").textContent=x}};let avant=0;
function boucle(f){const g=t=>{requestAnimationFrame(g);if(document.hidden||t-avant<30)return;const d=Math.min(.06,(t-avant)/1000);avant=t;f(d)};requestAnimationFrame(g)}
__JS__</script></body></html>"""

MOTEUR = dict(titre="Moteur à quatre temps", svg="""<svg class="vue" viewBox="0 0 360 500" role="img" aria-label="Coupe d'un cylindre : piston, bielle, vilebrequin, soupapes">
<rect id="gaz" x="112" width="136" y="140" height="40" rx="3"/><path d="M104 140V312M256 140V312" stroke="var(--doux)" stroke-width="9" stroke-linecap="round"/><path d="M100 136H138M166 136H194M222 136H260" stroke="var(--doux)" stroke-width="9" stroke-linecap="round"/>
<path d="M138 132C132 100 100 96 56 96M166 132C166 80 120 70 56 70" fill="none" stroke="var(--trait)" stroke-width="3"/><path d="M222 132C228 100 260 96 304 96M194 132C194 80 240 70 304 70" fill="none" stroke="var(--trait)" stroke-width="3"/>
<text x="16" y="58">Air et essence</text><text x="262" y="58">Échappement</text><g id="fl"></g><g id="va"><path d="M152 54V134M138 137H166" stroke="var(--encre)" stroke-width="5" stroke-linecap="round"/></g><g id="ve"><path d="M208 54V134M194 137H222" stroke="var(--encre)" stroke-width="5" stroke-linecap="round"/></g>
<g id="ca" fill="var(--second)"><path d="M-13 0A13 13 0 0 1 13 0L5 29A5 5 0 0 1 -5 29Z"/></g><g id="ce" fill="var(--second)"><path d="M-13 0A13 13 0 0 1 13 0L5 29A5 5 0 0 1 -5 29Z"/></g>
<path d="M180 108V136" stroke="var(--doux)" stroke-width="7"/><g id="et" stroke="#ffe9a8" stroke-width="3" stroke-linecap="round"><path d="M180 144v14M172 146l-9 10M188 146l9 10"/></g>
<circle cx="180" cy="400" r="72" fill="none" stroke="var(--trait)" stroke-width="3"/><g id="vb"><path d="M-30 14A34 34 0 1 0 30 14L9 -56H-9Z" fill="var(--trait)"/></g><line id="bi" stroke="var(--encre)" stroke-width="13" stroke-linecap="round"/><circle id="ma" r="7" fill="var(--fond)"/>
<g id="pi"><rect x="113" y="-30" width="134" height="62" rx="7" fill="var(--doux)"/><path d="M113 -19H247M113 -10H247" stroke="var(--fond)" stroke-width="3"/><circle cx="180" cy="8" r="8" fill="var(--fond)"/></g><circle cx="180" cy="400" r="9" fill="var(--accent)"/></svg>""",
    reglages='<label class="g">Vitesse <span id="vt"></span><input id="v" type="range" min="0" max="100" value="22"></label><div class="b" id="t"></div>',
    savoir=["<b>Deux tours de vilebrequin</b> pour une seule explosion. Le reste du temps, l'élan fait le travail.", "<b>L'arbre à cames</b> tourne deux fois moins vite : chaque soupape s'ouvre une fois tous les deux tours.", "<b>L'allumage</b> part un peu avant le haut : l'explosion a besoin de temps pour pousser.", "<b>Plusieurs cylindres</b> se relaient : la poussée devient régulière."],
    js="""const T=[["Admission","La soupape d'entrée s'ouvre, le piston descend et aspire l'air mêlé d'essence."],["Compression","Les deux soupapes sont fermées. Le piston remonte et écrase le mélange dans un petit volume."],["Explosion","La bougie allume le mélange. Les gaz chauds poussent le piston : le seul temps qui donne de la force."],["Échappement","La soupape de sortie s'ouvre. Le piston remonte et chasse les gaz brûlés."]];
let a=40,but=null;const R=55,L=130,CY=400,H=140;$("#fl").innerHTML=[...Array(8)].map(()=>'<circle r="4"/>').join("");
$("#t").replaceChildren(...T.map((x,i)=>{const b=Kit.el(`<button>${x[0]}</button>`);b.onclick=()=>{$("#v").value=0;but=i*180+(i===2?25:90)};return b}));$("#v").oninput=()=>but=null;
const leve=(x,d)=>{let k=((x-d+720)%720);return k<200?Math.sin(k/200*Math.PI):0};
function dessine(){const r=a*Math.PI/180,mx=180+R*Math.sin(r),my=CY-R*Math.cos(r),py=my-Math.sqrt(L*L-(mx-180)**2),haut=py-30,k=Math.floor(a/180)%4,p=(a%180)/180,s=leve(a,-10),o=leve(a,530);
 A("#pi",{transform:`translate(0 ${py})`});A("#bi",{x1:180,y1:py+8,x2:mx,y2:my});A("#ma",{cx:mx,cy:my});A("#vb",{transform:`translate(180 ${CY}) rotate(${a})`});A("#gaz",{height:Math.max(0,haut-H),fill:["#58b8ec","#58b8ec","#ff8a3c","#8a97a0"][k],opacity:[.3,.3+.5*p,.95-.6*p,.4][k]});
 A("#va",{transform:`translate(0 ${s*16})`});A("#ve",{transform:`translate(0 ${o*16})`});A("#ca",{transform:`translate(152 40) rotate(${(a-90)/2})`});A("#ce",{transform:`translate(208 40) rotate(${(a-630)/2})`});A("#et",{opacity:a>348&&a<384?1:0});
 [...$("#fl").children].forEach((c,i)=>{const f=((a/90+i/8)%1),e=k===3&&o>.1,q=k===0&&s>.1;c.setAttribute("opacity",q||e?Math.sin(f*Math.PI):0);c.setAttribute("fill",e?"#a9b4bb":"#7fd0ff");const u=1-f;if(q){c.setAttribute("cx",56*u*u+2*u*f*140+f*f*152);c.setAttribute("cy",83*u*u+2*u*f*80+f*f*(150))}else{c.setAttribute("cx",208*u*u+2*u*f*214+f*f*306);c.setAttribute("cy",150*u*u+2*u*f*80+f*f*83)}});
 dire(T[k][0],T[k][1]);[...$("#t").children].forEach((b,i)=>b.classList.toggle("on",i===k))}
boucle(d=>{const v=+$("#v").value;$("#vt").textContent=v?"":"arrêt";if(but!==null){let e=((but-a)%720+720)%720;if(e<2||CALME){a=but;but=null}else a+=Math.min(e,Math.max(2,e*d*5))}else if(!CALME||v!==22)a+=v*v*.09*d+v*1.6*d;a%=720;dessine()});dessine();""")

EMBRAYAGE = dict(titre="Embrayage de moto", svg="""<svg class="vue" viewBox="0 0 420 400" role="img" aria-label="Coupe d'un embrayage : disques du moteur et disques de la boîte, serrés ou écartés">
<defs><pattern id="pm" width="12" height="22" patternUnits="userSpaceOnUse"><rect width="12" height="22" fill="var(--second)"/><rect width="12" height="6" fill="#8d5a1c"/></pattern><pattern id="pb" width="12" height="22" patternUnits="userSpaceOnUse"><rect width="12" height="22" fill="var(--accent)"/><rect width="12" height="6" fill="#23667f"/></pattern></defs>
<path d="M70 70H318M70 70V330M70 330H318" fill="none" stroke="url(#pm)" stroke-width="12"/><rect x="14" y="186" width="56" height="28" fill="url(#pm)"/><g id="ds"></g><rect id="nx" x="96" y="160" width="212" height="80" fill="url(#pb)" opacity=".9"/><rect x="180" y="190" width="228" height="20" fill="url(#pb)"/>
<g id="pl"><rect x="0" y="86" width="14" height="70" rx="3" fill="var(--doux)"/><rect x="0" y="244" width="14" height="70" rx="3" fill="var(--doux)"/></g><path id="r1" fill="none" stroke="var(--encre)" stroke-width="3" stroke-linejoin="round"/><path id="r2" fill="none" stroke="var(--encre)" stroke-width="3" stroke-linejoin="round"/><path d="M372 92V150M372 250V308" stroke="var(--doux)" stroke-width="6" stroke-linecap="round"/>
<text x="14" y="176">Moteur</text><text x="352" y="182">Boîte</text><text x="70" y="54">Cloche : tourne avec le moteur</text><text x="70" y="356">Ressorts et plateau : ils serrent les disques</text><g transform="translate(70 384)"><rect y="-10" width="12" height="12" fill="var(--second)"/><text x="18">Disques du moteur</text><rect x="170" y="-10" width="12" height="12" fill="var(--accent)"/><text x="188">Disques de la boîte</text></g></svg>""",
    reglages='<label class="g">Levier <span id="lt"></span><input id="l" type="range" min="0" max="100" value="0"></label><label class="g">Moteur <span id="mt"></span><input id="m" type="range" min="10" max="100" value="45"></label><label class="g" style="cursor:default">Roue arrière <span id="rt"></span></label><div class="jauge"><i id="ro"></i></div><div class="b"><button id="d" class="fort">Faire un démarrage</button></div>',
    savoir=["<b>Empilement.</b> Une moto a plusieurs petits disques, presque toujours dans l'huile. Une voiture en a un seul, grand et sec.", "<b>Le point de patinage</b> est la zone où les disques frottent sans être collés : c'est là que se dose un démarrage.", "<b>Il s'use</b> quand il patine longtemps : main posée sur le levier, départs à haut régime.", "<b>Signe d'usure :</b> le régime monte, la moto n'accélère pas. Vérifiez d'abord la garde au levier."],
    js="""const N=7;let mot=45,roue=45,om=0,ob=0,scene=null;$("#ds").innerHTML=[...Array(N*2)].map((_,i)=>i%2?`<g><rect width="7" y="108" height="52" fill="url(#pb)"/><rect width="7" y="240" height="52" fill="url(#pb)"/></g>`:`<g><rect width="9" y="76" height="70" fill="url(#pm)"/><rect width="9" y="254" height="70" fill="url(#pm)"/></g>`).join("");
$("#d").onclick=()=>{scene=0;roue=0;$("#l").value=100;$("#m").value=35};for(const s of ["#l","#m"])$(s).addEventListener("pointerdown",()=>scene=null);
const zig=(x0,x1,y)=>{let p=`M${x0} ${y}`;for(let i=1;i<8;i++)p+=`L${x0+(x1-x0)*i/8} ${y+(i%2?-9:9)}`;return p+`L${x1} ${y}`};
boucle(d=>{if(scene!==null){scene+=d;$("#l").value=scene<1.2?100:scene<5?100-(scene-1.2)/3.8*100:0;if(scene>5.6)scene=null}
 const l=+$("#l").value,m=+$("#m").value,serre=l<30?1:l>70?0:1-(l-30)/40;mot+=(m-mot)*d*4;roue+=(mot-roue)*(serre>=1?d*7:serre*d*1.7);if(!serre)roue=Math.max(0,roue-d*4);
 const e=1.5+Math.max(0,l-22)/78*4.6,x0=100;[...$("#ds").children].forEach((g,i)=>g.setAttribute("transform",`translate(${x0+i*(9+e)} 0)`));const xp=x0+N*2*(9+e);A("#pl",{transform:`translate(${xp} 0)`});A("#nx",{width:xp-90});A("#r1",{d:zig(xp+14,370,121)});A("#r2",{d:zig(xp+14,370,279)});
 if(!CALME){om=(om+mot*d*3.2)%22;ob=(ob+roue*d*3.2)%22;A("#pm",{patternTransform:`translate(0 ${om})`});A("#pb",{patternTransform:`translate(0 ${ob})`})}
 $("#ro").style.width=roue+"%";$("#lt").textContent=l<5?"relâché":l>95?"tiré à fond":l+" %";$("#mt").textContent=Math.round(1000+m*70)+" tr/min";$("#rt").textContent=roue<1?"à l'arrêt":!serre?"roue libre":Math.abs(roue-mot)<2?"suit le moteur":"patine";
 serre>=1?dire("Embrayé","Les ressorts serrent la pile. Les disques orange du moteur et les disques bleus de la boîte tournent ensemble : la roue pousse."):serre>0?dire("Point de patinage","Les disques frottent sans être collés. La roue prend sa vitesse petit à petit : c'est ainsi qu'on démarre sans caler."):dire("Débrayé","Le levier écarte le plateau. Les disques se séparent : le moteur tourne seul, on peut changer de vitesse ou s'arrêter.")});""")

FREIN = dict(titre="Frein à disque", svg="""<svg class="vue" viewBox="0 0 420 430" role="img" aria-label="Levier, maître-cylindre, liquide, étrier et disque">
<path id="tu" d="M128 74H250C330 74 340 110 340 150" fill="none" stroke="var(--trait)" stroke-width="14"/><path d="M128 74H250C330 74 340 110 340 150" fill="none" stroke="#e0a13c" stroke-width="6" id="lq"/><rect x="52" y="56" width="82" height="36" rx="5" fill="none" stroke="var(--doux)" stroke-width="4"/><rect id="li" y="60" height="28" fill="#e0a13c"/><rect id="mp" y="59" width="9" height="30" rx="2" fill="var(--encre)"/>
<g id="lv"><path d="M0 0C10 40 14 80 6 128" fill="none" stroke="var(--encre)" stroke-width="10" stroke-linecap="round"/></g><circle cx="38" cy="72" r="6" fill="var(--accent)"/><text x="52" y="44">Maître-cylindre</text><text x="62" y="146">Levier</text><text x="196" y="58">Liquide de frein</text>
<g transform="translate(180 296)"><circle r="104" fill="none" stroke="var(--doux)" stroke-width="34" id="dq"/><g id="tr"></g><circle r="26" fill="none" stroke="var(--trait)" stroke-width="8"/></g><path d="M252 206A116 116 0 0 1 298 280L262 288A80 80 0 0 0 230 236Z" fill="var(--accent)" opacity=".85"/><path d="M340 150V212H290" fill="none" stroke="#e0a13c" stroke-width="6"/>
<g transform="translate(330 262)"><rect x="-6" y="-6" width="96" height="116" rx="10" fill="var(--fond)" stroke="var(--trait)" stroke-width="2"/><rect x="38" y="4" width="8" height="96" id="dc" fill="var(--doux)"/><g id="g1"><rect y="26" width="9" height="50" fill="var(--second)"/><rect x="-11" y="34" width="11" height="34" fill="var(--encre)"/></g><g id="g2"><rect y="26" width="9" height="50" fill="var(--second)"/><rect x="9" y="34" width="11" height="34" fill="var(--encre)"/></g></g><text x="324" y="392">Disque pincé,</text><text x="324" y="410">vu de face</text></svg>""",
    reglages='<label class="g">Levier de frein <span id="lt"></span><input id="l" type="range" min="0" max="100" value="0"></label><label class="g" style="cursor:default">Vitesse <span id="vt"></span></label><div class="jauge"><i id="vi"></i></div><label class="g" style="cursor:default">Chaleur du disque <span id="ct"></span></label><div class="jauge"><i id="ch" style="background:var(--second)"></i></div><div class="b"><button id="r" class="fort">Relancer à 90 km/h</button></div>',
    savoir=["<b>Un liquide ne se comprime pas :</b> la force de la main arrive à l'étrier, multipliée par la taille des pistons.", "<b>Levier mou :</b> de l'air dans le circuit. L'air, lui, se comprime. Purgez avant de rouler.", "<b>Freiner, c'est chauffer.</b> Le disque transforme la vitesse en chaleur, puis l'air la disperse.", "<b>Liquide :</b> il prend l'eau avec le temps. À changer tous les deux ans environ, selon le manuel."],
    js="""let v=90,an=0,c=0;$("#tr").innerHTML=[...Array(24)].map((_,i)=>{const a=i*15*Math.PI/180,r=i%2?96:111;return`<circle cx="${Math.cos(a)*r}" cy="${Math.sin(a)*r}" r="4.500" fill="var(--fond)"/>`}).join("")+[...Array(5)].map((_,i)=>{const a=i*72*Math.PI/180;return`<path d="M${Math.cos(a)*28} ${Math.sin(a)*28}L${Math.cos(a)*88} ${Math.sin(a)*88}" stroke="var(--trait)" stroke-width="9"/>`}).join("");
$("#r").onclick=()=>{v=90;$("#l").value=0};const mix=(k)=>`rgb(${147+k*108},${164-k*70},${178-k*130})`;
boucle(d=>{const l=+$("#l").value,f=Math.max(0,(l-18)/82),x=56+l*.34;v=Math.max(0,v-f*46*d-(v>0&&l<3?.4*d:0));c+=(f*v/90*1.5-c*.22)*d*1.0;c=Math.max(0,Math.min(1,c));if(!CALME)an+=v*d*4.200;
 A("#lv",{transform:`translate(38 72) rotate(${-l*.16+6})`});A("#mp",{x});A("#li",{x:x+9,width:130-x-9});A("#tr",{transform:`rotate(${an})`});const j=9*(1-Math.min(1,l/18));A("#g1",{transform:`translate(${29-j} 0)`});A("#g2",{transform:`translate(${46+j} 0)`});A("#dq",{stroke:mix(c)});A("#dc",{fill:mix(c)});A("#lq",{"stroke-width":6+f*5});
 $("#lt").textContent=l<3?"relâché":l+" %";$("#vt").textContent=Math.round(v)+" km/h";$("#vi").style.width=v/90*100+"%";$("#ct").textContent=c<.15?"froid":c<.5?"tiède":"brûlant";$("#ch").style.width=c*100+"%";
 v<=0&&l>18?dire("Arrêté","Toute la vitesse est partie en chaleur. Relancez pour essayer un freinage plus doux."):l<3?dire("Roue libre","Les plaquettes frôlent le disque sans le toucher. La roue tourne."):l<=18?dire("Attaque","Le levier pousse le piston, le liquide avance, les plaquettes arrivent au contact. C'est la garde."):f<.6?dire("Freinage","Le liquide pousse les pistons de l'étrier. Les deux plaquettes pincent le disque : la roue ralentit."):dire("Freinage fort","Beaucoup de pression : le disque chauffe vite. Sur la route, serrez progressivement, sinon la roue se bloque.")});""")
SUJETS = {"moteur": MOTEUR, "embrayage": EMBRAYAGE, "frein": FREIN}
TEXTE = {
    "moteur": "Un moteur à quatre temps, dans l'ordre :\n1. Admission : le piston descend et aspire l'air mêlé d'essence.\n2. Compression : il remonte et écrase le mélange.\n3. Explosion : la bougie allume, les gaz poussent le piston. C'est le seul temps qui donne de la force.\n4. Échappement : il remonte et chasse les gaz brûlés.\nDeux tours de vilebrequin pour une explosion. L'animation est ouverte : touchez un temps pour l'arrêter dessus.",
    "embrayage": "L'embrayage relie le moteur à la boîte, ou les sépare :\n- Levier relâché : des ressorts serrent une pile de disques. Moteur et boîte tournent ensemble.\n- Levier tiré : la pile s'écarte. Le moteur tourne seul, vous changez de vitesse.\n- Entre les deux : les disques patinent. C'est ainsi qu'on démarre sans caler.\nMoto : plusieurs petits disques, presque toujours dans l'huile. Voiture : un seul grand disque sec.\nL'animation est ouverte : tirez le levier, ou touchez « Faire un démarrage ».",
    "frein": "Un frein à disque, de la main à la roue :\n1. Le levier pousse un piston dans le maître-cylindre.\n2. Le liquide ne se comprime pas : il transmet la force jusqu'à l'étrier.\n3. Les pistons de l'étrier serrent deux plaquettes sur le disque.\n4. Le frottement change la vitesse en chaleur.\nLevier mou : air dans le circuit, ne roulez pas avant la purge.\nL'animation est ouverte : serrez le levier et regardez le disque chauffer."}


def mechanism_show(topic):
    """Ouvre l'animation d'un mécanisme."""
    import studio
    s = SUJETS.get(str(topic or "").lower())
    if not s:
        return f"Animations prêtes : {', '.join(SUJETS)}."
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / f"Mécanique - {s['titre']}.html"
    h = GABARIT.replace("__SVG__", s["svg"]).replace("__REG__", s["reglages"]).replace("__SAVOIR__", "".join(f"<li>{x}</li>" for x in s["savoir"])).replace("__JS__", s["js"]).replace("__T__", s["titre"])
    p.write_text(studio.avec_kit(h), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[mecanique] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def direct(q):
    import brain
    k = "embrayage" if re.search(r"\bembrayage", q) else "frein" if re.search(r"\bfreins?\b|\bfreinage\b", q) else "moteur"
    brain._cartes("mechanism_show", mechanism_show(k))
    return TEXTE[k]


SPECS = [("mechanism_show", "Montre une animation à manipuler qui explique un mécanisme : moteur à quatre temps, embrayage de moto ou frein à disque.",
          {"type": "object", "properties": {"topic": {"type": "string", "enum": list(SUJETS)}}, "required": ["topic"]})]
FUNCS = {"mechanism_show": mechanism_show}
DANGEROUS = set()
