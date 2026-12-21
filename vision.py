"""Vision : Jarvis regarde l'écran du PC ou du téléphone et répond à une question."""
import io, os, base64

import httpx

GROQ_VISION = os.getenv("GROQ_VISION_MODEL", "qwen/qwen3.8-27b")


def _jpeg(img, max_w=1280):
    from PIL import Image
    if not isinstance(img, Image.Image):
        img = Image.open(io.BytesIO(img))
    img = img.convert("RGB")
    if img.width > max_w:
        img = img.resize((max_w, int(img.height * max_w / img.width)))
    b = io.BytesIO(); img.save(b, "JPEG", quality=80)
    return base64.b64encode(b.getvalue()).decode(), img.size


def ask(img, question):
    data, (w, h) = _jpeg(img)
    q = (f"{question}\nRéponds en français, précis et court. L'image fait {w}x{h} pixels ; "
         "si on te demande où cliquer, donne des coordonnées approximatives dans cette image.")
    if os.getenv("ANTHROPIC_API_KEY"):
        import anthropic
        import brain
        r = anthropic.Anthropic().messages.create(model=brain.CLAUDE_MODEL, max_tokens=800, messages=[{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": data}},
            {"type": "text", "text": q}]}])
        return r.content[0].text, (w, h)
    import providers
    gm = next((p for p in providers.available() if p["id"] == "gemini"), None)
    if gm:   # Gemini voit très bien les photos (texte, objets, documents)
        try:
            r = httpx.post(gm["base"].rstrip("/") + "/chat/completions", timeout=90,
                           headers={"Authorization": f"Bearer {gm['key']}"},
                           json={"model": gm["model"], "max_tokens": 1200, "messages": [{"role": "user", "content": [
                               {"type": "text", "text": q},
                               {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}"}}]}]})
            if r.status_code == 200:
                return r.json()["choices"][0]["message"]["content"], (w, h)
        except Exception:
            pass
    g = next((p for p in providers.available() if p["id"] == "groq"), None)
    gkey = g["key"] if g else os.getenv("GROQ_API_KEY")
    if gkey:
        r = httpx.post("https://api.groq.com/openai/v1/chat/completions", timeout=90,
                       headers={"Authorization": f"Bearer {gkey}"},
                       json={"model": GROQ_VISION, "max_tokens": 800, "messages": [{"role": "user", "content": [
                           {"type": "text", "text": q},
                           {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{data}"}}]}]})
        if r.status_code != 200:
            return f"Vision indisponible (Groq {r.status_code}) : {r.text[:150]}", (w, h)
        return r.json()["choices"][0]["message"]["content"], (w, h)
    try:   # hors ligne / sans clé : Muse Glimmer (multimodal) en local s'il est installé
        import brain
        if brain.muse_ready() and brain.ollama_ok():
            r = brain.local_http().post(f"{brain.OLLAMA_URL}/api/chat", timeout=300, json={
                "model": brain.MUSE_MODEL, "stream": False, "keep_alive": brain.OLLAMA_OPTS["keep_alive"],
                "messages": [{"role": "user", "content": q, "images": [data]}]})
            txt = (r.json().get("message") or {}).get("content", "").strip()
            if txt:
                return txt, (w, h)
    except Exception:
        pass
    return "Vision indisponible : il faut une clé Groq ou Claude (bouton ⚙).", (w, h)


def screen_look(question: str = "Décris ce qui est affiché à l'écran."):
    """Capture l'écran du PC et l'analyse."""
    from PIL import ImageGrab
    shot = ImageGrab.grab(all_screens=False)
    sw, _ = shot.size
    text, (w, _) = ask(shot, question)
    k = sw / w
    return f"{text}\n(Pour cliquer avec l'outil mouse, multiplie les coordonnées de l'image par {k:.2f}.)"


def phone_look(question: str = "Décris ce qui est affiché à l'écran du téléphone."):
    """Capture l'écran du téléphone et l'analyse."""
    import subprocess, phone
    d = phone.device()
    if not d:
        return "Téléphone non connecté."
    png = subprocess.run([phone.adb_path(), "-s", d, "exec-out", "screencap", "-p"], capture_output=True,
                         timeout=40, creationflags=phone.NOWIN).stdout
    from PIL import Image
    img = Image.open(io.BytesIO(png))
    text, (w, _) = ask(img, question)
    return f"{text}\n(Pour toucher avec phone_tap x,y, multiplie les coordonnées de l'image par {img.width / w:.2f}.)"


S = {"type": "string"}
def image_look(path: str, question: str = "Décris cette image en détail (texte visible compris)."):
    """Analyse une image enregistrée sur le PC (photo envoyée, capture, document scanné)."""
    import tools
    try:
        p = tools._path(path) if hasattr(tools, "_path") else path
        with open(p, "rb") as f:
            return ask(f.read(), question)[0]
    except Exception as e:
        return f"Image illisible : {e}"


SPECS = [
    ("image_look", "Analyse une image du PC (photo envoyée par l'utilisateur, capture, document scanné, ticket) : description, texte visible, réponse à une question.",
     {"type": "object", "properties": {"path": {"type": "string"}, "question": {"type": "string"}}, "required": ["path"]}),
    ("screen_look", "Regarde l'écran du PC et répond à une question (lire, trouver un bouton, comprendre).",
     {"type": "object", "properties": {"question": S}, "required": []}),
    ("phone_look", "Regarde l'écran du téléphone (capture) et répond à une question.",
     {"type": "object", "properties": {"question": S}, "required": []}),
]
FUNCS = {"image_look": image_look, "screen_look": screen_look, "phone_look": phone_look}
