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
"gros": "l'idée en 1 à 4 mots, à afficher en très grand", "image": "description visuelle précise de la scène, sans texte, sans personne réelle ni marque"}}]}}
N'invente aucun chiffre, prix, coordonnée ni témoignage : seulement ceux du sujet. Pas de repère entre crochets."""

# Décor de chaque scène : formes franches, deux couleurs, jamais deux fois le même à la suite
COULEURS = {"sport": ("101210", "C6F04A", "FFFFFF"), "nuit": ("0C1420", "5CC8F2", "FFFFFF"), "papier": ("F3EBDD", "A4452C", "241D16"), "vif": ("E5383B", "FFD23F", "FFFFFF"), "foret": ("123024", "E8B45E", "FFFFFF")}
DECORS = ("<circle cx='{w}' cy='{b}' r='{r}' fill='{a}'/>", "<path d='M0 {h}L{w} {m}V{h}Z' fill='{a}'/>", "<circle cx='{cx}' cy='{m2}' r='{r2}' fill='none' stroke='{a}' stroke-width='{e}'/>",
          "<rect x='0' y='{m}' width='{w}' height='{h}' fill='{a}'/>", "<path d='M{w} 0L{c} 0L{w} {m3}Z' fill='{a}'/><rect x='{ma}' y='{bas}' width='{c}' height='{f}' fill='{a}'/>",
          "<g stroke='{a}' stroke-width='{f}'><path d='M0 {t1}H{w}M0 {t2}H{w}M0 {t3}H{w}'/></g>")


def _planches(work, scenes, W, H, theme):
    """Fonds et textes de toutes les scènes, dessinés en une fois par Edge ou Chrome puis découpés. Renvoie le nombre de scènes prêtes."""
    import html as h, studio
    from PIL import Image
    nav = studio.navigateur()
    if not nav:
        return 0
    fond, acc, enc = ("#" + x for x in COULEURS.get(theme, COULEURS["sport"]))
    v = dict(w=W, h=H, a=acc, b=int(H * .08), r=int(min(W, H) * .34), m=int(H * .62), c=W // 2, cx=int(W * .8), m2=int(H * .62), r2=int(min(W, H) * .24), e=int(min(W, H) * .07), m3=int(H * .19), ma=int(W * .08), bas=int(H * .9), f=max(6, W // 130),
             t1=int(H * .1), t2=int(H * .115), t3=int(H * .13))
    n = len(scenes)
    txt = ""
    for i, s in enumerate(scenes):
        g = h.escape(re.sub(r"[\[\]*_]", "", str(s.get("gros") or " ".join(str(s["texte"]).split()[:3]))).upper())
        g = re.sub(r" (?=[?!:»])", "\u00a0", g)      # le « ? » ne reste jamais seul sur sa ligne
        txt += (f"<section style='top:{i * H}px'><b style='font-size:{int(min(W * .23, H * .17 if W > H else H * .13))}px'>{g}</b><p>{h.escape(str(s['texte']))}</p></section>")
    css = (f"*{{margin:0;box-sizing:border-box}}html,body{{width:{W}px;height:{H * n}px;overflow:hidden}}section{{position:absolute;left:0;width:{W}px;height:{H}px;overflow:hidden}}svg{{display:block}}"
           f"b{{position:absolute;left:8%;right:{'24%' if W > H else '8%'};top:{'20%' if W > H else '27%'};color:{enc};font-family:'Bahnschrift','Segoe UI Black','Arial Black',Impact,sans-serif;font-weight:800;line-height:1.02;letter-spacing:-.01em;text-wrap:balance}}"
           f"p{{position:absolute;left:8%;right:8%;bottom:{'9%' if W > H else '19%'};padding:.55em .75em;border-radius:.35em;background:{'rgba(0,0,0,.72)'};color:#fff;font:600 {int(W * (.028 if W > H else .05))}px/1.32 'Segoe UI',Arial,sans-serif;text-wrap:balance}}")
    decor = "".join(f"<section style='top:{i * H}px;background:{fond}'><svg width={W} height={H}>{DECORS[i % len(DECORS)].format(**v)}</svg></section>" for i in range(n))
    for nom, corps in (("fond", decor), ("texte", txt)):
        (work / f"{nom}.html").write_text(f"<!DOCTYPE html><meta charset=utf-8><style>{css}</style><body>{corps}<script>document.querySelectorAll('b').forEach(b=>{{let t=parseFloat(b.style.fontSize);while(t>40&&(b.scrollWidth>b.clientWidth+1||b.offsetHeight>{int(H * (.36 if W > H else .3))}))b.style.fontSize=(t-=4)+'px'}})</script>", encoding="utf-8")
        studio._ouvre(nav, work, f"--window-size={W},{H * n}", "--force-device-scale-factor=1", "--default-background-color=00000000", f"--screenshot={work / (nom + '.png')}", (work / f"{nom}.html").as_uri(), limite=90)
        if not (work / f"{nom}.png").is_file():
            return 0
        im = Image.open(work / f"{nom}.png")
        if im.size != (W, H * n):
            return 0
        for i in range(n):
            im.crop((0, i * H, W, (i + 1) * H)).save(work / f"{nom}{i}.png")
    return n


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


def _etape(x):
    import studio
    studio._etape(x)


def _slug(s):
    import creator
    return creator._slug(s)


def create_video(subject: str, seconds: int = 30, format: str = "story", voice: str = "", music: str = "", style: str = "graphique", theme: str = ""):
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
    parts, fails, planches = [], 0, 0
    if not (style or "").startswith("image"):
        try:
            _etape("DESSIN DES SCÈNES")
            planches = _planches(work, scenes, W, H, theme if theme in COULEURS else ("sport" if re.search(r"(?i)sport|lutte|boxe|mma|coach|muscu", subject) else "nuit"))
        except Exception as e:
            print(f"[video] planches : {type(e).__name__} {str(e)[:120]}", flush=True)
    for i, sc in enumerate(scenes):
        if planches:
            _etape(f"MONTAGE {i + 1} / {len(scenes)}")
            audio = vmod.tts(sc["texte"], voice or None)
            dur = (_duration(ff, audio) + 0.4) if audio else max(3.0, len(sc["texte"].split()) / 2.6)
            args = [ff, "-y", "-loop", "1", "-framerate", "30", "-i", f"fond{i}.png", "-loop", "1", "-framerate", "30", "-i", f"texte{i}.png"] + (["-i", str(audio)] if audio else ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo"])
            sens = "-" if i % 2 else ""
            args += ["-filter_complex", f"[0:v]scale={int(W * 1.12) // 2 * 2}:-2,crop={W}:{H}:x='(iw-{W})*(0.5+{sens}0.45*(2*t/{dur:.2f}-1))':y='(ih-{H})/2'[f];[1:v]format=rgba,fade=t=in:st=0.05:d=0.35:alpha=1[t];"
                     f"[f][t]overlay=x=0:y='{H // 22}*exp(-9*t)':eval=frame,fade=t=in:st=0:d=0.18,format=yuv420p[v]", "-map", "[v]", "-map", "2:a", "-t", f"{dur:.2f}",
                     "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-r", "30", "-c:a", "aac", "-ar", "44100", "-ac", "2", f"p{i}.mp4"]
            try:
                _run(args, work); parts.append(f"p{i}.mp4")
            except Exception as e:
                fails += 1; last = str(e)
            continue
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
    try:      # vignette et vrai titre pour l'interface
        import studio
        studio.APERCUS.mkdir(parents=True, exist_ok=True)
        _run([ff, "-y", "-ss", "1", "-i", str(dest), "-frames:v", "1", "-vf", "scale=540:-2", str(studio.APERCUS / f"{dest.stem}.png")], dest.parent)
        (studio.APERCUS / f"{dest.stem}.titre").write_text(str(title), encoding="utf-8")
    except Exception as e:
        print(f"[video] vignette : {type(e).__name__} {str(e)[:100]}", flush=True)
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
    ("create_video", "Crée une vidéo courte complète (TikTok, Reels, Shorts, pub, présentation) : script IA, scènes animées, voix off, "
     "sous-titres. style = graphique (défaut : typographie et formes animées, net) | images (illustrations par IA, qualité inégale). theme facultatif : sport, nuit, papier, vif, foret. format = story (vertical 9:16) | portrait | paysage | carre ; seconds 10-90 ; "
     "voice = voix précise facultative ; music = chemin d'un MP3 facultatif. Prend 1 à 5 minutes.",
     {"type": "object", "properties": {"subject": S, "seconds": {"type": "integer"}, "format": S, "voice": S, "music": S, "style": S, "theme": S},
      "required": ["subject"]}),
]
FUNCS = {"create_video": create_video, "screen_record": screen_record}
DANGEROUS = set()
