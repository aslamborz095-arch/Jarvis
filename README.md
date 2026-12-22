# J.A.R.V.I.S.

Assistant personnel sur ton PC Windows. Pilotable depuis le PC et le téléphone, à la voix, au clavier ou aux mains.

## Installation (une fois)
1. Dézippe le dossier `jarvis` où tu veux (ex : `C:\JARVIS`).
2. Clic droit sur `install.ps1` → **Exécuter avec PowerShell**.
   Si Windows bloque : ouvre PowerShell dans le dossier et tape
   `powershell -ExecutionPolicy Bypass -File install.ps1`
3. Colle ta clé API Claude quand on te la demande (console.anthropic.com → API Keys).
   Facturation séparée de l'abonnement Claude, à l'usage. Sans clé : Jarvis tourne en local uniquement.
4. Note le **code d'accès** affiché en jaune. L'interface le demande une fois par appareil.

Le script installe : Python, les dépendances, Ollama + modèle local, le suivi des mains, la reconnaissance vocale hors ligne, le démarrage automatique et Tailscale.

## Utilisation
- **PC** : `http://127.0.0.1:8765` (s'ouvre tout seul ; Jarvis démarre avec Windows).
- **Téléphone** : installe Tailscale, connecte le même compte, ouvre l'adresse `https://<ton-pc>.<...>.ts.net` affichée à la fin de l'installation. Menu du navigateur → « Ajouter à l'écran d'accueil » = appli Jarvis.
- **Voix** : touche Espace ou clic sur le réacteur → parle → Espace/clic pour envoyer. Jarvis répond à voix haute.
- **Mains** (bouton ✋, PC avec webcam) :
  - 1er clic = pilote l'interface Jarvis. Index = curseur, pincer pouce-index = clic.
  - 2e clic (🖱) = pilote la souris de Windows.
  - 3e clic = arrêt.
- **Tâches** : demande n'importe quoi (« range mes téléchargements par type », « cherche les offres d'agent de sûreté à Genève et résume-les », « ouvre Spotify »). Jarvis enchaîne les étapes.
- **Sécurité** : commandes système et écriture de fichiers = validation à l'écran. Désactivable : `CONFIRM_DANGEROUS=false` dans `.env`.

## Hors réseau
- Coupure internet → bascule automatique sur le modèle local (voyant **LOCAL** orange).
- Modèle local : `qwen2.5:7b` par défaut ; si le PC a un GPU ≥ 20 Go de VRAM ou ≥ 32 Go de RAM, Jarvis télécharge en arrière-plan et préfère **Muse Glimmer 1.5** (`ollama run muse-glimmer-1.5`, 30B, texte + images, Apache 2.0), aussi utilisé pour la vision hors ligne. `OLLAMA_MUSE=off` pour le désactiver. Commande : « quel cerveau local ? ».
- Voix, mains, interface, commandes PC : 100 % locaux.
- Indisponible hors ligne : recherche web, Claude.
- Téléphone hors ligne : il doit être sur le même Wi-Fi que le PC (Tailscale fonctionne en réseau local).

## Fichiers
- `server.py` : serveur + API · `brain.py` : Claude / local, enchaînement des tâches · `tools.py` : actions sur le PC
- `static/` : interface HUD, voix, mains · `.env` : réglages · `data/notes.json` : ce que Jarvis retient de toi
- `jarvis.log` : journal

## Ajouter une capacité
Ajoute une fonction dans `tools.py` + une ligne dans `SPECS`. Jarvis l'utilise immédiatement après redémarrage.

## Dépannage
- Voyant **AUCUN CERVEAU** : lance `ollama serve` ou vérifie la clé dans `.env`.
- Micro/caméra refusés sur téléphone : passe bien par l'adresse `https://…ts.net`, pas par l'IP.
- Redémarrer Jarvis : Gestionnaire des tâches → terminer `pythonw.exe`, puis double-clic sur `jarvis-hidden.vbs`.

## Mises à jour automatiques
Jarvis vérifie le dépôt GitHub `aslamborz095-arch/jarvis` au démarrage puis toutes les 6 h. Nouvelle version → téléchargée, installée, redémarrage automatique. Tes réglages (`.env`), ta mémoire (`data/`) et l'environnement Python ne sont jamais touchés. Version affichée sous la date dans l'interface. Désactivable : `AUTO_UPDATE=false` dans `.env`.

## Mot d'éveil « Hey Jarvis »
Sur le PC, Jarvis écoute en permanence le micro (100 % local, rien n'est envoyé). Dis **« Hey Jarvis »** → bip → donne ton ordre → il répond à voix haute. Les échanges s'affichent aussi dans l'interface (PC et téléphone). Voyant **HEY JARVIS** vert = actif. Sensibilité : `WAKE_THRESHOLD` dans `.env` (plus bas = plus sensible). Désactiver : `WAKE_WORD=false`.

## Téléphone Android (Redmi)
Jarvis pilote le téléphone par ADB sans fil : ouvrir des applis, lire l'écran, toucher, écrire, glisser, notifications, liens, préparer appels et SMS. Association une seule fois via le bouton 📱 de l'interface (les étapes y sont décrites). Ensuite le téléphone se reconnecte tout seul quand il est sur le même Wi-Fi que le PC.

## Vitesse
Le modèle local reste chargé en mémoire et les consignes + outils sont mis en cache (préchauffage au démarrage) : seules les nouvelles phrases sont traitées. Avec une clé Claude, le cache de prompt est aussi activé.

## Gmail, Agenda, musique
- **Google** : bouton ⚙ → coller le fichier OAuth (client « Application de bureau » créé dans Google Cloud) → CONNECTER GOOGLE (sur le PC). Jarvis lit/cherche les mails, crée des brouillons, envoie (avec validation), gère l'agenda.
- **Musique** : lecture/pause/suivant/volume et recherche Spotify, sur le PC ou le téléphone.

## Colis
`parcels.py` lit tes mails de suivi (AliExpress, Amazon, DPD, Colissimo, Chronopost, UPS, GLS, Mondial Relay, Vinted, Leboncoin…) via Gmail, toutes les 30 min. Section **Colis** sur `/tableau`, annonce vocale quand un colis passe « en livraison » ou « livré », et « où en sont mes colis ? ». Inactif tant que Google n'est pas connecté. État dans `data/parcels.json`.

## Ventes leboncoin
`leboncoin.py` lit les mails leboncoin.fr via Gmail, toutes les 20 min : messages d'acheteurs, offres, ventes, annonces en ligne/modifiées/expirées. Section **Ventes leboncoin** sur `/tableau` (messages et offres en haut, en rouge), annonce vocale « Nouveau message leboncoin pour … », et « où en sont mes ventes ? » / « mes annonces leboncoin ». Auto-test : `python leboncoin.py`. État dans `data/leboncoin.json`.

## Revenus
`revenus.py` lit les mails de vente/paiement (Shopify, Amazon KDP, Systeme.io, Stripe, PayPal, Etsy) via Gmail, toutes les 20 min : date, source, montant en €, référence. Section **Revenus** sur `/tableau` (jour, 7 jours, mois, total, par source, dernières ventes), annonce vocale d'une nouvelle vente, et « combien j'ai gagné ? » / « mes revenus » / « gains du mois ». Les versements Shopify Payments sont listés mais exclus des totaux (déjà comptés via les commandes). Auto-test : `python revenus.py`. État dans `data/revenus.json`.

## Courrier administratif
`admin_mail.py` surveille les mails officiels (Ameli, impôts/DGFiP, URSSAF, guichet unique/INPI, CAF, France Travail, ANTS, préfecture, alertes bancaires) via Gmail, toutes les 15 min. Priorité maximale : section **Courrier administratif** tout en haut de `/tableau` (urgents en rouge), annonce vocale unique de chaque nouveau mail, et « j'ai du courrier administratif ? » / « j'ai traité mon courrier administratif ». Liste des organismes et mots-clés dans la constante `ORGANISMES`. Auto-test : `python admin_mail.py`. État dans `data/admin_mail.json`.

## Bouclier anti-arnaque
`phishing.py` analyse les mails de la boîte de réception (Gmail, toutes les 10 min) contre le phishing, suite à la fuite Xpollens/Bitstack (13-14/12/2026) : nom d'expéditeur d'une marque connue (Bitstack, Xpollens, Revolut, banques, Ameli, impôts, ANTS, La Poste/Colissimo, CAF, URSSAF, France Travail, Amazon, leboncoin, PayPal) sur un domaine non officiel, liens trompeurs ou sur domaine sosie (homoglyphes, mots ajoutés, punycode), mots d'urgence / de vol de codes, pièces jointes .html/.zip/.exe, SPF/DKIM/DMARC en échec. Note >= 5 : « ARNAQUE PROBABLE », section rouge **Bouclier anti-arnaque** tout en haut de `/tableau` (avec conseils permanents), annonce vocale unique. Les mails officiels ne sont pas signalés. Aucun mail n'est jamais supprimé. Commandes : « est-ce une arnaque ? », « j'ai des mails suspects ? », « vérifie ce mail / ce lien » (outil `phishing_check` sur un texte ou une URL collés). Listes dans `BRANDS` / `MOTS`. Auto-test : `python phishing.py`. État dans `data/phishing.json`.

## Fuites & comptes
`fuites.py` repère via Gmail (toutes les 20 min) les mails d'entreprises annonçant une fuite de données (domaines gratuits et mails signalés par le bouclier anti-arnaque écartés) et les mails Google « Se connecter avec Google » (applications reliées au compte). Section **Fuites & comptes** sur `/tableau` (rouge si moins de 30 jours), annonce vocale unique par nouvelle fuite, « mes comptes sont-ils en sécurité ? » / « des fuites de données ? », et « j'ai changé mon mot de passe Darty » pour marquer comme traité. Auto-test : `python fuites.py`. État dans `data/fuites.json`.

## Abonnements & échéances
`echeances.py` repère via Gmail (toutes les 20 min) les dates limites qui coûtent de l'argent ou font perdre quelque chose : nom de domaine ou hébergement qui expire, fin d'essai gratuit, renouvellement ou prélèvement à venir, paiement refusé, service suspendu (publicités, catégorie Promotions et mails d'arnaque écartés ; les projets Supabase restent gérés par `supa.py`). Section **Échéances** sur `/tableau` (triée par jours restants, rouge si 7 jours ou moins ou paiement refusé), annonce vocale unique puis rappels à J-3 et J-1, « mes échéances ? » / « qu'est-ce qui expire ? », et « j'ai renouvelé mon domaine Canva » pour marquer comme traité. Auto-test : `python echeances.py`. État dans `data/echeances.json`.

## Logement
`logement.py` surveille les mails de logement (CDC Habitat, Tours Habitat, Val Touraine Habitat, Action Logement, demande-logement-social.gouv.fr, Atlantic Aménagement, 3F, ICF, Vilogia, alertes location leboncoin/SeLoger/PAP/Bien'ici) via Gmail, toutes les 15 min. Offre/proposition de logement, visite et commission d'attribution = urgent (rouge, annonce vocale unique) ; dossier à compléter / renouvellement = important ; bienvenue, activation et newsletters ignorés. Section **Logement** sur `/tableau` (urgent en premier), et « j'ai des offres de logement ? ». Listes d'expéditeurs et mots-clés dans les constantes en tête de fichier. Auto-test : `python logement.py`. État dans `data/logement.json`.

## Emploi
`emploi.py` lit les mails d'offres (Adecco, QAPA, Indeed, France Travail, HelloWork, Welcome to the Jungle, jobs.ch, jobup.ch, LinkedIn, agences d'intérim) via Gmail, toutes les 20 min, et ne garde que le profil : agent de sûreté/sécurité, SSIAP, APS, surveillance, sûreté hospitalière, aéroportuaire, et tout ce qui est en Suisse. Le reste est ignoré en silence (« X offres hors profil ignorées »). Section **Emploi** sur `/tableau`, annonce vocale de chaque offre correspondante, et « des offres d'emploi pour moi ? ». Mots-clés dans les constantes `PROFIL` / `SUISSE` / `SOURCES` en tête de fichier. Auto-test : `python emploi.py`. État dans `data/emploi.json`.

`placements.py` suit le bitcoin, NVIDIA et TotalEnergies en euros sans clé d'API (CoinGecko → Gemini → Binance pour le BTC ; Yahoo Finance → stooq pour les actions, USD→EUR via frankfurter), cache 10 min, variation du jour et sur 7 jours, positions (quantité + prix d'achat) avec plus/moins-value, alertes vocales (seuil au-dessus/en dessous ou ±X % sur la journée, ±5 % par défaut, une annonce par alerte et par jour). Section **Placements** sur `/tableau`, commandes « où en sont mes placements ? », « alerte si le bitcoin passe sous 80000 », « j'ai 3 actions NVIDIA achetées à 120 ». Auto-test : `python placements.py`. État dans `data/placements.json`.

## Auto-apprentissage
- **Leçons** : après chaque tâche, Jarvis analyse ce qui a marché ou échoué et en tire des règles (`data/lessons.json`), réinjectées quand une demande similaire revient.
- **Faits** : ce que tu dis de toi est retenu automatiquement (`data/notes.json`).
- **Mémoire longue** : toutes les conversations sont archivées (`data/archive.jsonl`) ; « tu te souviens de… ? » → outil `recall`.
- **Compétences** : Jarvis écrit ses propres outils Python (`data/skills/`). Chaque nouvelle compétence s'affiche avec son code et attend ton AUTORISER. Idées de compétences proposées dans le journal (💡).
