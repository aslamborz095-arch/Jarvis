"""Suivi d'écriture : une page unique dans Applis ; mots écrits par jour, chapitres et leur état, date de fin estimée. L'IA rendait cinq chapitres inventés (29/12)."""
import datetime, hashlib, json, pathlib, re

NOM = "Mon-ecriture.html"
ETATS = ["À écrire", "Brouillon", "À relire", "Fini"]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mon écriture</title><style>
body{padding:24px 20px 60px}main{max-width:820px}.haut{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;margin-bottom:12px}h1{font-size:clamp(24px,4vw,30px)}.gros{font:600 clamp(32px,8vw,50px)/1.1 var(--titre);letter-spacing:-.02em;font-variant-numeric:tabular-nums}.gros small{font-size:.45em;font-weight:500;color:var(--doux);letter-spacing:0}.dit{color:var(--doux);margin:6px 0 14px}.dit b{color:var(--encre);font-weight:600}.jauge{height:10px;margin-bottom:22px}
.j{display:grid;grid-template-columns:repeat(14,1fr);gap:5px;height:96px;align-items:end}.j div{height:100%;display:flex;align-items:flex-end;border-bottom:2px solid var(--trait)}.j i{display:block;width:100%;background:var(--accent);opacity:.5;border-radius:3px 3px 0 0}.j div:last-child i{opacity:1}.axe{display:flex;justify-content:space-between;font-size:13px;color:var(--doux);margin:4px 0 8px}
h2{font-size:19px;margin:30px 0 4px}.c{display:grid;grid-template-columns:34px minmax(0,1fr) auto 122px;gap:4px 12px;align-items:center;padding:9px 0;border-top:1px solid var(--trait)}.c .n{color:var(--doux);font-variant-numeric:tabular-nums}.c .t{background:none;border:0;padding:0;min-height:40px;justify-content:flex-start;text-align:left;font-size:16px;font-weight:600;white-space:normal}.c .m{color:var(--doux);font-size:15px;font-variant-numeric:tabular-nums}.c select{min-height:40px;padding:6px 8px;font-size:15px}.c.f .t{opacity:.55}.c p{grid-column:2/5;color:var(--doux);font-size:15px;margin-top:-4px}
.b{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}@media(max-width:520px){.c{grid-template-columns:26px minmax(0,1fr) 116px}.c .m{display:none}.c p{grid-column:2/4}}
</style></head><body data-theme="nuit"><main><div class="haut"><h1 id="h"></h1><button class="fort" id="plus">Noter des mots</button></div><div id="t"></div><div id="g"></div><h2>Chapitres</h2><div id="l"></div><div class="b"><button id="ac">Ajouter un chapitre</button><button class="nu" id="r">Titre et objectif</button><button class="nu" id="x">Exporter pour Excel</button></div></main><script>
const E=__E__,d=Kit.memo("ecriture",{t:"Mon roman",o:60000,s:[],c:[]}),$=Kit.$,el=Kit.el,e=Kit.esc,N=n=>Kit.nombre(Math.round(n)),plus=(s,n)=>{const x=new Date(s+"T12:00");x.setDate(x.getDate()+n);return Kit.auj(x)};
const sauve=()=>{d.garder();dessine()},CH=[{nom:"t",label:"Titre ou sujet",requis:1},{nom:"m",label:"Mots",type:"number",demi:1},{nom:"s",label:"État",options:E,demi:1},{nom:"n",label:"Ce qui se passe, à corriger",type:"long"}];
function dessine(){const v=d.v,A=Kit.auj(),ch=v.c.reduce((a,x)=>a+(x.m||0),0),se=v.s.reduce((a,x)=>a+x.n,0),T=Math.max(0,ch+se),J=[...Array(14)].map((_,i)=>{const q=plus(A,i-13);return{q,n:v.s.filter(x=>x.d===q).reduce((a,x)=>a+x.n,0)}}),q14=J.reduce((a,x)=>a+Math.max(0,x.n),0),jours=J.filter(x=>x.n>0).length,reste=Math.max(0,v.o-T),auj=J[13].n;
 $("#h").textContent=v.t;let dit=!T?"Notez vos mots après chaque séance, même cent.":!reste?"<b>Objectif atteint.</b> Place à la relecture.":q14&&jours>1?`${auj>0?"Aujourd'hui : <b>"+N(auj)+" mots</b>. ":""}À ce rythme, fin vers le <b>${e(Kit.date(plus(A,Math.min(3000,Math.ceil(reste/(q14/14)))),{day:"numeric",month:"long",year:"numeric"}))}</b>.`:`Encore ${N(reste)} mots. ${N(Math.ceil(reste/90))} par jour pour finir en trois mois.`;
 $("#t").innerHTML=`<div class="gros">${N(T)} <small>mots sur ${N(v.o)}</small></div><p class="dit">${dit}</p><div class="jauge"><i style="width:${Math.min(100,T/v.o*100)}%"></i></div>`;const M=Math.max(...J.map(x=>x.n),1);
 $("#g").innerHTML=v.s.length?`<div class="j" role="img" aria-label="Mots par jour, quatorze jours">${J.map(x=>`<div title="${e(Kit.date(x.q))} : ${N(x.n)} mots"><i style="height:${Math.max(0,x.n)/M*100}%"></i></div>`).join("")}</div><div class="axe"><span>${e(Kit.date(J[0].q))}</span><span>${jours} jour${jours>1?"s":""} d'écriture sur 14</span><span>aujourd'hui</span></div>`:"";
 $("#l").replaceChildren(...(v.c.length?v.c.map((x,i)=>{const r=el(`<div class="c ${x.s==="Fini"?"f":""}"><span class="n">${i+1}</span><button class="t">${e(x.t)}</button><span class="m">${x.m?N(x.m)+" mots":""}</span><select aria-label="État">${E.map(s=>`<option ${s===x.s?"selected":""}>${s}</option>`).join("")}</select>${x.n?`<p>${e(x.n)}</p>`:""}</div>`);r.querySelector("select").onchange=q=>{x.s=q.target.value;sauve()};r.querySelector("button").onclick=()=>Kit.fiche("Chapitre "+(i+1),[...CH,{nom:"z",label:"Supprimer ce chapitre",type:"checkbox"}],x,w=>{const z=w.z;delete w.z;if(z){const a=v.c;v.c=a.filter(y=>y!==x);sauve();return Kit.mot("Chapitre supprimé","Annuler",()=>{v.c=a;sauve()})}Object.assign(x,w);sauve()});return r}):[el('<p class="dit" style="padding:10px 0">Aucun chapitre pour l\\'instant.</p>')]))}
$("#plus").onclick=()=>Kit.fiche("Mots écrits",[{nom:"n",label:"Nombre de mots",type:"number",requis:1,demi:1},{nom:"d",label:"Date",type:"date",demi:1}],{},x=>{const y={n:Math.round(x.n||0),d:x.d};d.v.s.push(y);sauve();Kit.mot(N(y.n)+" mots notés","Annuler",()=>{d.v.s=d.v.s.filter(z=>z!==y);sauve()})});
$("#ac").onclick=()=>Kit.fiche("Nouveau chapitre",CH,{s:"À écrire"},x=>{d.v.c.push(x);sauve()});$("#r").onclick=()=>Kit.fiche("Titre et objectif",[{nom:"t",label:"Titre du livre",requis:1},{nom:"o",label:"Objectif en mots",type:"number",requis:1}],d.v,x=>{d.v.t=x.t;d.v.o=Math.max(1,x.o||60000);sauve()});
$("#x").onclick=()=>Kit.csv("ecriture.csv",[["Chapitre","Titre","Mots","État","Notes"],...d.v.c.map((x,i)=>[i+1,x.t,x.m,x.s,x.n]),[],["Date","Mots"],...d.v.s.map(x=>[x.d,x.n])]);dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        v = json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("ecriture") or "{}")
    except (OSError, ValueError, AttributeError):
        v = {}
    return {"t": v.get("t") or "Mon roman", "o": v.get("o") or 60000, "s": v.get("s") or [], "c": v.get("c") or []}


def _garde(v):
    f = _fichier()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"ecriture": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")


def _page():
    import studio
    return studio.APPS / NOM


def writing_page(book: str = ""):
    """Ouvre la page ; avec un titre de manuscrit présent sur le PC : reprend ses vrais chapitres si la liste est vide."""
    import studio
    plus = ""
    if book.strip():
        import livre
        v, p = lire(), livre.trouver(book)
        if not p:
            plus = f"\nManuscrit « {book.strip()[:60]} » introuvable sur le PC."
        elif v["c"]:
            plus = "\nDes chapitres sont déjà notés : je n'ai rien remplacé."
        else:
            try:
                d = livre.load(p)
                v["c"] = [{"t": (x["titre"] or x["nom"]).strip()[:80].capitalize(), "m": len(x["texte"].split()), "s": "À relire", "n": ""} for x in d["parts"] if x["nom"] != "début"]
                v["t"] = re.sub(r"\s*[-–]\s*version.*$", "", d["nom"], flags=re.I)[:80]
                v["o"] = max(v["o"], round(sum(x["m"] for x in v["c"]), -3))
                _garde(v)
                plus = f"\n{len(v['c'])} chapitres repris du manuscrit, avec leur vrai nombre de mots."
            except Exception as e:
                plus = f"\nLecture du manuscrit impossible ({type(e).__name__})."
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = _page()
    p.write_text(studio.avec_kit(PAGE.replace("__E__", json.dumps(ETATS, ensure_ascii=False))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[ecriture] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}{plus}"


def writing_log(words: int, date: str = ""):
    """Note les mots écrits, dits par l'utilisateur."""
    import creator
    dit = re.sub(r"(?<=\d)[\s.\u202f\xa0](?=\d{3}\b)", "", getattr(creator.CONNU, "t", "") or "")
    try:
        n = int(words)
    except (TypeError, ValueError):
        n = 0
    if not 0 < n <= 30000:
        return "Combien de mots ?"
    if dit and str(n) not in re.findall(r"\d+", dit) and not re.search(r"\b(?:cent|mille)", dit):
        return "Refusé : l'utilisateur n'a pas donné ce nombre de mots."
    auj = datetime.date.today()
    try:
        j = datetime.date.fromisoformat(str(date)[:10])
    except ValueError:
        j = auj
    v = lire()
    v["s"].append({"n": n, "d": str(min(j, auj))})
    _garde(v)
    if not _page().is_file():
        writing_page()
    return f"{n} mots notés{'' if j >= auj else f' pour le {j.day}/{j.month:02d}'}. " + bilan()


def bilan():
    v = lire()
    t = sum(x.get("m") or 0 for x in v["c"]) + sum(x["n"] for x in v["s"])
    if not t and not v["c"]:
        return "Aucun mot noté. Dites par exemple « j'ai écrit 800 mots »."
    s = str(datetime.date.today() - datetime.timedelta(6))
    sem, fini = sum(x["n"] for x in v["s"] if x["d"] >= s), sum(x["s"] == "Fini" for x in v["c"])
    m = lambda x: f"{x:,}".replace(",", " ")
    return f"« {v['t']} » : {m(t)} mots sur {m(v['o'])}." + (f" Sept derniers jours : {m(sem)}." if sem else "") + (f" Chapitres finis : {fini} sur {len(v['c'])}." if v["c"] else "")


def direct(m):
    import brain
    brain._cartes("writing_page", writing_page())
    b = bilan()
    return "Votre suivi d'écriture est ouvert, monsieur. " + (b if not b.startswith("Aucun") else "Il est vide : ajoutez vos chapitres, ou dites « reprends les chapitres de mon manuscrit » suivi du titre. Après chaque séance, dites « j'ai écrit 800 mots ».")


def reprends(m):
    import brain
    r = writing_page(m.group("x").strip())
    brain._cartes("writing_page", r)
    return brain.fichier_cree(r) or r


S = {"type": "string"}
SPECS = [("writing_page", "Ouvre le suivi d'écriture du roman de l'utilisateur : mots, chapitres, état. book = titre d'un manuscrit présent sur le PC, seulement s'il demande de reprendre ses chapitres.", {"type": "object", "properties": {"book": S}, "required": []}),
         ("writing_log", "Note les mots que l'utilisateur dit avoir écrits : « j'ai écrit 800 mots ».", {"type": "object", "properties": {"words": {"type": "integer"}, "date": {"type": "string", "description": "AAAA-MM-JJ"}}, "required": ["words"]})]
FUNCS = {"writing_page": writing_page, "writing_log": writing_log}
DANGEROUS = set()
