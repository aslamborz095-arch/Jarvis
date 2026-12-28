"""Listes à cocher : page interactive (cases gardées, ajout, impression) et PDF. Mise en page fixe, l'IA ne donne que les points."""
import html, json, re, time


def controle(sections):
    if isinstance(sections, str):
        try:
            sections = json.loads(sections)
        except ValueError:
            return "Liste illisible : objets titre, points."
    out, vus = [], set()
    propre = lambda v, n: (lambda s: s[:1].upper() + s[1:])(re.sub(r"\s+", " ", re.sub(r"\*\*|^\s*(?:[-•☐]|\[ ?\]|\d+[.)])\s*", "", str(v or ""))).strip(" .;")[:n])
    for s in sections or []:
        if not isinstance(s, dict):
            return "Chaque partie a un titre et des points."
        pts = []
        for p in s.get("points") or []:
            p = propre(p, 140)
            if p and p.lower() not in vus:
                vus.add(p.lower()); pts.append(p)
        if pts:
            out.append((propre(s.get("titre"), 60) or "À faire", pts[:20]))
    if not vus or len(vus) < 3 or len(out) > 12:
        return "Il faut 3 points au moins, 12 parties au plus."
    return out


PAGE = """<!DOCTYPE html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>__T__</title><style>
body{padding:24px 20px 60px}main{max-width:720px}h1{font-size:clamp(23px,4vw,30px);line-height:1.2}.haut{position:sticky;top:0;background:var(--fond);padding:12px 0 14px;z-index:2;margin-bottom:14px}.haut p{display:flex;justify-content:space-between;color:var(--doux);margin-bottom:8px;max-width:none;font-variant-numeric:tabular-nums}
.partie{margin-bottom:26px}.partie h2{display:flex;justify-content:space-between;font-size:18px;margin-bottom:4px}.partie h2 span{font:400 15px var(--texte);color:var(--doux)}.partie ul{list-style:none;padding:0}
.partie label{display:flex;gap:14px;align-items:flex-start;padding:11px 0;border-top:1px solid var(--trait);cursor:pointer;min-height:46px;font:400 16px/1.45 var(--texte);color:var(--encre)}.partie li:first-child label{border-top:0}.partie input{flex:none;width:22px;height:22px;margin:1px 0 0}.partie li.fait span{color:var(--doux);text-decoration:line-through}
.pied{display:flex;flex-wrap:wrap;gap:10px}.ajout{display:flex;gap:10px;margin-bottom:18px}.ajout input{flex:1}
@media print{.haut,.ajout,.pied{display:none!important}.partie{break-inside:avoid}.partie label{padding:6px 0;min-height:0}}
</style></head><body data-theme="nuit"><main><h1>__T__</h1><div class="haut"><p><span id="n"></span><span id="r"></span></p><div class="jauge"><i id="j"></i></div></div><div id="l"></div>
<form class="ajout"><input id="x" maxlength="140" placeholder="Ajouter un point" aria-label="Ajouter un point"><button>Ajouter</button></form><div class="pied"><button id="p">Imprimer</button><button id="z" class="nu">Tout décocher</button></div></main><script>
const L=__L__,d=Kit.memo("liste",{fait:[],plus:[]}),$=s=>document.querySelector(s);
function montre(){const S=d.v.plus.length?[...L,["Ajoutés",d.v.plus]]:L,F=new Set(d.v.fait);let t=0,k=0;
 $("#l").replaceChildren(...S.map(([ti,ps])=>{const s=document.createElement("section");s.className="partie";const h=document.createElement("h2"),c=document.createElement("span"),u=document.createElement("ul");h.append(ti,c);let q=0;
  ps.forEach(p=>{const li=document.createElement("li"),la=document.createElement("label"),i=document.createElement("input"),x=document.createElement("span");i.type="checkbox";i.checked=F.has(p);li.className=i.checked?"fait":"";x.textContent=p;t++;if(i.checked){q++;k++}
   i.onchange=()=>{const a=document.activeElement===i;d.v.fait=i.checked?[...d.v.fait,p]:d.v.fait.filter(y=>y!==p);d.garder();montre();if(a)[...document.querySelectorAll(".partie input")].find(y=>y.p===p)?.focus({preventScroll:true})};i.p=p;la.append(i,x);li.append(la);u.append(li)});
  c.textContent=q+" / "+ps.length;s.append(h,u);return s}));
 $("#n").textContent=k===t?"Tout est prêt":k+" sur "+t;$("#r").textContent=k===t?"":"Reste "+(t-k);$("#j").style.width=k/t*100+"%"}
$(".ajout").onsubmit=e=>{e.preventDefault();const v=$("#x").value.trim();if(v&&![...L.flatMap(x=>x[1]),...d.v.plus].includes(v)){d.v.plus.push(v);d.garder();montre()}$("#x").value=""};
$("#p").onclick=()=>print();$("#z").onclick=()=>{const a=d.v.fait;d.v.fait=[];d.garder();montre();Kit.mot("Tout est décoché","Annuler",()=>{d.v.fait=a;d.garder();montre()})};montre();
</script></body></html>"""


def papier(titre, ls):
    e = html.escape
    corps = "".join(f"<section><h2>{e(t)}</h2><ul>{''.join(f'<li><i></i>{e(p)}</li>' for p in ps)}</ul></section>" for t, ps in ls)
    return f"""<!DOCTYPE html><html lang=fr><head><meta charset=utf-8><title>{e(titre)}</title><style>@page{{size:A4;margin:16mm}}*{{box-sizing:border-box;margin:0;padding:0}}body{{font:11.5pt/1.45 "Segoe UI",sans-serif;color:#1a1d1f}}h1{{font-size:21pt;line-height:1.25;margin-bottom:16pt}}
section{{margin-bottom:14pt}}h2{{font-size:13pt;margin-bottom:5pt;break-after:avoid}}ul{{list-style:none}}li{{display:flex;gap:9pt;padding:3.5pt 0;break-inside:avoid}}i{{flex:none;width:11pt;height:11pt;border:1.2pt solid #59646b;border-radius:2pt;margin-top:2.5pt}}</style></head><body><h1>{e(titre)}</h1>{corps}</body></html>"""


def create_checklist(title: str, sections: list):
    import creator, docmaker, mentale, studio
    ls = controle(sections)
    if isinstance(ls, str):
        return ls
    if (faute := mentale.accents(title + str(ls))):
        return faute
    titre = title.strip()[:80] or "Liste à cocher"
    studio.APPS.mkdir(parents=True, exist_ok=True)
    p = studio.APPS / f"{creator._slug('Liste ' + re.sub(r'(?i)^(?:check-?list|liste)\s*(?:à cocher)?\s*(?:pour |de |:)?\s*', '', titre))[:55]}-{time.strftime('%Y%m%d-%H%M%S')}.html"
    p.write_text(studio.avec_kit(PAGE.replace("__T__", html.escape(titre)).replace("__L__", json.dumps(ls, ensure_ascii=False).replace("<", "\\u003c"))), encoding="utf-8")
    try:
        docmaker.imprime(papier(titre, ls), p.with_suffix(".pdf"))
        studio.vignette(p, studio.APERCUS / f"{p.stem}.png")
    except Exception as e:
        print(f"[liste] {type(e).__name__} {e}", flush=True)
    return f"Liste créée : {p}"


S = {"type": "string"}
SPECS = [("create_checklist", "Crée une liste à cocher (checklist) affichée tout de suite : cases gardées en mémoire, ajout de points, PDF à imprimer. Pour préparer un voyage, un événement, une ronde, un entretien, des démarches. 2 à 6 parties, 3 à 8 points chacune, un point = une chose précise à prendre ou à faire (3 à 14 mots). Aucun fait incertain, rien d'inventé sur l'utilisateur.",
          {"type": "object", "properties": {"title": S, "sections": {"type": "array", "items": {"type": "object", "properties": {"titre": S, "points": {"type": "array", "items": S}}, "required": ["titre", "points"]}}}, "required": ["title", "sections"]})]
FUNCS = {"create_checklist": create_checklist}
DANGEROUS = set()
