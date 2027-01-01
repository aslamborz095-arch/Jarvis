"""Tableau de marque de lutte : temps, points, avertissements, supériorité technique et départage selon le règlement international (UWW, janvier 2026). Sans IA (01/01/2027)."""
import json, re

NOM = "Tableau-de-marque.html"
PAGE = r"""<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Tableau de marque</title><style>
body{--ro:#c8202f;--bl:#1656c9;padding:0;height:100vh;height:100dvh;display:flex;flex-direction:column;background:#070b10;color:#fff;overflow:hidden}
.h{display:flex;align-items:center;justify-content:space-between;gap:10px;padding:8px 14px;flex:none}.h span{color:#a9bac6;font-size:clamp(14px,2.4vmin,22px)}.h button{min-height:40px;padding:0 12px}
#c{flex:none;text-align:center;font:700 clamp(54px,17vmin,190px)/1 var(--titre);font-variant-numeric:tabular-nums;letter-spacing:-.03em;cursor:pointer;background:none;border:0;color:#fff;min-height:0;padding:0 20px;margin:0 auto}#c.arr{color:#f2b35c}#c.fin{color:#ff8a80}
.m{flex:1;min-height:0;display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:8px}.k{border-radius:18px;display:flex;flex-direction:column;align-items:center;justify-content:space-between;padding:10px;min-height:0;min-width:0;position:relative}.r{background:var(--ro)}.b{background:var(--bl)}.k.gagne{box-shadow:inset 0 0 0 6px #fff}.k.perd{opacity:.45}
.k h2{max-width:100%;font-size:clamp(18px,4vmin,40px);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.s{font:800 min(36vh,34vw)/.84 var(--titre);font-variant-numeric:tabular-nums;letter-spacing:-.05em}.s.neuf{animation:pop .35s cubic-bezier(.2,.9,.3,1.3)}@keyframes pop{from{transform:scale(1.22)}}
.av{min-height:18px;display:flex;gap:6px;align-items:center;font-size:14px}.av i{width:16px;height:22px;border-radius:3px;background:#ffd24a}
.pt{display:grid;grid-template-columns:repeat(4,1fr);gap:7px;width:100%;max-width:560px}.pt button{min-height:clamp(44px,8vh,72px);padding:0;font-size:clamp(20px,3.6vmin,32px);font-weight:700;background:rgba(0,0,0,.24);color:#fff;border-color:rgba(255,255,255,.35)}.pt button.l{grid-column:span 2;font-size:15px;font-weight:600;min-height:42px}
#v{flex:none;text-align:center;padding:2px 14px 6px;font-size:clamp(16px,2.9vmin,28px);font-weight:600;min-height:1.5em}.f{flex:none;display:flex;gap:8px;justify-content:center;flex-wrap:wrap;padding:0 10px max(10px,env(safe-area-inset-bottom))}.f button{min-height:46px}
@media(orientation:portrait){.s{font-size:min(24vh,42vw)}}@media(max-width:620px) and (min-height:461px){.pt{grid-template-columns:1fr 1fr}.pt button{min-height:60px}.h span{font-size:14px}#st{flex:1}}@media(max-height:460px){.k{flex-direction:row;justify-content:space-around;padding:26px 10px 8px}.k h2{position:absolute;top:3px;left:12px;font-size:16px}.av{position:absolute;top:5px;right:12px}.av i{width:12px;height:16px}.s{font-size:min(34vh,17vw)}.pt{width:68%}.pt button{min-height:42px}.pt button.l{min-height:36px;font-size:12px;letter-spacing:-.01em}.h{padding-block:0}#c{font-size:15vh}#v{padding:0;font-size:14px}.f button{min-height:38px}}
</style></head><body data-theme="nuit"><div class="h"><span id="st"></span><span id="pe"></span><button class="nu" id="reg">Réglages</button></div><button id="c" aria-label="Démarrer ou arrêter le temps"></button>
<div class="m"><section class="k r" aria-label="Rouge"><h2></h2><div class="s"></div><div class="av"></div><div class="pt"></div></section><section class="k b" aria-label="Bleu"><h2></h2><div class="s"></div><div class="av"></div><div class="pt"></div></section></div>
<div id="v" role="status"></div><div class="f"><button class="fort" id="go"></button><button id="an">Annuler</button><button id="to">Tombé</button><button id="nv">Nouveau match</button><button class="nu" id="hi">Matchs</button></div><script>
const R=__R__,C=Kit.memo("marque",{s:"libre",a:"grand",n:["Rouge","Bleu"],e:[],h:[]}),$=Kit.$,el=Kit.el,e=Kit.esc,K=[...document.querySelectorAll(".k")];if(R.s)C.v.s=R.s;if(R.a)C.v.a=R.a;if(R.n){C.v.n=R.n;C.v.e=[]}
const ST={libre:["Lutte libre",10],feminine:["Lutte féminine",10],greco:["Gréco-romaine",8]},AG={grand:["U20, U23, seniors",180],jeune:["U15, U17, vétérans",120]},D=()=>AG[C.v.a][1],mm=s=>Math.floor(s/60)+":"+String(s%60).padStart(2,"0");
let per=1,reste=D()*1000,fin=0,court=false,pause=false,vu=-1,garde=false,ecran;
const t=()=>court?Math.max(0,fin-performance.now()):reste,pts=i=>C.v.e.filter(x=>x.c===i&&x.p).reduce((a,x)=>a+x.p,0),av=i=>C.v.e.filter(x=>x.c===i&&x.av).length;
// Départage, article 29 : plus grosse action, nombre de ces actions, moins d'avertissements, dernier point
function depart(){const A=[0,1].map(i=>C.v.e.filter(x=>x.c===i&&x.p).map(x=>x.p)),M=A.map(a=>Math.max(0,...a));if(M[0]!==M[1])return[M[0]>M[1]?0:1,`action à ${Math.max(...M)} points`];
 const n=A.map((a,i)=>a.filter(p=>p===M[i]).length);if(M[0]&&n[0]!==n[1])return[n[0]>n[1]?0:1,`plus d'actions à ${M[0]} point${M[0]>1?"s":""}`];if(av(0)!==av(1))return[av(0)<av(1)?0:1,"moins d'avertissements"];const d=C.v.e.filter(x=>x.p).at(-1);return d?[d.c,"dernier point marqué"]:null}
function verdict(){const tb=C.v.e.find(x=>x.tb);if(tb)return[tb.c,"par tombé"];for(const i of[0,1])if(av(i)>=3)return[1-i,"trois avertissements à l'adversaire"];const a=pts(0),b=pts(1);if(Math.abs(a-b)>=ST[C.v.s][1])return[a>b?0:1,"par supériorité technique"];
 if(per===2&&t()<=0){if(a!==b)return[a>b?0:1,"aux points"];const d=depart();return d?[d[0],"à égalité, "+d[1],a===1&&b===1]:[-1,"0 à 0 : la décision revient à l'arbitre"]}return null}
function montre(){const v=verdict(),s=Math.ceil(t()/1000);$("#st").textContent=ST[C.v.s][0]+", "+AG[C.v.a][0];$("#pe").textContent=pause?"Pause":"Période "+per+" sur 2";$("#c").textContent=mm(s);$("#c").className=v?"fin":court?"":"arr";
 K.forEach((k,i)=>{k.querySelector("h2").textContent=C.v.n[i];const S=k.querySelector(".s"),n=String(pts(i));if(S.textContent!==n){const a=S.textContent;S.textContent=n;if(a){S.classList.remove("neuf");void S.offsetWidth;S.classList.add("neuf")}}k.querySelector(".av").innerHTML="<i></i>".repeat(Math.min(3,av(i)));k.classList.toggle("gagne",!!v&&v[0]===i);k.classList.toggle("perd",!!v&&v[0]===1-i)});
 $("#v").textContent=v?(v[0]<0?v[1]:"Vainqueur : "+C.v.n[v[0]]+", "+v[1]+(v[2]?". 1 à 1 : vérifiez la règle sur la passivité":"")):pause?"30 secondes de repos":"";$("#go").textContent=court?"Arrêter":v?"Terminé":pause?"Reprendre":per===1&&reste===D()*1000?"Démarrer":"Reprendre";$("#go").disabled=!!v;$("#an").disabled=!C.v.e.length;$("#to").disabled=!!v;return v}
function stop(){reste=t();court=false}function marque(){const v=montre();if(v&&!garde){garde=true;stop();montre();sonne(2)}if(!v)garde=false}
const sonne=n=>{for(let i=0;i<n;i++)setTimeout(()=>Kit.son(440,420,"square",.16),i*480)};
function bat(){if(!court)return;const s=Math.ceil(t()/1000);if(s!==vu){vu=s;if(s>0&&s<=5)Kit.son(700,70);montre()}if(t()<=0){court=false;reste=0;if(pause){pause=false;per=2;reste=D()*1000;sonne(1);montre()}else if(per===1&&!verdict()){sonne(2);pause=true;reste=30000;fin=performance.now()+reste;court=true;montre()}else marque()}}setInterval(bat,100);
const lance=async()=>{if(verdict())return;if(court)stop();else{fin=performance.now()+reste;court=true;vu=-1;try{ecran=await navigator.wakeLock?.request("screen")}catch{}}montre()};
const note=x=>{if(verdict())return Kit.mot("Match terminé : annulez la dernière action pour corriger");C.v.e.push({...x,t:mm(Math.ceil(t()/1000)),q:pause?1:per});C.garder();marque()};
K.forEach((k,i)=>{const p=k.querySelector(".pt");for(const n of[1,2,4,5]){const b=el(`<button aria-label="${n} point${n>1?"s":""} ${i?"bleu":"rouge"}">${n}</button>`);b.onclick=()=>note({c:i,p:n});p.append(b)}const b=el('<button class="l">Avertissement</button>');b.onclick=()=>note({c:i,av:1});p.append(b);const g=el('<button class="l">Retirer 1</button>');g.onclick=()=>{const L=C.v.e,k2=L.findLastIndex(x=>x.c===i);if(k2>=0){L.splice(k2,1);C.garder();marque()}};g.textContent="Corriger";p.append(g)});
$("#c").onclick=$("#go").onclick=lance;$("#an").onclick=()=>{C.v.e.pop();C.garder();marque()};
$("#to").onclick=()=>{if(court){stop();montre()}Kit.fiche("Tombé",[{nom:"c",label:"Vainqueur",options:[["0",C.v.n[0]],["1",C.v.n[1]]]}],{},v=>note({c:+v.c,tb:1}),"Valider")};
const neuf=()=>{const v=verdict();if(C.v.e.length){C.v.h.unshift({d:Kit.auj(),n:C.v.n,p:[pts(0),pts(1)],s:C.v.s,v:v?(v[0]<0?v[1]:C.v.n[v[0]]+", "+v[1]):"non terminé",l:C.v.e});C.v.h.length=Math.min(40,C.v.h.length)}C.v.e=[];court=pause=garde=false;per=1;reste=D()*1000;C.garder();montre()};
const qui=(titre,ok)=>Kit.fiche(titre,[{nom:"r",label:"Rouge",requis:1,demi:1},{nom:"b",label:"Bleu",requis:1,demi:1},{nom:"s",label:"Style",options:Object.entries(ST).map(([k,x])=>[k,x[0]]),demi:1},{nom:"a",label:"Âge",options:Object.entries(AG).map(([k,x])=>[k,x[0]]),demi:1}],{r:C.v.n[0],b:C.v.n[1],s:C.v.s,a:C.v.a},v=>{ok?.();const ch=v.a!==C.v.a;C.v.n=[v.r,v.b];C.v.s=v.s;C.v.a=v.a;if(ch&&!court&&per===1)reste=D()*1000;C.garder();marque()},"Valider");
$("#reg").onclick=()=>qui("Réglages du match");$("#nv").onclick=()=>{if(court){stop();montre()}qui("Nouveau match",neuf)};
$("#hi").onclick=()=>{const d=el('<dialog><h2>Derniers matchs</h2><div id="lh"></div><div style="margin-top:16px;text-align:right"><button>Fermer</button></div></dialog>');document.body.append(d);d.querySelector("div:last-child button").onclick=()=>{d.close();d.remove()};d.onclose=()=>d.remove();
 Kit.liste(d.querySelector("#lh"),C.v.h,x=>({titre:`${x.n[0]} ${x.p[0]} à ${x.p[1]} ${x.n[1]}`,detail:`${Kit.date(x.d)}, ${ST[x.s][0].toLowerCase()}. ${x.v}`,actions:{Copier:async()=>{const T=`${x.n[0]} (rouge) ${x.p[0]} à ${x.p[1]} ${x.n[1]} (bleu)\n${ST[x.s][0]}, ${Kit.date(x.d)}\n${x.v}\n`+x.l.map(k=>`P${k.q} ${k.t} ${x.n[k.c]} : ${k.p?k.p+(k.p>1?" points":" point"):k.av?"avertissement":"tombé"}`).join("\n");try{await navigator.clipboard.writeText(T);Kit.mot("Feuille copiée")}catch{Kit.telecharger("match.txt",T)}}}}),{titre:"Aucun match gardé",texte:"Un match est gardé quand vous en commencez un nouveau."});d.showModal()};
addEventListener("keydown",x=>{if(document.querySelector("dialog[open]")||x.target.tagName==="BUTTON"&&x.key===" ")return;if(x.key===" "){x.preventDefault();lance()}else if(x.key==="Backspace")$("#an").click()});
if(verdict())garde=true;montre();
</script></body></html>"""


def wrestling_scoreboard(style="", age="", red="", blue=""):
    import studio, threading
    s = {"libre": "libre", "feminine": "feminine", "féminine": "feminine", "greco": "greco", "gréco": "greco"}.get(str(style or "").lower().strip()[:8].replace("-romaine", ""), "")
    a = str(age or "") if age in ("grand", "jeune") else ""
    R = {"s": s, "a": a, "n": [str(red).strip()[:24] or "Rouge", str(blue).strip()[:24] or "Bleu"] if (red or blue) else None}
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__R__", json.dumps(R, ensure_ascii=False).replace("<", "\\u003c"))), encoding="utf-8")
    threading.Thread(target=lambda: studio.vignette(p, studio.APERCUS / f"{p.stem}.png"), daemon=True).start()
    return (f"Page créée : {p}\nTableau de marque prêt. Touchez le temps pour démarrer ou arrêter.\n"
            "- Deux périodes de 3 minutes (2 en U15, U17 et vétérans), 30 secondes de pause.\n- Arrêt à 10 points d'écart en libre et en féminine, 8 en gréco.\n- Trois avertissements : match perdu. Égalité départagée toute seule.\n"
            "Règlement international de janvier 2026. En club, vos propres règles priment.")


def dit(m):
    import brain
    from toolbox import plain
    q = plain(m.string)
    s = "greco" if "greco" in q else "feminine" if re.search(r"\b(?:feminine|filles?|femmes?)\b", q) else "libre" if "libre" in q else ""
    a = "jeune" if re.search(r"\b(?:u ?15|u ?17|cadets?|minimes?|veterans?|jeunes|enfants?)\b", q) else "grand" if re.search(r"\b(?:u ?20|u ?23|seniors?|juniors?|adultes?)\b", q) else ""
    import instant
    n = re.search(r"\bentre ([A-ZÀ-Ý][\w'-]{1,20}) et ([A-ZÀ-Ý][\w'-]{1,20})", getattr(instant.SOURCE, "t", "") or "")
    r = wrestling_scoreboard(s, a, *(n.groups() if n else ("", "")))
    brain._cartes("wrestling_scoreboard", r)
    return r.split("\n", 1)[1]


SPECS = [("wrestling_scoreboard", "Tableau de marque pour arbitrer un match de lutte : temps, points, avertissements, vainqueur. style : libre, feminine, greco. age : jeune (U15, U17, vétérans) ou grand.",
          {"type": "object", "properties": {"style": {"type": "string"}, "age": {"type": "string"}, "red": {"type": "string"}, "blue": {"type": "string"}}, "required": []})]
FUNCS = {"wrestling_scoreboard": wrestling_scoreboard}
DANGEROUS = set()
