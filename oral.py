"""Entraînement à l'entretien d'embauche, à voix haute : questions de sûreté, chrono, trame, puis on se note. Sans IA.
Avant (30/12) : une liste de conseils. Rien n'est enregistré : ni la voix, ni les réponses, seulement les notes que l'utilisateur se donne."""
import json, re

NOM = "Entretien-oral.html"
# question, ce que le recruteur cherche, trame, piège ; s = Suisse seulement
Q = [
    ("Présentez-vous en une minute.", "Une ligne claire : votre métier, votre force, ce que vous voulez.", "Métier actuel et lieu. Deux expériences utiles au poste. Un diplôme. Pourquoi ce poste, maintenant.", "Raconter toute votre vie dans l'ordre.", ""),
    ("Pourquoi voulez-vous ce poste ?", "Vous savez qui ils sont, et vous restez.", "Un fait précis sur l'entreprise. Une compétence que vous apportez. Ce que vous voulez apprendre.", "Parler du salaire en premier.", ""),
    ("Racontez une situation tendue que vous avez calmée.", "Du sang-froid, une méthode, un résultat.", "Situation en une phrase. Ce que vous deviez protéger. Ce que vous avez dit et fait. Le résultat. Ce que vous en gardez.", "Nommer un patient ou un client, ou jouer le héros.", ""),
    ("Quand utilisez-vous la force ?", "Vous connaissez la loi et vos limites.", "Le dialogue d'abord, l'alerte, le renfort. La force seulement si elle est nécessaire et proportionnée. Le compte rendu écrit.", "Laisser croire que la force vous attire.", ""),
    ("Que faites-vous si un départ de feu se déclare pendant votre ronde ?", "Un ordre d'actions sûr.", "Alarme et alerte. Extincteur adapté si le feu est petit et la sortie derrière vous. Évacuation, portes fermées. Accueil des pompiers.", "Dire que vous allez l'éteindre seul.", ""),
    ("Un collègue dort pendant sa garde. Que faites-vous ?", "De la loyauté, sans complaisance.", "Vous le réveillez et vous vérifiez qu'il va bien. Vous assurez le poste. Vous lui parlez. Si cela se répète ou met en danger : responsable.", "Dire que cela ne vous regarde pas.", ""),
    ("Quelle est votre principale faiblesse ?", "De l'honnêteté et un progrès réel.", "Un vrai défaut, sans danger pour le poste. Un exemple. Ce que vous faites pour le corriger. Le résultat.", "« Je suis trop perfectionniste. »", ""),
    ("Pourquoi quitter votre poste actuel ?", "Pas de conflit caché.", "Ce que vous avez appris. Ce que vous cherchez en plus. Le lien avec leur offre.", "Critiquer votre chef ou vos collègues.", ""),
    ("Où vous voyez-vous dans trois ans ?", "Un projet crédible, chez eux.", "La maîtrise du poste. Une formation précise. Une responsabilité possible.", "Annoncer un projet sans rapport avec eux.", ""),
    ("Êtes-vous disponible la nuit, les week-ends, les jours fériés ?", "Une réponse nette.", "Oui ou non, sans hésiter. Votre expérience des horaires. Votre organisation. Vos vraies limites.", "Dire oui à tout, puis refuser après l'embauche.", ""),
    ("Quelles sont vos prétentions salariales ?", "Un chiffre préparé, pas un malaise.", "Une fourchette brute, par an ou par mois. Sur quoi elle s'appuie : grille, expérience, horaires. Ouvert à la discussion.", "Répondre « comme vous voulez ».", ""),
    ("Avez-vous des questions ?", "De l'intérêt et du sérieux.", "La première semaine de travail. L'équipe et le matériel. Ce qui fait réussir dans ce poste. La suite de la sélection.", "« Non, tout est clair. »", ""),
    ("Pourquoi la Suisse ?", "Un projet solide, pas une fuite.", "Une raison professionnelle. Votre connaissance de la région. Logement et date d'arrivée. Votre durée d'engagement.", "« Pour le salaire. »", "s"),
    ("Où en êtes-vous de vos autorisations et de vos équivalences ?", "Vous avez déjà fait les démarches.", "Ce que vous possédez. Ce que vous avez demandé. Ce que l'employeur doit déposer. Les délais.", "Inventer un document que vous n'avez pas.", "s"),
    ("Connaissez-vous notre région et nos usages ?", "Une adaptation réelle.", "Un fait sur le canton. La ponctualité et la discrétion. Les langues parlées sur le site.", "Comparer sans arrêt avec la France.", "s")]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Entretien à voix haute</title><style>
body{padding:22px 20px 50px}main{max-width:760px}.h{display:flex;justify-content:space-between;align-items:baseline;gap:16px;color:var(--doux);margin-bottom:26px}h1{font-size:18px;font-weight:600;color:var(--encre)}
#q{font:600 clamp(27px,5.4vw,42px)/1.16 var(--titre);letter-spacing:-.015em;text-wrap:balance;min-height:2.3em}#c{display:flex;align-items:baseline;gap:14px;margin:22px 0 10px}#c b{font:600 clamp(54px,12vw,84px)/1 var(--titre);letter-spacing:-.03em;font-variant-numeric:tabular-nums}#c span{color:var(--doux);font-size:17px}.jauge{margin-bottom:20px}
.b{display:flex;flex-wrap:wrap;gap:8px}dl{margin-top:26px;border-top:1px solid var(--trait)}dl div{display:grid;grid-template-columns:150px minmax(0,1fr);gap:4px 18px;padding:14px 0;border-bottom:1px solid var(--trait);line-height:1.5}dt{color:var(--doux)}dd{margin:0}dd ol{margin:0;padding-left:20px}dd li{padding:2px 0}
.n{margin-top:22px}.n p{margin-bottom:10px;font-weight:500}ul.r{list-style:none;padding:0;margin-top:20px}ul.r li{display:flex;justify-content:space-between;gap:16px;border-top:1px solid var(--trait);padding:12px 0}ul.r span{flex:none;color:var(--doux)}ul.r .bas{color:var(--second)}ul.r .haut{color:var(--vert)}.note{color:var(--doux);font-size:14px;margin-top:26px;max-width:64ch}
@media(max-width:560px){dl div{grid-template-columns:minmax(0,1fr)}}
</style></head><body data-theme="nuit"><main><div class="h"><h1>Entretien à voix haute</h1><span id="k"></span></div><div id="z"></div><p class="note">Parlez vraiment, debout, comme si le recruteur était là. Rien n'est enregistré : seules vos notes sont gardées, sur ce PC.</p></main><script>
const T=__Q__,S=__S__,d=Kit.memo("oral",{n:{}}),$=Kit.$,el=Kit.el,e=Kit.esc,Z=$("#z"),NB=6,PARLE=90;let L=[],i=0,phase="",t=0,h=0,notes=[];
const mel=a=>{for(let k=a.length-1;k>0;k--){const j=Math.floor(Math.random()*(k+1));[a[k],a[j]]=[a[j],a[k]]}return a},moy=q=>{const n=d.v.n[q];return n?.length?n.at(-1):0};
function depart(){clearInterval(h);const vues=T.filter(q=>moy(q[0])),faibles=vues.filter(q=>moy(q[0])<3);$("#k").textContent=vues.length+" questions travaillées sur "+T.length;Z.replaceChildren(el(`<div><p id="q">${S?"Entretien en Suisse":"Entretien de sûreté"}</p><p style="color:var(--doux);margin:14px 0 20px;max-width:56ch;line-height:1.5">Six questions. Dix secondes pour réfléchir, une minute trente pour répondre. Ensuite, comparez avec la trame et notez-vous.${faibles.length?" Vos questions fragiles reviennent d'abord.":""}</p><div class="b"><button class="fort">Commencer</button></div>${vues.length?'<ul class="r">'+vues.map(q=>`<li>${e(q[0])}<span class="${["","bas","","haut"][moy(q[0])]}">${["","À refaire","Moyenne","Solide"][moy(q[0])]}</span></li>`).join("")+"</ul>":""}</div>`));
 Z.querySelector(".fort").onclick=()=>{const s=T.filter(q=>q[4]),r=T.filter(q=>!q[4]),rang=q=>moy(q[0])===3?2:moy(q[0])?0:1,tri=a=>mel([...a]).sort((x,y)=>rang(x)-rang(y));L=S?[T[0],...tri(s).slice(0,2),...tri(r.slice(1)).slice(0,3)]:[T[0],...tri(r.slice(1)).slice(0,NB-1)];i=0;notes=[];question()}}
function question(){phase="pense";t=10;$("#k").textContent="Question "+(i+1)+" sur "+L.length;Z.replaceChildren(el(`<div><p id="q">${e(L[i][0])}</p><div id="c"><b></b><span></span></div><div class="jauge"><i></i></div><div class="b"><button class="fort"></button></div></div>`));Z.querySelector(".fort").onclick=()=>phase==="pense"?parle():trame();clearInterval(h);let a=performance.now();h=setInterval(()=>{const n=performance.now(),b=Math.ceil(t);t-=(n-a)/1000;a=n;if(phase==="parle"&&b!==Math.ceil(t)&&Math.ceil(t)===15)Kit.son(440,120);if(t<=0)return phase==="pense"?parle():(Kit.son(330,260),trame());vue()},100);vue()}
function vue(){const p=phase==="pense",m=Math.max(0,Math.ceil(t));$("#c b").textContent=p?m:Math.floor(m/60)+":"+String(m%60).padStart(2,"0");$("#c span").textContent=p?"Réfléchissez : un exemple, un résultat.":t>75?"Allez droit au fait.":t>15?"Un exemple précis.":"Concluez.";Z.querySelector(".jauge i").style.width=(1-t/(p?10:PARLE))*100+"%";Z.querySelector(".fort").textContent=p?"Je suis prêt":"J'ai fini"}
function parle(){phase="parle";t=PARLE;Kit.son(620,140);vue()}
function trame(){clearInterval(h);const q=L[i],mis=Math.max(1,Math.round(PARLE-Math.max(0,t)));Z.replaceChildren(el(`<div><p id="q">${e(q[0])}</p><dl><div><dt>Votre temps</dt><dd>${mis} secondes. ${mis<25?"Court : ajoutez un exemple.":mis>80?"Long : visez une minute.":"Bonne durée."}</dd></div><div><dt>Ce qu'ils cherchent</dt><dd>${e(q[1])}</dd></div><div><dt>Trame</dt><dd><ol>${q[2].split(". ").map(x=>`<li>${e(x.replace(/\\.$/,""))}</li>`).join("")}</ol></dd></div><div><dt>Le piège</dt><dd>${e(q[3])}</dd></div></dl><div class="n"><p>Votre réponse, honnêtement ?</p><div class="b"><button>À refaire</button><button>Moyenne</button><button>Solide</button></div></div></div>`));
 [...Z.querySelectorAll(".n button")].forEach((b,k)=>b.onclick=()=>{(d.v.n[q[0]]??=[]).push(k+1);d.v.n[q[0]]=d.v.n[q[0]].slice(-10);d.garder();notes.push([q[0],k+1]);++i<L.length?question():bilan()})}
function bilan(){const f=notes.filter(x=>x[1]===1),s=notes.filter(x=>x[1]===3);$("#k").textContent="Terminé";Z.replaceChildren(el(`<div><p id="q">${s.length} solide${s.length>1?"s":""} sur ${notes.length}</p><p style="color:var(--doux);margin-top:12px;max-width:56ch;line-height:1.5">${f.length?"À reprendre demain : "+f.map(x=>"« "+e(x[0])+" »").join(", ")+". Écrivez trois mots clés, pas un texte à réciter.":"Rien à refaire. Recommencez dans deux jours, devant quelqu'un si possible."}</p><ul class="r">${notes.map(x=>`<li>${e(x[0])}<span class="${["","bas","","haut"][x[1]]}">${["","À refaire","Moyenne","Solide"][x[1]]}</span></li>`).join("")}</ul><div class="b" style="margin-top:20px"><button class="fort">Refaire une série</button></div></div>`));Z.querySelector(".fort").onclick=depart}
depart();
</script></body></html>"""


def interview_practice(swiss=False):
    """Ouvre l'entraînement à l'entretien."""
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    L = [list(x) for x in Q if swiss or not x[4]]
    p.write_text(studio.avec_kit(PAGE.replace("__Q__", json.dumps(L, ensure_ascii=False)).replace("__S__", "true" if swiss else "false")), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[oral] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def direct(q):
    import brain
    s = bool(re.search(r"\b(?:suisse|geneve|lausanne|valais|sion|vaud)\b", q))
    brain._cartes("interview_practice", interview_practice(s))
    return ("L'entraînement est ouvert, monsieur : six questions" + (", dont deux sur la Suisse" if s else "") + ".\nDix secondes pour réfléchir, une minute trente pour répondre à voix haute.\nEnsuite : ce que le recruteur cherche, la trame, le piège, et vous vous notez.\nVos questions fragiles reviennent en premier la fois suivante. Votre voix n'est pas enregistrée.")


SPECS = [("interview_practice", "Entraîne l'utilisateur à un entretien d'embauche à voix haute, avec chrono, trame et notes. Pour un métier de sûreté ou de sécurité.",
          {"type": "object", "properties": {"swiss": {"type": "boolean", "description": "Vrai si l'entretien est en Suisse"}}, "required": []})]
FUNCS = {"interview_practice": interview_practice}
DANGEROUS = set()
