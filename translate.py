"""Traduction parlée et mode interprète.

translate_speak : traduit un texte et le dit à voix haute avec une voix native de la langue (PC).
interpreter_mode : Jarvis devient interprète en direct sur le PC (« Hey Jarvis, mode interprète anglais ») :
chaque phrase en français est dite dans la langue choisie, chaque phrase dans l'autre langue est dite en français.
« stop » / « fin du mode interprète » ou 2 minutes sans parole pour arrêter.
"""
import json, re

LANGS = {   # nom → (code Whisper, voix Microsoft neuronale gratuite)
    "anglais": ("en", "en-GB-RyanNeural"), "americain": ("en", "en-US-AndrewNeural"), "espagnol": ("es", "es-ES-AlvaroNeural"),
    "allemand": ("de", "de-DE-ConradNeural"), "italien": ("it", "it-IT-DiegoNeural"), "portugais": ("pt", "pt-PT-DuarteNeural"),
    "bresilien": ("pt", "pt-BR-AntonioNeural"), "russe": ("ru", "ru-RU-DmitryNeural"), "arabe": ("ar", "ar-SA-HamedNeural"),
    "turc": ("tr", "tr-TR-AhmetNeural"), "chinois": ("zh", "zh-CN-YunxiNeural"), "japonais": ("ja", "ja-JP-KeitaNeural"),
    "coreen": ("ko", "ko-KR-InJoonNeural"), "neerlandais": ("nl", "nl-NL-MaartenNeural"), "polonais": ("pl", "pl-PL-MarekNeural"),
    "ukrainien": ("uk", "uk-UA-OstapNeural"), "roumain": ("ro", "ro-RO-EmilNeural"), "hindi": ("hi", "hi-IN-MadhurNeural"),
    "suedois": ("sv", "sv-SE-MattiasNeural"), "grec": ("el", "el-GR-NestorasNeural"), "hebreu": ("he", "he-IL-AvriNeural"),
    "vietnamien": ("vi", "vi-VN-NamMinhNeural"), "thai": ("th", "th-TH-NiwatNeural"), "indonesien": ("id", "id-ID-ArdiNeural"),
    "francais": ("fr", "fr-FR-HenriNeural"),
}
MODE = {"to": None}


def _norm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", (s or "").lower()).encode("ascii", "ignore").decode()
    return {"english": "anglais", "spanish": "espagnol", "german": "allemand", "russian": "russe", "arabic": "arabe",
            "chinese": "chinois", "italian": "italien", "turkish": "turc"}.get(s.strip(), s.strip())


def _lang(name):
    n = _norm(name)
    for k in LANGS:
        if n.startswith(k[:5]):
            return k
    return None


def _ai(prompt, tokens=800):
    import evolve
    return (evolve._llm(prompt, tokens, fast=True) or "").strip()


def translate(text, to):
    out = _ai(f"Traduis fidèlement en {to}, ton naturel et oral, sans commentaire ni guillemets :\n{text}")
    return out.strip().strip('"«» ')


def _say(text, lang):
    import voice
    voice.speak_local(text, LANGS[lang][1])


def translate_speak(text: str, to: str = "anglais", speak: bool = True):
    lang = _lang(to)
    if not lang:
        return f"Langue inconnue. Disponibles : {', '.join(LANGS)}."
    t = translate(text, lang)
    if not t:
        return "Traduction impossible (IA indisponible)."
    if speak:
        _say(t, lang)
    return f"{lang} : {t}"


def interpreter_mode(language: str = "anglais", on: bool = True):
    if not on or _norm(language) in ("off", "stop", "non"):
        MODE["to"] = None
        _stt_lang("fr")
        return "Mode interprète arrêté."
    lang = _lang(language)
    if not lang or lang == "francais":
        return f"Langue inconnue. Disponibles : {', '.join(k for k in LANGS if k != 'francais')}."
    MODE["to"] = lang
    _stt_lang(None)   # reconnaissance vocale multilingue pendant le mode
    return (f"Mode interprète français ↔ {lang} activé sur le PC. Parlez après « Hey Jarvis » : chaque phrase est traduite à voix haute. "
            "Dites « stop » pour arrêter.")


def _stt_lang(code):
    try:
        import stt
        stt.LANG = code
    except Exception:
        pass


STOP = re.compile(r"^\W*(?:(?:ok|merci|jarvis)\W+)*(?:stop|arr[eê]te|arr[eê]te-toi|termin[eé]|fin|(?:arr[eê]te|fin|stop|quitte)\W+(?:du |le )?mode(?: interpr[eè]te)?)"
                  r"(?:\W+(?:jarvis|merci))*\W*$", re.I)   # phrase entière : « où est le bus stop ? » doit être traduit


def interpret(text):
    """Une phrase entendue en mode interprète : détecte la langue, traduit dans l'autre, la dit. Renvoie le texte traduit."""
    lang = MODE["to"]
    if not lang:
        return None
    if STOP.search(text):
        interpreter_mode(on=False)
        _say("Mode interprète terminé.", "francais")
        return "Mode interprète terminé."
    raw = _ai(f"Phrase entendue : « {text} »\nSi elle est en français, traduis-la en {lang} ; sinon traduis-la en français. "
              'Réponds seulement en JSON : {"vers": "francais" ou "' + lang + '", "texte": "traduction orale naturelle"}', 600)
    try:
        d = json.loads(re.search(r"\{.*\}", raw, re.S).group(0))
        to, out = ("francais" if _norm(d.get("vers")).startswith("fran") else lang), d.get("texte", "").strip()
    except Exception:
        to, out = lang, translate(text, lang)
    if out:
        _say(out, to)
    return f"[{to}] {out}"


def translate_document(path: str, to: str = "anglais", format: str = "docx"):
    """Traduit un document entier (PDF, Word, texte, PowerPoint…) par morceaux et crée la version traduite."""
    import docs, docmaker, evolve, os, pathlib as pl
    lang = _lang(to)
    if not lang:
        return f"Langue inconnue. Disponibles : {', '.join(LANGS)}."
    src = pl.Path(os.path.expandvars(os.path.expanduser(path.strip().strip('"'))))
    if not src.exists():
        return "Document introuvable (find_files pour le chercher)."
    text = docs.text_of(src) or ""
    if not text.strip():
        return "Aucun texte lisible dans ce document (scan ? utilise image_look sur les pages)."
    paras, chunks, cur = text.split("\n"), [], ""
    for para in paras:
        if len(cur) + len(para) > 3500:
            chunks.append(cur); cur = ""
        cur += para + "\n"
    chunks = [c for c in chunks + [cur] if c.strip()]
    if len(chunks) > 40:
        return f"Document trop long ({len(text) // 1000} k caractères) : donne-moi des pages précises ou un extrait."
    out = []
    for c in chunks:
        t = evolve._llm(f"Traduis en {lang} ce passage de document, fidèlement, en gardant les titres, listes et paragraphes "
                        f"(titres en Markdown #). Réponds uniquement avec la traduction.\n\n{c}", 4000, fast=True) or ""
        if not t.strip():
            return f"Traduction interrompue (IA indisponible) après {len(out)} morceau(x) sur {len(chunks)}."
        out.append(t.strip())
    return docmaker.create_document(f"{src.stem} ({lang})", "\n\n".join(out), format)


S = {"type": "string"}
SPECS = [
    ("translate_document", "Traduit un document entier (PDF, Word, PowerPoint, texte) dans une langue et crée la version traduite (docx, pdf ou md).",
     {"type": "object", "properties": {"path": S, "to": S, "format": S}, "required": ["path", "to"]}),
    ("translate_speak", "Traduit un texte dans une langue (anglais, espagnol, russe, arabe, chinois, allemand, turc…) et le dit à voix haute "
     "avec une voix native sur le PC. speak=false : texte seulement.",
     {"type": "object", "properties": {"text": S, "to": S, "speak": {"type": "boolean"}}, "required": ["text", "to"]}),
    ("interpreter_mode", "Active (ou arrête avec on=false) le mode interprète en direct sur le PC : français ↔ langue choisie, "
     "chaque phrase entendue est traduite et dite à voix haute, pour parler avec quelqu'un d'une autre langue.",
     {"type": "object", "properties": {"language": S, "on": {"type": "boolean"}}, "required": ["language"]}),
]
FUNCS = {"translate_document": translate_document, "translate_speak": translate_speak, "interpreter_mode": interpreter_mode}
DANGEROUS = set()
