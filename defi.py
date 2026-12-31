"""Défi sportif d'un mois : une dose par jour calculée sur ce que l'utilisateur tient vraiment, jours de repos, cases à cocher. Sans IA (31/12).
Avant : « 500 pompes sur le mois », sans jour, sans repos et sans suivi."""
import datetime, html, json, re

NOM = "Mon-defi.html"
MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
# nom, mots, unité, séries, maximum supposé, nombre rond à viser, conseil
EX = {
    "pompes": ("Pompes", r"pompes?", "", 4, 15, 1, "Corps droit, poitrine près du sol. Trop dur : mains sur une chaise solide."),
    "squats": ("Squats", r"squats?|jambes|cuisses", "", 4, 30, 1, "Talons au sol, genoux dans l'axe des pieds. Douleur vive au genou : on arrête."),
    "gainage": ("Gainage", r"gainage|planche|abdos?|ventre", "s", 3, 45, 5, "Dos plat, fesses serrées. Le dos se creuse : la série est finie."),
    "tractions": ("Tractions", r"tractions?|dos", "", 4, 6, 1, "Descente lente. Aucune traction encore : saut puis descente en cinq secondes."),
    "corde": ("Corde à sauter", r"corde", "min", 3, 4, 1, "Petits sauts, sur sol souple. Mollets durs le lendemain : prenez le repos."),
    "marche": ("Marche", r"marche|marcher|pas par jour", "min", 1, 30, 5, "Un pas qui essouffle un peu, sans empêcher de parler."),
    "etirements": ("Étirements", r"etirements?|souplesse|mobilite", "min", 1, 10, 1, "Jamais jusqu'à la douleur. Trente secondes par position."),
}
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__T__</title><style>
body{padding:26px 20px 60px}main{max-width:760px;width:100%;margin:0 auto}h1{font-size:clamp(24px,5vw,34px);font-weight:500;margin-bottom:20px}.jour{color:var(--doux);margin-bottom:4px}.dose{font:600 clamp(44px,12vw,78px)/1 var(--titre);letter-spacing:-.03em;font-variant-numeric:tabular-nums;margin-bottom:10px}
.aide{color:var(--doux);line-height:1.5;margin-bottom:18px;max-width:60ch}.act{display:flex;flex-wrap:wrap;gap:10px;margin-bottom:32px}.g{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:7px;margin:0 0 28px}.g span{color:var(--doux);font-size:13px;text-align:center}
.g button{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;min-height:62px;padding:4px 2px;border-radius:12px;font-weight:400}.g b{font-size:13px;font-weight:400;color:var(--doux)}.g i{font-style:normal;font-size:15px;font-variant-numeric:tabular-nums;white-space:nowrap}
.g .repos{background:none;border-style:dashed}.g .repos i{color:var(--doux);font-size:13px}.g .auj{border-color:var(--accent);box-shadow:0 0 0 1px var(--accent)}.g .fait{background:var(--accent);border-color:var(--accent)}.g .fait *{color:var(--sur)}.g .rate i{opacity:.5}@media(max-width:480px){.g{gap:4px}.g i{font-size:12px}.g .repos i{font-size:11px}.g button{min-height:54px;border-radius:9px}}
</style></head><body data-theme="nuit"><main><h1>__T__</h1><p class="jour" id="j"></p><div class="dose" id="d"></div><p class="aide" id="a"></p><div class="act"><button class="fort" id="ok"></button><button id="m"></button></div><div class="g" id="g"></div><div id="c"></div><p class="aide">Un jour manqué ne se rattrape pas : reprenez à la case du jour. Douleur vive, vertige ou gêne dans la poitrine : arrêt et avis médical.</p></main><script>
const C=__C__,tout=Kit.memo("defi",{}),$=Kit.$,cle=C.ex+"-"+C.debut;tout.v[cle]??={max:C.max,fait:{},test:{}};const d=tout.v[cle],J=864e5,t0=new Date(C.debut+"T12:00"),date=i=>new Date(t0.getTime()+i*J),auj=Math.round((new Date(Kit.auj()+"T12:00")-t0)/J);
// deux jours d'effort, un jour de repos ; un essai au premier jour, au milieu et à la fin
const T=[0,15,C.n-1],TEST=C.series>1,genre=i=>TEST&&T.includes(i)?"essai":i%3===2?"repos":"effort",u=C.u?" "+C.u:"",rond=x=>Math.max(C.pas,Math.round(x/C.pas)*C.pas);
function maxi(i){let m=d.max;for(const k of T)if(k<i&&d.test[k])m=d.test[k];return m}
function dose(i){const g=genre(i);if(g!=="effort")return 0;return rond(maxi(i)*(TEST?.5+.2*(i%15)/15:1+.5*i/C.n))}
const ecrit=i=>{const g=genre(i);return g==="essai"?"Essai":g==="repos"?"Repos":(TEST?C.series+" × ":"")+dose(i)+u};
function total(){let s=0;for(const k in d.fait){const i=+k,g=genre(i);s+=g==="essai"?+d.test[i]||0:dose(i)*C.series}return s}
function suite(){let n=0;for(let i=Math.min(auj,C.n-1);i>=0;i--){if(d.fait[i]||genre(i)==="repos"&&i<=auj)n++;else if(i!==auj)break}return Object.keys(d.fait).length?n:0}
function coche(i){if(i>auj){Kit.mot("Ce jour n'est pas encore arrivé");return}if(d.fait[i]){delete d.fait[i];delete d.test[i];tout.garder();montre();return}
 if(genre(i)==="essai")Kit.fiche("Votre maximum aujourd'hui",[{nom:"m",label:C.nom+(C.u?" ("+C.u+")":"")+", en une seule fois",type:"number",requis:1}],{},v=>{if(!(v.m>0))return;d.test[i]=v.m;d.fait[i]=1;tout.garder();montre()});else{d.fait[i]=1;tout.garder();montre()}}
function montre(){const i=Math.max(0,Math.min(auj,C.n-1)),g=genre(i),fini=auj>=C.n;$("#j").textContent=auj<0?"Début "+date(0).toLocaleDateString("fr-FR",{weekday:"long",day:"numeric",month:"long"}):fini?"Défi terminé":"Jour "+(i+1)+" sur "+C.n;
 $("#d").textContent=fini?total().toLocaleString("fr-FR")+u:ecrit(i);$("#a").textContent=g==="essai"&&!fini?"Échauffez-vous cinq minutes, puis une seule série, proprement, jusqu'à votre limite. Le chiffre règle les jours suivants.":g==="repos"&&!fini?"Le muscle se construit aujourd'hui. Marche ou étirements légers si vous en avez envie.":C.aide+(TEST?" Une à deux minutes entre les séries.":"");
 $("#ok").hidden=auj<0||fini;$("#ok").textContent=d.fait[i]?"Fait. Annuler":"C'est fait";$("#ok").onclick=()=>coche(i);$("#m").textContent="Maximum de départ : "+d.max+u;$("#m").onclick=()=>Kit.fiche("Combien en tenez-vous d'affilée ?",[{nom:"m",label:C.nom+(C.u?" ("+C.u+")":""),type:"number",requis:1}],{m:d.max},v=>{if(v.m>0){d.max=v.m;tout.garder();montre()}});
 const G=$("#g"),vide=(date(0).getDay()+6)%7;G.replaceChildren(...["lun.","mar.","mer.","jeu.","ven.","sam.","dim."].map(x=>Kit.el("<span>"+x+"</span>")),...Array.from({length:vide},()=>Kit.el("<em></em>")),...Array.from({length:C.n},(_,k)=>{const b=Kit.el(`<button class="${genre(k)} ${k===auj?"auj":""} ${d.fait[k]?"fait":k<auj&&genre(k)!=="repos"?"rate":""}"><b>${date(k).getDate()}</b><i>${d.test[k]?d.test[k]+u:ecrit(k)}</i></button>`);b.setAttribute("aria-pressed",!!d.fait[k]);b.onclick=()=>coche(k);return b}));
 const S=Object.values(d.test);Kit.chiffres("#c",[["jours faits",Object.keys(d.fait).length],["jours de suite",suite()],[C.u?"au total ("+C.u+")":"au total",total().toLocaleString("fr-FR")],...(S.length>1?[["de progrès sur l'essai",(S.at(-1)-S[0]>=0?"+":"")+(S.at(-1)-S[0])+u]]:[])])}
montre();
</script></body></html>"""


def choix(q):
    from toolbox import plain
    q = plain(q or "")
    return next((k for k, v in EX.items() if re.search(rf"\b(?:{v[1]})\b", q)), "")


def challenge_page(exercise="pompes", start="", maximum=0):
    import studio, threading
    k = exercise if exercise in EX else choix(exercise) or "pompes"
    nom, _, u, series, mx, pas, aide = EX[k]
    t = datetime.date.today()
    try:
        a = datetime.date.fromisoformat(start)
    except (ValueError, TypeError):
        a = t
    fin = (a.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)
    n = (fin - a).days if a.day == 1 else 30
    m = int(maximum) if 0 < float(maximum or 0) < 1000 else mx
    titre = f"Défi {('de ', 'd’')[MOIS[a.month - 1][0] in 'ao']}{MOIS[a.month - 1]} : {nom.lower()}" if a.day == 1 else f"Défi 30 jours : {nom.lower()}"
    c = {"ex": k, "nom": nom, "debut": a.isoformat(), "n": n, "max": m, "series": series, "u": u, "pas": pas, "aide": aide}
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE.replace("__T__", html.escape(titre)).replace("__C__", json.dumps(c, ensure_ascii=False))), encoding="utf-8")
    threading.Thread(target=lambda: studio.vignette(p, studio.APERCUS / f"{p.stem}.png"), daemon=True).start()
    quand = "aujourd'hui" if a == t else "demain" if (a - t).days == 1 else f"le {a.day} {MOIS[a.month - 1]}"
    essai = series > 1
    return (f"Page créée : {p}\n{titre}, {n} jours, début {quand} :\n- Deux jours d'effort, un jour de repos.\n"
            + (f"- Essais au 1er, au 16e et au dernier jour : votre maximum règle la suite.\n- Départ supposé : {m}{' ' + u if u else ''} d'affilée. Changez ce chiffre dans la page si ce n'est pas le vôtre.\n" if essai else f"- De {m} à environ {round(m * 1.5 / pas) * pas} {u} par jour, peu à peu.\n")
            + "- Cochez chaque jour : la série et le total se comptent seuls.\n" + aide)


def dit(m):
    import brain
    from toolbox import plain
    q = plain(m.string)
    a = datetime.date.today()
    mo = next((i for i, x in enumerate(MOIS, 1) if re.search(rf"\b{plain(x)}\b", q)), 0)
    if mo and not (mo == a.month and a.day < 20):
        a = datetime.date(a.year + (mo <= a.month), mo, 1)
    elif re.search(r"\bdemain\b", q):
        a += datetime.timedelta(days=1)
    elif re.search(r"\bmois prochain\b", q):
        a = (a.replace(day=28) + datetime.timedelta(days=4)).replace(day=1)
    x = re.search(r"\b(?:je (?:fais|tiens)|maximum(?: de)?|max(?: de)?) (\d{1,3})\b", q)
    k = choix(q)
    r = challenge_page(k or "pompes", a.isoformat(), int(x[1]) if x else 0)
    brain._cartes("challenge_page", r)
    return r.split("\n", 1)[1] + ("" if k else "\nAutre choix : squats, gainage, tractions, corde à sauter, marche ou étirements.")


SPECS = [("challenge_page", "Crée un défi sportif d'un mois avec une dose par jour, des repos et des cases à cocher : " + ", ".join(EX) + ".", {"type": "object", "properties": {"exercise": {"type": "string", "enum": list(EX)}, "start": {"type": "string", "description": "AAAA-MM-JJ, seulement s'il l'a dit"}, "maximum": {"type": "integer", "description": "Nombre qu'il tient d'affilée, seulement s'il l'a dit"}}, "required": ["exercise"]})]
FUNCS = {"challenge_page": challenge_page}
DANGEROUS = set()
