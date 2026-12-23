"""Reconnaissance vocale : Whisper large-v3-turbo en ligne (Groq, gratuit, qualité de référence),
secours local faster-whisper (hors ligne)."""
import os, re, threading

_model = None
_lock = threading.Lock()
# Noms propres seulement : une liste de verbes (« Ouvre, lance, envoie, cherche… ») ressortait telle quelle sur un son flou, et Jarvis y répondait
PROMPT = "Jarvis, Spotify, YouTube, WhatsApp, Bambu Lab, SSIAP."
JUNK = re.compile(r"sous-?titr|radio-canada|amara\.org|merci d.avoir regard|abonnez|♪|ouvre, lance|lance, (?:mets, )?envoie, cherche", re.I)


LAST = {"models": ["whisper-large-v3-turbo", "whisper-large-v3"], "engine": "", "error": "", "pause": 0}   # état, visible dans /api/status


def _words(t):
    return re.findall(r"\w+", t.lower())


def clean(text):
    """Texte inventé par Whisper sur du bruit (amorce recopiée, phrase en boucle, génériques) → « »."""
    text = (text or "").strip()
    w = _words(text)
    if not w or JUNK.search(text):
        return ""
    p = _words(PROMPT)
    if len(w) >= 3 and any(w[i:i + 3] == p[j:j + 3] for i in range(len(w) - 2) for j in range(len(p) - 2)):
        return ""
    for n in range(2, min(12, len(w) // 2) + 1):   # même suite de mots répétée d'affilée
        for i in range(len(w) - 2 * n + 1):
            k = 1
            while w[i + k * n:i + (k + 1) * n] == w[i:i + n]:
                k += 1
            if k >= 3 or (k == 2 and n >= 4):
                return ""
    if len(w) >= 5 and max(w.count(x) for x in set(w)) > 0.6 * len(w):
        return ""
    return text


def has_speech(audio, threshold=0.4, ms=200):
    """Vraie voix dans l'extrait (float32 16 kHz) ? Vrai aussi si le détecteur est indisponible."""
    import numpy as np
    try:
        from faster_whisper.vad import get_speech_timestamps, VadOptions
        pk = float(np.abs(audio).max()) if audio.size else 0
        if pk < 1e-4:
            return False
        a = np.pad(audio * min(0.9 / pk, 40.0), 4000)
        return bool(get_speech_timestamps(a.astype(np.float32), VadOptions(threshold=threshold, min_speech_duration_ms=ms)))
    except Exception:
        return True


LANG = "fr"   # None = langue détectée automatiquement (mode interprète)

def _groq(path, prompt=True):
    import httpx, providers
    g = next((p for p in providers.available() if p["id"] == "groq"), None)
    key = g["key"] if g else os.getenv("GROQ_API_KEY")
    if not key:
        return None
    import time
    if time.time() < LAST["pause"]:
        return None
    for model in list(LAST["models"]):
        with open(path, "rb") as f:
            r = httpx.post("https://api.groq.com/openai/v1/audio/transcriptions", timeout=60,
                           headers={"Authorization": f"Bearer {key}"},
                           files={"file": (os.path.basename(path), f)},
                           data={"model": model, **({"language": LANG} if LANG else {}), **({"prompt": PROMPT} if LANG and prompt else {}),
                                 "temperature": "0", "response_format": "verbose_json"})
        if r.status_code == 200:
            j = r.json()
            segs = [s for s in j.get("segments") or [] if not (s.get("no_speech_prob", 0) > 0.6 and s.get("avg_logprob", 0) < -0.6)
                    and s.get("avg_logprob", 0) > -1.3 and s.get("compression_ratio", 1) < 2.6]
            LAST.update(engine=model, error="")
            return " ".join(s.get("text", "").strip() for s in segs).strip() if j.get("segments") else j.get("text", "").strip()
        LAST["error"] = f"{model} {r.status_code} : {r.text[:200]}"
        print(f"[stt] groq {LAST['error']}", flush=True)
        if r.status_code == 429:      # quota : on passe en local sans réessayer à chaque phrase
            LAST["pause"] = time.time() + 60
            return None
        if r.status_code in (404, 400) and "model" in r.text.lower():
            LAST["models"] = [m for m in LAST["models"] if m != model]
        elif r.status_code != 400:
            return None
    if not LAST["models"]:            # modèles retirés par Groq : on cherche les nouveaux
        LAST["pause"] = time.time() + 600
        try:
            ids = [m["id"] for m in httpx.get("https://api.groq.com/openai/v1/models", headers={"Authorization": f"Bearer {key}"}, timeout=15).json()["data"]]
            LAST["models"] = sorted((i for i in ids if "whisper" in i), key=lambda i: "turbo" not in i)
            print(f"[stt] modèles vocaux Groq : {LAST['models']}", flush=True)
            if LAST["models"]:
                LAST["pause"] = 0
        except Exception:
            pass
    return None


def load_audio(path):
    """Audio → float32 mono 16 kHz par FFmpeg (le lecteur de faster-whisper casse avec les versions récentes de PyAV)."""
    import subprocess
    import numpy as np, videomaker
    r = subprocess.run([videomaker._ffmpeg(), "-nostdin", "-loglevel", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                       capture_output=True, timeout=600, creationflags=videomaker.NOWIN)
    if r.returncode:
        raise RuntimeError("audio illisible : " + r.stderr.decode("utf-8", "replace")[-200:])
    return np.frombuffer(r.stdout, np.int16).astype(np.float32) / 32768.0


def _local(path):
    global _model
    with _lock:
        if _model is None:
            from faster_whisper import WhisperModel
            _model = WhisperModel(os.getenv("WHISPER_MODEL", "small"), device="auto", compute_type="int8")
        import numpy as np
        audio = load_audio(path)
        peak = float(np.abs(audio).max()) if audio.size else 0
        if peak > 1e-4:
            audio = audio * min(0.9 / peak, 30.0)      # micro faible : on remonte le volume
        segs, _ = _model.transcribe(audio, language=LANG, beam_size=5, initial_prompt=PROMPT if LANG else None, vad_filter=True,
                                    vad_parameters={"threshold": 0.3, "min_silence_duration_ms": 400})
        return " ".join(s.text for s in segs if s.avg_logprob > -1.3).strip()


def transcribe(path, prompt=True):
    """Texte dit dans le fichier ; « » si personne ne parle ou si c'est incompréhensible (jamais de phrase inventée)."""
    try:
        if not has_speech(load_audio(path)):
            return ""
    except Exception as e:
        print(f"[stt] {str(e)[:160]}", flush=True)
        return ""              # fichier vide ou illisible
    for p in ((True, False) if prompt else (False,)):   # résultat inventé avec l'amorce : 2e essai sans elle
        try:
            t = _groq(path, p)
        except Exception as e:
            LAST["error"] = f"{type(e).__name__} {str(e)[:120]}"
            print(f"[stt] {LAST['error']}", flush=True)
            t = None
        if t is None:          # hors ligne ou quota : cerveau local
            LAST["engine"] = "local"
            return clean(_local(path))
        if clean(t):
            return clean(t)
    return ""


_tiny = None


def quick(pcm16):
    """Transcription éclair (modèle tiny, local) d'un court extrait int16 16 kHz — pour repérer « Jarvis »."""
    global _tiny
    import numpy as np
    with _lock:
        if _tiny is None:
            from faster_whisper import WhisperModel
            _tiny = WhisperModel("tiny", device="cpu", compute_type="int8", cpu_threads=2)
        a = pcm16.astype(np.float32) / 32768.0
        pk = float(np.abs(a).max()) or 1.0
        a = a * min(0.9 / pk, 40.0)
        if a.size >= 4000 and not has_speech(a, 0.35, 120):   # bruit, clavier, moteur : pas de Whisper
            return ""
        # une seule passe : sans temperature=0, Whisper recommençait jusqu'à 6 fois sur un son flou (2 cœurs occupés en continu)
        segs, _ = _tiny.transcribe(a, language="fr", beam_size=1, initial_prompt="Jarvis, Hey Jarvis.", temperature=0.0, max_new_tokens=24,
                                   condition_on_previous_text=False, without_timestamps=True)
        segs = [s for s in segs if s.avg_logprob > -1.2 and s.no_speech_prob < 0.8]
        t = " ".join(s.text for s in segs).strip()
        return "" if t.lower().count("jarvis") >= 3 else t   # « Hey Jarvis, Hey Jarvis, Hey Jarvis » = phrase d'amorce répétée, inventée
