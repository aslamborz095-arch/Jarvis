"""Livres audio et lecture à voix haute.

audiobook_create : transforme un document (roman, ebook, PDF, Word, texte) en livre audio MP3 avec une voix neuronale gratuite,
par chapitres (un MP3 par chapitre si le texte a des titres « Chapitre … »), en arrière-plan. Documents\\Jarvis\\Audio.
Voix au choix : voix de Jarvis, ou une voix française d'homme / de femme (narration).
"""
import os, pathlib, re, subprocess, threading, time

ROOT = pathlib.Path.home() / "Documents" / "Jarvis" / "Audio"
NOWIN = 0x08000000 if os.name == "nt" else 0
VOICES = {"homme": "fr-FR-HenriNeural", "femme": "fr-FR-DeniseNeural", "narrateur": "fr-FR-RemyMultilingualNeural",
          "narratrice": "fr-FR-VivienneMultilingualNeural", "jeune": "fr-FR-EloiseNeural"}
JOBS = {}


def _chapters(text):
    parts = re.split(r"\n\s*((?:chapitre|chapter|partie|prologue|épilogue|epilogue)\b[^\n]{0,80})\n", text, flags=re.I)
    if len(parts) < 3:
        return [("Livre", text)]
    out = [("Début", parts[0])] if parts[0].strip() else []
    for i in range(1, len(parts) - 1, 2):
        out.append((parts[i].strip(), parts[i] + ".\n" + parts[i + 1]))
    return out


def _chunks(t, size=1400):
    """Morceaux ≤ 1 400 caractères : la voix en lit 1 500 au plus, le reste serait perdu (c'était le cas à 2 500)."""
    import textwrap
    sents, cur, out = [], "", []
    for s in re.split(r"(?<=[.!?…])\s+", t):
        sents += textwrap.wrap(s, size, break_long_words=True) if len(s) > size else [s]
    for s in sents:
        if len(cur) + len(s) > size and cur:
            out.append(cur); cur = ""
        cur += s + " "
    if cur.strip():
        out.append(cur)
    return out


def _work(job, chapters, voice):
    import voice as vmod, videomaker, creator
    ff = videomaker._ffmpeg()
    made = []
    for ci, (title, body) in enumerate(chapters):
        parts = []
        for ch in _chunks(body):
            if not re.search(r"\w", ch):
                job["done"] += 1
                continue
            f = None
            for wait in (0, 5, 30, 120):   # coupure réseau : on insiste au lieu de sauter un passage
                time.sleep(wait)
                f = vmod.tts(ch.strip(), voice)
                if f:
                    break
            if f:
                parts.append(f)
            else:
                job["lost"] = job.get("lost", 0) + 1
            job["done"] += 1
        if not parts:
            continue
        lst = ROOT / f"_liste-{int(time.time())}.txt"
        lst.write_text("".join(f"file '{pathlib.Path(p).as_posix()}'\n" for p in parts), encoding="utf-8")
        out = job["dir"] / f"{ci + 1:02d} - {creator._slug(title)[:40]}.mp3"
        subprocess.run([ff, "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c:a", "libmp3lame", "-b:a", "96k",
                        "-metadata", f"title={title}", "-metadata", f"album={job['name']}", "-metadata", f"track={ci + 1}", str(out)],
                       capture_output=True, timeout=1800, creationflags=NOWIN)
        lst.unlink(missing_ok=True)
        if out.exists():
            made.append(out.name)
            for p in set(parts):   # morceaux temporaires du cache vocal : on libère la place
                try:
                    pathlib.Path(p).unlink()
                except Exception:
                    pass
    job.update(state="terminé", files=made)
    try:
        import wake, phone
        msg = f"Livre audio « {job['name']} » terminé : {len(made)} fichier(s) dans {job['dir']}."
        if job.get("lost"):
            msg += f" Attention : {job['lost']} passage(s) manquant(s) (voix indisponible), relance la création."
        wake.push("notice", text=msg)
        phone.notify_async(msg, "Livre audio")
    except Exception:
        pass


def audiobook_create(path: str, voice: str = "narrateur", title: str = ""):
    import docs, creator
    src = pathlib.Path(os.path.expandvars(os.path.expanduser(path.strip().strip('"'))))
    if not src.exists():
        return "Document introuvable (find_files pour le chercher)."
    text = docs.text_of(src, pages=2000) or ""
    if len(text.strip()) < 50:
        return "Pas assez de texte lisible dans ce document."
    v = VOICES.get((voice or "").lower(), voice or VOICES["narrateur"])
    if v.lower() in ("jarvis", "ta voix"):
        v = None
    chapters = _chapters(text)
    name = title or src.stem
    d = ROOT / creator._slug(name)[:50]
    d.mkdir(parents=True, exist_ok=True)
    total = sum(len(_chunks(b)) for _, b in chapters)
    job = {"name": name, "dir": d, "state": "en cours", "done": 0, "total": total, "files": []}
    JOBS[name] = job
    threading.Thread(target=_work, args=(job, chapters, v), daemon=True).start()
    minutes = len(text.split()) / 150
    return (f"Livre audio lancé : « {name} », {len(chapters)} partie(s), ~{minutes:.0f} min d'écoute, voix {v or 'de Jarvis'}. "
            f"Fabrication en arrière-plan (≈ {max(1, total // 12)} min) ; je préviens à la fin. Dossier : {d}")


def audiobook_status():
    if not JOBS:
        return "Aucun livre audio en cours."
    return "\n".join(f"- {j['name']} : {j['state']} ({j['done']}/{j['total']} morceaux)" + (f", {len(j['files'])} fichier(s)" if j["files"] else "")
                     for j in JOBS.values())


S = {"type": "string"}
SPECS = [
    ("audiobook_create", "Transforme un document (roman, ebook, PDF, Word) en livre audio MP3 par chapitres, voix neuronale gratuite "
     "(voice = narrateur | narratrice | homme | femme | jeune | jarvis), en arrière-plan.",
     {"type": "object", "properties": {"path": S, "voice": S, "title": S}, "required": ["path"]}),
    ("audiobook_status", "Avancement des livres audio en cours.", {"type": "object", "properties": {}}),
]
FUNCS = {"audiobook_create": audiobook_create, "audiobook_status": audiobook_status}
DANGEROUS = set()
