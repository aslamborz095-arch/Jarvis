"""« Mon PC rame » : mesure tout de suite la mémoire, le processeur, le disque et les programmes lourds, dit quoi fermer, et ferme proprement à la demande. Sans IA (30/12).
Fermeture polie : Windows demande au programme de se fermer, qui propose d'enregistrer ; jamais de force. Ni programmes système, ni outils Apple, ni Claude, ni Jarvis."""
import os, re, subprocess, time

NOMS = {"firefox.exe": "Firefox", "chrome.exe": "Chrome", "msedge.exe": "Edge", "opera.exe": "Opera", "brave.exe": "Brave", "dropbox.exe": "Dropbox", "wps.exe": "WPS Office", "winword.exe": "Word", "excel.exe": "Excel", "powerpnt.exe": "PowerPoint",
        "spotify.exe": "Spotify", "discord.exe": "Discord", "steam.exe": "Steam", "teams.exe": "Teams", "ms-teams.exe": "Teams", "whatsapp.exe": "WhatsApp", "vlc.exe": "VLC", "zoom.exe": "Zoom", "onedrive.exe": "OneDrive", "telegram.exe": "Telegram", "bambu-studio.exe": "Bambu Studio"}
AUTRES = {"claude.exe": "Claude", "pythonw.exe": "Jarvis", "python.exe": "Jarvis", "msmpeng.exe": "l'antivirus Windows", "ollama.exe": "le cerveau local", "ollama app.exe": "le cerveau local", "svchost.exe": "les services Windows", "explorer.exe": "le bureau Windows", "searchapp.exe": "la recherche Windows"}
SANS_PERTE = {"Dropbox", "Spotify", "Discord", "Steam", "OneDrive", "WhatsApp", "Telegram"}


def _programmes():
    """nom lisible → [Mo, % processeur, noms de fichiers]"""
    import psutil
    P = list(psutil.process_iter(["name", "memory_info"]))
    for p in P:
        try:
            p.cpu_percent(None)
        except Exception:
            pass
    time.sleep(1.2)
    n, D = psutil.cpu_count() or 1, {}
    for p in P:
        try:
            f = (p.info["name"] or "").lower()
            if not f or f == "system idle process":
                continue
            x = D.setdefault(NOMS.get(f) or AUTRES.get(f) or p.info["name"], [0, 0, set()])
            x[0] += p.info["memory_info"].rss / 2**20
            x[1] += p.cpu_percent(None) / n
            x[2].add(f)
        except Exception:
            pass
    return D


def _go(mo):
    return f"{mo / 1024:.1f} Go".replace(".", ",") if mo >= 1000 else f"{mo:.0f} Mo"


def pc_slow():
    """Pourquoi le PC est lent, maintenant."""
    import psutil
    D, m, d = _programmes(), psutil.virtual_memory(), psutil.disk_usage("C:\\" if os.name == "nt" else "/")
    cpu = min(100, sum(x[1] for x in D.values()))
    jours = (time.time() - psutil.boot_time()) / 86400
    lourds = sorted(((k, x) for k, x in D.items() if k in NOMS.values() and x[0] > 150), key=lambda t: -t[1][0])[:4]
    actifs = sorted(((k, x) for k, x in D.items() if x[1] > 12), key=lambda t: -t[1][1])[:3]
    libre = d.free / 2**30
    L = []
    if m.percent >= 85:
        L.append("La mémoire est presque pleine : c'est elle qui ralentit tout.")
    elif cpu >= 80:
        L.append("Le processeur est à fond : " + ", ".join(f"{k} {x[1]:.0f} %" for k, x in actifs) + "." if actifs else "Le processeur est à fond.")
    elif d.percent >= 93:
        L.append("Le disque est presque plein : Windows n'a plus de place pour travailler.")
    else:
        L.append("Rien de bloquant en ce moment, monsieur.")
    L += [f"Mémoire : {m.percent:.0f} %", f"Processeur : {cpu:.0f} %", f"Disque : {d.percent:.0f} %"]
    k = 1
    if lourds and m.percent >= 70:
        for nom, x in lourds[:3]:
            L.append(f"{k}. Dites « ferme {nom} » : {_go(x[0])} rendus." + ("" if nom in SANS_PERTE else " Enregistrez d'abord ce que vous faites.")); k += 1
    if sum(n in D for n in ("Firefox", "Chrome", "Edge", "Opera", "Brave")) > 1:
        L.append(f"{k}. Un seul navigateur à la fois : chacun garde ses pages en mémoire."); k += 1
    if jours > 4:
        L.append(f"{k}. Redémarrez : le PC tourne depuis {jours:.0f} jours."); k += 1
    if libre < 25:
        L.append(f"{k}. Libérez de la place : {libre:.0f} Go restants. « Qu'est-ce qui prend de la place ? » : je cherche."); k += 1
    if k == 1:
        L.append("1. Ça rame encore ? Redites-le pendant que ça bloque : je mesure l'instant même.")
    j = D.get("Jarvis")
    if j:
        L.append(f"Moi, je prends {_go(j[0])}.")
    return "\n".join(L)


def close_app(name=""):
    """Demande à un programme de se fermer, sans le forcer."""
    from toolbox import plain
    n = plain(str(name or "")).strip()
    F = [f for f, v in NOMS.items() if plain(v) == n or f == n or f == n + ".exe"] or [f for f, v in NOMS.items() if n and plain(v).split()[0] == n]
    if not F:
        return f"Je ne ferme pas « {name} ». Programmes possibles : {', '.join(sorted(set(NOMS.values())))}."
    nom = NOMS[F[0]]
    F = [f for f, v in NOMS.items() if v == nom]
    import psutil
    la = lambda: sum(p.info["memory_info"].rss for p in psutil.process_iter(["name", "memory_info"]) if (p.info["name"] or "").lower() in F and p.info["memory_info"]) / 2**20
    avant = la()
    if not avant:
        return f"{nom} n'est pas ouvert."
    if os.name != "nt":
        return "Fermeture possible seulement sur Windows."
    for f in F:
        subprocess.run(["taskkill", "/IM", f], capture_output=True, encoding="utf-8", errors="replace", creationflags=0x08000000)
    for _ in range(12):
        time.sleep(.5)
        if not la():
            return f"{nom} est fermé, {_go(avant)} de mémoire rendus."
    r = la()
    return f"{nom} est encore ouvert ({_go(r)}) : il attend peut-être votre réponse à l'écran, ou il tourne près de l'horloge. Je ne le force pas, pour ne rien perdre."


def ferme(m):
    """« ferme Firefox » : seulement un programme connu, sinon l'IA."""
    from toolbox import plain
    import brain
    n = m["app"].strip()
    if n not in {plain(v) for v in NOMS.values()} | {plain(v).split()[0] for v in NOMS.values()}:
        return None
    if getattr(brain._TLS, "essai", None) is not None:
        return f"Essai : je demanderais à {n.capitalize()} de se fermer."
    return close_app(n)


SPECS = [("pc_slow", "Dit pourquoi le PC est lent maintenant : mémoire, processeur, disque, programmes lourds, quoi fermer.", {"type": "object", "properties": {}, "required": []}),
         ("close_app", "Ferme proprement un programme du PC (Firefox, Chrome, Dropbox, Word, Spotify…), sans forcer.", {"type": "object", "properties": {"name": {"type": "string"}}, "required": ["name"]})]
FUNCS = {"pc_slow": pc_slow, "close_app": close_app}
DANGEROUS = {"close_app"}
