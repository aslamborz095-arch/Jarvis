"""Trouver un nom : l'IA propose, Jarvis vérifie en vrai les adresses .fr et .com auprès des registres (RDAP, public, sans clé).
Avant : trois noms jetés dans une phrase, dont une marque connue (29/12)."""
import re
from concurrent.futures import ThreadPoolExecutor

REGISTRES = {"fr": "https://rdap.nic.fr/domain/", "com": "https://rdap.verisign.com/com/v1/domain/"}


def _adresse(nom):
    from toolbox import plain
    return re.sub(r"[^a-z0-9]+", "", plain(nom))[:60]


def _etat(adresse, ext):
    """« pris », « libre » (absent du registre) ou « ? » (registre muet)."""
    import httpx
    for _ in range(2):
        try:
            c = httpx.get(REGISTRES[ext] + f"{adresse}.{ext}", timeout=8, follow_redirects=True, headers={"Accept": "application/rdap+json"}).status_code
        except httpx.HTTPError:
            continue
        if c in (200, 404):
            return "pris" if c == 200 else "libre"
        if c != 429:
            break
    return "?"


def name_ideas(names: list, subject: str = ""):
    """[{name, why}] → tableau trié : adresses libres d'abord."""
    if isinstance(names, str):
        names = [x for x in re.split(r"[,;\n]", names) if x.strip()]
    t = lambda x, n: re.sub(r"[|*_`\n]+", " ", str(x or "")).strip(" .")[:n]
    L, vus = [], set()
    for x in [y for x in names or [] for y in ([x] if isinstance(x, dict) or "," not in str(x) else str(x).split(","))][:16]:
        n, w = (t(x.get("name"), 40), t(x.get("why"), 70)) if isinstance(x, dict) else (t(x, 40), "")
        a = _adresse(n)
        if len(a) > 2 and a not in vus:
            vus.add(a); L.append((n, w, a))
    if not L:
        return "Donne au moins un nom."
    import creator
    dit = _adresse(getattr(creator.CONNU, "q", "") or "")
    if len(L) < 6 and dit and not any(a in dit for _, _, a in L):      # un seul nom proposé (29/12) ; vérifier un nom donné par l'utilisateur reste permis
        return f"Refusé : {len(L)} nom seulement. Rappelle name_ideas avec 12 noms différents dans la même liste, chacun avec son idée (why)."
    with ThreadPoolExecutor(8) as ex:
        E = list(ex.map(lambda p: _etat(*p), [(a, e) for _, _, a in L for e in ("fr", "com")]))
    R = sorted(((*l, E[2 * i], E[2 * i + 1]) for i, l in enumerate(L)), key=lambda r: -(2 * (r[3] == "libre") + 2 * (r[4] == "libre") - (r[3] == "?") - (r[4] == "?")))
    raison = any(r[1] for r in R)
    ls = ["| Nom | " + ("Idée | " if raison else "") + ".fr | .com |", "| --- | " + ("--- | " if raison else "") + "--- | --- |"] + [f"| {n} | " + (f"{w} | " if raison else "") + f"{f} | {c} |" for n, w, _, f, c in R]
    deux = [r[0] for r in R if r[3] == r[4] == "libre"]
    s = t(subject, 60)
    return (("Noms pour " + s if s else "Noms") + ", adresses vérifiées à l'instant :\n\n" + "\n".join(ls) + "\n\n"
            + (f"Mon choix : {deux[0]}, libre en .fr et en .com.\n" if deux else "Aucun n'est libre des deux côtés. Dites « d'autres noms, plus rares ».\n")
            + ("« ? » : le registre n'a pas répondu.\n" if "?" in E else "")
            + "Adresse libre ne veut pas dire marque libre : cherchez le nom sur https://data.inpi.fr avant de vous engager, puis sur Etsy et Instagram.")


SPECS = [("name_ideas", "Vérifie des idées de noms (boutique, marque, appli, compte, activité) : adresses .fr et .com libres ou prises, tableau trié. À appeler dès que l'utilisateur cherche un nom d'activité, avec 10 à 12 propositions.",
          {"type": "object", "properties": {"subject": {"type": "string", "description": "ce qu'on nomme, ex. « votre boutique de bougies »"}, "names": {"type": "array", "items": {"type": "object", "properties": {
              "name": {"type": "string"}, "why": {"type": "string", "description": "l'idée derrière, 3 à 7 mots"}}, "required": ["name"]}}}, "required": ["names"]})]
FUNCS = {"name_ideas": name_ideas}
DANGEROUS = set()
