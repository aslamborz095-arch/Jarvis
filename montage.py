"""Retoucher ses propres vidéos : couper, passer en vertical, sous-titrer, alléger, accélérer, coller, extraire le son. FFmpeg sur le PC ; seuls les sous-titres envoient le son à Groq (30/12).
L'original n'est jamais modifié : le résultat est un nouveau fichier dans Documents\\Jarvis\\Videos."""
import json, os, pathlib, re, shutil, subprocess, tempfile, time

ROOT = pathlib.Path.home() / "Documents" / "Jarvis" / "Videos"
NOWIN = 0x08000000 if os.name == "nt" else 0
EXT = "mp4,mov,mkv,avi,webm,m4v,3gp"
X264 = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart"]
ACTIONS = {"couper": "coupee", "vertical": "verticale", "sous-titres": "sous-titree", "compresser": "legere", "muet": "muette", "audio": "son", "accelerer": "acceleree", "ralentir": "ralentie", "gif": "gif", "coller": "collee", "tourner": "tournee"}


def _trouve(nom):
    import tools
    nom = str(nom or "").strip().strip("«»\"' ")
    if re.search(r"[\\/]", nom):
        p = tools._path(nom)
        return p if p.is_file() else None
    nom = re.sub(r"(?i)\.(?:" + EXT.replace(",", "|") + r")$|^(?:ma |la |cette )?(?:derniere |dernière )?vid[ée]o(?: |$)", "", nom).strip()
    L = [x for x in tools.find_files(nom, ext=EXT, limit=5).splitlines()[1:] if x.strip()]
    return pathlib.Path(L[0]) if L else None


def secondes(t):
    """« 1:20 », « 1 min 20 », « 80 s » → 80.0"""
    t = str(t).strip().lower().replace(",", ".")
    if re.fullmatch(r"\d+(?::\d+){1,2}(?:\.\d+)?", t):
        s = 0
        for x in t.split(":"):
            s = s * 60 + float(x)
        return s
    m = re.fullmatch(r"(?:(\d+) ?(?:min(?:utes?)?|mn|m)\b ?)?(?:(\d+(?:\.\d+)?) ?(?:s|sec|secondes?)?)?", t)
    if not m or not (m[1] or m[2]):
        raise ValueError(f"durée « {t} » non comprise")
    return int(m[1] or 0) * 60 + float(m[2] or 0)


def _infos(ff, p):
    r = subprocess.run([ff, "-hide_banner", "-i", str(p)], capture_output=True, encoding="utf-8", errors="replace", creationflags=NOWIN).stderr
    d, t = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r), re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", r)
    return (int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]) if d else 0), ((int(t[1]), int(t[2])) if t else (0, 0)), "Audio:" in r


def _run(args, cwd=None):
    r = subprocess.run(args, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace", timeout=1800, creationflags=NOWIN)
    if r.returncode:
        raise RuntimeError((r.stderr or "").strip().splitlines()[-1][:200] if r.stderr else "FFmpeg a échoué")


def _phrases(ff, p, work):
    """Paroles horodatées, par Whisper chez Groq."""
    import httpx, providers
    g = next((x for x in providers.available() if x["id"] == "groq"), None)
    cle = g["key"] if g else os.getenv("GROQ_API_KEY")
    if not cle:
        raise RuntimeError("il faut la clé Groq pour écouter la vidéo")
    _run([ff, "-y", "-i", str(p), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "48k", str(work / "son.mp3")])
    with open(work / "son.mp3", "rb") as f:
        r = httpx.post("https://api.groq.com/openai/v1/audio/transcriptions", timeout=300, headers={"Authorization": f"Bearer {cle}"}, files={"file": ("son.mp3", f)},
                       data={"model": "whisper-large-v3-turbo", "temperature": "0", "response_format": "verbose_json", "timestamp_granularities[]": "word"})
    if r.status_code != 200:
        raise RuntimeError(f"transcription refusée ({r.status_code}), réessayez plus tard")
    return r.json().get("words") or []


def groupes(mots, long=24, pause=.7):
    """Mots horodatés → petites lignes lisibles : (début, fin, texte)."""
    L = []
    for m in mots:
        t, a, b = str(m.get("word", "")).strip(), float(m["start"]), float(m["end"])
        if not t:
            continue
        if L and len(L[-1][2]) + 1 + len(t) <= long and a - L[-1][1] < pause and not re.search(r"[.!?…]$", L[-1][2]):
            L[-1] = [L[-1][0], b, L[-1][2] + " " + t]
        else:
            L.append([a, b, t])
    for i, x in enumerate(L):      # la ligne reste jusqu'à la suivante, une seconde au plus
        x[1] = max(x[0] + .35, min(x[1] + 1, L[i + 1][0] if i + 1 < len(L) else x[1] + 1))
    return [tuple(x) for x in L]


def _ass(L, w, h):
    f = lambda s: f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"
    t = round(min(w, h * .75) * .075)
    return (f"[Script Info]\nScriptType: v4.00+\nPlayResX: {w}\nPlayResY: {h}\nWrapStyle: 0\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, OutlineColour, BackColour, Bold, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV\n"
            f"Style: J,Arial,{t},&H00FFFFFF,&H00101010,&H80000000,-1,1,{max(2, t // 12)},{max(1, t // 30)},2,{w // 12},{w // 12},{round(h * (.24 if h > w else .09))}\n\n[Events]\nFormat: Layer, Start, End, Style, Text\n"
            + "".join(f"Dialogue: 0,{f(a)},{f(b)},J,{x.replace('{', '(').replace('}', ')')}\n" for a, b, x in L))


def video_edit(path="", action="", value=""):
    """Retouche une vidéo de l'utilisateur ; l'original reste intact."""
    import videomaker
    from toolbox import plain
    a = plain(str(action or "")).strip().replace("_", "-").replace(" ", "-")
    a = {"sous-titrer": "sous-titres", "sous-titre": "sous-titres", "alleger": "compresser", "accelere": "accelerer", "ralenti": "ralentir", "son": "audio", "mp3": "audio", "assembler": "coller", "pivoter": "tourner", "recadrer": "vertical"}.get(a, a)
    if a not in ACTIONS:
        return "Retouches possibles : couper, vertical, sous-titres, compresser, muet, audio, accelerer, ralentir, gif, coller, tourner."
    noms = [x for x in re.split(r"\s*[;|]\s*|\s+\+\s+", str(path or "")) if x] if a == "coller" else [path]
    if a == "coller" and len(noms) < 2:
        return "Erreur : donnez au moins deux vidéos à coller, séparées par « ; »."
    P = [_trouve(n) for n in noms]
    if None in P:
        return f"Erreur : je ne trouve pas la vidéo « {noms[P.index(None)] or '?'} » sur le PC. Copiez-la d'abord dans Vidéos ou Téléchargements, ou donnez son nom exact."
    ff, p, v = videomaker._ffmpeg(), P[0], str(value or "").strip()
    d, (w, h), son = _infos(ff, p)
    if not d:
        return f"Erreur : « {p.name} » n'est pas une vidéo lisible."
    if d > 1800 and a not in ("couper", "muet", "audio"):
        return f"Erreur : « {p.name} » dure {d / 60:.0f} minutes, trop long pour cette retouche. Coupez d'abord un passage."
    ROOT.mkdir(parents=True, exist_ok=True)
    ext = {"audio": ".mp3", "gif": ".gif"}.get(a, ".mp4")
    out = ROOT / f"{p.stem[:60]}-{ACTIONS[a]}{ext}"
    if out.exists():
        out = out.with_name(f"{out.stem}-{time.strftime('%H%M%S')}{ext}")
    work = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-montage-"))
    e, dit = [ff, "-y", "-i", str(p)], ""
    try:
        if a == "couper":
            m = re.split(r"\s*(?:-|–|à|a|jusqu'à|;|,)\s*", v, maxsplit=1)
            if not v or len(m) == 2 and not m[1]:
                return "Erreur : dites de quand à quand, par exemple « de 0:10 à 0:45 »."
            x, y = (secondes(m[0]), secondes(m[1])) if len(m) == 2 else (0, secondes(m[0]))
            y = min(y, d)
            if y - x < .3:
                return f"Erreur : passage vide. La vidéo dure {d:.0f} secondes."
            _run([ff, "-y", "-ss", f"{x:.3f}", "-i", str(p), "-t", f"{y - x:.3f}", *X264, str(out)])
        elif a == "vertical":
            if re.search(r"plein|recadr|zoom|centre", plain(v)):
                _run(e + ["-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1", *X264, str(out)])
                dit = " Recadrée au centre : les côtés sont perdus."
            else:
                _run(e + ["-filter_complex", "[0:v]split[a][b];[a]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=9:2,eq=brightness=-0.12,scale=1080:1920[f];[b]scale=1080:1920:force_original_aspect_ratio=decrease:force_divisible_by=2[v];[f][v]overlay=(W-w)/2:(H-h)/2,setsar=1[o]",
                          "-map", "[o]", "-map", "0:a?", *X264, str(out)])
                dit = " Fond flou en haut et en bas, rien n'est coupé."
        elif a == "sous-titres":
            if not son:
                return f"Erreur : « {p.name} » n'a pas de son."
            L = groupes(_phrases(ff, p, work))
            if not L:
                return f"Erreur : aucune parole entendue dans « {p.name} »."
            (work / "t.ass").write_text(_ass(L, w, h), encoding="utf-8")
            _run(e + ["-vf", "ass=t.ass", *X264, str(out)], cwd=work)
            dit = " Relisez les mots : " + " ".join(x[2] for x in L)[:400]
        elif a == "compresser":
            n = re.search(r"\d+(?:[.,]\d+)?", v)
            mo = float(n[0].replace(",", ".")) if n else max(1, p.stat().st_size / 2**20 / 3)
            k = max(120, int(mo * 8192 * .95 / d) - 112)
            _run(e + ["-vf", f"scale='min(iw,{1920 if k > 2500 else 1280 if k > 900 else 854})':-2", "-c:v", "libx264", "-preset", "veryfast", "-b:v", f"{k}k", "-maxrate", f"{int(k * 1.3)}k", "-bufsize", f"{k * 2}k", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(out)])
        elif a == "muet":
            _run(e + ["-map", "0:v", "-c", "copy", "-an", str(out)])
        elif a == "audio":
            if not son:
                return f"Erreur : « {p.name} » n'a pas de son."
            _run(e + ["-vn", "-b:a", "192k", str(out)])
        elif a in ("accelerer", "ralentir"):
            n = re.search(r"\d+(?:[.,]\d+)?", v)
            f = min(8, max(1.05, float(n[0].replace(",", ".")) if n else 2))
            f = 1 / f if a == "ralentir" else f
            t, r = [], f
            while r > 2 or r < .5:
                t.append(2 if r > 2 else .5); r /= t[-1]
            _run(e + ["-filter:v", f"setpts=PTS/{f:.4f}"] + (["-filter:a", ",".join(f"atempo={x:.4f}" for x in t + [r])] if son else []) + ["-r", "30", *X264, str(out)])
        elif a == "gif":
            _run([ff, "-y", "-t", "12", "-i", str(p), "-filter_complex", "fps=12,scale='min(480,iw)':-2:flags=lanczos,split[a][b];[a]palettegen=128[c];[b][c]paletteuse=dither=bayer", str(out)])
            dit = " Douze premières secondes." if d > 12 else ""
        elif a == "tourner":
            _run(e + ["-vf", "transpose=2" if "gauche" in v else "hflip,vflip" if "180" in v or "envers" in v else "transpose=1", *X264, str(out)])
        else:
            W, H = w // 2 * 2, h // 2 * 2
            for i, q in enumerate(P):
                x, _, s = _infos(ff, q)
                _run([ff, "-y", "-i", str(q)] + ([] if s else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"]) + ["-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=30", "-map", "0:v:0", "-map", "0:a:0" if s else "1:a:0", "-ar", "44100", "-ac", "2", "-t", f"{x:.3f}", *X264, str(work / f"{i}.mp4")])
            (work / "l.txt").write_text("".join(f"file '{i}.mp4'\n" for i in range(len(P))), encoding="utf-8")
            _run([ff, "-y", "-f", "concat", "-safe", "0", "-i", "l.txt", "-c", "copy", str(out)], cwd=work)
            dit = " Ordre : " + ", ".join(q.name for q in P) + "."
    except (RuntimeError, ValueError, OSError, subprocess.TimeoutExpired) as x:
        out.unlink(missing_ok=True)
        return f"Erreur : retouche impossible, {str(x)[:220] or type(x).__name__}."
    finally:
        shutil.rmtree(work, ignore_errors=True)
    try:
        import studio
        studio.APERCUS.mkdir(parents=True, exist_ok=True)
        if ext == ".mp4":
            _run([ff, "-y", "-ss", "0.5", "-i", str(out), "-frames:v", "1", "-vf", "scale=540:-2", str(studio.APERCUS / f"{out.stem}.png")])
    except Exception as x:
        print(f"[montage] vignette : {type(x).__name__} {str(x)[:100]}", flush=True)
    n, mo = _infos(ff, out)[0], lambda q: f"{q.stat().st_size / 2**20:.1f} Mo".replace(".", ",")
    return f"Vidéo créée : {out}\nRésultat : {n:.0f} secondes, {mo(out)} (original {d:.0f} secondes, {mo(p)}, intact).{dit}"


def demande(message):
    """« Coupe ma dernière vidéo de 0:10 à 0:45 », « mets la vidéo balade en vertical » : sans IA."""
    from toolbox import plain
    t = re.sub(r"^\s*\[[^\]]*\]\s*", "", message or "").strip().rstrip(" .!?")
    q = plain(t)
    if not re.search(r"\bvideos?\b", q) or len(q) > 140 or re.search(r"\b(?:comment|script|idees?|crees?|fais|titre|legende|puis|tiktok de|youtube|resume)\b", q):
        return None
    o = r"(?:(?:ma|la|cette) )?(?P<der>derniere )?video(?: (?:de |du |d'|appelee |nommee )?(?P<nom>(?!en |de \d|du \d|sans |plus |a |et |au )[\w' .-]{2,50}?))?"
    R = [(rf"(?:coupe|garde|decoupe|raccourcis) {o} (?:de |entre )(?P<v>[\d:]+(?: ?(?:min|s|secondes?|minutes?))*(?: \d+)?) (?:a|et) (?P<v2>[\d:]+(?: ?(?:min|s|secondes?|minutes?))*(?: \d+)?)", "couper"),
         (rf"(?:mets|passe|convertis|transforme) {o} (?:en vertical|a la verticale|en format vertical|au format tiktok|en 9 ?[:/x] ?16)", "vertical"),
         (rf"(?:ajoute|mets) (?:des |les )?sous-?titres (?:a|sur|dans) {o}|sous-?titre {o.replace('?P<der>', '?P<der2>').replace('?P<nom>', '?P<nom2>')}", "sous-titres"),
         (rf"(?:compresse|allege) {o}(?: (?:a|sous|en dessous de) (?P<v>\d+) ?(?:mo|mega\w*))?", "compresser"),
         (rf"(?:enleve|coupe|retire|supprime) le son de {o}", "muet"), (rf"(?:extrais|recupere|sors) (?:le son|l'audio|la musique) de {o}", "audio"),
         (rf"(?P<act>accelere|ralentis) {o}(?: (?:par |x ?|fois )?(?P<v>\d(?:[.,]\d+)?)(?: fois)?)?", "?")]
    for r, a in R:
        if (m := re.fullmatch(r, q)):
            g = m.groupdict()
            v = f"{g['v']} - {g['v2']}" if g.get("v2") else g.get("v") or ""
            a = a if a != "?" else "accelerer" if g["act"] == "accelere" else "ralentir"
            import brain
            s = video_edit(g.get("nom") or g.get("nom2") or "", a, v)
            if s.startswith("Erreur : "):
                return s[9:10].upper() + s[10:]
            brain._cartes("video_edit", s)
            return "C'est fait, monsieur. " + s.split("Résultat : ", 1)[1]
    return None


SPECS = [("video_edit", "Retouche une vidéo que l'utilisateur a déjà sur le PC (l'original reste intact). action : couper (value « 0:10 - 0:45 »), vertical (format TikTok, fond flou ; value « plein » pour recadrer), sous-titres (écrits à partir de la voix), compresser (value = Mo visés), muet, audio (extrait le son en MP3), accelerer ou ralentir (value = facteur), gif, coller (path = vidéos séparées par « ; »), tourner (value droite, gauche, 180). path = nom du fichier, vide = la plus récente.",
          {"type": "object", "properties": {"path": {"type": "string"}, "action": {"type": "string", "enum": list(ACTIONS)}, "value": {"type": "string"}}, "required": ["action"]})]
FUNCS = {"video_edit": video_edit}
DANGEROUS = set()
