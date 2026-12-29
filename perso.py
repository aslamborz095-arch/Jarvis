"""Ce qui concerne la personne (nom, ville, véhicules, cinémas, réponses à elle) : lu dans data/perso.json, sur le PC seulement.
Rien de personnel dans le code : sans ce fichier, Jarvis reste neutre. Lu une fois au démarrage."""
import json, os, pathlib, re, unicodedata

FILE = pathlib.Path(os.getenv("JARVIS_PERSO") or pathlib.Path(__file__).parent / "data" / "perso.json")
try:
    D = json.loads(FILE.read_text(encoding="utf-8"))
    D = D if isinstance(D, dict) else {}
except Exception:
    D = {}


def get(k, defaut=None):
    v = D.get(k)
    return defaut if v in (None, "") else v


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s).lower()) if unicodedata.category(c) != "Mn")


if D.get("lieu") and plain(D["lieu"]) != plain(D.get("ville", "")):      # il a déménagé : cinémas, bailleurs… de l'ancienne ville mis de côté, pas effacés
    D_LIEU = {k: D.pop(k) for k in ("cinemas", "bailleurs", "antipoison", "actu_ville") if k in D}
    D["relu"] = {k: v for k, v in (D.get("relu") or {}).items() if k != "sortie_deux"}

PRENOM, NOM, VILLE = str(get("prenom", "")).strip(), str(get("nom", "")).strip(), str(get("ville", "")).strip()
COMPLET = f"{PRENOM} {NOM}".strip() or "[Prénom et nom]"
QUI = PRENOM or "l'utilisateur"
DE = ("d'" if plain(QUI)[:1] in "aeiouyh" else "de ") + QUI if PRENOM else "de l'utilisateur"
PRESENTE = (f"Il s'appelle {COMPLET}" if PRENOM else "") + (" et habite " + VILLE if PRENOM and VILLE else f"Il habite {VILLE}" if VILLE else "")      # pour les consignes de l'IA
RIEN = "aucun-mot-enregistre"      # une branche de motif qui ne correspond à rien


def rx(motif):
    """§T : mots de son téléphone, §M : de sa moto, §A : de ses voitures, §V : sa ville. Vides, ils ne correspondent à rien."""
    return motif.replace("§M", get("mots_moto", RIEN)).replace("§A", get("mots_auto", RIEN)).replace("§T", get("mots_telephone", RIEN)).replace("§V", re.escape(plain(VILLE)) if VILLE else RIEN)


def fiche():
    """Ce que la page Réglages montre et change."""
    return {"prenom": PRENOM, "nom": NOM, "poste": get("poste", ""), "ville": VILLE,
            "vehicules": [{k: v.get(k, "") for k in ("nom", "reservoir", "conso")} for v in get("vehicules", [])]}


def _lire():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def modifier(f, situer=None):
    """Réglages remplis à la main → nouveau contenu du fichier, ou un texte qui dit ce qui ne va pas. situer(ville) → (lat, lon, nom) ou None."""
    t = lambda k, n=60: " ".join(str(f.get(k, "")).split())[:n]
    d = _lire()
    if not t("prenom"):
        return "Il me faut au moins votre prénom."
    d.update(prenom=t("prenom"), nom=t("nom"), poste=t("poste"))
    if t("ville") and plain(t("ville")) != plain(d.get("ville", "")):
        ou = situer(t("ville")) if situer else None
        if not ou:
            return f"Je ne trouve pas la commune « {t('ville')} » en France."
        d.setdefault("lieu", d.get("ville", ""))
        d.update(ville=ou[2], lat=ou[0], lon=ou[1])
    vs = []
    for v in (f.get("vehicules") or [])[:8]:
        nom = " ".join(str(v.get("nom", "")).split())[:40]
        if not nom:
            continue
        try:
            res, conso = (float(str(v.get(k) or 0).replace(",", ".")) for k in ("reservoir", "conso"))
        except ValueError:
            return f"{nom} : le réservoir et la consommation sont des nombres."
        if not (2 <= res <= 200 and 1 <= conso <= 40):
            return f"{nom} : indiquez le réservoir en litres et la consommation aux 100 km."
        n = {"nom": nom, "reservoir": int(res) if res == int(res) else res, "conso": int(conso) if conso == int(conso) else conso}
        vieux = next((x for x in d.get("vehicules", []) if x.get("nom") == nom), None)
        if vieux:
            vs.append({**vieux, **n}); continue
        mots = [m for m in re.findall(r"[a-z0-9]+", plain(nom)) if len(m) > 2 or m.isdigit()] or [re.escape(plain(nom))]
        cle = "mots_moto" if "moto" in mots else "mots_auto"
        neufs = [m for m in mots if m not in ("moto", "voiture", "auto")]
        d[cle] = "|".join(dict.fromkeys([x for x in d.get(cle, "").split("|") if x] + neufs))
        vs.append({**n, "rx": r"\b(?:" + "|".join(mots) + r")\b"})
    if "vehicules" in f:
        d["vehicules"] = vs
    return d


def ecrire(d):
    FILE.parent.mkdir(parents=True, exist_ok=True)
    if FILE.exists():
        FILE.with_suffix(".avant.json").write_bytes(FILE.read_bytes())
    FILE.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
