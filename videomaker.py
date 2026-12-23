"""Création de vidéos courtes (TikTok, Reels, Shorts, YouTube) sans service payant.

create_video : l'IA écrit un script en scènes → une image IA par scène (generate_image) → voix off (voix de Jarvis ou
une voix choisie) → montage FFmpeg : zoom lent (Ken Burns), sous-titres incrustés, fondu, musique facultative.
Résultat : Documents\\Jarvis\\Videos\\<titre>.mp4 (lien téléphone /api/doc/Videos/<fichier>).
"""
import json, pathlib, re, shutil, subprocess, textwrap, time

ROOT = pathlib.Path.home() / "Documents" / "Jarvis"
NOWIN = 0x08000000 if __import__("os").name == "nt" else 0
DIMS = {"story": (1080, 1920), "portrait": (1080, 1350), "paysage": (1920, 1080), "carre": (1080, 1080)}
FONTS = ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]

SCRIPT = """Écris le script d'une vidéo courte en français. Sujet : {s}
Durée visée : {d} secondes, {n} scènes. Style : accroche forte dans la 1re scène, rythme dynamique, appel à l'action à la fin.
Réponds UNIQUEMENT en JSON : {{"titre": "...", "scenes": [{{"texte": "phrase dite en voix off (max 22 mots)",
"image": "description visuelle précise de la scène, sans texte, sans personne réelle ni marque"}}]}}"""


def _ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    import devices
    return devices._need("imageio_ffmpeg", "imageio-ffmpeg").get_ffmpeg_exe()


def _run(args, cwd):
    r = subprocess.run(args, cwd=cwd, capture_output=True, encoding="utf-8", errors="replace", timeout=600, creationflags=NOWIN)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return r.stderr


def _duration(ff, f):
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", subprocess.run([ff, "-i", str(f)], capture_output=True, encoding="utf-8", errors="replace",
                                                                     creationflags=NOWIN).stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 4.0


def _slug(s):
    import creator
    return creator._slug(s)


def create_video(subject: str, seconds: int = 30, format: str = "story", voice: str = "", music: str = ""):
    import creator, evolve
    import voice as vmod
    seconds = max(10, min(int(seconds or 30), 90))
    n = max(3, min(round(seconds / 5), 12))
    fmt = format if format in DIMS else "story"
    W, H = DIMS[fmt]
    raw = evolve._llm(SCRIPT.format(s=subject, d=seconds, n=n), 2500, fast=False) or ""
    try:
        plan = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
        scenes = [s for s in plan["scenes"] if s.get("texte")][:12]
    except Exception:
        return "Script impossible (IA indisponible ou réponse illisible). Réessaie dans un moment."
    title = plan.get("titre") or subject[:40]
    ff = _ffmpeg()
    work = ROOT / "Videos" / f"_travail-{int(time.time())}"
    work.mkdir(parents=True, exist_ok=True)
    font = next((f for f in FONTS if pathlib.Path(f).exists()), None)
    if font:
        shutil.copy(font, work / "font.ttf")
    parts, fails = [], 0
    for i, sc in enumerate(scenes):
        out = creator.generate_image(sc.get("image") or sc["texte"], "story" if fmt == "story" else fmt)
        m = re.search(r"Image créée[^:]*: (.+?)\n", out + "\n")
        img = pathlib.Path(m.group(1).strip()) if m else None
        if not img or not img.exists():
            fails += 1
            continue
        audio = vmod.tts(sc["texte"], voice or None)
        dur = (_duration(ff, audio) + 0.35) if audio else max(3.0, len(sc["texte"].split()) / 2.6)
        (work / f"t{i}.txt").write_text("\n".join(textwrap.wrap(sc["texte"], 26 if W < H else 42)), encoding="utf-8")
        frames = int(dur * 30)
        zoom = f"zoompan=z='min(zoom+0.0007,1.15)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={W}x{H}:fps=30"
        sub = (f",drawtext=fontfile=font.ttf:textfile=t{i}.txt:fontcolor=white:fontsize={int(W / 17)}:line_spacing=12:"
               f"borderw=5:bordercolor=black@0.85:x=(w-text_w)/2:y=h*0.70") if font else ""
        vf = f"scale={W * 2}:{H * 2}:force_original_aspect_ratio=increase,crop={W * 2}:{H * 2},{zoom}{sub},fade=t=in:st=0:d=0.25,format=yuv420p"
        args = [ff, "-y", "-loop", "1", "-i", str(img)] + (["-i", str(audio)] if audio else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"])
        args += ["-vf", vf, "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-r", "30",
                 "-c:a", "aac", "-ar", "44100", "-ac", "2", "-shortest", f"p{i}.mp4"]
        try:
            _run(args, work)
            parts.append(f"p{i}.mp4")
        except Exception as e:
            fails += 1
            last = str(e)
    if not parts:
        return f"Vidéo impossible : aucune scène montée ({locals().get('last', 'images indisponibles')})."
    (work / "liste.txt").write_text("".join(f"file '{p}'\n" for p in parts), encoding="utf-8")
    dest = ROOT / "Videos" / f"{_slug(title)}.mp4"
    if dest.exists():
        dest = dest.with_name(f"{dest.stem}-{time.strftime('%H%M%S')}.mp4")
    if music and pathlib.Path(music).exists():
        _run([ff, "-y", "-f", "concat", "-safe", "0", "-i", "liste.txt", "-stream_loop", "-1", "-i", str(music), "-filter_complex",
              "[1:a]volume=0.12[m];[0:a][m]amix=inputs=2:duration=first[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy",
              "-c:a", "aac", str(dest)], work)
    else:
        _run([ff, "-y", "-f", "concat", "-safe", "0", "-i", "liste.txt", "-c", "copy", "-movflags", "+faststart", str(dest)], work)
    shutil.rmtree(work, ignore_errors=True)
    total = _duration(ff, dest)
    return (f"Vidéo créée : {dest} ({len(parts)} scènes, {total:.0f} s, {W}x{H})" + (f", {fails} scène(s) sautée(s)" if fails else "")
            + f"\nTitre : {title}\n(lien téléphone : /api/doc/Videos/{dest.name})")


def screen_record(seconds: int = 30, fps: int = 20):
    """Filme l'écran du PC (tutoriel, bug à montrer, partie de jeu) en MP4, en arrière-plan."""
    import os, threading
    if os.name != "nt":
        return "Disponible seulement sur le PC Windows."
    sec = max(3, min(int(seconds or 30), 1800))
    ff = _ffmpeg()
    dest = ROOT / "Videos" / f"ecran-{time.strftime('%Y%m%d-%H%M%S')}.mp4"
    dest.parent.mkdir(parents=True, exist_ok=True)

    def go():
        subprocess.run([ff, "-y", "-f", "gdigrab", "-framerate", str(max(5, min(int(fps or 20), 30))), "-i", "desktop", "-t", str(sec),
                        "-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28",
                        "-pix_fmt", "yuv420p", str(dest)], capture_output=True, timeout=sec + 120, creationflags=NOWIN)
        try:
            import wake
            wake.push("notice", text=f"Enregistrement d'écran terminé : {dest.name}")
        except Exception:
            pass
    threading.Thread(target=go, daemon=True).start()
    return f"Enregistrement de l'écran lancé pour {sec} s → {dest}\n(lien téléphone : /api/doc/Videos/{dest.name})"


S = {"type": "string"}
SPECS = [
    ("screen_record", "Filme l'écran du PC en vidéo MP4 pendant N secondes (tutoriel, bug, jeu) ; Documents\\Jarvis\\Videos.",
     {"type": "object", "properties": {"seconds": {"type": "integer"}, "fps": {"type": "integer"}}}),
    ("create_video", "Crée une vidéo courte complète (TikTok, Reels, Shorts, pub, présentation) : script IA, images IA par scène, voix off, "
     "zoom animé, sous-titres incrustés. format = story (vertical 9:16) | portrait | paysage | carre ; seconds 10-90 ; "
     "voice = voix précise facultative ; music = chemin d'un MP3 facultatif. Prend 1 à 5 minutes.",
     {"type": "object", "properties": {"subject": S, "seconds": {"type": "integer"}, "format": S, "voice": S, "music": S},
      "required": ["subject"]}),
]
FUNCS = {"create_video": create_video, "screen_record": screen_record}
DANGEROUS = set()
