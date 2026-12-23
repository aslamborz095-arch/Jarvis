"""Surveillance par la webcam du PC : détection de mouvement, photo et alerte.

camera_watch : surveille la pièce pendant N minutes (ou jusqu'à camera_stop) ; à chaque mouvement : photo horodatée dans
Documents\\Jarvis\\Surveillance, notification téléphone (+ voix facultative), au plus une alerte par minute.
camera_photo : prend une photo avec la webcam.
La commande par les mains est mise en pause pendant la surveillance (une seule appli peut tenir la caméra), puis reprise.
"""
import os, pathlib, threading, time

ROOT = pathlib.Path.home() / "Documents" / "Jarvis" / "Surveillance"
STATE = {"on": False, "until": 0, "alerts": 0, "last": "", "thread": None}


def _open(idx=0):
    import cv2
    cam = cv2.VideoCapture(idx, cv2.CAP_DSHOW) if os.name == "nt" else cv2.VideoCapture(idx)
    if not cam.isOpened():
        raise RuntimeError("webcam introuvable ou occupée")
    for _ in range(5):   # laisse l'exposition se régler
        cam.read()
    return cam


def _hands_pause():
    try:
        import hands_native
        if hands_native.STATE.get("running"):
            hands_native.stop()
            time.sleep(1.5)
            return True
    except Exception:
        pass
    return False


def _hands_resume(was):
    if was:
        try:
            import hands_native
            hands_native.start()
        except Exception:
            pass


def camera_photo():
    import cv2
    was = _hands_pause()
    try:
        cam = _open()
        ok, frame = cam.read()
        cam.release()
    finally:
        _hands_resume(was)
    if not ok:
        return "Photo impossible (webcam ?)."
    ROOT.mkdir(parents=True, exist_ok=True)
    f = ROOT / f"photo-{time.strftime('%Y%m%d-%H%M%S')}.jpg"
    cv2.imwrite(str(f), frame)
    return f"Photo prise : {f}\n(lien téléphone : /api/doc/Surveillance/{f.name})"


def _loop(speak, sensitivity):
    import cv2
    was = _hands_pause()
    try:
        cam = _open()
    except Exception as e:
        STATE["on"] = False
        STATE["last"] = f"erreur : {e}"
        _hands_resume(was)
        return
    ROOT.mkdir(parents=True, exist_ok=True)
    base, last_alert = None, 0
    min_area = {"faible": 9000, "normale": 3500, "forte": 1200}.get(sensitivity, 3500)
    try:
        while STATE["on"] and time.time() < STATE["until"]:
            ok, frame = cam.read()
            if not ok:
                time.sleep(1)
                continue
            g = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(frame, (480, 270)), cv2.COLOR_BGR2GRAY), (21, 21), 0)
            if base is None:
                base = g.astype("float")
                continue
            cv2.accumulateWeighted(g, base, 0.05)   # fond qui s'adapte doucement (lumière)
            diff = cv2.threshold(cv2.absdiff(g, cv2.convertScaleAbs(base)), 28, 255, cv2.THRESH_BINARY)[1]
            diff = cv2.dilate(diff, None, iterations=2)
            cnts, _ = cv2.findContours(diff, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if any(cv2.contourArea(c) > min_area / 4 for c in cnts) and time.time() - last_alert > 60:
                last_alert = time.time()
                f = ROOT / f"mouvement-{time.strftime('%Y%m%d-%H%M%S')}.jpg"
                cv2.putText(frame, time.strftime("%d/%m/%Y %H:%M:%S"), (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
                cv2.imwrite(str(f), frame)
                STATE["alerts"] += 1
                STATE["last"] = f.name
                txt = f"Mouvement détecté devant le PC à {time.strftime('%H:%M')}."
                try:
                    import phone, wake
                    phone.notify_async(txt + f" Photo : /api/doc/Surveillance/{f.name}", "Surveillance")
                    wake.push("notice", text=txt)
                    if speak:
                        threading.Thread(target=wake.speak, args=("Attention, mouvement détecté. Vous êtes filmé.",), daemon=True).start()
                except Exception:
                    pass
            time.sleep(0.25)
    finally:
        cam.release()
        STATE["on"] = False
        _hands_resume(was)


def camera_watch(minutes: int = 60, speak: bool = False, sensitivity: str = "normale"):
    if STATE["on"]:
        return f"Surveillance déjà active ({STATE['alerts']} alerte(s)). camera_stop pour l'arrêter."
    STATE.update(on=True, until=time.time() + max(1, min(int(minutes or 60), 720)) * 60, alerts=0, last="")
    STATE["thread"] = threading.Thread(target=_loop, args=(bool(speak), (sensitivity or "normale").lower()), daemon=True)
    STATE["thread"].start()
    time.sleep(3)
    if not STATE["on"]:
        return f"Surveillance impossible : {STATE['last']}."
    return (f"Surveillance webcam active pendant {int(minutes or 60)} min : photo + notification téléphone à chaque mouvement"
            + (" + avertissement vocal" if speak else "") + ". Dis « arrête la surveillance » pour stopper.")


def camera_stop():
    was = STATE["on"]
    STATE["on"] = False
    return f"Surveillance arrêtée ({STATE['alerts']} alerte(s){', dernière photo ' + STATE['last'] if STATE['last'] else ''})." if was else "Aucune surveillance en cours."


S = {"type": "string"}
SPECS = [
    ("camera_watch", "Surveille la pièce avec la webcam du PC : photo + notification téléphone à chaque mouvement. minutes (défaut 60, max 720), "
     "speak = avertissement vocal, sensitivity = faible | normale | forte.",
     {"type": "object", "properties": {"minutes": {"type": "integer"}, "speak": {"type": "boolean"}, "sensitivity": S}}),
    ("camera_stop", "Arrête la surveillance webcam.", {"type": "object", "properties": {}}),
    ("camera_photo", "Prend une photo avec la webcam du PC.", {"type": "object", "properties": {}}),
]
FUNCS = {"camera_watch": camera_watch, "camera_stop": camera_stop, "camera_photo": camera_photo}
DANGEROUS = set()
