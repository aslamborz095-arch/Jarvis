"""Journal d'entraînement : une page unique dans Applis ; séances, temps, effort, semaines comparées. L'IA rendait un programme tout inventé à la place (29/12)."""
import datetime, hashlib, json, pathlib, re

NOM = "Mon-entrainement.html"
SPORTS = ["Lutte", "Musculation", "Course", "Boxe, MMA", "Mobilité", "Autre"]
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mon entraînement</title><style>
body{padding:24px 20px 60px}main{max-width:820px}.haut{display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between;margin-bottom:14px}h1{font-size:clamp(24px,4vw,30px)}.gros{font:600 clamp(28px,6vw,42px)/1.12 var(--titre);letter-spacing:-.02em}.dit{color:var(--doux);margin:6px 0 20px}.dit b{color:var(--second);font-weight:600}
.sem{display:grid;grid-template-columns:repeat(8,1fr);gap:8px;align-items:end;height:128px;margin-bottom:4px}.sem div{display:flex;flex-direction:column;justify-content:flex-end;height:100%;text-align:center;font-size:13px;color:var(--doux);font-variant-numeric:tabular-nums}.sem i{display:block;background:var(--accent);opacity:.45;border-radius:4px;margin-top:4px;min-height:3px}.sem div:last-child i{opacity:1}.sem div:last-child{color:var(--encre)}.axe{display:grid;grid-template-columns:repeat(8,1fr);gap:8px;font-size:12px;color:var(--doux);text-align:center;margin-bottom:26px}
#l h2{font-size:16px;font-weight:600;color:var(--doux);margin:22px 0 2px}.s{display:grid;grid-template-columns:92px minmax(0,1fr) auto;gap:2px 14px;padding:13px 0;border-top:1px solid var(--trait)}.s time{color:var(--doux);font-size:15px;line-height:24px}.s b{font-weight:600}.s p{color:var(--doux);font-size:15px;white-space:pre-line}.s .q{text-align:right;font-size:15px;font-variant-numeric:tabular-nums}.s .q small{display:block;color:var(--doux);font-size:14px}.s .a{grid-column:2/4;display:flex;gap:4px;margin-left:-10px}.s .a button{min-height:34px;padding:0 10px;font-size:14px}
.b{margin-top:20px}@media(max-width:480px){.s{grid-template-columns:minmax(0,1fr) auto}.s time{grid-column:1/3}.s .a{grid-column:1/3}.sem,.axe{gap:4px}.axe span:nth-child(even){visibility:hidden}}
</style></head><body data-theme="nuit"><main><div class="haut"><h1>Mon entraînement</h1><button class="fort" id="plus">Ajouter</button></div><div id="t"></div><div id="g"></div><div id="l"></div><button class="nu b" id="x">Exporter pour Excel</button></main><script>
const S=__S__,d=Kit.memo("entrainement",[]),$=Kit.$,el=Kit.el,e=Kit.esc,J=864e5,jour=s=>new Date(s+"T12:00"),lundi=s=>{const x=jour(s);x.setDate(x.getDate()-(x.getDay()+6)%7);return Kit.auj(x)},plus=(s,n)=>{const x=jour(s);x.setDate(x.getDate()+n);return Kit.auj(x)};
const temps=m=>m<60?m+" min":Math.floor(m/60)+" h"+(m%60?" "+String(m%60).padStart(2,"0"):"");
const CH=[{nom:"s",label:"Séance",options:S,demi:1},{nom:"d",label:"Date",type:"date",demi:1},{nom:"m",label:"Durée en minutes",type:"number",requis:1,demi:1},{nom:"e",label:"Effort de 1 à 10",type:"number",demi:1},{nom:"c",label:"Ce que j'ai fait, sensations",type:"long"}];
const sauve=()=>{d.garder();dessine()},ordre=x=>({...x,m:Math.max(1,Math.min(600,Math.round(x.m||0))),e:x.e?Math.max(1,Math.min(10,Math.round(x.e))):null});let tout=0;
function dessine(){const L=lundi(Kit.auj()),W=[...Array(8)].map((_,i)=>{const a=plus(L,(i-7)*7),b=plus(a,7),l=d.v.filter(x=>x.d>=a&&x.d<b);return{a,l,m:l.reduce((t,x)=>t+x.m,0)}}),w=W[7],av=W.slice(3,7).filter(x=>x.m),moy=av.length>1?av.reduce((t,x)=>t+x.m,0)/av.length:0,der=[...d.v].sort((a,b)=>a.d<b.d?1:-1)[0],n=w.l.length;
 const vide=der?Math.round((jour(Kit.auj())-jour(der.d))/J):0,titre=!d.v.length?"Première séance à noter":n?n+" séance"+(n>1?"s":"")+", "+temps(w.m)+" cette semaine":vide>6?"Dernière séance il y a "+vide+" jours":"Pas encore de séance cette semaine";
 const dit=!d.v.length?"Une ligne par séance suffit : durée, effort, sensations.":moy&&w.m>moy*1.5&&w.m>120?`<b>Nettement plus que d'habitude</b> (${temps(Math.round(moy))} par semaine). Allégez la prochaine séance.`:moy?`Moyenne des semaines précédentes : ${temps(Math.round(moy))}.`:"Les semaines se compareront dès la troisième.";
 $("#t").innerHTML=`<div class="gros">${e(titre)}</div><p class="dit">${dit}</p>`;const M=Math.max(...W.map(x=>x.m),1);
 $("#g").innerHTML=d.v.length?`<div class="sem" role="img" aria-label="Temps par semaine">${W.map(x=>`<div>${x.m?temps(x.m):""}<i style="height:${x.m/M*82}%"></i></div>`).join("")}</div><div class="axe">${W.map(x=>`<span>${Kit.date(x.a,{day:"numeric",month:"numeric"})}</span>`).join("")}</div>`:"";$("#x").hidden=!d.v.length;
 const T=[...d.v].sort((a,b)=>a.d<b.d?1:-1),V=tout?T:T.slice(0,20);let mois="";const R=[];for(const x of V){const m=Kit.date(x.d,{month:"long",year:"numeric"});if(m!==mois){mois=m;R.push(el(`<h2>${e(m[0].toUpperCase()+m.slice(1))}</h2>`))}
  const r=el(`<div class="s"><time>${e(Kit.date(x.d,{weekday:"short",day:"numeric"}))}</time><div><b>${e(x.s)}</b>${x.c?`<p>${e(x.c)}</p>`:""}</div><div class="q">${temps(x.m)}${x.e?`<small>effort ${x.e}/10</small>`:""}</div><div class="a"><button class="nu">Modifier</button><button class="nu">Supprimer</button></div></div>`),[a,b]=r.querySelectorAll("button");
  a.onclick=()=>Kit.fiche("Modifier la séance",CH,x,v=>{Object.assign(x,ordre(v));sauve()});b.onclick=()=>{const t=d.v;d.v=t.filter(y=>y!==x);sauve();Kit.mot("Séance supprimée","Annuler",()=>{d.v=t;sauve()})};R.push(r)}
 if(T.length>V.length){const b=el(`<button class="nu b">Voir les ${T.length-V.length} plus anciennes</button>`);b.onclick=()=>{tout=1;dessine()};R.push(b)}$("#l").replaceChildren(...R)}
$("#plus").onclick=()=>{const p=d.v.at(-1);Kit.fiche("Nouvelle séance",CH,{s:p?.s||S[0],m:p?.m||60},v=>{d.v.push(ordre(v));sauve()})};
$("#x").onclick=()=>Kit.csv("entrainement.csv",[["Date","Séance","Minutes","Effort","Notes"],...d.v.map(x=>[x.d,x.s,x.m,x.e,x.c])]);dessine();
</script></body></html>"""


def _fichier():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        return json.loads(json.loads(_fichier().read_text(encoding="utf-8")).get("entrainement") or "[]")
    except (OSError, ValueError, AttributeError):
        return []


def training_page():
    import studio
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__S__", json.dumps(SPORTS, ensure_ascii=False))), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[journal] vignette : {type(e).__name__} {e}", flush=True)
    return f"Suivi créé : {p}"


def _temps(m):
    return f"{m} min" if m < 60 else f"{m // 60} h" + (f" {m % 60:02d}" if m % 60 else "")


def training_log(sport: str, minutes: int, date: str = "", effort: int = 0, note: str = ""):
    """Note une séance faite, dite par l'utilisateur."""
    import creator
    from toolbox import plain
    dit = plain(getattr(creator.CONNU, "t", "") or "")
    if dit and not re.search(r"\d|\bheures?\b|\bminutes?\b|\brounds?\b", dit):
        return "Refusé : l'utilisateur n'a pas dit la durée. Demande-la."
    try:
        m = int(float(str(minutes).replace(",", ".")))
    except ValueError:
        m = 0
    if not 1 <= m <= 600:
        return "Combien de temps a duré la séance ?"
    auj = datetime.date.today()
    try:
        j = datetime.date.fromisoformat(str(date)[:10])
    except ValueError:
        j = auj
    if j > auj:
        return "Cette date est dans le futur : une séance se note une fois faite."
    q = plain(sport)
    s = next((x for x in SPORTS if plain(x)[:5] == q[:5] or re.search({"Lutte": r"lutt|grappl", "Musculation": r"muscu|renfo|pompes|halter", "Course": r"cour|footing|running", "Boxe, MMA": r"box|mma|sparring", "Mobilité": r"mobil|etire|yoga"}.get(x, r"$^"), q)), "Autre")
    note = re.sub(r"\s+", " ", str(note or "")).strip()[:400]
    if s == "Autre" and sport.strip() and plain(sport) not in plain(note):
        note = sport.strip()[:60] + (". " + note if note else "")
    v = lire()
    x = {"s": s, "d": str(j), "m": m, "e": int(effort) if str(effort).isdigit() and 1 <= int(effort) <= 10 else None, "c": note}
    if any(y["d"] == x["d"] and y["s"] == s and y["m"] == m for y in v):
        return "Cette séance est déjà notée."
    v.append(x)
    f = _fichier()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({"entrainement": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
    if not _page().is_file():
        training_page()
    return f"Séance notée : {s.lower()}, {_temps(m)}{'' if j == auj else f', le {j.day}/{j.month:02d}'}. " + bilan()


def _page():
    import studio
    return studio.APPS / NOM


def bilan():
    v = lire()
    if not v:
        return "Aucune séance notée. Dites par exemple « j'ai fait une heure de lutte »."
    auj = datetime.date.today()
    l = auj - datetime.timedelta(auj.weekday())
    w = [x for x in v if x["d"] >= str(l)]
    if w:
        return f"Cette semaine : {len(w)} séance{'s' if len(w) > 1 else ''}, {_temps(sum(x['m'] for x in w))}."
    d = max(v, key=lambda x: x["d"])
    n = (auj - datetime.date.fromisoformat(d["d"])).days
    return f"Pas de séance cette semaine. Dernière : {d['s'].lower()}, il y a {n} jour{'s' if n > 1 else ''}."


def direct(m):
    import brain
    brain._cartes("training_page", training_page())
    return "Votre journal d'entraînement est ouvert, monsieur. " + bilan()


def carnets():
    """Zone « Mes carnets » de la page Aujourd'hui : les pages déjà ouvertes une fois, avec leur état."""
    import annee, budget, candidatures, clients, courses, depart, entretien, heures, occasion, publications, releve, repas, roman, studio
    e = entretien.bilan().split("\n")[0]
    L = [("Relève", releve.NOM, releve.bilan()), ("Publications", publications.NOM, publications.bilan()), ("Départ en Suisse", depart.NOM, depart.bilan()), ("Objectifs", annee.NOM, annee.bilan().split(" Dites")[0]), ("Heures de travail", heures.NOM, heures.bilan().split(". Dites")[0] + ("." if ". Dites" in heures.bilan() else "")), ("Entraînement", NOM, bilan()), ("Candidatures", candidatures.NOM, candidatures.bilan().split("\n")[0 if "Aucune relance" in candidatures.bilan() else -1]),
         ("Clients", clients.NOM, clients.bilan().split(" Dites")[0]), ("Écriture", roman.NOM, roman.bilan().split(" Dites")[0]), ("Entretien des véhicules", entretien.NOM, "Compteurs et vidanges à noter." if e.startswith("Rien") else e), ("Visites d'occasion", occasion.NOM, occasion.bilan()), ("Menus", repas.NOM, repas.bilan()), ("Courses", courses.NOM, "Rien à acheter." if "vide" in courses.bilan() else courses.bilan()), ("Budget", "Mon-budget.html", "Dépenses fixes et reste à vivre.")]
    return [{"nom": n, "page": p, "texte": "Rien de noté pour l'instant." if t.startswith("Aucun") else t} for n, p, t in L if (studio.APPS / p).is_file()]


def point(m=None):
    """« Fais le point sur mes carnets »."""
    L = [c for c in carnets() if not re.match(r"Rien|Compteurs|Dépenses fixes", c["texte"])]
    return "\n".join(["Vos carnets :"] + [f"- {c['nom']} : {c['texte']}" for c in L]) if L else "Vos carnets sont encore vides, monsieur. Heures, entraînement, candidatures, clients, écriture, entretien, courses : dites-moi ce que vous avez fait, je le note. Tout est sur la page « Aujourd'hui »."


S = {"type": "string"}
SPECS = [("training_page", "Ouvre le journal d'entraînement de l'utilisateur : séances faites, temps par semaine.", {"type": "object", "properties": {}, "required": []}),
         ("training_log", "Note une séance de sport que l'utilisateur dit avoir faite : « j'ai fait une heure de lutte », « 45 min de course hier, effort 7 ».",
          {"type": "object", "properties": {"sport": S, "minutes": {"type": "integer"}, "date": {"type": "string", "description": "AAAA-MM-JJ"}, "effort": {"type": "integer", "description": "1 à 10, seulement s'il le dit"}, "note": S}, "required": ["sport", "minutes"]})]
FUNCS = {"training_page": training_page, "training_log": training_log}
DANGEROUS = set()
