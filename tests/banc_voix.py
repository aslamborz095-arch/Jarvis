"""Banc d'essai : Whisper tiny/base/small et Parakeet v3 (int8) sur des phrases françaises, voix claire puis bruitée. 2 cœurs, comme sur le PC."""
import os, pathlib, re, sys, time, unicodedata
sys.path.insert(0, str(pathlib.Path(__file__).parent.parent))
import numpy as np, psutil, stt, voice
PH = ["Hey Jarvis.", "Hey Jarvis, quelle heure est-il ?", "Hey Jarvis, mets le son à quarante.", "Rappelle-moi demain à neuf heures d'appeler le garage.", "Ouvre YouTube et lance Spotify.",
      "Quel temps fait-il à Genève ?", "Combien font cent francs suisses en euros ?", "Oui.", "Non merci.", "Arrête la musique.", "Envoie un message à maman : j'arrive dans dix minutes.",
      "Ajoute du lait et des œufs à ma liste de courses.", "Verrouille l'ordinateur.", "Cherche le prix d'une imprimante Bambu Lab sur AliExpress."]
NON = ["J'arrive tout de suite.", "Le service commence à vingt heures.", "Tu as vu le jardin ce matin ?", "Bonsoir à tous, voici les titres de l'actualité."]
VO = ["fr-FR-HenriNeural", "fr-FR-DeniseNeural", "fr-FR-RemyMultilingualNeural"]
NUM = {"quarante": "40", "neuf heures": "9h", "cent": "100", "dix": "10", "vingt heures": "20h"}


def norm(t):
    t = unicodedata.normalize("NFKD", t.lower().replace("œ", "oe")).encode("ascii", "ignore").decode()
    for a, b in NUM.items():
        t = re.sub(rf"\b{a}\b", b, t)
    return re.findall(r"[a-z0-9]+", re.sub(r"(\d) ?h(?:eures?)?\b", r"\1h", t))


def wer(a, b):
    a, b = norm(a), norm(b); d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[-1], len(a)


r = np.random.default_rng(3); sons = []
for i, p in enumerate(PH + NON):
    a = stt.load_audio(voice.tts(p, VO[i % 3])) * 0.3
    sons.append((p, a, np.clip(a + r.normal(0, 0.018, len(a)), -1, 1).astype(np.float32)))
ram = lambda: psutil.Process().memory_info().rss // 2**20


def whisper(n):
    from faster_whisper import WhisperModel
    m = WhisperModel(n, device="cpu", compute_type="int8", cpu_threads=2)
    return lambda a: " ".join(s.text for s in m.transcribe(a, language="fr", beam_size=1, temperature=0.0, without_timestamps=True)[0]).strip()


def parakeet(q):
    import onnx_asr, onnxruntime as ort
    o = ort.SessionOptions(); o.intra_op_num_threads = 2; o.inter_op_num_threads = 1
    m = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v3", quantization=q, sess_options=o, providers=["CPUExecutionProvider"])
    return lambda a: m.recognize(a, sample_rate=16000)



def para_ram(arene):
    import onnx_asr, onnxruntime as ort
    o = ort.SessionOptions(); o.intra_op_num_threads, o.inter_op_num_threads = 2, 1
    o.add_session_config_entry("session.intra_op.allow_spinning", "0")
    if not arene:
        o.enable_cpu_mem_arena = False; o.enable_mem_pattern = False
    m = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v3", quantization="int8", sess_options=o, providers=["CPUExecutionProvider"])
    return lambda a: m.recognize(a, sample_rate=16000)


import psutil, sys as _s
if len(_s.argv) > 1:
    p = psutil.Process(); mo = lambda: f"rss {p.memory_info().rss / 2**20:.0f} privee {p.memory_info().private / 2**20:.0f}"
    import numpy as np
    print("depart", mo()); go = para_ram(_s.argv[1] == "avec"); print("charge", mo())
    for d in (1, 3, 8, 20, 3, 8, 3, 3):
        x = np.tile(sons[0][1], 20)[:16000 * d].astype(np.float32); t = time.time(); r = go(x); print(f"{d:>3} s : {time.time() - t:.2f} s", mo(), str(r)[:40])
else:
    import subprocess
    for a in ("avec", "sans"):
        print("=== arene", a, flush=True); subprocess.run([_s.executable, __file__, a])
