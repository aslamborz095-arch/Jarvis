"""Reconnaissance vocale : Whisper large-v3-turbo en ligne (Groq, gratuit, qualité de référence),
secours local faster-whisper (hors ligne)."""
import os, threading

_model = None
_lock = threading.Lock()
PROMPT = "Jarvis, assistant personnel. Ouvre, lance, mets, envoie, cherche, rappelle-moi, agenda, mail, téléphone, Spotify, YouTube, WhatsApp."


LANG = "fr"   # None = langue détectée automatiquement (mode interprète)

def _groq(path):
    import httpx, providers
    g = next((p for p in providers.available() if p["id"] == "groq"), None)
    key = g["key"] if g else os.getenv("GROQ_API_KEY")
    if not key:
        return None
    for model in ("whisper-large-v3-turbo", "whisper-large-v3"):
        with open(path, "rb") as f:
            r = httpx.post("https://api.groq.com/openai/v1/audio/transcriptions", timeout=60,
                           headers={"Authorization": f"Bearer {key}"},
                           files={"file": (os.path.basename(path), f)},
                           data={"model": model, **({"language": LANG, "prompt": PROMPT} if LANG else {}), "temperature": "0"})
        if r.status_code == 200:
            return r.json().get("text", "").strip()
        if r.status_code not in (400, 404):
            return None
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
        return " ".join(s.text for s in segs).strip()


def transcribe(path):
    try:
        t = _groq(path)
        if t:
            return t
    except Exception:
        pass
    return _local(path)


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
        try:   # pas de voix dans l'extrait (bruit, clavier, moteur) : pas de Whisper
            from faster_whisper.vad import get_speech_timestamps, VadOptions
            if a.size >= 4000 and not get_speech_timestamps(np.pad(a, 4000), VadOptions(threshold=0.35, min_speech_duration_ms=120)):
                return ""
        except Exception:
            pass
        # une seule passe : sans temperature=0, Whisper recommençait jusqu'à 6 fois sur un son flou (2 cœurs occupés en continu)
        segs, _ = _tiny.transcribe(a, language="fr", beam_size=1, initial_prompt="Jarvis, Hey Jarvis.", temperature=0.0, max_new_tokens=24,
                                   condition_on_previous_text=False, without_timestamps=True)
        segs = [s for s in segs if s.avg_logprob > -1.2 and s.no_speech_prob < 0.8]
        t = " ".join(s.text for s in segs).strip()
        return "" if t.lower().count("jarvis") >= 3 else t   # « Hey Jarvis, Hey Jarvis, Hey Jarvis » = phrase d'amorce répétée, inventée
