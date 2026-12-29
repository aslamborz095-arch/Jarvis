"""Heures de travail : une page unique dans Applis ; postes, heures de nuit et de dimanche, repos trop courts, total du mois. L'IA rendait un tableau Excel à remplir à la main (29/12).
Nuit comptée de 21 h à 6 h et repos de 12 h : règles de l'hôpital public ; modifiables dans la page."""
import datetime, hashlib, json, pathlib, re

NOM = "Mes-heures.html"
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mes heures</title><style>
body{padding:24px 20px 60px}main{max-width:820px}.haut{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;margin-bottom:14px}h1{font-size:clamp(24px,4vw,30px)}.mois{display:flex;align-items:center;gap:6px;margin-bottom:4px;color:var(--doux);font-size:17px}.mois button{min-width:44px;padding:0;font-size:20px}.mois span{min-width:150px;text-align:center}
.gros{font:600 clamp(32px,8vw,50px)/1.1 var(--titre);letter-spacing:-.02em;font-variant-numeric:tabular-nums}.dit{color:var(--doux);margin:6px 0 14px}.part{display:flex;gap:3px;height:12px;margin-bottom:8px}.part i{border-radius:4px}.leg{display:flex;flex-wrap:wrap;gap:4px 20px;font-size:14px;color:var(--doux);margin-bottom:16px}.leg i{display:inline-block;width:9px;height:9px;border-radius:3px;margin-right:7px}.al{color:var(--second);margin-bottom:6px}
.s{display:grid;grid-template-columns:104px minmax(0,1fr) auto;gap:2px 14px;padding:13px 0;border-top:1px solid var(--trait)}.s time{color:var(--doux)}.s b{font-weight:600;font-variant-numeric:tabular-nums}.s p{color:var(--doux);font-size:15px}.s .q{text-align:right;font-variant-numeric:tabular-nums}.s .q small{display:block;color:var(--doux);font-size:14px}.s .a{grid-column:2/4;display:flex;gap:4px;margin-left:-10px}.s .a button{min-height:34px;padding:0 10px;font-size:14px}
.b{display:flex;flex-wrap:wrap;gap:8px;margin-top:20px}.note{color:var(--doux);font-size:14px;margin-top:18px}@media(max-width:480px){.s{grid-template-columns:minmax(0,1fr) auto}.s time{grid-column:1/3}.s .a{grid-column:1/3}}@media print{button{display:none!important}}
</style></head><body data-theme="nuit"><main><div class="haut"><h1>Mes heures</h1><button class="fort" id="plus">Ajouter</button></div><div class="mois"><button class="nu" id="av" aria-label="Mois précédent">‹</button><span id="m"></span><button class="nu" id="ap" aria-label="Mois suivant">›</button></div><div id="t"></div><div id="l"></div><div class="b"><button class="nu" id="r">Réglages</button><button class="nu" id="x">Exporter pour Excel</button></div><p class="note" id="n"></p></main><script>
const d=Kit.memo("heures",{l:[],r:{a:"21:00",b:"06:00",repos:12}}),$=Kit.$,el=Kit.el,e=Kit.esc,M=s=>{const[a,b]=s.split(":");return+a*60+ +b},T=m=>{m=Math.round(m);const h=Math.floor(m/60);return h?h+" h"+(m%60?" "+String(m%60).padStart(2,"0"):""):m+" min"},hm=s=>{const[a,b]=s.split(":");return+a+" h"+(b!=="00"?" "+b:"")};
const plus=(s,n)=>{const x=new Date(s+"T12:00");x.setDate(x.getDate()+n);return Kit.auj(x)},abs=(s,m)=>Math.round(Date.UTC(+s.slice(0,4),+s.slice(5,7)-1,+s.slice(8))/6e4)+m;
function calc(x){const a=M(x.a),b=M(x.b)+(M(x.b)<=a?1440:0),R=d.v.r,na=M(R.a),nb=M(R.b);let nuit=0,dim=0;for(let m=a;m<b;m++){const h=m%1440;if(na>nb?h>=na||h<nb:h>=na&&h<nb)nuit++;if(new Date(plus(x.d,m>=1440?1:0)+"T12:00").getDay()===0)dim++}const tot=b-a-(x.p||0);return{tot,nuit:Math.min(nuit,tot),dim:Math.min(dim,tot),deb:abs(x.d,a),fin:abs(x.d,b)}}
let mois=Kit.auj().slice(0,7);const sauve=()=>{d.garder();dessine()},CH=[{nom:"d",label:"Date de début",type:"date"},{nom:"a",label:"Début",type:"time",requis:1,demi:1},{nom:"b",label:"Fin",type:"time",requis:1,demi:1},{nom:"p",label:"Pause non payée (min)",type:"number",demi:1},{nom:"c",label:"Note",demi:1}];
function dessine(){$("#m").textContent=Kit.date(mois+"-01",{month:"long",year:"numeric"});const S=[...d.v.l].sort((x,y)=>x.d+x.a<y.d+y.a?-1:1),K=new Map(S.map(x=>[x,calc(x)])),V=S.filter(x=>x.d.startsWith(mois)),som=k=>V.reduce((a,x)=>a+K.get(x)[k],0),tot=som("tot"),nuit=som("nuit"),dim=som("dim"),A=new Map;
 S.forEach((x,i)=>{const w=[],y=S[i-1],k=K.get(x);if(y){const r=k.deb-K.get(y).fin;if(r<0)w.push("chevauche le poste précédent");else if(r<d.v.r.repos*60)w.push("repos avant : "+T(r))}let s=0;for(const z of S.slice(0,i+1))if(K.get(z).deb>k.fin-7*1440)s+=K.get(z).tot;if(s>2880)w.push(T(s)+" en sept jours");if(w.length)A.set(x,w)});
 const al=V.filter(x=>A.has(x)).length;$("#t").innerHTML=V.length?`<div class="gros">${T(tot)}</div><p class="dit">${V.length} poste${V.length>1?"s":""}, dont ${T(nuit)} de nuit${dim?" et "+T(dim)+" le dimanche":""}.</p><div class="part"><i style="flex:${tot-nuit};background:var(--second)"></i><i style="flex:${nuit};background:var(--accent)"></i></div><div class="leg"><span><i style="background:var(--accent)"></i>Nuit ${T(nuit)}</span><span><i style="background:var(--second)"></i>Jour ${T(tot-nuit)}</span></div>${al?`<p class="al">${al} poste${al>1?"s":""} à vérifier : repos ou durée.</p>`:""}`:'<div class="gros">Aucun poste</div><p class="dit">Ajoutez vos horaires : la nuit, le dimanche et les repos se calculent.</p>';
 $("#l").replaceChildren(...V.reverse().map(x=>{const k=K.get(x),w=A.get(x),r=el(`<div class="s"><time>${e(Kit.date(x.d,{weekday:"short",day:"numeric",month:"short"}))}</time><div><b>${hm(x.a)} à ${hm(x.b)}</b>${x.c?`<p>${e(x.c)}</p>`:""}${w?`<p style="color:var(--second)">${e(w.join(", "))}</p>`:""}</div><div class="q">${T(k.tot)}${k.nuit?`<small>${T(k.nuit)} de nuit</small>`:""}</div><div class="a"><button class="nu">Modifier</button><button class="nu">Supprimer</button></div></div>`),[a,b]=r.querySelectorAll("button");a.onclick=()=>Kit.fiche("Modifier le poste",CH,x,v=>{Object.assign(x,v);sauve()});b.onclick=()=>{const t=d.v.l;d.v.l=t.filter(y=>y!==x);sauve();Kit.mot("Poste supprimé","Annuler",()=>{d.v.l=t;sauve()})};return r}));
 $("#x").hidden=!d.v.l.length;$("#n").textContent=`Nuit comptée de ${hm(d.v.r.a)} à ${hm(d.v.r.b)}. Repos minimal ${d.v.r.repos} h. Votre fiche de paie et votre planning font foi.`}
$("#plus").onclick=()=>{const p=d.v.l.at(-1);Kit.fiche("Nouveau poste",CH,{a:p?.a||"19:00",b:p?.b||"07:00",p:p?.p||null},v=>{d.v.l.push(v);mois=v.d.slice(0,7);sauve()})};
const va=n=>{const x=new Date(mois+"-15T12:00");x.setMonth(x.getMonth()+n);mois=Kit.auj(x).slice(0,7);dessine()};$("#av").onclick=()=>va(-1);$("#ap").onclick=()=>va(1);
$("#r").onclick=()=>Kit.fiche("Réglages",[{nom:"a",label:"La nuit commence",type:"time",demi:1},{nom:"b",label:"La nuit finit",type:"time",demi:1},{nom:"repos",label:"Repos minimal (heures)",type:"number"}],d.v.r,v=>{d.v.r={a:v.a||"21:00",b:v.b||"06:00",repos:v.repos||12};sauve()});
$("#x").onclick=()=>Kit.csv("heures.csv",[["Date","Début","Fin","Pause","Heures","Nuit","Dimanche","Note"],...d.v.l.map(x=>{const k=calc(x),f=m=>(m/60).toFixed(2).replace(".",",");return[x.d,x.a,x.b,x.p||0,f(k.tot),f(k.nuit),f(k.dim),x.c]})]);dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        v = json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("heures") or "{}")
    except (OSError, ValueError, AttributeError):
        v = {}
    return {"l": v.get("l") or [], "r": v.get("r") or {"a": "21:00", "b": "06:00", "repos": 12}}


def _page():
    import studio
    return studio.APPS / NOM


def hours_page():
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = _page()
    p.write_text(studio.avec_kit(PAGE), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[heures] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def _min(s):
    m = re.match(r"\s*(\d{1,2})\s*(?:h|:)?\s*(\d\d)?", str(s or "").lower())
    return int(m[1]) * 60 + int(m[2] or 0) if m and int(m[1]) < 25 and int(m[2] or 0) < 60 else None


def _t(m):
    return f"{m // 60} h" + (f" {m % 60:02d}" if m % 60 else "") if m >= 60 else f"{m} min"


def calcule(x, r):
    a, b = _min(x["a"]), _min(x["b"])
    b += 1440 if b <= a else 0
    na, nb = _min(r["a"]), _min(r["b"])
    nuit = sum((h >= na or h < nb) if na > nb else na <= h < nb for h in (m % 1440 for m in range(a, b)))
    tot = b - a - int(x.get("p") or 0)
    d0 = datetime.datetime.fromisoformat(x["d"])
    return {"tot": tot, "nuit": min(nuit, tot), "deb": d0 + datetime.timedelta(minutes=a), "fin": d0 + datetime.timedelta(minutes=b)}


def hours_log(start: str, end: str, date: str = "", pause: int = 0, note: str = ""):
    """Note un poste travaillé, horaires dits par l'utilisateur."""
    import creator
    from toolbox import plain
    a, b = _min(start), _min(end)
    if a is None or b is None or a == b:
        return "Donnez l'heure de début et l'heure de fin."
    dit = plain(getattr(creator.CONNU, "t", "") or "")
    if dit and not {str(a // 60), str(b // 60)} <= {str(int(x)) for x in re.findall(r"\d{1,2}", dit)} | ({"0", "24"} if "minuit" in dit else set()) | ({"12"} if "midi" in dit else set()):
        return "Refusé : l'utilisateur n'a pas donné ces horaires. Demande-les."
    auj = datetime.date.today()
    try:
        j = datetime.date.fromisoformat(str(date)[:10])
    except ValueError:
        j = auj - datetime.timedelta(1) if b <= a and datetime.datetime.now().hour * 60 + datetime.datetime.now().minute < a else auj      # nuit finie ce matin : commencée la veille
    if j > auj:
        return "Ce poste n'a pas encore commencé : il se note une fois fait."
    if note and dit and not set(re.findall(r"[a-z]{4,}", plain(note))) <= set(re.findall(r"[a-z]{4,}", dit)):
        note = ""      # « Garde de nuit aux urgences », jamais dit
    v = lire()
    f2 = lambda m: f"{m // 60 % 24:02d}:{m % 60:02d}"
    x = {"d": str(j), "a": f2(a), "b": f2(b), "p": int(pause) if str(pause).isdigit() and 0 < int(pause) < 180 else None, "c": re.sub(r"\s+", " ", str(note or "")).strip()[:120]}
    if any(y["d"] == x["d"] and y["a"] == x["a"] for y in v["l"]):
        return "Ce poste est déjà noté."
    k = calcule(x, v["r"])
    avant = max((calcule(y, v["r"])["fin"] for y in v["l"] if calcule(y, v["r"])["deb"] < k["deb"]), default=None)
    v["l"].append(x)
    f = _fichier()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"heures": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
    if not _page().is_file():
        hours_page()
    r = f"Poste noté, commencé le {j.day}/{j.month:02d} : {_t(k['tot'])}" + (f", dont {_t(k['nuit'])} de nuit." if k["nuit"] else ".")
    repos = int((k["deb"] - avant).total_seconds() // 60) if avant else None
    if repos is not None and 0 <= repos < v["r"]["repos"] * 60:
        r += f" Attention : {_t(repos)} de repos seulement avant ce poste."
    return r + " " + bilan()


def bilan():
    v, m = lire(), str(datetime.date.today())[:7]
    k = [calcule(x, v["r"]) for x in v["l"] if x["d"].startswith(m)]
    if not k:
        return "Aucun poste noté ce mois-ci. Dites par exemple « j'ai travaillé de 19 h à 7 h »."
    return f"Ce mois-ci : {len(k)} poste{'s' if len(k) > 1 else ''}, {_t(sum(x['tot'] for x in k))}, dont {_t(sum(x['nuit'] for x in k))} de nuit."


def direct(m):
    import brain
    brain._cartes("hours_page", hours_page())
    return "Votre suivi d'heures est ouvert, monsieur. " + bilan()


S = {"type": "string"}
SPECS = [("hours_page", "Ouvre le suivi des heures de travail de l'utilisateur : postes, heures de nuit, repos.", {"type": "object", "properties": {}, "required": []}),
         ("hours_log", "Note un poste que l'utilisateur dit avoir travaillé : « j'ai travaillé de 19h à 7h ». Horaires dits seulement. date = jour où le poste a COMMENCÉ, vide s'il ne le précise pas.",
          {"type": "object", "properties": {"start": {"type": "string", "description": "HH:MM"}, "end": {"type": "string", "description": "HH:MM"}, "date": {"type": "string", "description": "AAAA-MM-JJ"}, "pause": {"type": "integer", "description": "minutes non payées"}, "note": S}, "required": ["start", "end"]})]
FUNCS = {"hours_page": hours_page, "hours_log": hours_log}
DANGEROUS = set()
