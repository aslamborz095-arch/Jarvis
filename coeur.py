"""Massage cardiaque : métronome à 110 par minute pour une vraie urgence, et entraînement au rythme (clavier, souris ou doigt). Sans IA (30/12).
Repères : 100 à 120 appuis par minute, 5 à 6 centimètres, relâcher entièrement, 30 appuis puis 2 insufflations si l'on sait les faire."""

NOM = "Massage-cardiaque.html"
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Massage cardiaque</title><style>
body{padding:16px 20px 30px;touch-action:manipulation}main{max-width:900px;display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:4px 38px;align-items:center}.h{grid-column:1/3;display:flex;flex-wrap:wrap;gap:6px 20px;justify-content:space-between;align-items:center}h1{font-size:clamp(21px,3.6vw,27px)}
.app{grid-column:1/3;color:var(--rouge);font-weight:600;margin:6px 0 4px}svg{width:100%;max-height:52vh;display:block;cursor:pointer;-webkit-tap-highlight-color:transparent;user-select:none}
#n{font:600 clamp(84px,19vw,150px)/.95 var(--titre);letter-spacing:-.04em;font-variant-numeric:tabular-nums}#e{font:600 clamp(22px,4vw,30px)/1.2 var(--titre);min-height:1.25em;margin-top:6px}#e.oui{color:var(--vert)}#e.non{color:var(--second)}#x{color:var(--doux);line-height:1.5;min-height:4.5em;margin:6px 0 14px;max-width:44ch}
.b{display:flex;flex-wrap:wrap;gap:8px}.b button{min-height:52px;padding:0 20px}.tps{color:var(--doux);font-variant-numeric:tabular-nums;margin-top:14px}.note{grid-column:1/3;color:var(--doux);font-size:14px;margin-top:18px;max-width:74ch}
@media(max-width:680px){main{grid-template-columns:minmax(0,1fr)}.h,.app,.note{grid-column:1}svg{max-height:32vh}#x{min-height:0}#n{font-size:88px}}
@media(max-height:560px) and (max-width:680px){body{padding:8px 14px}.app{font-size:14px;margin:2px 0}svg{max-height:24vh}#n{font-size:52px;float:right}#e{font-size:20px}#x{font-size:14px;margin:4px 0 8px}}
</style></head><body data-theme="nuit"><main><div class="h"><h1>Massage cardiaque</h1><div id="o"></div></div><p class="app">Urgence réelle : 15 ou 112 d'abord, téléphone en haut-parleur, défibrillateur demandé.</p>
<svg id="v" viewBox="0 0 420 300" role="img" aria-label="Mains au milieu de la poitrine, bras tendus"><path d="M10 262H410" stroke="var(--trait)" stroke-width="4"/>
<path id="corps" fill="var(--doux)"/><circle cx="62" cy="222" r="29" fill="var(--doux)"/><path d="M84 238L104 244" stroke="var(--doux)" stroke-width="22"/><path id="cote" fill="none" stroke="var(--fond)" stroke-width="3" opacity=".6"/><path id="coeur" fill="var(--rouge)" d="M0 7C-15 -5 -9 -17 0 -9C9 -17 15 -5 0 7Z"/>
<g id="sec"><circle cx="262" cy="34" r="20" fill="var(--accent)"/><path d="M252 62L204 150" stroke="var(--accent)" stroke-width="17" stroke-linecap="round"/><path d="M266 64L208 152" stroke="#8adcf8" stroke-width="15" stroke-linecap="round"/><rect x="186" y="148" width="42" height="15" rx="7" fill="#d6f3ff"/></g><path id="dos" d="M258 62Q322 96 330 176L300 250L356 256" fill="none" stroke="var(--accent)" stroke-width="22" stroke-linecap="round" stroke-linejoin="round"/>
<g id="jg"><path d="M392 170V236" stroke="var(--trait)" stroke-width="12" stroke-linecap="round"/><path id="jv" stroke="var(--vert)" stroke-width="12" stroke-linecap="round"/><text x="404" y="158" text-anchor="end" style="font:500 13px var(--texte);fill:var(--doux)">5 à 6 cm</text></g></svg>
<div><div id="n">0</div><p id="e"></p><p id="x"></p><div class="b"><button class="fort" id="go"></button><button id="sf"></button></div><p class="tps" id="t"></p></div><p class="note">Seulement si la personne ne répond pas et ne respire pas normalement. Au milieu de la poitrine, bras tendus, épaules au-dessus des mains. Laissez la poitrine remonter à chaque fois. Enfant : une ou deux mains. Bébé : deux doigts. Cet écran aide au rythme, il ne remplace ni le 15 ni une formation.</p></main><script>
const $=Kit.$,CALME=matchMedia("(prefers-reduced-motion:reduce)").matches,BPM=110,P=60/BPM;let mode="m",marche=false,souffles=false,k=0,t0=0,prochain=0,force=0,frappes=[],pause=0,rel=0,ac=null,deb=0;
const A=(s,o)=>{const n=$(s);for(const q in o)n.setAttribute(q,o[q])},dit=(t,c="",x)=>{if($("#e").textContent!==t)$("#e").textContent=t;$("#e").className=c;if(x!=null&&$("#x").textContent!==x)$("#x").textContent=x};
function bip(q,hz,ms,vol=.16){try{ac=ac||new(window.AudioContext||window.webkitAudioContext)();ac.resume();const o=ac.createOscillator(),g=ac.createGain(),a=Math.max(ac.currentTime,q);o.frequency.value=hz;g.gain.setValueAtTime(vol,a);g.gain.exponentialRampToValueAtTime(.001,a+ms/1000);o.connect(g).connect(ac.destination);o.start(a);o.stop(a+ms/1000)}catch{}}
function appui(){force=1;k++;if(souffles&&k>=30){pause=4;$("#n").textContent=30;return}if(!souffles&&k>30)k=1;$("#n").textContent=k}
function pousse(){if(!marche||mode!=="e"||pause>0)return;const n=performance.now()/1000;frappes.push(n);if(frappes.length>9)frappes.shift();appui();bip(0,520,40,.08);if(frappes.length<4)return dit("Continuez…","");const r=Math.round(60*(frappes.length-1)/(n-frappes[0]));r<100?dit(r+" par minute, trop lent","non"):r>120?dit(r+" par minute, trop rapide","non"):dit(r+" par minute, bon rythme","oui")}
function lance(){marche=!marche;if(marche){k=0;pause=0;frappes=[];rel=0;deb=t0=performance.now()/1000;prochain=t0+.25;$("#n").textContent=0;bip(0,300,30,.02);mode==="m"?dit("Appuyez à chaque bip","oui","Comptez à voix haute. Fort et vite, sans vous arrêter."):dit("À vous","","Barre d'espace, clic ou doigt sur le dessin : gardez le rythme sans métronome.")}else dit("Arrêté","",mode==="m"?"Reprenez dès que possible : chaque arrêt fait chuter la circulation.":"Encore une série de deux minutes ?");boutons()}
function boutons(){$("#go").textContent=marche?"Arrêter":mode==="m"?"Lancer le métronome":"Commencer";$("#sf").textContent=souffles?"30 appuis, 2 souffles":"Appuis sans arrêt";$("#sf").setAttribute("aria-pressed",souffles)}
$("#go").onclick=lance;$("#sf").onclick=()=>{souffles=!souffles;k=0;pause=0;$("#n").textContent=0;boutons();$("#x").textContent=souffles?"Pour ceux qui sont formés : tête basculée en arrière, nez pincé, deux souffles d'une seconde.":"Vous n'êtes pas formé, ou vous hésitez : appuyez sans arrêt, c'est efficace."};
$("#v").addEventListener("pointerdown",e=>{e.preventDefault();pousse()});addEventListener("keydown",e=>{if(e.code==="Space"&&!e.repeat&&marche&&mode==="e"){e.preventDefault();pousse()}});
function choisir(m){mode=m;marche=false;k=0;pause=0;$("#n").textContent=0;$("#t").textContent="";dit(m==="m"?"110 appuis par minute":"Trouvez le rythme","",m==="m"?"Un bip par appui. Poussez de 5 à 6 centimètres, puis relâchez entièrement.":"Entre 100 et 120 par minute, tenu deux minutes. L'écran vous corrige.");boutons()}
function dessin(){const f=CALME?0:Math.sin(Math.min(1,force)*Math.PI/2),b=f*24;A("#corps",{d:`M96 ${206}Q150 184 ${186} ${176+b*.75}Q207 ${168+b*1.25} ${230} ${176+b*.75}Q290 188 410 214V260H96Z`});A("#cote",{d:[0,1,2].map(i=>`M${168+i*20} ${190+b*.7}Q${176+i*20} ${222} ${166+i*20} 250`).join("")});A("#sec",{transform:`translate(0 ${b*1.05-2})`});A("#coeur",{transform:`translate(206 ${222+b*.35}) scale(${1.7-f*.45} ${1.7-f*.75})`});A("#jv",{d:`M392 170V${170+66*f}`,opacity:f>.04?1:0})}
let avant=0;function tour(n){requestAnimationFrame(tour);const s=n/1000,d=Math.min(.1,s-avant);avant=s;force=Math.max(0,force-d*3.3);if(marche){const m=performance.now()/1000;if(pause>0){pause-=d;dit(pause>2?"Souffle 1":"Souffle 2","",null);if(pause<=0){k=0;prochain=m+.1;frappes=[];$("#n").textContent=0;dit("Appuyez","oui",null)}}else if(mode==="m"&&m>=prochain){const fin=souffles&&k===29;bip(0,k%10===9?880:660,70);prochain+=P;if(m-prochain>P)prochain=m+P;appui();if(!fin)dit("Appuyez","oui",null)}
 const e=m-deb,l=Math.floor(e/120);$("#t").textContent="Temps : "+Math.floor(e/60)+":"+String(Math.floor(e%60)).padStart(2,"0")+". Relais dans "+Math.ceil(120-e%120)+" s";if(l>rel){rel=l;bip(0,990,500,.2);$("#x").textContent="Deux minutes : changez de secouriste, sans arrêter plus de quelques secondes."}}if(!document.hidden)dessin()}
setInterval(()=>{if(document.hidden&&marche&&mode==="m"&&pause<=0&&performance.now()/1000>=prochain){bip(0,660,70);prochain+=P;k=k%30+1}},60);
Kit.onglets("#o",["Métronome","S'entraîner"],x=>choisir(x[0]==="M"?"m":"e"));[...$("#o").children].forEach((b,i)=>b.classList.toggle("actif",i===("__M__"==="e"?1:0)));choisir("__M__");requestAnimationFrame(tour);$("#go").addEventListener("click",()=>navigator.wakeLock?.request("screen").catch(()=>{}));
</script></body></html>"""


def cpr_show(training=False):
    """Ouvre le métronome de massage cardiaque."""
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__M__", "e" if training else "m")), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[coeur] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def direct(q=""):
    import brain, re
    e = bool(re.search(r"\b(?:entrain\w*|m'entrainer|exercice|reviser|pratiquer)\b", q))
    try:
        brain._cartes("cpr_show", cpr_show(e))
    except Exception as x:      # une urgence ne doit jamais attendre la page
        print(f"[coeur] page : {type(x).__name__} {x}", flush=True)
        return ""
    return "\nMétronome ouvert à l'écran : un bip par appui." if not e else "L'entraînement est ouvert, monsieur : barre d'espace ou doigt, entre 100 et 120 appuis par minute, pendant deux minutes.\nPoussez de 5 à 6 centimètres, relâchez entièrement. L'onglet « Métronome » donne le rythme."


SPECS = [("cpr_show", "Ouvre le métronome de massage cardiaque (110 par minute), ou l'entraînement au rythme.",
          {"type": "object", "properties": {"training": {"type": "boolean", "description": "Vrai pour s'entraîner, faux pour une urgence"}}, "required": []})]
FUNCS = {"cpr_show": cpr_show}
DANGEROUS = set()
