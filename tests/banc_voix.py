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


for nom, f in (("whisper tiny", lambda: whisper("tiny")), ("whisper base", lambda: whisper("base")), ("whisper small", lambda: whisper("small")), ("parakeet v3 int8", lambda: parakeet("int8"))):
    try:
        m0 = ram(); t = time.time(); go = f(); go(sons[0][1]); charge = time.time() - t
        for k, lab in ((1, "clair"), (2, "bruité")):
            e = n = 0; ts = []; txt = []
            for s in sons:
                t = time.time(); x = go(s[k]); ts.append(time.time() - t); a, b = wer(s[0], x); e += a; n += b; txt.append(x)
            print(f"### {nom} {lab} : {100 * e / n:.0f} % d'erreurs, {np.mean(ts):.2f} s en moyenne, max {max(ts):.2f} s, chargement {charge:.0f} s, mémoire +{ram() - m0} Mo", flush=True)
            print("   ", " | ".join(txt), flush=True)
    except Exception as ex:
        print("###", nom, "échec :", type(ex).__name__, str(ex)[:300], flush=True)
