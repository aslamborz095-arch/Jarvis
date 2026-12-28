"""Mot d'éveil « Hey Jarvis » : écoute permanente du micro du PC, 100 % local.

Dis « Hey Jarvis » → bip → donne ton ordre → Jarvis répond à voix haute sur le PC.
"""
import os, re, time, wave, queue, tempfile, threading, subprocess, collections

import brain, stt

from collections import deque
TRACE = deque(maxlen=30)   # derniers réveils (en mémoire vive), lisibles dans /api/voix


def trace(kind, text="", **k):
    TRACE.append({"t": time.strftime("%H:%M:%S"), "etape": kind, "texte": (text or "")[:120], "moteur": stt.LAST["engine"], **k})


THRESHOLD = float(os.getenv("WAKE_THRESHOLD", "0.35"))
DEVICE = os.getenv("WAKE_DEVICE") or None   # nom ou numéro du micro (sinon micro par défaut)
STATE = {"enabled": False, "busy": False, "error": None, "level": 0.0, "score": 0.0, "device": None}
EVENTS = collections.deque(maxlen=60)
_counter = [0]
RATE, CHUNK = 16000, 1280  # 80 ms


def push(kind, **data):
    _counter[0] += 1
    if "id" in data:   # un id métier (mission…) ne doit jamais écraser le numéro d'évènement
        data["ref"] = data.pop("id")
    EVENTS.append({"id": _counter[0], "type": kind, **data})


NATIVE_POLL = [0.0]   # dernier passage de l'appli Android (notifications natives)


def events_after(i):
    return [e for e in EVENTS if isinstance(e.get("id"), int) and e["id"] > i]


def beep(freq=880, ms=120):
    try:
        import winsound
        winsound.Beep(freq, ms)
    except Exception:
        pass


def speak(text):
    import voice
    voice.speak_local(text)


_SENT = re.compile(r"^[\s\S]*?[.!?…:](?=\s)|^[\s\S]*?\n")
_MD = re.compile(r"\*\*|__|`+|^#+\s*|^\s*[-*•]\s+", re.M)
TOOL_FR = {"web_search": "RECHERCHE WEB", "fetch_url": "LECTURE PAGE", "deep_research": "RECHERCHE", "read_file": "LECTURE FICHIER",
           "python_run": "CALCUL", "create_document": "DOCUMENT", "document_edit": "RETOUCHE", "generate_image": "IMAGE", "create_webpage": "SITE",
           "memory_search": "MÉMOIRE", "skill_get_weather": "MÉTÉO", "weather_forecast": "MÉTÉO"}


class LiveSpeaker:
    """Réponse du mot d'éveil en direct : texte poussé à l'écran au fil de l'eau, voix qui démarre dès la 1re phrase.
    Les phrases arrivées pendant qu'il parle sont dites d'un bloc ensuite (moins de coupures entre phrases)."""

    def __init__(self):
        self.buf, self.said, self.spoken, self.done = "", 0, False, False
        self.cv = threading.Condition()
        self.last_push = 0.0
        self.th = threading.Thread(target=self._run, daemon=True)
        self.th.start()

    def event(self, ev):
        t = ev.get("t")
        with self.cv:
            if t == "delta":
                self.buf += ev["text"]
                self.cv.notify()
            elif t == "reset" and not self.spoken:
                self.buf, self.said = "", 0
            elif t == "tool":
                push("state", state="thinking", label=TOOL_FR.get(ev["name"], ev["name"].replace("_", " ").upper()))
        if t == "delta" and time.time() - self.last_push > 0.4:
            self.last_push = time.time()
            push("live", text=_MD.sub("", self.buf))

    def _take(self):
        rest = self.buf[self.said:]
        if self.done:
            self.said = len(self.buf)
            return rest
        end = 0
        while True:
            m = _SENT.match(rest[end:])
            if not m:
                break
            end += m.end()
        self.said += end
        return rest[:end]

    def _run(self):
        while True:
            with self.cv:
                chunk = self._take()
                while not _MD.sub("", chunk).strip() and not self.done:
                    self.cv.wait(0.5)
                    chunk += self._take()
                if not _MD.sub("", chunk).strip() and self.done:
                    return
            self.spoken = True
            push("state", state="speaking")
            speak(_MD.sub("", chunk).strip())

    def finish(self, full=""):
        """Fin du flux : dit le reste puis attend la fin de la voix. Rien reçu en direct → dit la réponse finale."""
        with self.cv:
            if not self.buf.strip() and full:
                self.buf = full
            self.done = True
            self.cv.notify()
        self.th.join(timeout=180)


def _rms(a):
    import numpy as np
    return float(np.sqrt(np.mean(a.astype(np.float32) ** 2)))


def _record(q, noise, wait=4, frames=None):
    """Enregistre la commande jusqu'au silence (max 12 s ; rien dit pendant `wait` s → None)."""
    thr = max(30.0, noise * 2.2)   # micro faible : seuil bas
    frames, started, silent = list(frames or []), bool(frames), 0   # frames : phrase déjà commencée (dite juste après « Jarvis »)
    t0 = time.time()
    while time.time() - t0 < 12:
        c = q.get()
        frames.append(c)
        loud = _rms(c) > thr
        if loud:
            started, silent = True, 0
        elif started:
            silent += 1
            if silent > 14:          # ~1,1 s de silence
                break
        elif time.time() - t0 > wait:   # rien dit à temps
            return None
    return frames if started else None


# phrases que Whisper invente sur du silence : à ignorer
HALLU = re.compile(r"sous-?titr|radio-canada|amara|merci d.avoir regard|abonnez|♪|^\W*$", re.I)


def _chime_path():
    """Carillon WAV généré une fois (joué instantanément, contrairement à la synthèse vocale)."""
    import numpy as np
    p = os.path.join(tempfile.gettempdir(), "jarvis_chime.wav")
    if not os.path.exists(p):
        sr, out = 22050, []
        for f, d in ((880, 0.09), (1320, 0.14)):
            x = np.arange(int(sr * d)) / sr
            env = np.minimum(1, x / 0.005) * np.exp(-x * 18)
            out.append(np.sin(2 * np.pi * f * x) * env)
        a = (np.concatenate(out) * 0.6 * 32767).astype(np.int16)
        with wave.open(p, "wb") as wf:
            wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(sr); wf.writeframes(a.tobytes())
    return p


def ack():
    """Réponse immédiate au mot d'éveil : carillon audible sur les haut-parleurs (≈0,25 s)."""
    try:
        import winsound
        winsound.PlaySound(_chime_path(), winsound.SND_FILENAME)
    except Exception:
        beep()


FOLLOWUPS = int(os.getenv("JARVIS_FOLLOWUPS", "3"))      # questions de suite sans mot d'éveil (0 = désactivé)
FOLLOW_WAIT = float(os.getenv("JARVIS_FOLLOW_WAIT", "5"))  # secondes d'écoute après une réponse
STOP = re.compile(r"^(merci|c.est tout|stop|rien|non merci|ok merci|ça ira|ca ira)\b", re.I)


def _save_wav(frames):
    import numpy as np
    path = os.path.join(tempfile.gettempdir(), "jarvis_cmd.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        a = np.concatenate(frames).astype(np.float32)
        pk = float(np.abs(a).max()) or 1.0
        a = np.clip(a * min(29000.0 / pk, 30.0), -32768, 32767).astype(np.int16)   # volume normalisé
        w.writeframes(a.tobytes())
    return path


def _drain(q):
    out = []
    while not q.empty():
        out.append(q.get_nowait())
    return out


def _speech(frames):
    import numpy as np
    return bool(frames) and stt.has_speech(np.concatenate(frames).astype(np.float32) / 32768.0)


def _strip(text):
    """Enlève « Hey Jarvis » (et ce qui précède) en tête de la commande."""
    m = HINT.search(text or "")
    if m and m.start() < 12:
        text = text[m.end():]
    return NAME.sub("", text or "").strip(" ,.!?")


def _noisy(frames, noise):
    """Voix à peine au-dessus du bruit de la pièce (moins de 3 fois) ?"""
    lv = sorted(_rms(f) for f in frames)
    return bool(lv) and lv[int(len(lv) * 0.85)] < 3 * noise


def _hear(frames, noise):
    return _strip(stt.transcribe(_save_wav(frames), noisy=SET["moteur"] == "groq" or _noisy(frames, noise)))


def _handle(q, noise, seg=None, sure=False, first=""):
    """seg : extrait où le 2e détecteur a cru entendre « Jarvis » → vérifié avant de réagir, sauf s'il est sûr (nom entendu par Parakeet)."""
    STATE["busy"] = True
    try:
        text, heard = "", list(seg or [])
        late = _drain(q)                      # ce qui a été dit pendant l'analyse : avant, c'était jeté (début de phrase perdu)
        if _speech(late[-25:]):               # l'utilisateur enchaîne déjà : on le laisse finir, sans carillon
            push("state", state="listening")
            heard = _record(q, noise, frames=heard + late)
        else:
            heard += late
        if seg:
            full = stt.transcribe(_save_wav(heard), prompt=False, noisy=_noisy(heard, noise), vad=False)
            m = HINT.search(full)
            found = bool(m) and (bool(NAME.search(full)) or m.start() <= 6)
            if not found and not sure:        # fausse alerte (télé, discussion) : silence complet
                STATE["false_text"] = full[:80]
                trace("faux réveil ignoré", full)
                STATE["false"] = STATE.get("false", 0) + 1
                push("state", state="idle")
                return
            rest = heard[len(seg):]           # nom mal relu dans la phrase entière : on garde seulement ce qui suit
            text = full[m.end():].strip(" ,.!?") if found else (_strip(first) + " " + (_hear(rest, noise) if _speech(rest) else "")).strip()
            if len(text) >= 3 and _noisy(heard, noise):
                text = _hear(heard, noise) or text
            trace("réveil", text, brut=(full or first)[:120])
        elif len(heard) > 6 and _speech(heard):
            text = _hear(heard, noise)
        if len(text) >= 3:
            ack()
            push("state", state="thinking")
        else:                                 # juste « Hey Jarvis » : carillon, puis on écoute
            push("state", state="listening")
            ack()
            late = _drain(q)                  # commande dite avant la fin du carillon ou de la vérification : gardée
            frames = _record(q, noise, wait=6, frames=late if _speech(late) else None)
            if not frames:
                push("state", state="idle")
                return
            push("state", state="thinking")
            text = _hear(frames, noise)
            trace("commande", text)
            if len(text) < 3:
                push("state", state="idle")
                if _speech(frames):
                    speak("Je n'ai pas compris, monsieur.")
                return
        turn = 0
        while True:
            push("user", text=text)
            import translate
            if translate.MODE["to"]:   # mode interprète : traduction à voix haute, écoute sans mot d'éveil jusqu'à « stop »
                out = translate.interpret(text)
                push("reply", res={"reply": out or "…", "log": [], "backend": "interprète"})
                if not translate.MODE["to"]:
                    break
                time.sleep(0.35)
                while not q.empty():
                    q.get_nowait()
                push("state", state="listening")
                frames = _record(q, noise, wait=120)
                if not frames:
                    break
                push("state", state="thinking")
                text = (stt.transcribe(_save_wav(frames)) or "").strip(" ,.!?")
                if not text or HALLU.search(text) or len(text) < 2:
                    break
                continue
            turn += 1
            ls = LiveSpeaker()
            try:
                res = brain.ask_stream(text, ls.event)
            except Exception as e:
                res = {"reply": f"Erreur : {e}", "log": []}
            if res.get("confirm"):
                ls.finish()
                push("confirm", res=res)
                speak("J'ai besoin de votre autorisation à l'écran.")
                break
            push("reply", res=res)
            push("state", state="speaking")
            ls.finish(res.get("reply", ""))
            if coupee() or turn > FOLLOWUPS or not FOLLOWUPS:
                break
            # conversation continue : on écoute la suite quelques secondes, sans mot d'éveil
            time.sleep(0.35)
            while not q.empty():          # écho de sa propre voix
                q.get_nowait()
            push("state", state="listening")
            frames = _record(q, noise, wait=FOLLOW_WAIT)
            if not frames:
                break
            push("state", state="thinking")
            text = _hear(frames, noise)
            trace("suite", text)
            if not text or HALLU.search(text) or len(text) < 3 or STOP.search(text) or stt.LAST.get("foreign"):   # autre langue : discussion dans la pièce
                break
        push("state", state="idle")
    finally:
        while not q.empty():      # oublie ce que le micro a entendu pendant la réponse
            q.get_nowait()
        STATE["busy"] = False
        STATE["score"] = 0.0
        STATE["quiet_until"] = time.time() + 0.6   # fin de l'écho ; le nom est de toute façon vérifié (2 s faisaient rater un « Hey Jarvis » enchaîné)


SKIP = re.compile(r"mapper|mixage|stereo|stéréo|ligne|line|pilote de capture|primary", re.I)
NAME = re.compile(r"\b(hey |h[eé] |eh |et )?(dj?|ch|g|j)['’]?ar ?vi(?:[sc]|ss)e?\b|jarvis", re.I)
HINT = re.compile(NAME.pattern + r"|(?:dj|ch|g|j)ar ?(?:v[iey]|di(?!n))\w*", re.I)   # large pour le petit Whisper (« Bejardis ») : vérifié ensuite par le grand


def _candidates(sd):
    """Micros réels (API MME, sans doublons), le micro par défaut en premier, Bluetooth en dernier."""
    mme = next((i for i, h in enumerate(sd.query_hostapis()) if "MME" in h["name"]), 0)
    try:
        default = sd.default.device[0]
    except Exception:
        default = -1
    out = [i for i, d in enumerate(sd.query_devices())
           if d["max_input_channels"] > 0 and d["hostapi"] == mme and not SKIP.search(d["name"])]
    bt = lambda i: "bthhfenum" in sd.query_devices(i)["name"] or "Hands-Free" in sd.query_devices(i)["name"]
    return sorted([i for i in out if i == default or not bt(i)], key=lambda i: i != default) + [i for i in out if i != default and bt(i)]


def pick_device():
    """Teste chaque micro 0,8 s et garde celui qui capte vraiment quelque chose."""
    import numpy as np, sounddevice as sd
    if DEVICE:
        return int(DEVICE) if DEVICE.isdigit() else DEVICE
    best, best_r = None, 0.0
    for i in _candidates(sd)[:6]:
        box = []

        def probe():
            try:
                with sd.InputStream(samplerate=RATE, channels=1, dtype="int16", device=i) as s:
                    a, _ = s.read(int(RATE * 0.8))
                box.append(_rms(a[int(RATE * 0.1):, 0]))
            except Exception:
                pass
        th = threading.Thread(target=probe, daemon=True); th.start(); th.join(3)   # un micro Bluetooth absent peut bloquer
        if not box:
            continue
        r = box[0]
        STATE.setdefault("probe", {})[sd.query_devices(i)["name"]] = round(r)
        if r > best_r * 1.5:          # un micro vivant capte au moins le souffle de la pièce
            best, best_r = i, r
        if best_r > 60 and "bthhfenum" not in sd.query_devices(i)["name"]:
            break
    return best


def fix_mic():
    """Répare seul le micro Windows (micfix.py), dans un processus à part : une panne audio n'arrête pas Jarvis."""
    if os.name != "nt":
        return
    import pathlib, sys
    try:
        r = subprocess.run([sys.executable.replace("pythonw.exe", "python.exe"), str(pathlib.Path(__file__).with_name("micfix.py"))],
                           capture_output=True, encoding="utf-8", errors="replace", timeout=180, creationflags=0x08000000)
        STATE["mic_fix"] = r.stdout.strip() or f"réparation interrompue (code {r.returncode})"
    except Exception as e:
        STATE["mic_fix"] = f"réparation impossible : {e}"[:120]


SET = {"seuil": THRESHOLD, "confiance": 2.0, "moteur": "parakeet"}   # réglés par /micro (mictest.py)
_TAP = {"on": False, "chunks": [], "score": 0.0}


def load_settings():
    import json, pathlib
    SET.update(seuil=THRESHOLD, confiance=2.0, moteur="parakeet")   # 2.0 : toujours vérifié, sauf si /micro a mesuré mieux
    try:
        d = json.loads((pathlib.Path(__file__).parent / "data" / "voix_reglage.json").read_text(encoding="utf-8"))
        SET.update({k: d[k] for k in SET if k in d})
    except (OSError, ValueError):
        pass


def tap(seconds):
    """Prête le micro au réglage guidé : (morceaux bruts, meilleur score du 1er détecteur). Aucune réaction pendant ce temps."""
    _TAP.update(chunks=[], score=0.0, on=True)
    try:
        time.sleep(seconds)
    finally:
        _TAP["on"] = False
    return list(_TAP["chunks"]), _TAP["score"]


def limiter(c, gain, lim):
    """Amplifie sans saturer : après un long silence le gain montait à 40 et la voix arrivait écrasée. → (son amplifié, limite suivante)"""
    import numpy as np
    pk = max(1.0, float(np.abs(c.astype(np.float32)).max()))
    lim = min(26000.0 / pk, lim * 1.06)
    g = max(min(gain, lim), 0.05)
    return (np.clip(c.astype(np.float32) * g, -32768, 32767).astype(np.int16) if abs(g - 1) > 0.05 else c), lim


def named(score, said, seg):
    """Le nom a-t-il vraiment été dit ? → (oui/non, avis du grand modèle). Un score élevé ne suffit pas : 0,94 obtenu sur « Okay. »"""
    if HINT.search(said or ""):
        return True, ""
    if score < 0.5:
        return False, ""
    big = stt.online(_save_wav(seg), None)
    if big is None:                       # hors ligne : seul un score très élevé passe
        return score >= 0.85, ""
    return bool(HINT.search(big)), big


def _run():
    import numpy as np, sounddevice as sd, openwakeword
    from openwakeword.model import Model
    path = next(p for p in openwakeword.get_pretrained_model_paths() if "jarvis" in p)
    model = Model(wakeword_model_paths=[path])
    q = queue.Queue()

    def cb(indata, frames, t, status):
        q.put(indata[:, 0].copy())

    if not STATE.get("mic_fix"):
        fix_mic()
    dev = pick_device()
    def warm():
        stt.prepare()                                        # Parakeet, sinon petit Whisper
        if not stt.PARA["model"]:
            stt.quick(np.zeros(1600, dtype=np.int16))
    threading.Thread(target=warm, daemon=True).start()
    with sd.InputStream(samplerate=RATE, channels=1, dtype="int16", blocksize=CHUNK, callback=cb, device=dev):
        STATE["enabled"], STATE["error"] = True, None
        try:
            STATE["device"] = sd.query_devices(dev, "input")["name"]
        except Exception:
            pass
        noise, peaks, burst, quiet, t0, last_check = 300.0, [], [], 0, time.time(), 0.0
        last_dur, ring, hold, lim = 0.0, [], 0.0, 40.0
        load_settings()
        pre, open_until, cost, cost_t0 = [], 0.0, 0.0, time.time()   # porte de silence : pas d'IA sur le silence
        while True:
            c = q.get()
            if coupee():
                STATE["enabled"] = False
                return                                       # sort du « with » : le micro est fermé, plus aucun son reçu
            r = _rms(c)
            if time.time() - cost_t0 >= 30:                  # coût du mot d'éveil, en % d'un cœur
                STATE["cost_pct"] = round(cost / (time.time() - cost_t0) * 100, 1)
                STATE["stt_rate"] = STATE.pop("stt_checks", 0) * 2          # vérifications Whisper par minute
                cost, cost_t0 = 0.0, time.time()
            peaks = (peaks + [r])[-750:]                     # ~60 s d'historique
            ref = sorted(peaks)[int(len(peaks) * 0.95)] if len(peaks) > 20 else 500
            STATE["mic_dead"] = len(peaks) >= 750 and ref < 12
            if STATE["mic_dead"] and time.time() - t0 > 120:
                return                                       # micro muet : on en cherche un autre
            gain = max(1.0, min(40.0, 2500.0 / max(ref, 20.0)))   # gain automatique : micro faible amplifié
            raw = c                                          # la reconnaissance vocale reçoit le son d'origine
            c, lim = limiter(c, gain, lim)
            if _TAP["on"]:                                   # réglage guidé en cours
                _TAP["chunks"].append(raw)
                _TAP["score"] = max(_TAP["score"], float(max(model.predict(c).values())))
                burst, quiet, pre, ring = [], 0, [], []
                continue
            ring = (ring + [raw])[-25:]                        # 2 dernières secondes, pour vérifier le réveil
            noise = 0.98 * noise + 0.02 * r   # bruit ambiant moyen
            STATE["level"] = round(max(STATE["level"] * 0.9, r))
            floor = sorted(peaks)[int(len(peaks) * 0.2)] if len(peaks) > 50 else 0
            if r * gain > max(60.0, floor * gain * 1.6) or STATE.get("force"):
                open_until = time.time() + 2.0               # son détecté : on écoute 2 s de plus après
            if time.time() > open_until and not STATE["busy"]:
                pre = (pre + [c])[-10:]                      # 0,8 s gardées pour ne pas couper le début du mot
                STATE["gated"] = STATE.get("gated", 0) + 1
                continue
            t1 = time.time()
            for b in pre:                                    # pré-écoute rejouée à l'ouverture
                model.predict(b)
            pre = []
            score = max(model.predict(c).values())
            cost += time.time() - t1
            STATE["score"] = round(max(STATE["score"] * 0.95, float(score)), 2)
            if STATE.pop("force", False) and not STATE["busy"]:   # geste main ouverte = écoute
                _handle(q, noise)
                model.reset(); burst, quiet = [], 0
                continue
            if time.time() < STATE.get("quiet_until", 0):
                STATE["muted"] = STATE.get("muted", 0) + (r * gain > max(300.0, noise * gain * 2.2))   # son reçu pendant la protection anti-écho
                burst, quiet = [], 0
                continue
            if time.time() < hold:
                score = 0.0
            seg, said = ring, ""
            if score >= SET["seuil"] and score < SET["confiance"] and stt.PARA["model"]:   # 1er détecteur peu sûr : le nom doit être entendu
                more = [q.get() for _ in range(5)]            # 0,4 s de plus : le détecteur réagit avant la fin du mot
                seg = ring + more
                said = stt.quick(np.concatenate(seg))
                ok, big = named(score, said, seg)
                if not ok:
                    trace("1er détecteur ignoré", said, score=round(float(score), 2), grand=big)
                    model.reset(); hold = time.time() + 1.5
                    burst, quiet = (burst + [raw] + seg[-5:] if burst else []), 0   # le 2e détecteur garde sa chance sur la phrase entière
                    continue
                said = said if HINT.search(said) else big or said
            if score >= SET["seuil"]:
                trace("1er détecteur", score=round(float(score), 2))
                _handle(q, noise, seg, True, said)            # l'extrait est transmis : la commande peut avoir déjà commencé
                model.reset(); burst, quiet = [], 0
                continue
            # 2e détecteur : un bout de phrase court → Whisper local vérifie s'il contient « Jarvis »
            if r * gain > max(300.0, noise * gain * 2.2):
                burst.append(raw); quiet = 0
            elif burst:
                burst.append(raw); quiet += 1
                if quiet >= 5:                                # 0,4 s de silence = fin de phrase
                    seg, burst, quiet = burst, [], 0
                    if 5 <= len(seg) <= 75 and time.time() - last_check > max(2.5, 3 * last_dur):   # au plus ~1/4 du temps
                        last_check = time.time()
                        text = stt.quick(np.concatenate(seg))
                        last_dur = time.time() - last_check
                        STATE["last_quick"] = text                # dernier essai du 2e détecteur (mémoire vive seulement)
                        cost += last_dur                          # Whisper compte dans le coût mesuré
                        STATE["stt_checks"] = STATE.get("stt_checks", 0) + 1
                        m = HINT.search(text or "") if not HALLU.search(text or "") else None
                        if m:
                            STATE["heard"] = text
                            _handle(q, noise, seg, bool(stt.PARA["model"] and NAME.search(text)), text)
                            model.reset()
            if len(burst) > 75:
                burst, quiet = [], 0


import json
ECOUTE = __import__("pathlib").Path(__file__).parent / "data" / "ecoute.json"
_COUPE = [None]      # None : pas encore lu ; 0 : écoute ; 1 : coupée ; sinon heure de reprise


def coupee():
    """Micro coupé à la demande de l'utilisateur ? (gardé après un redémarrage)"""
    if _COUPE[0] is None:
        try:
            _COUPE[0] = json.loads(ECOUTE.read_text(encoding="utf-8")).get("coupe", 0)
        except (OSError, ValueError, AttributeError):
            _COUPE[0] = 0
    if _COUPE[0] and _COUPE[0] != 1 and time.time() > _COUPE[0]:
        ecouter(True)
    return bool(_COUPE[0])


def ecouter(oui, duree=0):
    """28/12 : « coupe le micro » → « C'est fait », et rien n'était coupé. Ici le flux audio est vraiment fermé par _run."""
    _COUPE[0] = 0 if oui else time.time() + duree if duree else 1
    try:
        ECOUTE.parent.mkdir(exist_ok=True)
        ECOUTE.write_text(json.dumps({"coupe": _COUPE[0]}), encoding="utf-8")
    except OSError as e:
        print(f"[micro] choix non gardé : {e}", flush=True)
    if not oui:
        TRACE.clear()
        STATE.update(level=0.0, score=0.0, heard=None, last_quick="")
    push("state", state="idle")
    return not oui


def start():
    def loop():
        while True:
            if coupee():
                STATE["enabled"], STATE["error"] = False, None
                time.sleep(0.5)
                continue
            try:
                _run()
            except Exception as e:      # micro absent, dépendance manquante…
                STATE["enabled"], STATE["error"] = False, str(e)[:200]
                time.sleep(30)
    threading.Thread(target=loop, daemon=True).start()
