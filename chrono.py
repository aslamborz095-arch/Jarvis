"""Chrono d'entraînement : rounds, repos, préparation, sons, lisible de l'autre bout de la salle. Sans IA.

chrono_rounds : « lance un chrono, 5 rounds de 3 minutes, 1 minute de repos ». Une seule page, Applis/Chrono-entrainement.html, remplacée à chaque fois.
"""
import json, re

NB = r"(\d+(?:[.,]\d+)?)"
DUREE = NB + r" ?(minutes?|mins?|mn|m|'|secondes?|secs?|s|\")(?: ?(?:et )?(\d{1,2})(?: ?(?:secondes?|secs?|s))?(?![\d ]*(?:rounds?|series?|reprises?|x|minutes?|min)))?"


def _sec(m, i=1):
    v = float(m.group(i).replace(",", "."))
    minutes = m.group(i + 1)[0] in "m'"
    return int(round(v * 60 if minutes else v)) + (int(m.group(i + 2)) if minutes and m.group(i + 2) else 0)


def lit(q):
    """Phrase sans accents → (rounds, travail, repos) en secondes, ou rien."""
    q = " ".join(q.lower().replace("×", "x").split())
    q = re.sub(r"\b(?:une )?demi[- ]?minute\b", "30 secondes", re.sub(r"\bune minute\b", "1 minute", q))
    q = re.sub(r"(\d+) (minutes?|min) et demie?\b", r"\1 minute 30", q)
    if "tabata" in q:
        n = re.search(r"(\d+) ?(?:tours?|rounds?|series?)", q)
        return (int(n[1]) if n else 8), 20, 10
    q = re.sub(r"(minutes?|mins?|mn) (\d+ ?(?:secondes?|secs?|s)) (?=(?:de )?(?:repos|recup|pause))", r"\1, repos \2 ", q)      # « 2 minutes 30 secondes de repos »
    n = re.search(r"(\d+) ?(?:rounds?|reprises?|series?|tours?|fois|x)\b ?(?:de |d'|x )?", q)
    if not n:
        return None
    reste = q[n.end():]
    t = re.match(DUREE, reste)
    if not t:
        return None
    apres = reste[t.end():]
    r = re.search(DUREE + r" ?(?:de |d')?(?:repos|recup\w*|pause)", apres) or re.search(r"(?:repos|recup\w*|pause)s?(?: de| d'| :|,)? ?" + DUREE, apres)
    return int(n[1]), _sec(t), _sec(r) if r else (60 if _sec(t) >= 90 else 30)


def dit(s):
    m, r = divmod(int(s), 60)
    return " ".join(x for x in ((f"{m} minute{'s' if m > 1 else ''}" if m else ""), (f"{r} seconde{'s' if r > 1 else ''}" if r else "")) if x) or "0 seconde"


PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Chrono d'entraînement</title><style>
*{box-sizing:border-box;margin:0}html,body{height:100%}body{--f:#0a1218;--e:#eef6fa;--d:#93aab5;background:var(--f);color:var(--e);font:18px/1.3 "Segoe UI",system-ui,sans-serif;transition:background .25s,color .25s;overflow:hidden}
body.travail{--f:#c6f04a;--e:#0d1204;--d:#435016}body.repos{--f:#12395a;--e:#f2f8fc;--d:#a9c8dd}body.prep{--f:#f2b134;--e:#1c1202;--d:#5e430a}
main{height:100%;display:grid;grid-template-rows:auto 1fr auto auto;gap:1.5vh;padding:max(16px,3vh) max(18px,4vw) max(18px,3vh)}.haut{display:flex;justify-content:space-between;font-size:clamp(17px,3.4vmin,30px);color:var(--d);font-variant-numeric:tabular-nums}
#t{align-self:center;justify-self:center;font-weight:700;font-size:min(34vw,58vh);line-height:.86;letter-spacing:-.045em;font-variant-numeric:tabular-nums}#p{font-weight:700;color:var(--e)}
.pts{display:flex;gap:6px;height:10px}.pts i{flex:1;border-radius:5px;background:color-mix(in srgb,var(--e) 20%,transparent);overflow:hidden}.pts b{display:block;height:100%;width:0;background:var(--e)}
.bas{display:flex;flex-wrap:wrap;gap:12px;justify-content:center;align-items:center;min-height:64px}button{font:inherit;font-weight:600;font-size:18px;line-height:1;min-height:56px;padding:0 26px;border-radius:16px;border:2px solid color-mix(in srgb,var(--e) 35%,transparent);background:none;color:var(--e);cursor:pointer}button.fort{background:var(--e);color:var(--f);border-color:var(--e)}button:focus-visible{outline:3px solid var(--e);outline-offset:3px}
.reg{display:none;gap:12px 22px;flex-wrap:wrap;justify-content:center;width:100%}.pret .reg{display:flex}.reg div{text-align:center}.reg span{display:block;color:var(--d);font-size:15px;margin-bottom:6px}.reg p{display:flex;align-items:center;gap:4px;font-size:21px;font-weight:600;font-variant-numeric:tabular-nums}.reg output{min-width:3.2em}.reg button{min-height:46px;width:46px;padding:0;font-size:22px;border-radius:13px}
.pret{overflow:auto!important}.pret #t{font-size:min(24vw,34vh)}@media(max-height:420px){main{gap:8px;padding-block:12px}.pret #t{font-size:20vh}.reg span{margin-bottom:2px}.pret .bas{gap:8px}.bas{min-height:50px}button{min-height:46px}}@media(prefers-reduced-motion:reduce){body{transition:none}}
</style></head><body class="pret"><main><div class="haut"><span id="r"></span><span id="p"></span><span id="reste"></span></div><div id="t" role="timer"></div><div class="pts" id="pts"></div><div class="bas"><div class="reg" id="reg"></div><button class="fort" id="go">Démarrer</button><button id="saut" hidden>Passer</button><button id="raz" hidden>Recommencer</button></div></main><script>
let C=__C__;const $=i=>document.getElementById(i),mm=s=>Math.floor(s/60)+":"+String(s%60).padStart(2,"0");let son,plan=[],k=0,fin=0,resteMs=0,etat="pret",dern=0,ecran;
const bip=(f,d,v=.5,q=0)=>{try{son??=new AudioContext();const o=son.createOscillator(),g=son.createGain(),t=son.currentTime+q;o.type="square";o.frequency.value=f;g.gain.setValueAtTime(v*.35,t);g.gain.exponentialRampToValueAtTime(.001,t+d);o.connect(g).connect(son.destination);o.start(t);o.stop(t+d)}catch{}};
const cloche=n=>{for(let i=0;i<n;i++)bip(880,.5,1,i*.28)};
function prepare(){plan=[{t:"prep",s:10}];for(let i=1;i<=C.n;i++){plan.push({t:"travail",s:C.w,i});if(i<C.n&&C.r)plan.push({t:"repos",s:C.r,i})}}
function regle(){$("reg").replaceChildren(...[["Rounds","n",1,1,30,x=>x],["Travail","w",C.w<60?5:15,5,3600,mm],["Repos","r",C.r<30?5:15,0,900,mm]].map(([nom,c,pas,a,b,f])=>{const d=document.createElement("div"),s=document.createElement("span"),p=document.createElement("p"),o=document.createElement("output");s.textContent=nom;o.textContent=f(C[c]);
  const bt=(x,v)=>{const e=document.createElement("button");e.textContent=x;e.setAttribute("aria-label",nom+(v>0?" plus":" moins"));e.onclick=()=>{C[c]=Math.max(a,Math.min(b,C[c]+v));montre();[...$("reg").querySelectorAll("button")].find(z=>z.getAttribute("aria-label")===e.getAttribute("aria-label"))?.focus()};return e};p.append(bt("−",-pas),o,bt("+",pas));d.append(s,p);return d}))}
function montre(){
  if(etat==="pret"){prepare();regle();document.body.className="pret";$("t").textContent=mm(C.w);$("r").textContent=C.n+(C.n>1?" rounds":" round");$("p").textContent="";$("reste").textContent="Total "+mm(C.n*C.w+(C.n-1)*C.r);points(-1);$("go").textContent="Démarrer";$("saut").hidden=$("raz").hidden=true;return}
  const e=plan[k],ms=etat==="pause"?resteMs:Math.max(0,fin-performance.now()),s=Math.ceil(ms/1000);
  document.body.className=e.t;$("t").textContent=s>=60?mm(s):s;$("p").textContent=etat==="pause"?"PAUSE":{prep:"PRÊT ?",travail:"TRAVAIL",repos:"REPOS"}[e.t];
  $("r").textContent=e.t==="prep"?C.n+(C.n>1?" rounds":" round"):"Round "+(e.t==="repos"?e.i+1:e.i)+" / "+C.n;$("reste").textContent="Reste "+mm(s+plan.slice(k+1).reduce((a,x)=>a+x.s,0));points(1-ms/1000/e.s);
  if(etat==="court"&&s!==dern){dern=s;if(s<=3&&s>0)bip(660,.12,.8);else if(s===10&&e.t==="travail"&&e.s>=40){bip(520,.1);bip(520,.1,.5,.16)}}}
function points(f){if($("pts").children.length!==C.n)$("pts").replaceChildren(...Array.from({length:C.n},()=>{const i=document.createElement("i");i.append(document.createElement("b"));return i}));const e=plan[k];[...$("pts").children].forEach((x,j)=>{x.firstChild.style.width=(f<0||!e.i||j+1>e.i?0:j+1<e.i||e.t==="repos"?1:f)*100+"%"})}
function suivant(){k++;dern=0;if(k>=plan.length){termine();return}fin=performance.now()+plan[k].s*1000;plan[k].t==="travail"?cloche(1):cloche(2);montre()}
function termine(){cloche(3);etat="fini";document.body.className="";$("t").textContent="Fini";$("p").textContent="";$("r").textContent=C.n+(C.n>1?" rounds terminés":" round terminé");$("reste").textContent="";[...$("pts").children].forEach(x=>x.firstChild.style.width="100%");$("saut").hidden=true;$("raz").hidden=true;$("go").textContent="Recommencer";ecran?.release?.().catch(()=>{})}
async function veille(){try{ecran=await navigator.wakeLock.request("screen")}catch{}}
$("go").onclick=()=>{if(etat==="fini"){etat="pret";k=0;montre();return}if(etat==="pret"){prepare();k=0;dern=0;fin=performance.now()+plan[0].s*1000;etat="court";bip(520,.12);veille()}else if(etat==="court"){resteMs=Math.max(0,fin-performance.now());etat="pause"}else{fin=performance.now()+resteMs;etat="court"}$("go").textContent=etat==="pause"?"Reprendre":"Pause";$("saut").hidden=$("raz").hidden=false;montre()};
$("saut").onclick=()=>{etat="court";$("go").textContent="Pause";suivant()};$("raz").onclick=()=>{etat="pret";k=0;montre()};
addEventListener("keydown",e=>{if(e.code==="Space"&&e.target.tagName!=="BUTTON"){e.preventDefault();$("go").click()}});document.addEventListener("visibilitychange",()=>{if(!document.hidden&&etat==="court")veille()});
setInterval(()=>{if(etat!=="court")return;while(etat==="court"&&performance.now()>=fin){const d=fin;suivant();if(etat==="court"&&performance.now()-d>1500)fin=d+plan[k].s*1000}if(etat==="court")montre()},100);montre();
</script></body></html>"""


def chrono_rounds(rounds: int = 3, work_seconds: int = 180, rest_seconds: int = 60):
    import studio
    try:
        n, w, r = max(1, min(int(rounds), 30)), max(5, min(int(work_seconds), 3600)), max(0, min(int(rest_seconds), 900))
    except (TypeError, ValueError):
        return "Valeurs illisibles : nombre de rounds, puis travail et repos en secondes."
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / "Chrono-entrainement.html"
    p.write_text(PAGE.replace("__C__", json.dumps({"n": n, "w": w, "r": r})), encoding="utf-8")
    return f"Chrono créé : {p}"


def lance(q):
    """Réponse sans IA : la page s'affiche avec les bons réglages."""
    x = lit(q)
    if not x or not (1 <= x[0] <= 30 and 5 <= x[1] <= 3600 and x[2] <= 900):
        return None
    import brain
    r = chrono_rounds(*x)
    brain._cartes("create_app", r)
    return f"Chrono prêt, monsieur : {x[0]} round{'s' if x[0] > 1 else ''} de {dit(x[1])}" + (f", {dit(x[2])} de repos" if x[0] > 1 and x[2] else "") + ". Appuyez sur Démarrer, 10 secondes pour vous placer."


I = {"type": "integer"}
SPECS = [("chrono_rounds", "Affiche un chrono d'entraînement en rounds (lutte, boxe, MMA, tabata, circuit) : travail, repos, sons. Durées en secondes. Pour un simple minuteur unique, ne pas l'utiliser.",
          {"type": "object", "properties": {"rounds": I, "work_seconds": I, "rest_seconds": I}, "required": ["rounds", "work_seconds"]})]
FUNCS = {"chrono_rounds": chrono_rounds}
DANGEROUS = set()
