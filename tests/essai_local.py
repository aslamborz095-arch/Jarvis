"""Cerveau local réel : 24 demandes, outils remplacés par des enregistreurs (rien n'est exécuté). Réservé à GitHub."""
import os, pathlib, sys, time, json
if not os.getenv("GITHUB_ACTIONS"):
    sys.exit("Réservé au serveur d'essai GitHub.")
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import brain, tools, fastpath
fastpath.answer = lambda m: None   # on teste le modèle, pas les commandes instantanées
brain.learn = brain._measure = lambda *a, **k: None
brain.save_history = lambda: None
brain.chain = lambda *a, **k: ["ollama"]
brain.CONFIRM = False
FAUX = {"web_search": "Hors ligne : recherche impossible.", "tasks_list": "- acheter du pain", "reminders_list": "Aucun rappel.",
        "find_files": "1 trouvé : C:\\Users\\tumso\\Documents\\contrat.pdf", "budget_report": "Décembre : 312 € dépensés, dont essence 80 €.",
        "habits_report": "sport : série 3", "system_status": '{"cpu_pct": 12, "ram_pct": 71}', "parcels_status": "Un colis livré demain."}
appels = []
def execute(n, a):
    appels.append((n, a)); return FAUX.get(n, "C'est fait.")
tools.execute = execute
CAS = [("Baisse la luminosité à 30 et verrouille le PC", {"pc_settings"}), ("Ajoute acheter du pain à ma liste de tâches", {"task_add"}), ("Qu'est-ce que j'ai à faire ?", {"tasks_list", "briefing"}),
       ("J'ai dépensé 45 euros d'essence", {"expense_add"}), ("Combien j'ai dépensé ce mois-ci ?", {"budget_report"}), ("Coche ma séance de sport", {"habit_check"}),
       ("Rappelle-moi lundi à 9h de payer le loyer", {"remind"}), ("Trouve le fichier contrat dans mes documents", {"find_files", "search_in_files"}), ("Ouvre le bloc-notes", {"open_target"}),
       ("Génère un mot de passe de 20 caractères", {"password_generate"}), ("Mets la musique suivante sur mon téléphone", {"media_control"}), ("Lance une séance de concentration de 25 minutes", {"focus_start"}),
       ("Prends une photo avec la webcam", {"camera_photo"}), ("Appelle maman", {"call_phone"}), ("Filme l'écran pendant 20 secondes", {"screen_record"}), ("Range mes téléchargements", {"organize_folder"}),
       ("Crée un document Word avec ma liste de courses : pain, lait, œufs", {"create_document"}), ("Tous les matins à 7h fais-moi le briefing", {"routine_add"}), ("Retiens que ma moto est une CFMOTO 450SR", {"remember"}),
       ("Comment va le processeur ?", {"system_status", "health_check"}), ("Montre-moi l'atelier holographique", {"hologram_show"}),
       # aucune action attendue
       ("Raconte-moi une blague", set()), ("Quelle est la capitale de la Suisse ?", set()), ("Explique-moi ce qu'est un SSIAP en une phrase", set())]
ok, t0 = 0, time.time()
for q, bons in CAS:
    brain.HISTORY[:] = []; appels.clear(); t = time.time()
    st = {}
    r = brain.ask(q)
    noms = [a[0] for a in appels]
    bien = bool(bons & set(noms)) if bons else not (set(noms) - {"recall", "web_search"})
    ok += bien
    print("✓" if bien else "✗", f"{time.time() - t:4.0f}s", q, "→", json.dumps(appels, ensure_ascii=False)[:260], "|", (r.get("reply") or "")[:160].replace("\n", " "), "|", r.get("backend"), [l for l in r.get("log", []) if "erreur" in l or "indispo" in l], flush=True)
print(f"{ok}/{len(CAS)} — {time.time() - t0:.0f} s")
sys.exit(ok < 16)
