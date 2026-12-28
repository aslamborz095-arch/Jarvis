"""Contrat de séances de coaching : texte fixe relu, repères à compléter. L'IA oubliait la rétractation et affirmait une assurance que personne n'avait mentionnée (28/12)."""
import re


def signataire():
    import verif
    m = re.search(r"Signature : (\w+ \w+)", " ".join(x[1] for x in verif.MEMOS if isinstance(x[1], str)))
    return m.group(1) if m else "[Prénom et nom]"


def coaching(prix="", duree="", nombre=""):
    import docmaker
    moi = signataire()
    p = f"{prix} €" if prix else "[prix] €"
    texte = f"""# Contrat de séances de coaching sportif

## Entre
**Le coach** : {moi}, [adresse], [téléphone], [e-mail], SIREN [numéro], carte professionnelle d'éducateur sportif n° [numéro].

**Le client** : [prénom et nom], [adresse], [téléphone], [e-mail].

## 1. Objet
Séances individuelles de [lutte, renforcement, préparation physique], adaptées au niveau du client. Objectif convenu : [objectif]. Le coach s'engage sur les moyens, pas sur un résultat chiffré.

## 2. Séances
| Élément | Convenu |
|---|---|
| Nombre de séances | {nombre or '[nombre]'} |
| Durée d'une séance | {duree or '[60 minutes]'} |
| Lieu | [domicile du client, extérieur ou salle] |
| Jours et heures | [à préciser] |
| Validité | [3 mois] à partir de la première séance |

## 3. Prix et paiement
Prix d'une séance : {p}. Total : [total] €. Frais de déplacement : [aucun ou montant].
Paiement par [virement, chèque, espèces], après chaque séance ou par forfait. Contrat signé chez le client : aucun paiement avant sept jours. Une facture est remise.

## 4. Annulation et retard
Une séance se reporte sans frais jusqu'à [24 heures] avant. Passé ce délai, elle est due, sauf maladie ou cas de force majeure justifié. Si le coach annule, la séance est reportée ou remboursée. Un retard du client est pris sur la durée de la séance.

## 5. Santé et sécurité
Le client signale toute maladie, blessure, grossesse ou traitement avant la première séance, puis tout changement. En cas de doute, il demande un avis médical. Il arrête l'exercice en cas de douleur, de vertige ou d'essoufflement anormal.

## 6. Assurance
Responsabilité civile professionnelle du coach : [assureur, numéro de contrat]. Le client peut souscrire une assurance individuelle accident.

## 7. Droit de rétractation
Contrat signé hors d'un local professionnel ou à distance : le client peut se rétracter pendant 14 jours après la signature, sans motif ni frais. Il renvoie le formulaire ci-dessous ou une déclaration claire. S'il demande à commencer avant la fin de ce délai puis se rétracte, il paie seulement les séances déjà faites.

☐ Je demande à commencer les séances avant la fin du délai de 14 jours.

## 8. Fin du contrat
Chaque partie peut arrêter avec [15 jours] de préavis écrit. Les séances payées et non faites sont remboursées.

## 9. Données et images
Les informations du client servent uniquement au suivi et ne sont pas transmises. Aucune photo ni vidéo n'est publiée sans son accord écrit.

## 10. Litige
Les parties cherchent d'abord un accord. Le client peut saisir gratuitement le médiateur de la consommation : [nom, adresse, site].

Fait en deux exemplaires, à [ville], le [date].

| Le coach | Le client |
|---|---|
| {moi} | [prénom et nom] |
| [signature] | [signature, précédée de « lu et approuvé »] |

## Formulaire de rétractation
À renvoyer seulement si vous voulez vous rétracter.
À l'attention de {moi}, [adresse], [e-mail] : je vous notifie ma rétractation du contrat de coaching signé le [date].
Nom et adresse du client : [à remplir]. Date et signature : [à remplir].
"""
    import brain
    r = docmaker.create_document("Contrat de coaching sportif", texte, "docx")
    if "créé" not in r:
        return r
    brain._cartes("create_document", r)
    return ("C'est fait, monsieur : « Contrat de coaching sportif.docx », dans « Fichiers de Jarvis ». Les parties entre crochets sont à compléter.\n"
            "Avant de le faire signer :\n- Coaching payé : carte professionnelle d'éducateur sportif obligatoire. Vérifiez que vos diplômes y donnent droit.\n- Assurance professionnelle et médiateur de la consommation : à choisir avant le premier client.\n"
            "Modèle général : faites-le relire si un client important le signe.")


def direct(m):
    q = m.string
    x = re.search(r"\b(\d{2,3}) ?(?:euros?|e)\b", q); n = re.search(r"\b(\d{1,3}) seances?\b", q)
    return coaching(x[1] if x else "", "", n[1] if n else "")
