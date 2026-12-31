"""Lettres de démarche en Word : texte relu, références vérifiées, repères [entre crochets] pour ce qu'on ne sait pas. Sans IA (31/12)."""
import datetime, re

import perso

MOIS = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split()
FIN = "Je vous prie d'agréer, Madame, Monsieur, mes salutations distinguées."
# clé : (titre, destinataire, objet, recommandé, corps, conseil)
L = {
    "caution": ("Lettre restitution du dépôt de garantie", "[Nom du propriétaire ou de l'agence]\n[adresse]", "mise en demeure de restituer mon dépôt de garantie", True,
                "J'ai rendu les clés du logement situé [adresse du logement] le [date de remise des clés]. Un dépôt de garantie de [montant du dépôt] vous avait été versé.\n\n"
                "La loi du 6 juillet 1989, article 22, vous donne un mois pour le rendre quand l'état des lieux de sortie est conforme à celui d'entrée, deux mois sinon, sur justificatifs. Ce délai est dépassé.\n\n"
                "Je vous mets en demeure de me verser cette somme dans les huit jours suivant la réception de cette lettre, majorée de 10 % du loyer mensuel hors charges, soit [10 % du loyer], pour chaque mois de retard commencé. En cas de retenue, je vous demande les devis ou factures correspondants.\n\n"
                "Sans réponse de votre part, je saisirai la commission départementale de conciliation, puis le juge.",
                "Joignez une copie des deux états des lieux et votre RIB. Un mois si l'état des lieux est conforme, deux mois sinon : avant ce délai, la lettre est prématurée.\nEnsuite : commission départementale de conciliation, gratuite, puis tribunal judiciaire."),
    "cumul": ("Lettre demande de cumul d'activités", "[Nom de l'établissement]\nÀ l'attention de la direction des ressources humaines\n[adresse de l'établissement]", "demande d'autorisation de cumul avec une activité accessoire", False,
              "Agent de votre établissement au poste @POSTE@, je demande l'autorisation d'exercer une activité accessoire, en application du décret n° 2020-69 du 30 janvier 2020, articles 10 à 13.\n\n"
              "Nature de l'activité : [encadrement sportif, coaching à domicile]\nEmployeur ou organisme : [à mon compte, sous le régime de la micro-entreprise]\nDurée : à partir du [date de début], pour [durée]\nTemps prévu : [nombre d'heures] par semaine, en dehors de mes heures de service\nRémunération prévue : [montant estimé]\n\n"
              "Cette activité n'affectera ni mon service, ni mes temps de repos, ni mes obligations de discrétion et de neutralité.\n\nJe reste à votre disposition pour toute précision.",
              "À envoyer avant de commencer. Réponse sous un mois ; sans réponse écrite, c'est un refus. Demandez un accusé de réception.\nL'encadrement sportif figure dans la liste des activités possibles. Créer une vraie entreprise à plein régime suit une autre règle : temps partiel demandé."),
    "colis": ("Lettre commande non livrée", "[Nom du vendeur]\n[adresse]", "mise en demeure de livrer ma commande n° [numéro de commande]", True,
              "Le [date de commande], j'ai commandé [article] pour [montant payé]. La livraison était prévue le [date prévue]. À ce jour, je n'ai rien reçu.\n\n"
              "Je vous mets en demeure de livrer dans les dix jours suivant la réception de cette lettre, conformément à l'article L216-6 du code de la consommation.\n\n"
              "Passé ce délai, je considérerai la vente comme annulée et vous devrez me rembourser la totalité des sommes versées, frais de livraison compris, dans les quatorze jours (article L216-7).",
              "Vendeur professionnel seulement. Le vendeur répond de la livraison, même si le transporteur a perdu le colis.\nEn parallèle : litige sur la plateforme d'achat, puis demande de rétrofacturation à votre banque si vous avez payé par carte, et SignalConso."),
    "facture": ("Lettre contestation de facture", "[Nom de l'entreprise]\nService réclamations\n[adresse]", "contestation de la facture n° [numéro de facture]", True,
                "J'ai reçu le [date de réception] la facture n° [numéro de facture] d'un montant de [montant de la facture].\n\nJe la conteste pour la raison suivante : [raison précise : déjà payée, service non fourni, montant faux].\n\n"
                "Vous trouverez ci-joint : [preuve de paiement, échanges, contrat].\n\nJe vous demande d'annuler cette facture et de me le confirmer par écrit dans les quinze jours. Dans l'attente, je vous demande de suspendre toute relance et de ne pas transmettre ce dossier à un organisme de recouvrement, la somme étant contestée.\n\n"
                "Sans réponse, je saisirai votre médiateur de la consommation.",
                "Payez la partie que vous ne contestez pas. Gardez une copie de tout.\nUne société de recouvrement n'a pas les pouvoirs d'un huissier : sans jugement, elle ne peut rien saisir."),
}


def create_letter(kind: str, amount: str = ""):
    import docmaker, proactive
    if kind not in L:
        return "Erreur : lettres prêtes : caution, cumul, colis, facture."
    titre, dest, objet, reco, corps, conseil = L[kind]
    j = datetime.date.today()
    poste = perso.get("poste", "") or "[poste]"
    corps = corps.replace("au poste @POSTE@", ("d'" if poste[:1].lower() in "aeiouéh" else "de ") + poste if poste[0] != "[" else "en poste de [poste]").replace("établissement d'", "établissement, au poste d'").replace("établissement de ", "établissement, au poste de ")
    if amount:
        corps = re.sub(r"\[montant (?:du dépôt|payé|de la facture)\]", amount, corps)
    r = docmaker.create_document(titre, f"{perso.COMPLET}\n[adresse]\n[téléphone]\n\n{dest}\n\n{getattr(proactive, 'CITY', '') or '[ville]'}, le {'1er' if j.day == 1 else j.day} {MOIS[j.month - 1]} {j.year}\n\nObjet : {objet}\n"
                                 + ("Lettre recommandée avec avis de réception\n" if reco else "") + f"\nMadame, Monsieur,\n\n{corps}\n\n{FIN}\n\n[signature]\n{perso.COMPLET}", "docx")
    return r + "\n" + conseil if "créé" in r else r


def dit(kind, texte=""):
    m = re.search(r"(\d[\d ]*(?:[.,]\d{1,2})?) ?(?:euros?|€)", texte or "")
    r = create_letter(kind, f"{m[1].strip().replace('.', ',')} €" if m else "")
    if "créé" not in r:
        return r
    import brain
    brain._cartes("create_letter", r)
    vides = list(dict.fromkeys(re.findall(r"\[([^\]\n]{3,60})\]", L[kind][1] + L[kind][2] + L[kind][4])))
    if m:
        vides = [v for v in vides if not v.startswith("montant ") or "estimé" in v]
    return f"Lettre prête, monsieur : « {L[kind][0]} », dans « Fichiers de Jarvis ».\nÀ compléter : {', '.join(x.split(' : ')[0] for x in vides[:7])}, vos coordonnées.\n{L[kind][5]}"


SPECS = [("create_letter", "Lettre de démarche déjà rédigée et relue, en Word : caution (dépôt de garantie non rendu), cumul (demande de cumul d'activités d'un agent public), colis (commande jamais livrée), facture (contestation). Pour ces quatre sujets, à préférer à create_document.",
          {"type": "object", "properties": {"kind": {"type": "string", "enum": list(L)}, "amount": {"type": "string"}}, "required": ["kind"]})]
FUNCS = {"create_letter": create_letter}
DANGEROUS = set()
