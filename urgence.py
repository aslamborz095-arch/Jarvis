"""Guide d'urgence pas à pas : une question à la fois, gros boutons, chronomètre, métronome, journal des heures à recopier dans le rapport. Sans IA (30/12).
Suit les gestes de pratique.SOS (PSC) ; ne remplace ni le 15 ni une formation."""
import json, re

NOM = "Guide-d-urgence.html"
# nœud : titre, texte ou étapes, choix [(libellé, suite, ton)], options m=métronome, c=compte à rebours, d=durée à tenir en minutes
N = {
  "debut": dict(t="Que se passe-t-il ?", x=[], c=[["Il est par terre, ou ne répond pas", "repond"], ["Il s'étouffe", "etouffe"], ["Il saigne beaucoup", "saigne"], ["Douleur dans la poitrine", "poitrine"], ["Il parle mais se sent mal", "malaise"], ["Brûlure", "brulure"]]),
  "repond": dict(t="Est-ce qu'il répond ?", x=["Vérifiez que l'endroit est sûr pour vous.", "Prenez ses mains : « Vous m'entendez ? Serrez-moi les mains. »"], c=[["Oui, il répond", "malaise"], ["Non, rien", "respire", "fort"]]),
  "respire": dict(t="Est-ce qu'il respire ?", x=["Criez à l'aide.", "Main sur le front, basculez la tête en arrière, menton levé.", "Penchez-vous : regardez la poitrine, écoutez, sentez le souffle. Dix secondes au plus."], s=10, c=[["Oui, régulièrement", "pls"], ["Non, mal, ou je ne sais pas", "massage", "rouge"]]),
  "massage": dict(t="Massez, maintenant", x=["Appelez le 15 ou le 112, haut-parleur. Quelqu'un cherche le défibrillateur.", "Talon de la main au milieu de la poitrine, bras tendus. Enfoncez de 5 à 6 cm, relâchez entièrement.", "Un appui par battement. Changez de personne toutes les deux minutes."], m=1, c=[["Le défibrillateur est là", "dae"], ["Il respire de nouveau", "pls"]]),
  "dae": dict(t="Défibrillateur", x=["Allumez-le : il parle, suivez-le.", "Poitrine nue et sèche. Une électrode sous la clavicule droite, l'autre sous l'aisselle gauche.", "« Écartez-vous » : personne ne touche.", "Reprenez le massage dès qu'il le dit. Laissez les électrodes en place."], m=1, c=[["Il respire de nouveau", "pls"]]),
  "pls": dict(t="Sur le côté", x=["Appelez le 15 si ce n'est pas fait.", "Bras proche de vous à angle droit, dos de son autre main contre son oreille.", "Pliez la jambe opposée, faites-le rouler vers vous.", "Ouvrez sa bouche, tournée vers le sol. Couvrez-le.", "Regardez sa respiration sans arrêt."], c=[["Il ne respire plus", "massage", "rouge"], ["Il se réveille", "malaise"]]),
  "etouffe": dict(t="Est-ce qu'il tousse ou parle ?", x=[], c=[["Oui, il tousse", "tousse"], ["Non : adulte ou enfant", "claques", "rouge"], ["Non : bébé de moins d'un an", "bebe", "rouge"]]),
  "tousse": dict(t="Laissez-le tousser", x=["Ne tapez pas dans le dos.", "Restez à côté, encouragez-le à tousser.", "Appelez le 15 pour un avis."], c=[["Il ne tousse plus, ne parle plus", "etouffe", "rouge"], ["C'est passé", "fini"]]),
  "claques": dict(t="5 claques, puis 5 poussées", x=["Penché en avant : jusqu'à 5 claques fortes entre les omoplates.", "Derrière lui, poing au creux de l'estomac : jusqu'à 5 poussées vers vous et vers le haut.", "Femme enceinte ou très forte corpulence : au milieu de la poitrine.", "Alternez. Quelqu'un appelle le 15."], c=[["C'est sorti", "sorti"], ["Il perd connaissance", "massage", "rouge"]]),
  "bebe": dict(t="Bébé : dos, puis poitrine", x=["À plat ventre sur votre avant-bras, tête plus basse que le corps, menton tenu entre vos doigts : 5 claques entre les omoplates.", "Retournez-le sur l'autre avant-bras, tête basse : 5 appuis à deux doigts au milieu de la poitrine.", "Alternez. Jamais au ventre. Quelqu'un appelle le 15."], c=[["C'est sorti", "sorti"], ["Il ne réagit plus", "massebebe", "rouge"]]),
  "massebebe": dict(t="Massage du bébé", x=["15 en haut-parleur, sur une surface dure.", "Deux doigts au milieu de la poitrine, d'un tiers de son épaisseur, environ 4 cm.", "Si vous savez : 5 souffles, bouche sur son nez et sa bouche, puis 30 appuis et 2 souffles."], m=1, c=[["Il respire de nouveau", "fini"]]),
  "sorti": dict(t="Il respire", x=["Installez-le comme il est le mieux, rassurez-le.", "Appelez le 15 dans tous les cas : après des poussées, un médecin doit l'examiner."], c=[["Terminé", "fini"]]),
  "saigne": dict(t="Appuyez fort", x=["Gants ou sac plastique, puis la main sur la plaie, avec un tissu propre. Ne relâchez pas.", "Allongez-le, appelez le 15.", "Pansement serré pour libérer vos mains.", "Un objet planté ? Ne le retirez pas, appuyez autour."], c=[["Ça coule encore : bras ou jambe", "garrot", "rouge"], ["Ça s'arrête", "surveille"]]),
  "garrot": dict(t="Garrot", x=["Bande large, entre la plaie et le cœur, à quelques centimètres de la plaie. Jamais sur un coude ou un genou.", "Serrez jusqu'à l'arrêt du sang, ça fait mal, c'est normal.", "Laissez-le visible. Ne le desserrez plus.", "L'heure est notée dans le journal : dites-la au 15."], c=[["C'est posé", "surveille"]]),
  "poitrine": dict(t="Comme un infarctus", x=["Appelez le 15 tout de suite.", "Assis ou allongé, comme il respire le mieux. Plus un pas.", "Demandez : depuis quand, médicaments, allergies.", "Rien à boire ni à manger. Quelqu'un va chercher le défibrillateur, au cas où."], c=[["Il ne répond plus", "respire", "rouge"], ["Les secours sont là", "fini"]]),
  "malaise": dict(t="Il parle : posez les questions", x=["Allongé ou assis, comme il préfère. Vêtements desserrés.", "Bouche de travers, un bras faible, parole bizarre ? 15 tout de suite.", "Qu'est-ce que vous ressentez ? Depuis quand ? C'est la première fois ?", "Médicaments, maladies, dernier repas, chute ?", "Appelez le 15, répétez ce qu'il vous a dit."], c=[["Il ne répond plus", "respire", "rouge"], ["Douleur dans la poitrine", "poitrine"], ["Les secours sont là", "fini"]]),
  "brulure": dict(t="Eau tempérée, tout de suite", x=["Robinet, 15 à 25 °C, sans forte pression. Dix minutes au moins, vingt si possible.", "Bijoux et vêtements retirés, sauf s'ils collent.", "15 si : visage, mains, articulation, enfant, électrique, chimique, étendue, blanche ou noire.", "Ni glace, ni corps gras. Ne percez rien."], d=20, c=[["Les vingt minutes sont faites", "surveille"]]),
  "surveille": dict(t="Surveillez jusqu'aux secours", x=["Couvrez-le, parlez-lui.", "Pâle, froid, sueurs, il s'endort : rappelez le 15.", "Rien à boire ni à manger."], c=[["Il ne répond plus", "respire", "rouge"], ["Les secours sont là", "fini"]]),
  "fini": dict(t="Passez le relais", x=["Dites aux secours : ce que vous avez vu, ce que vous avez fait, à quelle heure.", "Le journal ci-dessous est prêt à copier dans votre rapport.", "Lavez-vous les mains. Et soufflez : parlez-en à quelqu'un ensuite."], c=[["Recommencer", "debut"]])}
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Guide d'urgence</title><style>
body{padding:14px 20px 40px}main{max-width:760px}.h{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;justify-content:space-between;margin-bottom:14px}#ch{font:600 24px/1 var(--titre);font-variant-numeric:tabular-nums}.h button{min-height:48px;padding:0 18px}#q{background:var(--rouge);color:#1d0503;border-color:transparent;font-weight:650}#q.ok{background:none;color:var(--vert);border-color:var(--vert)}
#n{animation:n .28s cubic-bezier(.2,.8,.2,1)}@keyframes n{from{opacity:0;transform:translateX(26px)}}h1{font-size:clamp(30px,6.4vw,46px);line-height:1.08;letter-spacing:-.02em;margin-bottom:14px;text-wrap:balance}ol{list-style:none;padding:0;margin:0 0 18px;counter-reset:a}ol li{counter-increment:a;padding:9px 0 9px 36px;position:relative;font-size:clamp(17px,2.6vw,20px);line-height:1.42;border-top:1px solid var(--trait)}ol li::before{content:counter(a);position:absolute;left:0;color:var(--rouge);font-weight:650}
.c{display:grid;gap:9px}.c button{min-height:60px;font-size:clamp(17px,2.6vw,20px);text-align:left;padding:10px 18px;justify-content:flex-start;white-space:normal;line-height:1.25}.c .rouge{background:color-mix(in srgb,var(--rouge) 22%,transparent);border-color:var(--rouge);color:var(--encre)}
#z{display:flex;align-items:center;gap:18px;margin:0 0 18px;min-height:74px}#z i{width:66px;height:66px;border-radius:50%;background:var(--rouge);flex:none}#z b{font:600 40px/1 var(--titre);font-variant-numeric:tabular-nums}#z span{color:var(--doux);line-height:1.35}#z button{margin-left:auto}
.r{margin-top:16px}details{margin-top:22px;border-top:1px solid var(--trait)}summary{min-height:48px;display:flex;align-items:center;cursor:pointer;color:var(--doux)}pre{white-space:pre-wrap;font:inherit;line-height:1.55;color:var(--doux);margin-bottom:10px}.note{color:var(--doux);font-size:14px;margin-top:18px}@media(prefers-reduced-motion:reduce){#n{animation:none}}
</style></head><body data-theme="nuit"><main><div class="h"><span id="ch">0:00</span><button id="q">15 appelé ?</button></div><div id="n"></div><button class="nu r" id="r" hidden>Revenir</button><details id="j"><summary>Journal des heures</summary><pre id="J"></pre><button id="cp">Copier</button></details><p class="note">15 ou 112, en Suisse 144. Ce guide suit les gestes de premiers secours, il ne remplace pas les consignes du 15.</p></main><script>
const N=__N__,$=Kit.$,el=Kit.el,e=Kit.esc,CALME=matchMedia("(prefers-reduced-motion:reduce)").matches;let ici="debut",H=[],J=[],t0=0,tn=0,ac=null,son=true,pro=0,co=0;
const hh=()=>{const d=new Date;return d.getHours()+" h "+String(d.getMinutes()).padStart(2,"0")+" min "+String(d.getSeconds()).padStart(2,"0")},mm=s=>Math.floor(s/60)+":"+String(Math.floor(s%60)).padStart(2,"0"),dit=t=>{J.push(hh()+" : "+t);$("#J").textContent=J.join("\\n")},S=()=>performance.now()/1000;
function bip(q,hz=700,ms=70){if(!ac||!son)return;try{const o=ac.createOscillator(),g=ac.createGain(),a=Math.max(ac.currentTime,q);o.frequency.value=hz;g.gain.setValueAtTime(.16,a);g.gain.exponentialRampToValueAtTime(.001,a+ms/1000);o.connect(g).connect(ac.destination);o.start(a);o.stop(a+ms/1000)}catch{}}
function va(k,lab,retour){try{ac=ac||new(window.AudioContext||window.webkitAudioContext)();ac.resume()}catch{}if(!t0){t0=S();navigator.wakeLock?.request("screen").catch(()=>{})}if(k==="debut"&&!retour){H=[];J=[];t0=0;$("#q").className="";$("#q").textContent="15 appelé ?";$("#J").textContent=""}else if(!retour){H.push(ici);dit((lab?lab+". ":"")+N[k].t.replace(/ \\?$/,"")+(/[?]$/.test(N[k].t)?" : vérifié":""))}ici=k;tn=S();pro=S()+.4;co=0;dessine();scrollTo(0,0)}
function dessine(){const n=N[ici],w=el(`<div id="n"><h1>${e(n.t)}</h1>${n.m||n.s||n.d?'<div id="z"></div>':""}${n.x.length?`<ol>${n.x.map(x=>`<li>${e(x)}</li>`).join("")}</ol>`:""}<div class="c"></div></div>`);if(n.m)w.querySelector("#z").append(el('<i id="p"></i>'),el('<div><b id="k">0</b><br><span id="o">110 par minute</span></div>'),(b=>{b.onclick=()=>{son=!son;b.textContent=son?"Couper le son":"Remettre le son"};return b})(el(`<button>${son?"Couper le son":"Remettre le son"}</button>`)));else if(n.s||n.d)w.querySelector("#z").append(el('<div><b id="k"></b><br><span id="o"></span></div>'));
 w.querySelector(".c").append(...n.c.map(([l,k,c])=>{const b=el(`<button class="${c||""}">${e(l)}</button>`);b.onclick=()=>va(k,l);return b}));$("#n").replaceWith(w);$("#r").hidden=!H.length||ici==="debut"}
$("#r").onclick=()=>{const k=H.pop();if(k)va(k,"",1)};$("#q").onclick=()=>{if($("#q").className)return;$("#q").className="ok";$("#q").textContent="15 appelé à "+hh().replace(/ min.*/,"");if(!t0)t0=S();dit("Appel du 15")};
$("#cp").onclick=async()=>{const t="Journal du "+Kit.date(Kit.auj())+"\\n"+J.join("\\n");try{await navigator.clipboard.writeText(t)}catch{const z=el("<textarea></textarea>");z.value=t;document.body.append(z);z.select();document.execCommand("copy");z.remove()}Kit.mot("Journal copié")};
function tour(){const s=S(),n=N[ici];if(t0)$("#ch").textContent=mm(s-t0);const d=s-tn;if(n.m){if(s>=pro){co++;bip(0,co%30===0?990:700);pro+=60/110;if(s-pro>1)pro=s+.5;$("#k").textContent=(co-1)%30+1;const p=$("#p");if(p&&!CALME)p.animate([{transform:"scale(1)"},{transform:"scale(.72)",offset:.25},{transform:"scale(1)"}],{duration:480,easing:"ease-out"})}const r=120-d%120;$("#o").textContent="110 par minute. Relais dans "+Math.ceil(r)+" s"}
 else if(n.s){const r=Math.max(0,n.s-d);$("#k").textContent=Math.ceil(r);$("#o").textContent=r?"secondes pour regarder":"Un doute ? C'est non : massez."}else if(n.d){$("#k").textContent=mm(Math.max(0,n.d*60-d));$("#o").textContent="d'eau, à partir de maintenant"}}
setInterval(tour,40);addEventListener("beforeunload",()=>ac?.close());dessine();if(__D__!=="debut")va(__D__,"");
</script></body></html>"""


def emergency_guide(start: str = ""):
    """Ouvre le guide d'urgence pas à pas."""
    import studio
    k = start if start in N else "debut"
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__N__", json.dumps(N, ensure_ascii=False)).replace("__D__", json.dumps(k))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[urgence] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def direct(q=""):
    import brain
    k = next((n for rx, n in ((r"etouff|avale de travers", "etouffe"), (r"saign|hemorrag|plaie", "saigne"), (r"brul", "brulure"), (r"poitrine|cardiaque|infarctus", "poitrine"), (r"par terre|repond (?:pas|plus)|inconscient|evanoui|reagit (?:pas|plus)", "repond")) if re.search(rx, q)), "")
    brain._cartes("emergency_guide", emergency_guide(k))
    return "Guide d'urgence ouvert : une question à la fois, touchez la réponse.\nUn doute ? 15 ou 112 tout de suite, téléphone en haut-parleur.\nCes gestes ne remplacent pas les consignes du 15."


SPECS = [("emergency_guide", "Ouvre le guide d'urgence pas à pas : questions, gestes, métronome, chronomètre et journal des heures.",
          {"type": "object", "properties": {"start": {"type": "string", "enum": ["debut", "repond", "etouffe", "saigne", "poitrine", "malaise", "brulure"]}}, "required": []})]
FUNCS = {"emergency_guide": emergency_guide}
DANGEROUS = set()
