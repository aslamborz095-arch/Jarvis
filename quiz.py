"""Quiz interactifs : question, réponse, explication, score, reprise des erreurs. Une page dans Applis, jouable sur le PC et le téléphone.

create_quiz : l'IA fournit questions, choix, bonne réponse et explication ; tout est contrôlé ici, puis l'ordre des choix est mélangé.
"""
import html, json, re, time


def controle(questions):
    if isinstance(questions, str):
        try:
            questions = json.loads(questions)
        except ValueError:
            return "Questions illisibles : liste d'objets question, choix, bonne (numéro à partir de 1), pourquoi."
    out, vues = [], set()
    for i, q in enumerate(questions or [], 1):
        if not isinstance(q, dict):
            return f"Question {i} illisible."
        t, ch = str(q.get("question") or "").strip(), [re.sub(r"^\s*(?:[A-Fa-f]|\d)\s*[).:]\s*", "", str(x)).strip() for x in q.get("choix") or []]
        try:
            b = int(q.get("bonne")) - 1
        except (TypeError, ValueError):
            return f"Question {i} : « bonne » doit être le numéro du bon choix, à partir de 1."
        if not t or not 2 <= len(ch) <= 6 or not all(ch) or not 0 <= b < len(ch):
            return f"Question {i} incomplète : une question, 2 à 6 choix, et le numéro du bon."
        if len({c.lower() for c in ch}) < len(ch):
            return f"Question {i} : deux choix identiques."
        if any(re.search(r"(?i)\b(?:toutes les r[ée]ponses|aucune des r[ée]ponses|r[ée]ponses? [a-f] et)\b", c) for c in ch):
            return f"Question {i} : pas de « toutes les réponses » ni « A et B », l'ordre des choix est mélangé."
        nums = [re.findall(r"\d+(?:[.,]\d+)?", c) for c in ch]
        dits = re.findall(r"\d+(?:[.,]\d+)?", str(q.get("pourquoi") or ""))
        if all(nums) and dits and not set(nums[b]) & set(dits):      # « 112 » marqué juste, « le 114 » dans l'explication (27/12)
            return f"Question {i} : l'explication contredit la réponse marquée juste (« {ch[b]} »). Corrige les choix ou le numéro."
        if t.lower() in vues:
            continue
        vues.add(t.lower())
        out.append({"q": t[:300], "c": [c[:160] for c in ch], "b": b, "p": str(q.get("pourquoi") or "").strip()[:400]})
    return out[:40] if len(out) >= 2 else "Il faut au moins deux questions différentes."


def relit(qs):
    """Une autre lecture, sans voir la réponse marquée : toute question où les deux ne sont pas d'accord est retirée."""
    import evolve
    liste = "\n".join(f"{i}. {q['q']}\n" + "\n".join(f"   {j}) {c}" for j, c in enumerate(q["c"], 1)) for i, q in enumerate(qs, 1))
    try:
        r = evolve._llm("Réponds à ce QCM. Pour chaque question, le numéro du seul choix exact, ou 0 si aucun choix ou plusieurs choix sont exacts. "
                        "Réponds UNIQUEMENT par une ligne par question, sous la forme « question:choix ».\n\n" + liste, 60 + 12 * len(qs)) or ""
    except Exception:
        return qs
    vu = {int(a): int(b) for a, b in re.findall(r"(?m)^\D{0,3}(\d+)\s*[:=]\s*(\d+)", r)}
    if len(vu) < len(qs) * 0.8:      # relecture inexploitable
        return qs
    return [q for i, q in enumerate(qs, 1) if vu.get(i, q["b"] + 1) == q["b"] + 1]


def page(titre, qs):
    d = json.dumps(qs, ensure_ascii=False).replace("<", "\\u003c")
    return """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>""" + html.escape(titre) + """</title><style>
*{box-sizing:border-box;margin:0}html{color-scheme:dark;scrollbar-width:thin;scrollbar-color:#3a5563 #0a1218}body{background:#0a1218;color:#e8f3f8;font:17px/1.5 "Segoe UI",system-ui,sans-serif;min-height:100vh;display:flex;justify-content:center;padding:26px 20px 34px}
main{width:100%;max-width:660px}.haut{display:flex;justify-content:space-between;gap:16px;color:#93aab5;font-size:15px;font-variant-numeric:tabular-nums}.barre{height:4px;border-radius:2px;background:#1c2c36;margin:10px 0 28px;overflow:hidden}.barre i{display:block;height:100%;background:#5cc8f2;width:0;transition:width .3s}
h1{font-size:25px;line-height:1.3;font-weight:600;margin-bottom:22px;text-wrap:balance}.choix{display:grid;gap:10px}button{font:inherit;color:inherit;cursor:pointer}.choix button{display:flex;gap:14px;align-items:center;text-align:left;width:100%;min-height:56px;padding:12px 16px;border:1px solid #29404d;border-radius:14px;background:#101d26;transition:border-color .15s,background .15s}
.choix button:hover:enabled{border-color:#5cc8f2}.choix button:disabled{cursor:default;color:#93aab5}.choix kbd{font:600 14px/1 inherit;font-family:inherit;color:#93aab5;min-width:12px}.choix .ok{border-color:#34c77b!important;background:#10291f!important;color:#e8f3f8!important}.choix .non{border-color:#ef6b6b!important;background:#2c1719!important;color:#e8f3f8!important}.choix span:last-child{margin-left:auto;font-size:14px;font-weight:600;white-space:nowrap}.choix span:last-child:empty{display:none}
.suite{min-height:120px;margin-top:20px}.suite p{margin-bottom:16px;color:#c9dbe3}.fort{padding:12px 24px;border:0;border-radius:12px;background:#5cc8f2;color:#04141c;font-weight:600;min-height:48px}.doux{padding:12px 20px;border:1px solid #29404d;border-radius:12px;background:none;min-height:48px}button:focus-visible{outline:2px solid #5cc8f2;outline-offset:2px}
.fin{font-size:64px;font-weight:300;line-height:1.1;margin-bottom:6px;font-variant-numeric:tabular-nums}.rang{display:flex;flex-wrap:wrap;gap:10px;margin:24px 0 30px}.err{border-top:1px solid #1c2c36;padding:14px 0}.err b{font-weight:600}.err p{color:#93aab5;margin-top:3px}
@media(max-width:520px){body{padding:18px 14px 28px;font-size:16px}h1{font-size:21px}}@media(prefers-reduced-motion:reduce){*{transition:none!important}}
</style></head><body><main id="m" aria-live="polite"></main><script>
const Q=""" + d + """,m=document.getElementById("m"),el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const mele=l=>{l=[...l];for(let i=l.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[l[i],l[j]]=[l[j],l[i]]}return l};
let file=[],n=0,juste=0,rates=[],touches=[];
function debut(l){file=mele(l);n=0;juste=0;rates=[];pose()}
function pose(){
  const q=file[n],h=el("div","haut"),b=el("div","barre"),i=el("i"),c=el("div","choix"),s=el("div","suite");
  h.append(el("span","","Question "+(n+1)+" sur "+file.length),el("span","",juste+(juste>1?" bonnes réponses":" bonne réponse")));b.append(i);i.style.width=n/file.length*100+"%";
  const ordre=mele(q.c.map((_,k)=>k));touches=[];
  ordre.forEach((k,r)=>{const o=el("button");o.append(el("kbd","",r+1),el("span","",q.c[k]),el("span"));o.onclick=()=>repond(k,o);c.append(o);touches.push(o);o.k=k});
  function repond(k,o){const ok=k===q.b;ok?juste++:rates.push([q,k]);touches.forEach(x=>{x.disabled=true;if(x.k===q.b){x.classList.add("ok");x.lastChild.textContent="Bonne réponse"}});if(!ok){o.classList.add("non");o.lastChild.textContent="Votre choix"}
    if(q.p)s.append(el("p","",q.p));const v=el("button","fort",n+1<file.length?"Question suivante":"Voir le résultat");v.onclick=()=>{n++;n<file.length?pose():fin()};s.append(v);i.style.width=(n+1)/file.length*100+"%";h.lastChild.textContent=juste+(juste>1?" bonnes réponses":" bonne réponse");touches=[v];v.focus({preventScroll:true});v.scrollIntoView({block:"nearest",behavior:"smooth"})}
  m.replaceChildren(h,b,el("h1","",q.q),c,s);scrollTo(0,0)}
function fin(){
  const p=juste/file.length,r=el("div","rang"),a=el("button","fort",rates.length?"Reprendre mes erreurs":"Recommencer");touches=[];
  a.onclick=()=>debut(rates.length?rates.map(x=>x[0]):Q);r.append(a);if(rates.length){const t=el("button","doux","Tout recommencer");t.onclick=()=>debut(Q);r.append(t)}
  m.replaceChildren(el("div","fin",juste+" / "+file.length),el("h1","",p===1?"Sans faute.":p>=.8?"Solide. Reste quelques détails.":p>=.5?"La base est là. Revoyez les points ci-dessous.":"À retravailler. Commencez par les points ci-dessous."),r);
  rates.forEach(([q,k])=>{const d=el("div","err");d.append(el("b","",q.q),el("p","","Bonne réponse : "+q.c[q.b]),el("p","","Votre choix : "+q.c[k]));m.append(d)});scrollTo(0,0)}
addEventListener("keydown",e=>{const o=touches[+e.key-1];if(o&&!o.disabled&&touches.length>1)o.click()});
debut(Q);
</script></body></html>"""


def create_quiz(title: str, questions: list):
    import creator, studio
    qs = controle(questions)
    if isinstance(qs, str):
        return qs
    tout = len(qs)
    qs = relit(qs)
    if len(qs) < max(2, tout / 2):
        return "Trop de réponses douteuses à la relecture : refais ces questions avec des faits certains."
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / f"{creator._slug(title)[:50]}-{time.strftime('%Y%m%d-%H%M%S')}.html"
    p.write_text(page(title.strip()[:70] or "Quiz", qs), encoding="utf-8")
    try:
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[quiz] vignette : {type(e).__name__} {e}", flush=True)
    return f"Quiz créé : {p} ({len(qs)} questions" + (f", {tout - len(qs)} douteuse(s) retirée(s)" if len(qs) < tout else "") + f"). Il est affiché : dis seulement à l'utilisateur de commencer, sans donner les réponses."


S = {"type": "string"}
SPECS = [("create_quiz", "Crée un quiz interactif (QCM noté, explications, reprise des erreurs) affiché tout de suite. Pour « fais-moi un quiz », « interroge-moi », « entraîne-moi au QCM ». Jamais create_document pour cela. "
          "10 questions si le nombre n'est pas dit, 4 choix plausibles de longueur voisine, une seule bonne réponse certaine, une explication d'une phrase. Aucun fait dont tu n'es pas sûr.",
          {"type": "object", "properties": {"title": S, "questions": {"type": "array", "items": {"type": "object", "properties": {"question": S, "choix": {"type": "array", "items": S}, "bonne": {"type": "integer", "description": "numéro du bon choix, à partir de 1"}, "pourquoi": S},
                                                                                                 "required": ["question", "choix", "bonne", "pourquoi"]}}}, "required": ["title", "questions"]})]
FUNCS = {"create_quiz": create_quiz}
DANGEROUS = set()
