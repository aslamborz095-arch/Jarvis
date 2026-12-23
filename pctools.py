"""Contrôle du PC Windows et petits outils du quotidien.

pc_control : volume (0-100, muet), luminosité, verrouiller, veille, éteindre/redémarrer dans N minutes (annulable), annuler,
Wi-Fi on/off, mode avion de l'écran (éteindre l'écran), vider la corbeille (confirmation), économiseur d'énergie.
clipboard : lire / écrire le presse-papiers (résumer ou traduire ce qui est copié).
organize_folder : range un dossier (Téléchargements…) par type de fichier ; aperçu d'abord, puis apply=true.
zip_folder : compresse un dossier ou un fichier en .zip (sauvegarde).
password_generate : mot de passe ou phrase de passe solide (rien n'est enregistré).
"""
import os, pathlib, secrets, shutil, string, subprocess, time, zipfile

NOWIN = 0x08000000 if os.name == "nt" else 0
HOME = pathlib.Path.home()


def _ps(cmd, timeout=30):
    r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + cmd], capture_output=True,
                       encoding="utf-8", errors="replace", timeout=timeout, creationflags=NOWIN)
    return (r.stdout or r.stderr or "").strip()


_AUDIO = [None]


def _volume(level=None, mute=None):
    """Toujours dans le même fil : un objet audio Windows libéré depuis un autre fil peut faire tomber Jarvis."""
    if _AUDIO[0] is None:
        from concurrent.futures import ThreadPoolExecutor
        _AUDIO[0] = ThreadPoolExecutor(1, "audio")
    return _AUDIO[0].submit(_volume_com, level, mute).result(30)


def _volume_com(level=None, mute=None):
    try:
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        import comtypes
        comtypes.CoInitialize()
        dev = AudioUtilities.GetSpeakers()
        vol = getattr(dev, "EndpointVolume", None) or cast(   # pycaw récent, sinon ancienne méthode
            dev.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume))
        if mute is not None:
            vol.SetMute(1 if mute else 0, None)
        if level is not None:
            vol.SetMasterVolumeLevelScalar(max(0, min(100, level)) / 100, None)
        return f"Volume {round(vol.GetMasterVolumeLevelScalar() * 100)} %{' (muet)' if vol.GetMute() else ''}."
    except Exception:
        # repli sans pycaw : touches multimédia (pas de 2 %)
        if level is not None:
            key = 175
            _ps("$w=New-Object -ComObject WScript.Shell;1..50|%{$w.SendKeys([char]174)};" + (f"1..{int(level) // 2}|%{{$w.SendKeys([char]{key})}}" if level else ""))
            return f"Volume réglé à environ {level} %."
        if mute is not None:
            _ps("(New-Object -ComObject WScript.Shell).SendKeys([char]173)")
            return "Son coupé/rétabli."
        return "Volume indisponible."


def pc_control(action: str, value: str = ""):
    if os.name != "nt":
        return "Disponible seulement sur le PC Windows."
    a, v = action.lower().strip(), (value or "").strip()
    if a == "volume":
        return _volume(level=int(float(v or 50)))
    if a in ("muet", "mute"):
        return _volume(mute=True)
    if a in ("son", "unmute"):
        return _volume(mute=False)
    if a in ("luminosite", "luminosité", "brightness"):
        _ps(f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{int(float(v or 60))})")
        return f"Luminosité {v or 60} % (écran de portable seulement)."
    if a in ("verrouiller", "lock"):
        import ctypes
        ctypes.windll.user32.LockWorkStation()
        return "PC verrouillé."
    if a in ("ecran_off", "eteindre_ecran", "screen_off"):
        import ctypes
        ctypes.windll.user32.SendMessageW(0xFFFF, 0x0112, 0xF170, 2)
        return "Écran éteint (bouge la souris pour le rallumer)."
    if a in ("veille", "sleep"):
        subprocess.Popen(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"], creationflags=NOWIN)
        return "Mise en veille."
    if a in ("eteindre", "éteindre", "shutdown", "redemarrer", "redémarrer", "restart"):
        mins = int(float(v or 1))
        flag = "/r" if a.startswith(("red", "res")) else "/s"
        subprocess.run(["shutdown", flag, "/t", str(mins * 60)], creationflags=NOWIN)
        return f"{'Redémarrage' if flag == '/r' else 'Arrêt'} du PC dans {mins} min (dis « annule l'arrêt » pour stopper)."
    if a in ("annuler", "annule", "cancel"):
        subprocess.run(["shutdown", "/a"], creationflags=NOWIN)
        return "Arrêt programmé annulé."
    if a in ("wifi_off", "wifi_on"):
        out = _ps(f"netsh interface set interface name=\"Wi-Fi\" admin={'disabled' if a == 'wifi_off' else 'enabled'}")
        return out or f"Wi-Fi {'coupé' if a == 'wifi_off' else 'activé'}."
    if a in ("corbeille", "vider_corbeille"):
        _ps("Clear-RecycleBin -Force -ErrorAction SilentlyContinue")
        return "Corbeille vidée."
    if a in ("economie", "économie", "batterie"):
        _ps("powercfg /setactive a1841308-3541-4fab-bc81-f71556f20b4a")
        return "Mode économie d'énergie activé."
    if a in ("performance", "performances"):
        _ps("powercfg /setactive 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c")
        return "Mode hautes performances activé."
    return "Actions : volume (0-100), muet, son, luminosite, verrouiller, ecran_off, veille, eteindre/redemarrer (minutes), annuler, wifi_on, wifi_off, corbeille, economie, performance."


POWER = ("veille", "sleep", "eteindre", "éteindre", "shutdown", "redemarrer", "redémarrer", "restart", "corbeille", "vider_corbeille")


def pc_settings(action: str, value: str = ""):
    if action.lower().strip() in POWER:
        return "Pour veille, arrêt, redémarrage ou corbeille, utilise pc_power."
    return pc_control(action, value)


def pc_power(action: str, value: str = ""):
    if action.lower().strip() not in POWER + ("annuler", "annule", "cancel"):
        return "Actions : veille, eteindre, redemarrer (value = minutes), annuler, corbeille."
    return pc_control(action, value)


def clipboard(action: str = "lire", text: str = ""):
    if action.lower().startswith(("ecri", "écri", "copi", "write", "set")):
        if os.name == "nt":
            subprocess.run(["powershell", "-NoProfile", "-Command", "Set-Clipboard -Value $env:JTXT"], env={**os.environ, "JTXT": text},
                           creationflags=NOWIN, timeout=15)
        return "Copié dans le presse-papiers."
    t = _ps("Get-Clipboard -Raw") if os.name == "nt" else ""
    return t[:8000] or "Presse-papiers vide (ou contenu non textuel)."


KINDS = {"Images": "jpg jpeg png gif webp heic bmp svg tif tiff raw", "Vidéos": "mp4 mov avi mkv webm m4v", "Musique": "mp3 wav flac m4a aac ogg",
         "Documents": "pdf doc docx odt txt rtf md epub", "Tableurs": "xls xlsx ods csv", "Présentations": "ppt pptx odp key",
         "Archives": "zip rar 7z tar gz", "Programmes": "exe msi apk bat cmd", "3D": "stl 3mf obj step stp gcode", "Code": "py js html css json ts"}


def organize_folder(folder: str = "Téléchargements", apply: bool = False):
    aliases = {"telechargements": "Downloads", "téléchargements": "Downloads", "bureau": "Desktop", "documents": "Documents", "images": "Pictures"}
    p = pathlib.Path(os.path.expanduser(folder))
    if not p.is_absolute():
        p = HOME / aliases.get(folder.lower().strip(), folder)
    if not p.is_dir():
        return f"Dossier introuvable : {p}"
    ext2 = {e: k for k, es in KINDS.items() for e in es.split()}
    plan = {}
    for f in p.iterdir():
        if f.is_file() and not f.name.startswith((".", "~$")) and f.suffix.lower() not in (".tmp", ".crdownload", ".part"):
            plan.setdefault(ext2.get(f.suffix.lower().lstrip("."), "Autres"), []).append(f)
    if not plan:
        return "Rien à ranger : aucun fichier à la racine du dossier."
    summary = ", ".join(f"{k} : {len(v)}" for k, v in sorted(plan.items(), key=lambda x: -len(x[1])))
    if not apply:
        return f"Aperçu pour {p} — {summary}. Dis « vas-y » (apply=true) pour ranger ; rien n'est supprimé."
    moved = 0
    for k, files in plan.items():
        d = p / k
        d.mkdir(exist_ok=True)
        for f in files:
            dest = d / f.name
            if dest.exists():
                dest = d / f"{f.stem}-{int(time.time())}{f.suffix}"
            try:
                shutil.move(str(f), dest)
                moved += 1
            except Exception:
                pass
    return f"{moved} fichier(s) rangé(s) dans {p} ({summary})."


def zip_folder(path: str, dest: str = ""):
    src = pathlib.Path(os.path.expanduser(path.strip().strip('"')))
    if not src.exists():
        return "Chemin introuvable."
    out = pathlib.Path(dest) if dest else (HOME / "Documents" / "Jarvis" / "Sauvegardes" / f"{src.name}-{time.strftime('%Y%m%d-%H%M')}.zip")
    out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for f in ([src] if src.is_file() else src.rglob("*")):
            if f.is_file():
                try:
                    z.write(f, f.relative_to(src.parent if src.is_file() else src))
                    n += 1
                except Exception:
                    pass
    return f"Archive créée : {out} ({n} fichier(s), {out.stat().st_size // 1024} Ko)."


WORDS = ("tigre lune acier fleuve orage bambou cristal falaise jardin lanterne marbre nuage olive phare quartz rubis sable tempete "
         "volcan zephyr ancre balcon cobalt dune etoile fougere granit horizon iris jade kiwi lagune mistral nectar opale").split()


def password_generate(length: int = 20, kind: str = "mot de passe"):
    if kind.lower().startswith("phrase"):
        words = [secrets.choice(WORDS).capitalize() for _ in range(max(4, min(int(length) if int(length) < 12 else 5, 10)))]
        return "-".join(words) + "-" + str(secrets.randbelow(90) + 10) + " (phrase de passe, non enregistrée)"
    n = max(12, min(int(length or 20), 64))
    alpha = string.ascii_letters + string.digits + "!@#$%&*-_=+?"
    while True:
        pw = "".join(secrets.choice(alpha) for _ in range(n))
        if any(c.islower() for c in pw) and any(c.isupper() for c in pw) and any(c.isdigit() for c in pw) and any(not c.isalnum() for c in pw):
            return f"{pw} (non enregistré — copie-le dans ton gestionnaire de mots de passe)"


S = {"type": "string"}
SPECS = [
    ("pc_settings", "Réglages du PC : volume (value 0-100), muet, son, luminosite, verrouiller, ecran_off, wifi_on, wifi_off, economie, performance.",
     {"type": "object", "properties": {"action": {"type": "string", "enum": ["volume", "muet", "son", "luminosite", "verrouiller", "ecran_off",
      "wifi_on", "wifi_off", "economie", "performance", "annuler"]}, "value": S}, "required": ["action"]}),
    ("pc_power", "Alimentation du PC : veille, eteindre / redemarrer (value = minutes, défaut 1), annuler (un arrêt programmé), corbeille (vider).",
     {"type": "object", "properties": {"action": S, "value": S}, "required": ["action"]}),
    ("clipboard", "Lit (action=lire) ou remplit (action=ecrire, text) le presse-papiers du PC.",
     {"type": "object", "properties": {"action": S, "text": S}}),
    ("organize_folder", "Range un dossier par type de fichier (Images, Vidéos, Documents…). Sans apply : aperçu. apply=true : range (rien supprimé).",
     {"type": "object", "properties": {"folder": S, "apply": {"type": "boolean"}}}),
    ("zip_folder", "Compresse un dossier ou fichier en .zip (sauvegarde dans Documents\\Jarvis\\Sauvegardes par défaut).",
     {"type": "object", "properties": {"path": S, "dest": S}, "required": ["path"]}),
    ("password_generate", "Génère un mot de passe solide (length) ou une phrase de passe (kind=phrase). Rien n'est enregistré.",
     {"type": "object", "properties": {"length": {"type": "integer"}, "kind": S}}),
]
FUNCS = {"pc_settings": pc_settings, "pc_power": pc_power, "clipboard": clipboard, "organize_folder": organize_folder, "zip_folder": zip_folder,
         "password_generate": password_generate}
DANGEROUS = {"organize_folder", "pc_power"}
