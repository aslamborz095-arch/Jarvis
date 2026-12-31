"""Offre d'emploi suspecte ? Relève les signes d'arnaque dans le texte collé, avec la phrase en cause. Calculé, sans IA, rien n'est envoyé (31/12)."""
import re

# (poids, motif, ce que ça veut dire)
SIGNES = [
    (5, r"(?:frais|caution|avance|acompte|versement|payer|r[ée]gler|virement)[^.\n]{0,45}(?:dossier|formation|mat[ée]riel|inscription|visa|permis|logement|uniforme|badge)", "On vous demande de l'argent. Un employeur paie, il ne se fait jamais payer."),
    (5, r"(?:encaisse[rz]?|d[ée]pose[rz]?|recev(?:oir|ez))[^.\n]{0,40}(?:ch[èe]que|fonds|virements?)|(?:transf[ée]re[rz]?|renvoye[rz]|reverse[rz])[^.\n]{0,30}(?:argent|somme|fonds|diff[ée]rence)|achete[rz][^.\n]{0,30}(?:cartes? cadeaux?|coupons?|pcs|transcash|crypto)", "On veut faire passer de l'argent par votre compte. C'est du blanchiment, et vous seriez responsable."),
    (4, r"(?:rib|iban|carte (?:bancaire|d'identit[ée])|passeport|pi[èe]ce d'identit[ée]|num[ée]ro de s[ée]curit[ée] sociale|carte vitale)[^.\n]{0,60}(?:avant|d[èe]s|candidature|dossier|postuler|par (?:mail|whatsapp|message))|(?:envoye[rz]|transmett(?:ez|re)|fourni[rs]sez?)[^.\n]{0,50}(?:rib|iban|carte (?:bancaire|d'identit[ée])|passeport|pi[èe]ce d'identit[ée])", "Papiers ou RIB demandés avant tout entretien. Rien avant une promesse d'embauche signée."),
    (3, r"whats ?app|telegram|signal\b|messenger", "Contact par messagerie privée, pas par l'entreprise."),
    (3, r"[\w.+-]+@(?:gmail|outlook|hotmail|yahoo|proton(?:mail)?|gmx|live|icloud|laposte)\.\w+", "Adresse mail gratuite, pas au nom de l'entreprise."),
    (3, r"sans (?:entretien|cv|exp[ée]rience ni dipl[ôo]me)|embauche imm[ée]diate|(?:recrut[ée]e?|accept[ée]e?|retenue?) (?:d'office|imm[ée]diatement|sans)", "Embauche sans vous rencontrer."),
    (2, r"urgent|places? limit[ée]es?|r[ée]pondez vite|sous 24 ?h|derni[èe]re chance|avant ce soir", "On vous presse pour vous empêcher de réfléchir."),
    (2, r"gagne[rz] (?:jusqu'[àa]|plus de|facilement)|revenus? (?:garantis?|illimit[ée]s?|passifs?)|argent facile|libert[ée] financi[èe]re|(?:chez vous|domicile)[^.\n]{0,30}(?:\d+ ?(?:h|heures?) par (?:jour|semaine))", "Promesse de gain, au lieu d'un salaire."),
    (2, r"cher(?:e)? (?:candidat|monsieur/madame|ami)|bonjour cher|kindly|veuillez agr[ée]er mon salut", "Formule de message envoyé en masse."),
]
URL = re.compile(r"https?://([^\s/]+)|\b(bit\.ly|tinyurl\.com|t\.co|cutt\.ly)\b", re.I)


def analyse(t):
    """→ (note, signes trouvés [(poids, sens, extrait)], informations absentes)"""
    vus = []
    for p, rx, sens in SIGNES:
        if m := re.search(rx, t, re.I):
            avant = re.split(r"[.!?\n]", t[:m.start()])[-1]
            # « aucun frais de dossier », « nous ne demandons jamais » : le contraire d'un signe
            if re.search(r"(?i)\b(?:aucune?s?|jamais|sans|pas de|ne)\b[^,;]{0,35}$", avant) and p > 2:
                continue
            a, b = max(0, m.start() - 25), min(len(t), m.end() + 25)
            vus.append((p, sens, re.sub(r"\s+", " ", ("…" if a else "") + t[a:b] + ("…" if b < len(t) else "")).strip()))
    if any(re.search(r"bit\.ly|tinyurl|t\.co|cutt\.ly", x[0] + x[1], re.I) for x in URL.findall(t)):
        vus.append((3, "Lien raccourci, qui cache la vraie adresse.", "lien raccourci"))
    h = re.search(r"(\d{2,3}(?:[.,]\d+)?) ?(?:€|euros?|chf|francs?) ?(?:/|de l'|par |brut de l')? ?h(?:eure)?\b", t, re.I)
    if h and float(h[1].replace(",", ".")) >= 45:
        vus.append((3, "Salaire horaire très au-dessus du marché pour un poste ordinaire.", h[0]))
    manque = [n for n, rx in (("le nom de l'entreprise", r"\b(?:sas|sarl|sasu|sa|s\.a\.|ag|gmbh|s[àa]rl|soci[ée]t[ée]|groupe|entreprise|h[ôo]pital|clinique|chu|agence|securitas|protectas|mairie|association)\b"),
                               ("le lieu de travail", r"\b\d{4,5}\b|\b(?:[àa]|lieu|poste bas[ée])\s*:?\s*[A-ZÀ-Ý][a-zà-ÿ]{2,}"), ("le type de contrat", r"\b(?:cdi|cdd|int[ée]rim|vacation|apprentissage|dur[ée]e (?:ind[ée])?d?[ée]termin[ée]e|temps (?:plein|partiel))\b|\d{2,3} ?%"),
                               ("le salaire", r"\d[\d .']* ?(?:€|euros?|chf|francs?|k€)")) if not re.search(rx, t, 0 if n == "le lieu de travail" else re.I)]
    return sum(v[0] for v in vus), sorted(vus, key=lambda v: -v[0]), manque


def job_offer_check(text: str):
    t = (text or "").strip()
    if len(t) < 60:
        return "Collez le texte complet de l'offre après votre demande : « vérifie cette offre d'emploi : … »."
    n, vus, manque = analyse(t)
    v = ("Très probablement une arnaque. Ne répondez plus, n'envoyez rien." if n >= 8 or any(x[0] == 5 for x in vus) else "Offre suspecte. Vérifiez avant de répondre." if n >= 4 else
         "Un ou deux points à éclaircir, rien de grave." if vus or len(manque) > 1 else "Aucun signe d'arnaque dans ce texte. Ça ne prouve pas que l'offre est vraie.")
    L = [v]
    if vus:
        L.append("Ce qui alerte :\n" + "\n".join(f"- {s} « {x} »" for _, s, x in vus[:6]))
    if manque:
        L.append("Non dit dans l'offre : " + ", ".join(manque) + ".")
    L.append("À faire :\n1. Cherchez l'entreprise vous-même, sur annuaire-entreprises.data.gouv.fr en France ou zefix.ch en Suisse.\n2. Appelez le standard trouvé sur son site officiel, pas le numéro de l'offre, et demandez si le poste existe.\n3. Ni argent, ni papiers, ni RIB avant un contrat signé.")
    if n >= 4:
        L.append("Déjà envoyé vos papiers ou de l'argent : banque tout de suite, plainte, et 17cyber.gouv.fr. Signalez l'annonce au site qui la publie.")
    return "\n".join(L)


DEMANDE = re.compile(r"^\s*(?:jarvis[, ]+)?(?:peux[- ]tu )?(?:v[ée]rifie[rz]?|analyse[rz]?|contr[ôo]le[rz]?|regarde[rz]?|est[- ]ce que|dis[- ]moi si)[- ]?(?:moi )?\s*(?:si )?(?:cette|l'|une) (?:offre|annonce)(?: d'emploi| de travail| de poste)?(?: est (?:une arnaque|vraie|fiable|s[ée]rieuse|louche))?\s*[:?\n]+\s*(.+)$", re.I | re.S)


def demande(message):
    m = DEMANDE.match(re.sub(r"^\s*\[[^\]]*\]\s*", "", message or ""))
    return job_offer_check(m[1]) if m and not re.match(r"https?://\S+$", m[1].strip()) else None


SPECS = [("job_offer_check", "Cherche les signes d'arnaque dans le texte d'une offre d'emploi collé par l'utilisateur ou lu sur une page. text = texte complet de l'offre.", {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]})]
FUNCS = {"job_offer_check": job_offer_check}
DANGEROUS = set()
