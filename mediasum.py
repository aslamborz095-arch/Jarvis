"""Résumé et transcription de vidéos et d'audios.

media_summarize : lien YouTube (sous-titres officiels ou auto), fichier audio/vidéo du PC (réunion, mémo vocal, cours, podcast)
→ transcription (Whisper Groq gratuit, découpé par tranches de 10 min ; secours Whisper local) → résumé, points clés,
ou réponse à une question. Transcription complète enregistrée dans Documents\\Jarvis\\Transcriptions.
"""
import os, pathlib, re, subprocess, tempfile, time

ROOT = pathlib.Path.home() / "Documents" / "Jarvis" / "Transcriptions"
NOWIN = 0x08000000 if os.name == "nt" else 0
YT = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?v=|shorts/|live/|embed/))([\w-]{11})")


def _youtube(vid):
    import devices
    yta = devices._need("youtube_transcript_api", "youtube-transcript-api")
    api = yta.YouTubeTranscriptApi()
    try:
        tl = api.list(vid)
        try:
            t = tl.find_transcript(["fr", "en"])
        except Exception:
            t = next(iter(tl))
        parts = t.fetch()
        lang = t.language_code
    except AttributeError:   # anciennes versions de la bibliothèque
        parts = yta.YouTubeTranscriptApi.get_transcript(vid, languages=["fr", "en"])
        lang = "?"
    txt = " ".join((getattr(p, "text", None) or p["text"]).replace("\n", " ") for p in parts)
    return txt, lang


def _groq_file(path):
    import httpx, providers
    g = next((p for p in providers.available() if p["id"] == "groq"), None)
    key = g["key"] if g else os.getenv("GROQ_API_KEY")
    if not key:
        return None
    with open(path, "rb") as f:
        r = httpx.post("https://api.groq.com/openai/v1/audio/transcriptions", timeout=300, headers={"Authorization": f"Bearer {key}"},
                       files={"file": (os.path.basename(path), f)}, data={"model": "whisper-large-v3-turbo", "temperature": "0"})
    return r.json().get("text", "").strip() if r.status_code == 200 else None


def _local_file(path):
    import videomaker, stt
    ff = videomaker._ffmpeg()
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-media-"))
    subprocess.run([ff, "-y", "-i", str(path), "-vn", "-ac", "1", "-ar", "16000", "-b:a", "32k", "-f", "segment",
                    "-segment_time", "600", str(tmp / "part%03d.mp3")], capture_output=True, timeout=1800, creationflags=NOWIN)
    parts = sorted(tmp.glob("part*.mp3"))
    if not parts:
        return None
    out = []
    for p in parts:
        t = _groq_file(p)
        if t is None:   # quota ou hors ligne : Whisper local (plus lent)
            wav = p.with_suffix(".wav")
            subprocess.run([ff, "-y", "-i", str(p), "-ac", "1", "-ar", "16000", str(wav)], capture_output=True, creationflags=NOWIN)
            old = stt.LANG
            stt.LANG = None
            try:
                t = stt.transcribe(str(wav)) or ""
            finally:
                stt.LANG = old
        out.append(t)
    for p in tmp.glob("*"):
        p.unlink(missing_ok=True)
    tmp.rmdir()
    return " ".join(out)


def media_summarize(source: str, question: str = "", mode: str = "resume"):
    src = (source or "").strip().strip('"')
    m = YT.search(src)
    try:
        if m:
            text, lang = _youtube(m.group(1))
            label = f"YouTube {m.group(1)}"
        else:
            p = pathlib.Path(os.path.expandvars(os.path.expanduser(src)))
            if not p.exists():
                return "Fichier introuvable. Donne un lien YouTube ou le chemin d'un fichier audio/vidéo (find_files pour le chercher)."
            text, label = _local_file(p), p.name
    except Exception as e:
        return f"Transcription impossible : {type(e).__name__} {str(e)[:200]} (vidéo sans sous-titres ? essaie avec le fichier)."
    if not text:
        return "Transcription vide (pas de parole détectée, ou IA de transcription indisponible)."
    ROOT.mkdir(parents=True, exist_ok=True)
    import creator
    f = ROOT / f"{creator._slug(label)}-{time.strftime('%Y%m%d-%H%M')}.txt"
    f.write_text(text, encoding="utf-8")
    if mode == "transcription":
        return f"Transcription ({len(text.split())} mots) : {f}\n{text[:3000]}"
    import evolve
    ask = (f"Réponds à cette question à partir de la transcription : {question}" if question else
           "Fais un résumé clair en français : 1 phrase d'idée générale, puis 5 à 10 points clés, puis les actions ou conseils concrets s'il y en a.")
    miss, body = 0, text
    if len(text) > 14000:   # trop long pour les IA gratuites en une fois : notes par partie, puis synthèse
        step = max(12000, len(text) // 14 + 1)
        parts, notes = [text[i:i + step] for i in range(0, len(text), step)], []
        for i, part in enumerate(parts):
            n = evolve._llm((f"Relève tout ce qui aide à répondre à « {question} »" if question else "Note les idées, faits, chiffres et conseils importants") +
                            f", en français, 8 points courts au plus, sans rien inventer. Partie {i + 1}/{len(parts)} :\n{part}", 700, fast=True) or ""
            miss += not n.strip()
            notes.append(f"[Partie {i + 1}] {n.strip()}")
        if miss == len(parts):
            return f"Résumé impossible pour l'instant (IA indisponibles). Transcription complète : {f}"
        body = "\n".join(notes)
    out = (evolve._llm(f"{ask}\nTranscription ({label}) :\n{body}", 1800, fast=False) or "").strip()
    if not out:
        return f"Résumé impossible pour l'instant (IA indisponibles). Transcription complète : {f}"
    more = f" ({miss} partie(s) non résumée(s), IA indisponible)" if miss else ""
    return f"{out}\n\nTranscription complète : {f}{more}"


S = {"type": "string"}
SPECS = [
    ("media_summarize", "Résume une vidéo YouTube (lien) ou un fichier audio/vidéo du PC (réunion, mémo vocal, cours, podcast), "
     "ou répond à une question sur son contenu. mode = resume | transcription. Toute langue.",
     {"type": "object", "properties": {"source": S, "question": S, "mode": S}, "required": ["source"]}),
]
FUNCS = {"media_summarize": media_summarize}
DANGEROUS = set()
