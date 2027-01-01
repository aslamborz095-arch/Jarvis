"""Personnages d'un roman : fiches, liens dessinés, questions qui manquent ; noms relevés dans le vrai manuscrit sans IA (01/01/2027).
Avant : un document Word vide. Rien n'est inventé : la page ne contient que ce qui est dans le texte ou ce que l'auteur écrit."""
import collections, hashlib, json, pathlib, re

NOM = "Mes-personnages.html"
PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mes personnages</title><style>
body{padding:24px 20px 60px}main{max-width:1040px;width:100%;margin:0 auto;display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:10px 40px;align-items:start}.haut{grid-column:1/-1;display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between}h1{font-size:clamp(22px,4vw,30px)}.b{display:flex;flex-wrap:wrap;gap:8px}
#g svg{display:block;width:100%;height:auto}#g line{stroke-width:2}#g .n{cursor:pointer}#g .n circle{fill:var(--carte);stroke:var(--trait);stroke-width:2;transition:stroke .2s}#g .n:is(:hover,:focus-visible) circle,#g .n.ch circle{stroke:var(--accent)}#g .n:focus{outline:none}#g text{font:500 15px var(--texte);fill:var(--encre);text-anchor:middle}#g .q{font-size:12.5px;fill:var(--doux);paint-order:stroke;stroke:var(--fond);stroke-width:5px}
#f h2{font-size:26px;margin-bottom:2px}#f .r{color:var(--doux);margin-bottom:14px}dl{display:grid;gap:12px;margin:0 0 18px}dt{color:var(--doux);font-size:14px}dd{margin:2px 0 0;line-height:1.45;white-space:pre-wrap}.qu{padding:14px 16px;border-radius:12px;background:color-mix(in srgb,var(--accent) 12%,transparent);margin:0 0 18px;line-height:1.45}.qu button{margin-top:10px}.v{color:var(--doux);line-height:1.5}
@media(max-width:760px){main{grid-template-columns:minmax(0,1fr)}}</style></head><body data-theme="nuit"><main><div class="haut"><h1 id="t"></h1><div class="b"><button class="fort" id="plus">Nouveau personnage</button><button id="lien">Lier deux personnages</button><button class="nu" id="cop">Tout copier</button></div></div><div id="g"></div><div id="f"></div></main><script>
const d=Kit.memo("personnages",{t:"Mes personnages",p:[],l:[]}),$=Kit.$,el=Kit.el,e=Kit.esc,COUL={"Amour":"#e66a8f","Famille":"#7cc4ff","Allié":"#4fc79a","Rival":"#f0a04b","Menace":"#ff6b5e","Secret":"#b79bff","Souvent ensemble":"#5d7886"};let ch=0;
const CH=[["role","Rôle dans l'histoire","Sans ce personnage, qu'est-ce qui ne peut plus arriver ?"],["veut","Ce qu'il veut","Que veut %, au point de mal agir pour l'obtenir ?"],["craint","Ce qu'il craint","Quelle est la seule chose que % ne supporterait pas de perdre ?"],["blessure","Sa blessure","Qu'est-il arrivé à % avant la première page ?"],["secret","Son secret","Que cache % au lecteur, ou à celui qu'il aime ?"],["change","Ce qui change en lui","À la dernière page, que fait % qu'il n'aurait jamais fait au début ?"],["corps","Ce qu'on remarque","Quel détail remarque-t-on chez %, avant son visage ?"],["voix","Sa façon de parler","Quelle phrase ne peut être dite que par % ?"]];
const champs=[{nom:"nom",label:"Nom",requis:1,demi:1},{nom:"age",label:"Âge",demi:1},...CH.map(c=>({nom:c[0],label:c[1],type:"long"}))],sauve=()=>{d.garder();montre()};
const edite=i=>Kit.fiche(i<0?"Nouveau personnage":"Modifier la fiche",champs,i<0?{}:d.v.p[i],v=>{if(i<0){d.v.p.push(v);ch=d.v.p.length-1}else{const a=d.v.p[i].nom;d.v.p[i]={...d.v.p[i],...v};d.v.l.forEach(l=>{if(l.a===a)l.a=v.nom;if(l.b===a)l.b=v.nom})}sauve()});
function graphe(){const P=d.v.p,n=P.length;if(!n){$("#g").innerHTML="";return}const pt=innerWidth<560,W=pt?370:620,H=n<3?(pt?190:260):(pt?390:500),cx=W/2,cy=H/2,rx=W/2-(pt?52:80),ry=H/2-58,pos=P.map((_,i)=>n===1?[cx,cy]:[cx+rx*Math.cos(i/n*6.2832-1.5708),cy+ry*Math.sin(i/n*6.2832-1.5708)]),ix=q=>P.findIndex(p=>p.nom===q);
 const li=d.v.l.map((l,k)=>{const a=pos[ix(l.a)],b=pos[ix(l.b)];if(!a||!b)return"";const on=l.a===P[ch]?.nom||l.b===P[ch]?.nom,t=.5+(k%3-1)*.09,x=a[0]+(b[0]-a[0])*t,y=a[1]+(b[1]-a[1])*t;return`<line x1="${a[0]}" y1="${a[1]}" x2="${b[0]}" y2="${b[1]}" stroke="${COUL[l.g]||"#5d7886"}" opacity="${on?1:.3}"/>${on?`<text class="q" x="${x}" y="${y-5}">${e((l.q||l.g).slice(0,26))}</text>`:""}`}).join("");
 $("#g").innerHTML=`<svg viewBox="0 0 ${W} ${H}" role="group" aria-label="Liens entre les personnages">${li}${P.map((p,i)=>{const r=Math.max(30,Math.min(46,24+p.nom.length*2.4));return`<g class="n ${i===ch?"ch":""}" tabindex="0" role="button" aria-label="${e(p.nom)}" data-i="${i}"><circle cx="${pos[i][0]}" cy="${pos[i][1]}" r="${r}"/><text x="${pos[i][0]}" y="${pos[i][1]+5}">${e(p.nom.length>11?p.nom.slice(0,10)+"…":p.nom)}</text></g>`}).join("")}</svg>`;
 document.querySelectorAll("#g .n").forEach(q=>{const go=()=>{ch=+q.dataset.i;montre()};q.onclick=go;q.onkeydown=x=>{if(x.key==="Enter"||x.key===" "){x.preventDefault();go()}}})}
function montre(){const P=d.v.p;$("#t").textContent=d.v.t;ch=Math.min(ch,Math.max(0,P.length-1));$("#lien").hidden=P.length<2;$("#cop").hidden=!P.length;graphe();const F=$("#f");if(!P.length){F.replaceChildren(el('<p class="v">Commencez par celui ou celle qui a le plus à perdre. Un nom suffit : les questions viennent ensuite, une par une.</p>'));return}
 const p=P[ch],q=CH.find(c=>!(p[c[0]]||"").trim()),L=d.v.l.filter(l=>l.a===p.nom||l.b===p.nom);F.replaceChildren(el(`<h2>${e(p.nom)}</h2>`),el(`<p class="r">${e([p.age?(/^\\d+$/.test(p.age)?p.age+" ans":p.age):"",p.note||""].filter(Boolean).join(", "))}</p>`));
 if(q){const b=el(`<div class="qu"><div>${e(q[2].replace("%",p.nom))}</div><button>Répondre</button></div>`);b.querySelector("button").onclick=()=>Kit.fiche(q[1],[{nom:"x",label:q[2].replace("%",p.nom),type:"long",requis:1}],{},v=>{p[q[0]]=v.x;sauve()});F.append(b)}
 const D=CH.filter(c=>(p[c[0]]||"").trim());if(D.length)F.append(el("<dl>"+D.map(c=>`<div><dt>${e(c[1])}</dt><dd>${e(p[c[0]])}</dd></div>`).join("")+"</dl>"));
 if(L.length){const u=el("<dl><div><dt>Ses liens</dt></div></dl>");L.forEach(l=>{const r=el(`<dd>${e(l.a===p.nom?l.b:l.a)} : ${e(l.q||l.g.toLowerCase())} <button class="nu" aria-label="Retirer ce lien">Retirer</button></dd>`);r.querySelector("button").onclick=()=>{d.v.l=d.v.l.filter(x=>x!==l);sauve()};u.firstChild.append(r)});F.append(u)}
 const b=el('<div class="b"><button>Modifier</button><button class="nu">Supprimer</button></div>');b.children[0].onclick=()=>edite(ch);b.children[1].onclick=()=>{const gl=d.v.l,gp=d.v.p;d.v.p=gp.filter(x=>x!==p);d.v.l=gl.filter(l=>l.a!==p.nom&&l.b!==p.nom);sauve();Kit.mot(p.nom+" supprimé","Annuler",()=>{d.v.p=gp;d.v.l=gl;sauve()})};F.append(b)}
$("#plus").onclick=()=>edite(-1);$("#lien").onclick=()=>{const N=d.v.p.map(p=>p.nom);Kit.fiche("Lier deux personnages",[{nom:"a",label:"Qui",options:N,demi:1},{nom:"b",label:"Avec qui",options:N,demi:1},{nom:"g",label:"Genre de lien",options:Object.keys(COUL).slice(0,6)},{nom:"q",label:"En quelques mots",placeholder:"il lui ment depuis dix ans"}],{a:N[ch],b:N[(ch+1)%N.length]},v=>{if(v.a===v.b){Kit.mot("Choisissez deux personnages différents");return}d.v.l=d.v.l.filter(l=>!(l.g==="Souvent ensemble"&&[l.a,l.b].includes(v.a)&&[l.a,l.b].includes(v.b)));d.v.l.push(v);sauve()})};
$("#cop").onclick=async()=>{const t=d.v.p.map(p=>[p.nom+(p.age?", "+p.age:""),...CH.filter(c=>p[c[0]]).map(c=>c[1]+" : "+p[c[0]]),...d.v.l.filter(l=>l.a===p.nom).map(l=>"Lien avec "+l.b+" : "+(l.q||l.g))].join("\\n")).join("\\n\\n");try{await navigator.clipboard.writeText(t);Kit.mot("Fiches copiées")}catch{Kit.mot("Copie refusée par le navigateur")}};montre();
</script></body></html>"""

PAS = set("""monsieur madame mademoiselle dieu paris france lundi mardi mercredi jeudi vendredi samedi dimanche janvier février mars avril mai juin juillet août septembre octobre novembre décembre
chapitre prologue épilogue non oui mais et ou alors puis elle il ils elles je tu nous vous on ce cette ces mon ma mes son sa ses ton ta tes le la les un une des merde putain merci pardon bonjour bonsoir docteur police noël instagram google whatsapp""".split())


def _f():
    return pathlib.Path(__file__).resolve().parent / "data" / "applis" / (hashlib.sha1(f"Applis/{NOM}".encode()).hexdigest()[:20] + ".json")


def lire():
    try:
        v = json.loads(json.loads(_f().read_text(encoding="utf-8")).get("personnages") or "{}")
    except (OSError, ValueError, AttributeError):
        v = {}
    return {"t": v.get("t") or "Mes personnages", "p": v.get("p") or [], "l": v.get("l") or []}


def releve(texte, mini=8):
    """Prénoms du texte : mot à majuscule en pleine phrase, jamais (ou presque) écrit en minuscules. → [(nom, fois)], [(a, b, paragraphes communs)]"""
    texte = re.sub(r"[’`]", "'", texte)
    mot = r"[A-ZÀ-Ý][a-zà-ÿ]{2,}(?:-[A-ZÀ-Ý][a-zà-ÿ]+)?"
    milieu = collections.Counter(a or b for a, b in re.findall(rf"(?<=[a-zà-ÿ,;] )({mot})\b|(?<= [dlnsmtcj]')({mot})\b", texte))
    bas, tous = collections.Counter(re.findall(r"\b[a-zà-ÿ]{3,}\b", texte)), collections.Counter(re.findall(rf"\b{mot}\b", texte))
    N = [(n, tous[n]) for n, k in milieu.items() if k >= 3 and tous[n] >= mini and n.lower() not in PAS and bas[n.lower()] <= tous[n] * .05]
    N = sorted(N, key=lambda x: -x[1])[:10]
    c = collections.Counter()
    for par in re.split(r"(?<=[.!?»])\s+(?=[—–«A-ZÀ-Ý])", texte):
        L = sorted({n for n, _ in N if re.search(rf"\b{n}\b", par)})
        c.update((a, b) for i, a in enumerate(L) for b in L[i + 1:])
    return N, [(a, b, k) for (a, b), k in c.most_common(12) if k >= 3]


def characters_page(book=""):
    import studio, threading
    plus = ""
    if (book or "").strip():
        import livre
        v, p = lire(), livre.trouver(book)
        if not p:
            plus = f"\nManuscrit « {book.strip()[:60]} » introuvable sur le PC."
        elif v["p"]:
            plus = "\nDes personnages sont déjà notés : je n'ai rien remplacé."
        else:
            try:
                d = livre.load(p)
                N, L = releve("\n".join(x["texte"] for x in d["parts"]))
                ou = {n: next((x["nom"] for x in d["parts"] if re.search(rf"\b{n}\b", x["texte"])), "") for n, _ in N}
                if N:
                    v = {"t": re.sub(r"\s*[-–]\s*version.*$", "", d["nom"], flags=re.I)[:60], "p": [{"nom": n, "note": f"cité {k} fois" + (f", première fois : {ou[n]}" if ou[n] else "")} for n, k in N], "l": [{"a": a, "b": b, "g": "Souvent ensemble", "q": ""} for a, b, _ in L]}
                    _f().parent.mkdir(parents=True, exist_ok=True)
                    _f().write_text(json.dumps({"personnages": json.dumps(v, ensure_ascii=False)}, ensure_ascii=False), encoding="utf-8")
                    plus = f"\n{len(N)} noms relevés dans le texte : " + ", ".join(f"{n} ({k} fois)" for n, k in N) + ".\nUn nom de lieu a pu se glisser dedans : supprimez-le. Le reste des fiches est vide, à vous de le remplir."
                else:
                    plus = "\nAucun prénom net relevé dans le texte."
            except Exception as e:
                plus = f"\nLecture du manuscrit impossible ({type(e).__name__})."
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / NOM
    p.write_text(studio.avec_kit(PAGE), encoding="utf-8")
    threading.Thread(target=lambda: studio.vignette(p, studio.APERCUS / f"{p.stem}.png"), daemon=True).start()
    return f"Page créée : {p}\nVos personnages sont ouverts, monsieur.{plus}"


def dit(m):
    import brain
    from toolbox import plain
    q = plain(m.string)
    x = re.search(r"\b(?:de|dans|depuis) (?:mon |le |ma )?(?:roman|livre|manuscrit)\b\s*(.*)$", q)
    lit = re.search(r"\b(?:reprends|releve|extrais|trouve|lis|liste)\b", q)
    n = re.sub(r"[«»\"]", " ", x[1]).strip() if x else ""
    r = characters_page((n or "mon livre") if lit else "")
    brain._cartes("characters_page", r)
    return r.split("\n", 1)[1] + ("" if lit or lire()["p"] else "\nAjoutez un nom : la page pose les questions une par une. Ou dites « relève les personnages de mon manuscrit ».")


SPECS = [("characters_page", "Ouvre les fiches des personnages de son roman, avec leurs liens. book = titre d'un manuscrit du PC, seulement s'il demande d'en relever les personnages.", {"type": "object", "properties": {"book": {"type": "string"}}, "required": []})]
FUNCS = {"characters_page": characters_page}
DANGEROUS = set()
