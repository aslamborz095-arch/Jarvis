"""Réglage guidé du micro : l'utilisateur lit 6 phrases, Jarvis compare ses moteurs sur SA voix et SON micro, puis se règle.

Passe par le même micro et le même chemin que « Hey Jarvis ». Aucun son n'est gardé : seulement les réglages (data/voix_reglage.json).
"""
import datetime, json, pathlib, re, time
import numpy as np
import stt, toolbox, wake

FILE = pathlib.Path(__file__).parent / "data" / "voix_reglage.json"
STEPS = [("silence", 4, ""), ("reveil", 3.5, "Hey Jarvis"), ("reveil", 3.5, "Hey Jarvis"), ("reveil", 3.5, "Hey Jarvis"),
         ("phrase", 5, "Quelle heure est-il à Genève ?"), ("phrase", 5, "Mets le son à quarante"), ("phrase", 6.5, "Rappelle-moi demain à neuf heures d'appeler le garage")]
RES = {}


def _w(t):
    import instant
    return re.findall(r"[a-z0-9]+", re.sub(r"(\d) ?h(?:eures?)?\b", r"\1 heures", instant.digits(toolbox.plain(t).replace("?", "").replace(",", ""))))


def errors(said, ref):
    """Part de mots faux (0 à 1)."""
    a, b = _w(ref), _w(said)
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return min(1.0, d[-1] / max(1, len(a)))


def step(n):
    kind, secs, ref = STEPS[n]
    if n == 0:
        RES.clear()
    if not wake.STATE["enabled"]:
        return {"erreur": "Le micro de Jarvis n'est pas actif : " + str(wake.STATE.get("error") or "inconnu")}
    if wake.STATE["busy"]:
        return {"erreur": "Jarvis est en train de parler ou d'écouter. Réessaie dans quelques secondes."}
    chunks, score = wake.tap(secs)
    if len(chunks) < 10:
        return {"erreur": "Aucun son reçu du micro."}
    lv = sorted(wake._rms(c) for c in chunks)
    out = {"type": kind, "phrase": ref, "niveau": round(lv[int(len(lv) * 0.9)]), "crete": int(max(np.abs(c.astype(np.int32)).max() for c in chunks))}
    if kind != "silence":
        audio = np.concatenate(chunks).astype(np.float32) / 32768.0
        out["score"] = round(float(score), 2)
        out["parakeet"] = stt._para(audio) or ""
        try:
            out["groq"] = stt._groq(wake._save_wav(chunks), False)
        except Exception:
            out["groq"] = None
        if kind == "phrase":
            out["err_parakeet"] = round(errors(out["parakeet"], ref), 2)
            out["err_groq"] = None if out["groq"] is None else round(errors(out["groq"], ref), 2)
        else:
            out["nom"] = bool(wake.HINT.search(out["parakeet"]))
    RES[n] = out
    return out


def finish():
    if len(RES) < len(STEPS):
        return {"erreur": "Il manque des étapes."}
    noise = max(1, RES[0]["niveau"])
    rev, phr = [x for x in RES.values() if x["type"] == "reveil"], [x for x in RES.values() if x["type"] == "phrase"]
    voice = float(np.median([x["niveau"] for x in rev + phr]))
    scores = sorted(x["score"] for x in rev)
    cfg, avis = {"date": datetime.datetime.now().isoformat(timespec="minutes")}, []
    ratio = voice / noise
    if ratio < 3:
        return {"ok": False, "avis": [f"Ta voix couvre à peine le bruit ({ratio:.1f} fois). Rapproche-toi, coupe la télé, ou branche un micro ou un casque, puis recommence."]}
    if max(x["crete"] for x in rev + phr) >= 32700:
        avis.append("Le micro sature : recule un peu ou baisse son volume dans Windows.")
    heard = sum(x["nom"] for x in rev)
    if scores[0] >= 0.15:                      # seuil juste sous tes trois essais, jamais trop bas
        cfg["seuil"] = round(min(0.45, max(0.2, scores[0] * 0.75)), 2)
    if heard < 3 and scores[0] >= 0.5:         # Parakeet rate ton « Hey Jarvis » : le 1er détecteur suffit au-dessus de ce score
        cfg["confiance"] = round(max(0.5, scores[0] * 0.9), 2)
    if heard == 0 and scores[-1] < 0.3:
        avis.append("Aucun des deux détecteurs n'a reconnu « Hey Jarvis » : prononce-le à l'anglaise (« Hé Djarvis »), puis recommence.")
    ep = float(np.mean([x["err_parakeet"] for x in phr]))
    g = [x["err_groq"] for x in phr if x["err_groq"] is not None]
    if len(g) == len(phr) and np.mean(g) + 0.1 < ep:
        cfg["moteur"] = "groq"
    best = "en ligne (Groq)" if cfg.get("moteur") else "sur le PC (Parakeet)"
    err = float(np.mean(g)) if cfg.get("moteur") else ep
    avis.insert(0, f"Réveil reconnu {sum(x['nom'] or x['score'] >= cfg.get('confiance', 0.85) for x in rev)} fois sur 3. Moteur choisi : {best}, {round(100 * (1 - err))} % des mots justes.")
    ok = err < 0.35 and (heard >= 2 or "confiance" in cfg)
    if not ok:
        avis.append("Résultat insuffisant : essaie un autre micro ou parle plus près. Réglages quand même enregistrés.")
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf-8")
    wake.load_settings()
    return {"ok": ok, "avis": avis, "reglages": cfg}
