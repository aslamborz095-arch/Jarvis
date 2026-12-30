"""Cahier de relève : une page unique dans Applis ; ce qui se passe pendant le poste, noté à la voix avec l'heure, puis lu et copié pour le collègue (30/12).
Aide personnelle : la main courante officielle reste celle du service. Jamais de nom de patient."""
import datetime, hashlib, json, pathlib, re

NOM = "Ma-releve.html"
GENRES = {"c": "Consigne", "s": "À surveiller", "m": "Matériel", "f": "Fait"}
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Ma relève</title><style>
body{padding:24px 20px 60px}main{max-width:760px}.haut{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between}h1{font-size:clamp(24px,4vw,30px)}.dit{color:var(--doux);margin:4px 0 18px}
form{display:flex;gap:8px;margin-bottom:10px}form input{flex:1;min-width:0;min-height:50px}form button{min-height:50px}.g{display:flex;flex-wrap:wrap;gap:6px;margin-bottom:20px}.g button{min-height:40px;padding:0 14px;font-size:15px}.g button.actif{background:var(--accent);color:#04121a;border-color:transparent}
.n{display:grid;grid-template-columns:68px minmax(0,1fr) auto;gap:4px 14px;align-items:start;padding:14px 0;border-top:1px solid var(--trait);transition:opacity .25s}.n time{white-space:nowrap;color:var(--doux);font-variant-numeric:tabular-nums;padding-top:1px}.n p{line-height:1.45;overflow-wrap:anywhere}.n small{display:block;font-size:14px;color:var(--doux);margin-top:2px}.n.s small{color:var(--second)}.n.c small{color:var(--accent)}.n button{min-height:40px;padding:0 10px;font-size:14px}.n.neuve{animation:arr .5s cubic-bezier(.2,.8,.2,1)}@keyframes arr{from{opacity:0;transform:translateY(-14px)}}
.b{display:flex;flex-wrap:wrap;gap:8px;margin-top:22px}details{margin-top:26px}summary{cursor:pointer;color:var(--doux);min-height:44px;display:flex;align-items:center}pre{white-space:pre-wrap;font:inherit;color:var(--doux);line-height:1.5;border-top:1px solid var(--trait);padding:12px 0}.note{color:var(--doux);font-size:14px;margin-top:20px;max-width:64ch}@media(max-width:480px){.n{grid-template-columns:62px minmax(0,1fr) auto;gap:4px 8px}}@media(prefers-reduced-motion:reduce){.n.neuve{animation:none}}
</style></head><body data-theme="nuit"><main><div class="haut"><h1>Ma relève</h1></div><p class="dit" id="d"></p><form id="f"><input id="i" placeholder="Porte B bloquée, technique prévenue" aria-label="Note" autocomplete="off"><button class="fort">Noter</button></form><div class="g" id="g" role="group" aria-label="Genre"></div><div id="l"></div><div class="b"><button class="fort" id="cp">Copier pour le collègue</button><button id="ok">Relève faite</button></div><div id="h"></div><p class="note">Aide personnelle : la main courante du service reste la référence. Pas de nom de patient, écrivez « patient box 4 ».</p></main><script>
const d=Kit.memo("releve",{n:[],h:[]}),$=Kit.$,el=Kit.el,e=Kit.esc,G={c:"Consigne",s:"À surveiller",m:"Matériel",f:"Fait"},ORD=["s","c","m","f"];let g="f",neuve=null;
const p2=n=>String(n).padStart(2,"0"),ici=()=>{const t=new Date;return t.getFullYear()+"-"+p2(t.getMonth()+1)+"-"+p2(t.getDate())+"T"+p2(t.getHours())+":"+p2(t.getMinutes())},hh=q=>+q.slice(11,13)+" h "+q.slice(14,16),sauve=()=>{d.garder();dessine()};
const texte=n=>"Relève du "+Kit.date(ici().slice(0,10))+"\\n"+ORD.map(k=>{const L=n.filter(x=>x.k===k).sort((a,b)=>a.q<b.q?-1:1);return L.length?"\\n"+G[k]+" :\\n"+L.map(x=>"- "+hh(x.q)+" : "+x.t).join("\\n")+"\\n":""}).join("");
function dessine(){const N=d.v.n;$("#d").textContent=N.length?N.length+" note"+(N.length>1?"s":"")+" à transmettre, depuis "+hh(N.map(x=>x.q).sort()[0])+".":"Rien à transmettre. Notez au fil du poste, ou dites « note pour la relève : porte B bloquée ».";
 $("#g").replaceChildren(...["f","s","c","m"].map(k=>{const b=el(`<button type="button" class="${k===g?"actif":""}" aria-pressed="${k===g}">${G[k]}</button>`);b.onclick=()=>{g=k;dessine();$("#i").focus()};return b}));
 $("#l").replaceChildren(...[...N].sort((a,b)=>a.q<b.q?1:-1).map(x=>{const r=el(`<div class="n ${x.k} ${x===neuve?"neuve":""}"><time>${hh(x.q)}</time><p>${e(x.t)}<small>${G[x.k]}</small></p><button class="nu">Modifier</button></div>`);r.querySelector("button").onclick=()=>Kit.fiche("Modifier",[{nom:"t",label:"Note",type:"long",requis:1},{nom:"h",label:"Heure",type:"time",demi:1},{nom:"k",label:"Genre",options:Object.values(G),demi:1},{nom:"z",label:"Supprimer cette note",type:"checkbox"}],{t:x.t,h:x.q.slice(11,16),k:G[x.k]},v=>{if(v.z){const a=d.v.n;d.v.n=a.filter(y=>y!==x);sauve();return Kit.mot("Note supprimée","Annuler",()=>{d.v.n=a;sauve()})}x.t=v.t;if(v.h)x.q=x.q.slice(0,11)+v.h;x.k=Object.keys(G).find(k=>G[k]===v.k)||x.k;sauve()});return r}));neuve=null;
 $(".b").hidden=!N.length;$(".b").style.display=N.length?"":"none";$("#h").replaceChildren(...(d.v.h.length?[el(`<details><summary>Relèves passées (${d.v.h.length})</summary>${d.v.h.map(x=>`<pre>${e(x)}</pre>`).join("")}</details>`)]:[]))}
$("#f").onsubmit=v=>{v.preventDefault();const t=$("#i").value.trim();if(!t)return;neuve={q:ici(),t,k:g};d.v.n.push(neuve);$("#i").value="";sauve()};
$("#cp").onclick=async()=>{const t=texte(d.v.n);try{await navigator.clipboard.writeText(t)}catch{const z=el("<textarea></textarea>");z.value=t;document.body.append(z);z.select();document.execCommand("copy");z.remove()}Kit.mot("Relève copiée")};
$("#ok").onclick=()=>{const n=d.v.n,h=d.v.h;d.v.h=[texte(n),...h].slice(0,14);d.v.n=[];sauve();Kit.mot("Relève rangée","Annuler",()=>{d.v.n=n;d.v.h=h;sauve()})};dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        v = json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("releve") or "{}")
        return {"n": list(v.get("n") or []), "h": list(v.get("h") or [])}
    except (OSError, ValueError, AttributeError):
        return {"n": [], "h": []}


def _h(q):
    return f"{int(q[11:13])} h {q[14:16]}"


def handover_page():
    """Ouvre le cahier de relève."""
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[releve] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def genre(t):
    from toolbox import plain
    q = plain(t)
    if re.search(r"\b(?:surveill\w*|attention|revien\w*|agite\w*|menac\w*|risque|a l'oeil)\b", q):
        return "s"
    if re.search(r"\b(?:cles?|badge|radio|talkie|camera|porte|portail|barriere|extincteur|alarme|ascenseur|lampe|ecran|casse\w*|panne|bloque\w*)\b", q):
        return "m"
    return "c" if re.search(r"\b(?:consigne|il faut|penser a|ne pas|doit|doivent|rappeler|faudra|interdit)\b", q) else "f"


def note(t, quand=None):
    """Range une note, mot pour mot."""
    import brain, studio
    t = re.sub(r"\s+", " ", t).strip(" .:,")[:400]
    if not t:
        return "Que dois-je noter pour la relève ?"
    t = t[:1].upper() + t[1:]
    k, q = genre(t), (quand or datetime.datetime.now()).strftime("%Y-%m-%dT%H:%M")
    if getattr(brain._TLS, "essai", None) is not None:
        return f"Essai, rien n'est gardé : {_h(q)}, {t} ({GENRES[k].lower()})."
    v = lire()
    v["n"].append({"q": q, "t": t, "k": k})
    f = _fichier()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"releve": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
    if not (studio.APPS / NOM).is_file():
        handover_page()
    n = len(v["n"])
    return f"Noté à {_h(q)}, {GENRES[k].lower()} : {t}. {n} note{'s' if n > 1 else ''} pour la relève."


DICTE = re.compile(r"^\s*(?:jarvis[, ]+)?(?:(?:note|ajoute|marque|écris|ecris|mets|dis)(?:[ -]moi)?(?: ça| ca)? (?:pour|à|a|dans) (?:la|ma) (?:rel[eè]ve|passation)|(?:à|a) dire (?:à|a) la rel[eè]ve|(?:pour|consigne pour) la rel[eè]ve)\s*(?::|,|que\b|qu.)\s*(.+)$", re.I | re.S)


def dictee(message):
    """« Note pour la relève : porte B bloquée ». Avant le découpage en plusieurs ordres : la note est gardée entière."""
    m = DICTE.match(re.sub(r"^\s*\[[^\]]*\]\s*", "", message or ""))
    return note(m[1]) if m else None


def bilan():
    n = lire()["n"]
    return f"{len(n)} note{'s' if len(n) > 1 else ''} à transmettre, la dernière à {_h(max(x['q'] for x in n))}." if n else "Rien à transmettre pour l'instant."


def direct(m=None):
    import brain
    brain._cartes("handover_page", handover_page())
    n = sorted(lire()["n"], key=lambda x: x["q"])
    if not n:
        return "Votre cahier de relève est ouvert, monsieur. Dites « note pour la relève : porte B bloquée », je garde l'heure."
    return "\n".join(["Pour la relève :"] + [f"{GENRES[k]} :\n" + "\n".join(f"- {_h(x['q'])} : {x['t']}" for x in n if x["k"] == k) for k in "scmf" if any(x["k"] == k for x in n)])


def handover_add(text: str):
    """Par l'IA : seulement ce que l'utilisateur vient de dire."""
    import creator
    from toolbox import plain
    dit = plain(getattr(creator.CONNU, "t", "") or "")
    mots = [w for w in re.findall(r"[a-z0-9]{4,}", plain(text)) if w not in ("releve", "note")]
    if dit and mots and sum(w in dit for w in mots) < len(mots) * 0.6:
        return "Refusé : garde les mots de l'utilisateur, sans rien ajouter."
    return note(text)


SPECS = [("handover_page", "Ouvre le cahier de relève de l'utilisateur : notes du poste à transmettre au collègue.", {"type": "object", "properties": {}, "required": []}),
         ("handover_add", "Ajoute au cahier de relève ce que l'utilisateur vient de dire, avec ses mots. Jamais de nom de patient.", {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]})]
FUNCS = {"handover_page": handover_page, "handover_add": handover_add}
DANGEROUS = set()
