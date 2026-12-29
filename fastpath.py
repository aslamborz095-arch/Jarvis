"""Réponses instantanées (0 IA, < 50 ms) pour les demandes triviales et sans ambiguïté.
Tout ce qui n'est pas reconnu avec certitude part vers les IA."""
import re, datetime, unicodedata
import perso

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]


def _p(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"^\s*(\[[^\]]*\]\s*)?((hey|he|eh|ok)\s+)?jarvis[\s,]*", "", s)
    return re.sub(r"[^a-z0-9' ]+", " ", s).strip()


def _heure():
    n = datetime.datetime.now()
    return f"Il est {n.hour} h {n.minute:02d}, monsieur." if n.minute else f"Il est {n.hour} h pile, monsieur."


def _date():
    n = datetime.date.today()
    return f"Nous sommes le {JOURS[n.weekday()]} {n.day} {MOIS[n.month - 1]} {n.year}."


def _etat():
    import psutil
    bat = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
    t = f"Processeur à {psutil.cpu_percent(interval=0.2):.0f} %, mémoire à {psutil.virtual_memory().percent:.0f} %"
    if bat:
        t += f", batterie à {bat.percent:.0f} %" + (" sur secteur" if bat.power_plugged else "")
    return t + "."



def _ventes():
    """Ventes leboncoin + Vinted (Vinted ajouté seulement s'il y a de l'activité)."""
    t = __import__("leboncoin").summary()
    try:
        v = __import__("vinted").summary()
        if "Aucune activité" not in v and "pas connecté" not in v:
            t += " " + v
    except Exception:
        pass
    return t


RULES = [
    (re.compile(r"^(quelle heure (est il|il est)|il est quelle heure|l heure( s il te plait)?|tu as l heure)$"), _heure),
    (re.compile(r"^(on est|nous sommes) quel jour( aujourd hui)?$|^quel jour (on est|sommes nous|est on)( aujourd hui)?$|^(quelle est la|la) date( d aujourd hui)?$"), _date),
    (re.compile(r"^(etat|statut) du (pc|systeme|ordinateur)$|^comment va (le pc|l ordinateur|le systeme)$"), _etat),
    (re.compile(r"^(et )?(ou|o) en (sont|est) (mes|mon|le|les) colis|^(mes|les) colis( en cours)?$|^(suivi|etat) (de |des )?(mes |les )?colis$|^(j ai|ai je|est ce que j ai) des colis"),
     lambda: __import__("parcels").summary()),
    (re.compile(r"^(et )?(ou|o) en (sont|est) (mes|mon|le|les) (ventes?|articles?|annonces?) (sur )?vinted|^(mes|les) (ventes?|articles?|annonces?|offres?) (sur )?vinted$|^vinted$|^(des |mes |les )?(nouveaux? |nouvelles? )?(offres?|messages?) (sur )?vinted|^(ai je|j ai|est ce que j ai) (des |un |une )?(nouveaux? |nouvelles? )?(messages?|offres?|ventes?) (sur )?vinted"),
     lambda: __import__("vinted").summary()),
    (re.compile(r"^(et )?(ou|o) en (sont|est) (mes|mon|le|les) (ventes?|annonces?)|^(mes|les) (ventes?|annonces?)( leboncoin| le bon coin)?$|^(suivi|etat) (de |des )?(mes |les )?(ventes|annonces)|^(mes )?annonces (leboncoin|le bon coin)$|^(ai je|j ai|est ce que j ai) (des |un )?(nouveau )?(messages?|offres?) (leboncoin|le bon coin)"),
     lambda: _ventes()),
    (re.compile((r"^(etat|statut) (de |du )?(supabase|§P)$|^(supabase|§P)( est)? en pause$|^(est ce que )?(supabase|§P) (est )?(en pause|eveille|en ligne)$").replace("§P", perso.get("projet_supabase", perso.RIEN))),
     lambda: __import__("supa").supabase_status(True)),
    (re.compile(r"^(combien (est ce que )?(j['’ ]?ai|j['’ ]?ai deja|on a|nous avons) (gagne|encaisse|fait)( aujourd['’ ]?hui| cette semaine| ce mois( ci)?| en tout)?|combien j['’ ]?ai gagne|(mes|les) (revenus|gains|rentrees d['’ ]?argent)( du (jour|mois)| de (la semaine|ce mois))?|(gains?|revenus?|ventes?) (du|de la|de ce|d['’ ]?aujourd['’ ]?hui)( jour| mois| semaine)?( d['’ ]?aujourd['’ ]?hui)?|(etat|suivi) (de |des )?(mes |les )?(revenus|gains)|(ou|o) en (sont|est) (mes|mon|le|les) (revenus|gains)|(mon )?chiffre d['’ ]?affaires)$"),
     lambda: __import__("revenus").summary()),
    (re.compile(r"^((et )?(ou|o) en (sont|est) (mes|mon|le|les|ma) (placements?|investissements?|crypto|cryptos|actions?|portefeuille|bitcoins?)|(mes|les) (placements?|investissements?|actions?|cryptos?)|(etat|suivi|point) (de |des |sur )?(mes |les )?(placements?|investissements?|actions?|portefeuille)|(combien (vaut|coute)|(quel est|c est quoi) le (cours|prix) (du|de|d['’ ]?))( le| l['’ ]?| la)? ?(bitcoin|btc|nvidia|totalenergies|total))( aujourd['’ ]?hui| en ce moment| maintenant)?$"),
     lambda: __import__("placements").placements_status(True)),
    (re.compile(r"^(est ce que )?(j['’ ]?ai|ai je|y a t il|il y a) (du |des |un |de nouveau |de nouveaux )?(nouveau |nouveaux )?(courriers?|mails?|messages?) (administratifs?|officiels?)( en attente)?$|^(mon |mes |le |les )?(courriers?|mails?) (administratifs?|officiels?)( en attente)?$|^(courriers?|mails?) (administratifs?|officiels?) (urgents?|en attente)$"),
     lambda: __import__("admin_mail").summary()),
    (re.compile(r"^(est ce que )?(j['’ ]?ai|ai je|y a t il|il y a) (des |une? |de nouvelles? |de nouveaux? )?(nouvelles? |nouveaux? )?(offres?|propositions?|courriers?|mails?|messages?|visites?) (de |d['’ ]?)?(logements?|hlm|bailleurs?)( en attente)?$|^(mes |les )?(offres?|propositions?|mails?|courriers?) (de |d['’ ]?)?(logements?|hlm|bailleurs?)( en attente)?$|^(ou|o) en (est|sont) (ma|mes) (demandes?|dossiers?) (de |d['’ ]?)?(logements?|hlm)$|^(etat|suivi) (de |du |des )?(mon |ma |mes )?(logements?|demandes? de logement)$"),
     lambda: __import__("logement").summary()),
    (re.compile(r"^(est ce que )?(j['’ ]?ai|ai je|y a t il|il y a) (des |une? |de nouvelles? |de nouveaux? )?(nouvelles? |nouveaux? )?(offres?|annonces?|propositions?) (d['’ ]?)?(emplois?|travail|boulot|jobs?)( pour moi| pour mon profil| qui (me )?correspondent?)?$|^(des |les |mes )?(offres?|annonces?) (d['’ ]?)?(emplois?|travail|boulot|jobs?)( pour moi| pour mon profil)?$|^(ou|o) en (sont|est) (mes|les) (offres?|recherches?) (d['’ ]?)?(emplois?|travail)$|^(du |un )?(travail|boulot|job|emploi) pour moi$"),
     lambda: __import__("emploi").summary()),
    (re.compile(r"^(est ce (que c['’ ]?est |que ce |qu['’ ]?il y a )?(une? )?(arnaques?|phishing|hame[cç]onnage|escroquerie)( en cours)?|(j['’ ]?ai|ai je|y a t il|il y a) (des |de |un |une |de nouveaux? )?(nouveaux? )?(mails?|messages?|courriers?|arnaques?|phishing)( suspects?| frauduleux| d['’ ]?arnaques?)?( en attente)?|(mes |les )?(mails?|messages?) suspects?|verifie (mes|les) (mails?|messages?))$"),
     lambda: __import__("phishing").phishing_status(False)),
    (re.compile(r"^(est ce que )?(mes comptes (sont( ils)?|est ils) (en securite|surs|proteges|pirates)|(j ai|ai je|y a t il|il y a )? ?(des |de nouvelles |une )?(nouvelles? )?fuites?( de donnees)?( me concernant)?|(mes |les )?fuites( de donnees)?|fuites (et|&) comptes)$"),
     lambda: __import__("fuites").fuites_status(False)),
    (re.compile(r"^((quelles sont )?(mes|les) (prochaines )?echeances|(mes|les) abonnements( et echeances)?|echeances|abonnements( et echeances)?|(qu'? ?est ce qui|qu'? ?y a t il qui|qu est ce qui|quoi) (expire|va expirer)( bientot)?|(est ce que )?(j'? ?ai|ai je|y a t il|il y a) (des |une )?(echeances?|abonnements?)( qui expirent?)?( bientot)?)$"),
     lambda: __import__("echeances").echeances_status(False)),
    (re.compile(r"^(quel|c est quoi (ton|le)) (est )?(ton |le )?cerveau (local|hors ligne)( utilises tu| tu utilises)?$|^(sur )?quel (modele|cerveau) (local )?(tu )?utilises( tu)?( en local| hors ligne)?$"),
     lambda: __import__("brain").local_brain_say()),
    (re.compile(r"^(passe|bascule|mets toi|utilise)( toi)?( sur| avec)? (le )?(muse glimmer|muse)( 1 5)?$"),
     lambda: __import__("brain").local_brain_say("muse")),
    (re.compile(r"^(passe|bascule|mets toi|utilise)( toi)?( sur| avec)? (le )?(modele |cerveau )?(leger|petit modele|qwen)$"),
     lambda: __import__("brain").local_brain_say("light")),
    (re.compile(r"^(merci|merci beaucoup|merci jarvis)$"), lambda: "À votre service, monsieur."),
    (re.compile(r"^(salut|bonjour|bonsoir|coucou)$"), lambda: ("Bonsoir" if datetime.datetime.now().hour >= 18 else "Bonjour") + ", monsieur. Que puis-je faire pour vous ?"),
]


def answer(message):
    try:
        import instant
        r = instant.answer(message)   # son, écran, rappels, calcul, météo : sans IA, même hors ligne
        if r:
            return r
    except Exception as e:
        print(f"[instant] {type(e).__name__} : {e}", flush=True)   # l'IA prend le relais
    m = _p(message)
    if not m or len(m.split()) > 8:
        return None
    for rx, f in RULES:
        if rx.search(m):
            return f()
    return None
