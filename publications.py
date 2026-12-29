"""Calendrier de publication : une page unique dans Applis ; semaine par semaine, texte prêt à copier, état, vues notées, ce qui marche le mieux.
« Fais-moi un plan de publication pour la semaine » fabriquait cinq images en 104 s, sans date ni suivi (29/12)."""
import datetime, hashlib, json, pathlib, re

NOM = "Mes-publications.html"
RESEAUX = ["TikTok", "Instagram", "YouTube", "Facebook", "LinkedIn", "Pinterest"]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mes publications</title><style>
body{padding:24px 20px 60px}main{max-width:1080px}.haut{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin-bottom:10px}h1{font:500 16px/1.4 var(--texte);letter-spacing:0;color:var(--doux)}.gros{font:600 clamp(26px,4.6vw,38px)/1.16 var(--titre);letter-spacing:-.02em;text-wrap:balance}.dit{color:var(--doux);margin:8px 0 20px}
.nav{display:flex;align-items:center;gap:6px;margin-bottom:12px}.nav b{font-size:17px;font-weight:600}.nav button{min-height:40px;padding:0 13px}.nav .pousse{margin-left:auto}
.s{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:8px}.j{min-width:0;border-top:2px solid var(--trait);padding-top:8px}.j.auj{border-color:var(--accent)}.j h2{font:560 14px/1.3 var(--texte);color:var(--doux);margin-bottom:8px}.j.auj h2{color:var(--accent)}.j .nu{width:100%;min-height:38px;font-size:14px;opacity:.75}
.p{display:block;width:100%;min-height:0;text-align:left;padding:11px 12px;margin-bottom:8px;background:var(--carte);border:1px solid var(--trait);border-radius:10px;font:500 15px/1.35 var(--texte)}.p small{display:block;font-size:13px;margin-bottom:4px;color:var(--doux)}.p.pret{border-color:var(--accent)}.p.pret small{color:var(--accent)}.p.fait{opacity:.6}.p.tard small{color:var(--second)}
.v h2{font-size:19px;margin:34px 0 10px}.v table{max-width:620px}.v td:not(:first-child),.v th:not(:first-child){text-align:right}
.txt{white-space:pre-wrap;font-size:16px;line-height:1.5;max-height:46vh;overflow:auto;margin:0 0 4px}.meta{color:var(--doux);margin:-10px 0 16px}dialog.lec{width:min(600px,calc(100vw - 28px))}dialog .fin{flex-wrap:wrap}
@media(max-width:820px){.s{grid-template-columns:1fr;gap:4px}.j{display:grid;grid-template-columns:78px minmax(0,1fr);gap:0 10px;padding:9px 0 3px;border-top-width:1px}.j h2{grid-row:1/9;padding-top:10px}.j .nu{justify-content:flex-start}.j>:not(h2){grid-column:2}}@media print{button.nu,.nav button{display:none!important}}
</style></head><body data-theme="nuit"><main><div class="haut"><h1>Mes publications</h1><button class="fort" id="plus">Ajouter</button></div><div id="t"></div><div class="nav"><button class="nu" id="av" aria-label="Semaine précédente">‹</button><b id="q"></b><button class="nu" id="ap" aria-label="Semaine suivante">›</button><button class="nu pousse" id="ce">Cette semaine</button></div><div class="s" id="s"></div><div class="v" id="v"></div></main><script>
const d=Kit.memo("publications",[]),$=Kit.$,el=Kit.el,e=Kit.esc,A=Kit.auj,J=864e5,R=__R__,ETAT=["À préparer","Prête","Publiée"],F=["Vidéo courte","Carrousel","Photo","Story","Texte"];
const plus=(s,n)=>new Date(new Date(s+"T12:00").getTime()+n*J).toISOString().slice(0,10),lundi=s=>plus(s,-((new Date(s+"T12:00").getDay()+6)%7)),ec=s=>Math.round((new Date(s+"T12:00")-new Date(A()+"T12:00"))/J),jour=s=>Kit.date(s,{weekday:"long"}),court=(s,n)=>s.length>n?s.slice(0,n).replace(/\\s+\\S*$/,"")+"…":s;
let sem=lundi(A());const sauve=()=>{d.garder();dessine()},CH=[{nom:"a",label:"Accroche, première phrase",requis:1},{nom:"t",label:"Texte ou déroulé",type:"long"},{nom:"d",label:"Date",type:"date",demi:1},{nom:"h",label:"Heure",demi:1,placeholder:"18:00"},{nom:"r",label:"Réseau",options:R,demi:1},{nom:"f",label:"Format",options:F,demi:1},{nom:"s",label:"État",options:ETAT}];
const quand=p=>{const n=ec(p.d);return(n===0?"aujourd'hui":n===1?"demain":n<0?"prévue "+jour(p.d)+" "+Kit.date(p.d,{day:"numeric",month:"long"}):jour(p.d))+(p.h?" à "+p.h.replace(":"," h ").replace(/ h 00$/," h"):"")};
function fiche(p){Kit.fiche(p?"Modifier":"Nouvelle publication",p?[...CH,{nom:"z",label:"Supprimer cette publication",type:"checkbox"}]:CH,p||{d:sem>A()?sem:A(),r:(d.v.at(-1)||{}).r||R[0],f:F[0],s:ETAT[0]},x=>{const z=x.z;delete x.z;if(!p)d.v.push(x);else if(z){const a=d.v;d.v=a.filter(y=>y!==p);sauve();return Kit.mot("Publication supprimée","Annuler",()=>{d.v=a;sauve()})}else Object.assign(p,x);sem=lundi(x.d||A());sauve()})}
function lire(p){const i=ETAT.indexOf(p.s),w=el(`<dialog class="lec"><h2>${e(p.a)}</h2><p class="meta">${e([p.r,p.f,quand(p),p.s.toLowerCase()].filter(Boolean).join(", "))}</p><p class="txt">${e(p.t||"Aucun texte. Touchez « Modifier » pour l'écrire.")}</p><div class="fin"><button class="nu m">Modifier</button><button class="nu f">Fermer</button><button class="c">Copier</button><button class="fort n">${i===0?"Elle est prête":i===1?"Je l'ai publiée":"Noter les vues"}</button></div></dialog>`),fin=()=>{w.close();w.remove()};document.body.append(w);w.onclick=x=>{if(x.target===w)fin()};
 w.querySelector(".f").onclick=fin;w.querySelector(".m").onclick=()=>{fin();fiche(p)};w.querySelector(".c").onclick=async()=>{const t=[p.a,p.t].filter(Boolean).join("\\n\\n");try{await navigator.clipboard.writeText(t)}catch{const z=el("<textarea>");z.value=t;w.append(z);z.select();document.execCommand("copy");z.remove()}Kit.mot("Texte copié")};
 w.querySelector(".n").onclick=()=>{fin();const vues=()=>Kit.fiche("Résultat",[{nom:"v",label:"Vues",type:"number"},{nom:"l",label:"Abonnés gagnés",type:"number"}],{v:p.v??"",l:p.l??""},x=>{Object.assign(p,x);sauve()});if(i<2){p.s=ETAT[i+1];if(i===1&&ec(p.d)>0)p.d=A();sauve();Kit.mot(i?"Publiée. Notez les vues dans deux jours.":"Prête","Annuler",()=>{p.s=ETAT[i];sauve()})}else vues()};w.showModal()}
function carte(p){const t=ec(p.d)<0&&p.s!=="Publiée",b=el(`<button class="p ${p.s==="Prête"?"pret":p.s==="Publiée"?"fait":""} ${t?"tard":""}"><small>${e([p.h&&p.h.replace(":"," h ").replace(/ h 00$/," h"),p.r].filter(Boolean).join(", "))}${t?", à rattraper":p.s==="Prête"?", prête":p.s==="Publiée"?(p.v?", "+Kit.nombre(p.v)+" vues":", publiée"):""}</small>${e(court(p.a,70))}</button>`);b.onclick=()=>lire(p);return b}
function dessine(){const V=d.v,av=V.filter(p=>p.s!=="Publiée").sort((a,b)=>(a.d+a.h).localeCompare(b.d+b.h)),n=av[0],fin=plus(sem,6),S=V.filter(p=>p.d>=sem&&p.d<=fin),faites=S.filter(p=>p.s==="Publiée").length,a=V.filter(p=>p.s==="Publiée"&&p.v==null&&ec(p.d)<=-2);
 const h=!V.length?["Aucune publication prévue","Dites à Jarvis « fais-moi un plan de publication pour la semaine », avec le sujet. Ou ajoutez la première."]:!n?["Tout est publié",a.length?"Notez les vues de "+a.length+" publication"+(a.length>1?"s":"")+" pour savoir ce qui marche.":"Préparez la semaine suivante."]:[(n.s==="Prête"?"À publier ":"À préparer pour ")+(ec(n.d)<0?"rattraper : ":quand(n)+" : ")+court(n.a,80),`${faites} publiée${faites>1?"s":""} sur ${S.length} ${sem===lundi(A())?"cette semaine":"cette semaine-là"}.`+(a.length?` Vues à noter : ${a.length}.`:"")];
 if(n&&ec(n.d)<0)h[0]="À rattraper : "+court(n.a,80);$("#t").innerHTML=`<div class="gros">${e(h[0])}</div><p class="dit">${e(h[1])}</p>`;$("#q").textContent="Du "+Kit.date(sem,{day:"numeric",month:sem.slice(5,7)===fin.slice(5,7)?undefined:"long"})+" au "+Kit.date(fin,{day:"numeric",month:"long"});$("#ce").hidden=sem===lundi(A());
 $("#s").replaceChildren(...[0,1,2,3,4,5,6].map(i=>{const s=plus(sem,i),k=el(`<div class="j ${s===A()?"auj":""}"><h2>${e(Kit.date(s,{weekday:"short",day:"numeric"}))}</h2></div>`);k.append(...V.filter(p=>p.d===s).sort((x,y)=>(x.h||"").localeCompare(y.h||"")).map(carte));const b=el('<button class="nu">Ajouter</button>');b.onclick=()=>{const t=sem;fiche();const c=document.querySelector("dialog [name=d]");if(c)c.value=s};k.append(b);return k}));
 const N=V.filter(p=>p.v>0),g=c=>{const m={};N.forEach(p=>(m[c(p)]??=[]).push(p.v));return Object.entries(m).map(([k,x])=>[k,x.length,Math.round(x.reduce((a,b)=>a+b)/x.length)]).sort((a,b)=>b[2]-a[2])};
 $("#v").innerHTML=N.length>3?`<h2>Ce qui marche, vues en moyenne</h2><table><tr><th>Jour, réseau ou format</th><th>Publications</th><th>Vues</th></tr>${[...g(p=>jour(p.d)).slice(0,3),...g(p=>p.r+", "+(p.f||"").toLowerCase()).slice(0,3)].map(([k,n,m])=>`<tr><td>${e(k[0].toUpperCase()+k.slice(1))}</td><td>${n}</td><td>${Kit.nombre(m)}</td></tr>`).join("")}</table>${N.length<10?'<p class="dit">À prendre avec prudence avant une dizaine de publications.</p>':""}`:""}
$("#plus").onclick=()=>fiche();$("#av").onclick=()=>{sem=plus(sem,-7);dessine()};$("#ap").onclick=()=>{sem=plus(sem,7);dessine()};$("#ce").onclick=()=>{sem=lundi(A());dessine()};{const f=d.v.filter(p=>p.s!=="Publiée"&&p.d>=A()).map(p=>p.d).sort()[0];if(f&&!d.v.some(p=>p.d>=sem&&p.d<=plus(sem,6)))sem=lundi(f)}dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        return json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("publications") or "[]")
    except (OSError, ValueError, AttributeError):
        return []


def posts_page():
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__R__", json.dumps(RESEAUX))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[publications] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def posts_plan(posts: list, theme: str = ""):
    """Range dans le calendrier les publications préparées. Dates passées ou absentes : réparties à partir de demain."""
    from toolbox import plain
    if isinstance(posts, str):
        try:
            posts = json.loads(posts)
        except ValueError:
            return "Publications illisibles."
    t = lambda x, n: re.sub(r"[ \t]+", " ", re.sub(r"\*\*|__|^#+ ", "", str(x or "").replace("\\n", "\n"), flags=re.M)).strip()[:n]
    v, auj, neuf = lire(), datetime.date.today(), []
    posts = [p for p in posts or [] if isinstance(p, dict) and t(p.get("hook"), 160)][:14]
    if not posts:
        return "Donne au moins une publication, avec hook et text."
    pas = 2 if len(posts) <= 3 else 1
    for i, p in enumerate(posts):
        try:
            d = datetime.date.fromisoformat(str(p.get("date"))[:10])
        except ValueError:
            d = None
        if not d or not auj <= d <= auj + datetime.timedelta(120):
            d = auj + datetime.timedelta(1 + i * pas)
        a = t(p.get("hook"), 160)
        if any(plain(x["a"]) == plain(a) for x in v):
            continue
        h = re.fullmatch(r"(\d{1,2})[h: ]*(\d\d)?", str(p.get("time") or "").strip().lower())
        r = next((x for x in RESEAUX if plain(x) in plain(p.get("network") or "")), "TikTok")
        f = plain(p.get("format") or "")
        neuf.append({"a": a, "t": t(p.get("text"), 3000), "d": str(d), "h": f"{int(h[1]):02d}:{h[2] or '00'}" if h and int(h[1]) < 24 else "", "r": r,
                     "f": next((n for m, n in (("carrou", "Carrousel"), ("story", "Story"), ("photo", "Photo"), ("text", "Texte")) if m in f), "Vidéo courte"), "s": "À préparer"})
    if not neuf:
        return "Ces publications sont déjà dans le calendrier."
    f = _fichier(); f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"publications": json.dumps(v + neuf, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
    p = posts_page()
    J = "lundi mardi mercredi jeudi vendredi samedi dimanche".split()
    L = [f"{i}. {J[datetime.date.fromisoformat(x['d']).weekday()].capitalize()} {int(x['d'][8:])}{', ' + x['h'].replace(':', ' h ').replace(' h 00', ' h') if x['h'] else ''} : {x['a']}" for i, x in enumerate(neuf, 1)]
    return p + f"\n{len(neuf)} publication{'s' if len(neuf) > 1 else ''} dans votre calendrier" + (f", sujet : {t(theme, 80)}" if t(theme, 80) else "") + ".\n" + "\n".join(L) + "\nTouchez-en une pour lire ou copier son texte."


def bilan():
    v = lire()
    n = sorted((x for x in v if x["s"] != "Publiée"), key=lambda x: x["d"])
    if not n:
        return "Rien de prévu à publier." if not v else "Publications : tout est publié."
    a, q = n[0]["a"][:60], datetime.date.fromisoformat(n[0]["d"])
    return f"{len(n)} publication{'s' if len(n) > 1 else ''} à venir. {'À rattraper' if q < datetime.date.today() else q.strftime('Le %d/%m')} : {a.rstrip('.')}."


def direct(m):
    import brain
    brain._cartes("posts_page", posts_page())
    b = bilan()
    return b if not b.startswith("Rien") else "Votre calendrier de publication est ouvert, monsieur. Il est vide : dites « fais-moi un plan de publication sur… », avec le sujet et le réseau."


S = {"type": "string"}
SPECS = [("posts_page", "Ouvre le calendrier de publication de l'utilisateur (TikTok, Instagram, YouTube…).", {"type": "object", "properties": {}, "required": []}),
         ("posts_plan", "Prépare un plan de publication daté (semaine, mois) et le range dans le calendrier : chaque publication avec son texte complet. Pour « plan de publication », « calendrier éditorial », « que poster cette semaine ». Sans image.",
          {"type": "object", "properties": {"theme": {"type": "string", "description": "sujet commun, en quelques mots"}, "posts": {"type": "array", "items": {"type": "object", "properties": {
              "hook": {"type": "string", "description": "première phrase dite ou écrite"}, "text": {"type": "string", "description": "déroulé en 3 à 5 plans avec ce qu'on montre et ce qu'on dit, puis légende et 3 hashtags"},
              "date": {"type": "string", "description": "AAAA-MM-JJ, à venir"}, "time": {"type": "string", "description": "HH:MM"}, "network": S, "format": S}, "required": ["hook", "text"]}}}, "required": ["posts"]})]
FUNCS = {"posts_page": posts_page, "posts_plan": posts_plan}
DANGEROUS = set()
