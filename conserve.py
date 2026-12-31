"""Combien de temps se garde un aliment, sans IA (31/12) : l'IA répondait « plusieurs jours » pour un foie gras entamé. Durées prudentes, frigo à 4 °C."""
import re

# mots, nom, au frigo, au congélateur, conseil
T = (
    (r"foie gras", "Foie gras entamé", "2 à 3 jours", "possible, mais la texture souffre", "Film au contact, dans la partie la plus froide."),
    (r"saumon fume|truite fumee", "Saumon fumé ouvert", "2 jours", "2 mois, si jamais décongelé", "Bien emballé, tout en bas du frigo."),
    (r"huitres?", "Huîtres ouvertes", "aucun jour : à manger tout de suite", "non", "Fermées : dans leur bourriche, au frais, jusqu'à la date du colis. Une huître qui reste ouverte se jette."),
    (r"crevettes?|fruits de mer|langoustines?|crabe", "Crevettes et crustacés cuits", "2 jours", "2 mois", "Au moindre doute, on jette."),
    (r"dinde|chapon|pintade|canard|magret|roti|viande cuite", "Viande ou volaille cuite", "3 jours", "2 à 3 mois", "Détachée de l'os, elle refroidit plus vite."),
    (r"viande hachee|steak hache", "Viande hachée crue", "1 jour", "2 à 3 mois", "Cuite à cœur, sans rose."),
    (r"steak|viande crue|cotelettes?|entrecote", "Viande crue en morceau", "2 à 3 jours", "6 mois", "La date de l'emballage passe avant."),
    (r"poisson(?: cru)?|cabillaud|saumon", "Poisson cru", "1 jour, 2 au plus", "3 mois", "Cuit : 2 jours."),
    (r"riz", "Riz cuit", "2 jours", "1 mois", "Au frigo dans l'heure : le riz tiède laissé dehors est un vrai risque."),
    (r"pates", "Pâtes cuites", "3 jours", "2 mois", "Avec une sauce à la crème : 2 jours."),
    (r"buche|gateau a la creme|patisseries?|eclairs?|mousse au chocolat|tiramisu", "Bûche ou dessert à la crème", "2 jours", "1 mois pour une bûche", "Œufs crus dedans : 24 heures."),
    (r"mayonnaise", "Mayonnaise maison", "24 heures", "non", "En pot du commerce, ouvert : un à deux mois, selon l'étiquette."),
    (r"oeufs? durs?", "Œufs durs", "une semaine dans leur coquille, 2 jours écalés", "non", "Notez la date sur la coquille."),
    (r"oeufs?", "Œufs crus", "jusqu'à 28 jours après la ponte", "battus seulement", "Coquille fêlée : poubelle. Ne les lavez pas."),
    (r"jambon|charcuterie|saucisson", "Jambon ou charcuterie en tranches", "3 jours une fois ouvert", "1 à 2 mois", "Un saucisson entier se garde des semaines au sec."),
    (r"lait", "Lait ouvert", "3 jours", "non", "Fermé, le lait UHT attend jusqu'à sa date."),
    (r"creme fraiche|creme liquide", "Crème ouverte", "3 à 4 jours", "non", "Cuillère propre à chaque fois."),
    (r"raclette|comte|fromages?", "Fromage à pâte dure", "2 à 3 semaines", "râpé, 2 mois", "Fromage frais ou au lait cru : 3 à 5 jours."),
    (r"soupe|potage|gratin|lasagnes?|quiche|plat cuisine|plats? prepares?|pizza|restes?", "Plat cuisiné", "3 jours", "2 à 3 mois", "Boîte fermée, au frigo dans les deux heures."),
    (r"thon|conserves?", "Conserve ouverte", "2 jours, hors de la boîte", "non", "Boîte bombée ou qui siffle à l'ouverture : on jette sans goûter."),
    (r"champagne|mousseux|cremant", "Champagne ouvert", "1 à 2 jours avec un bouchon adapté", "non", "La petite cuillère dans le goulot ne sert à rien."),
    (r"vin", "Vin ouvert", "3 à 5 jours rebouché, au frais", "en glaçons pour cuisiner", "Un vin tourné n'est pas dangereux, seulement mauvais."),
    (r"pain|baguette", "Pain", "2 à 3 jours dans un torchon, hors du frigo", "1 mois, tranché", "Moisi : tout le pain se jette, pas seulement la tache."),
)


def dit(m):
    from toolbox import plain
    q = plain(m.string)
    x = next((t for t in T if re.search(rf"\b(?:{t[0]})\b", q)), None)
    if not x:
        return None
    _, nom, f, c, note = x
    return (f"{nom} : {f}.\n- Congélateur : {c}.\n- {note}\n- Resté plus de deux heures hors du froid : on ne le remet pas au frigo.\n"
            "L'odeur ne prouve rien : un aliment dangereux peut sentir bon. Femme enceinte, jeune enfant, personne âgée ou malade : prenez la durée la plus courte.")
