"""Mémoire propre : Jarvis n'apprend que ce que l'utilisateur a vraiment dit.

Constat du 23/12 : des phrases inventées par la reconnaissance vocale, et les propres réponses de Jarvis, devenaient des « faits »
sur l'utilisateur, puis des idées de compétences. run_once() nettoie l'existant ; tout ce qui est écarté est gardé dans data/sauvegardes/.
"""
import datetime, json, pathlib, re
import perso
import stt, toolbox

DATA = pathlib.Path(__file__).parent / "data"
GEN = {w[:5] for w in """utilisateur monsieur jarvis souhaite voudrait veut possede dispose utilise travaille habite aime prefere demande indique mentionne
actuellement egalement toujours souvent nom nomme appelle projet personne information concernant""".split()} | {perso.plain(perso.PRENOM)[:5]}
SHORT = re.compile(r"(souhaite|veut|voudrait|essaie de?|a tent[ée]|a tap[ée]|a demand[ée]|a indiqu[ée] qu'il (a|dispose|passe)) .{0,12}"
                   r"(envoyer|ouvrir|conna[iî]tre|recevoir|r[ée]diger|un rappel|connecter|d'ouvrir|du temps|d'un peu de temps|une bonne)|"
                   r"aujourd'hui|en retard|bonne journ[ée]e|en [ée]chec|non fourni|faute de frappe|^url ?\d|rappel a (d[ée]j[àa] )?[ée]t[ée] programm|"
                   r"^il semble|^le message doit|^le contexte|surcharge|a [ée]t[ée] g[ée]olocalis|n'est pas encore connect|aucune routine|\"jardim\"", re.I)
UNCLEAR = re.compile(r"pr[ée]cis(er|ez|ions?)|indiquez|reformul|pas compris|que (puis|d[ée]sirez|souhaitez)[ -‑]?(je|vous)|pouvez[ -‑]vous (clarifier|me dire)", re.I)


def stems(s):
    return {w[:5] for w in re.findall(r"[a-z0-9]+", toolbox.plain(s)) if len(w) > 2 and w not in toolbox.STOP} - GEN


def names(s):
    """Noms propres (majuscule en cours de phrase, ou entre guillemets)."""
    q = " ".join(re.findall(r"[«\"“]\s*([^»\"”]{2,60})", s))
    caps = re.findall(r"(?<=[a-zé,:'’] )([A-ZÉÈ][\wéèêëàâîïôûç-]{2,})", s)
    return {w for w in stems(q + " " + " ".join(caps)) if w not in {"windo", "andro", "whats", "spoti", "googl"}}


def grounded(fact, said):
    """Le fait vient-il de ce que l'utilisateur a dit ? Noms propres présents, et plus de la moitié des mots utiles."""
    f, u = stems(fact), stems(said)
    return bool(f) and names(fact) <= u and len(f & u) > 0.5 * len(f)


def same(a, b):
    x, y = stems(a), stems(b)
    return bool(x and y) and len(x & y) / len(x | y) >= 0.6


def keep_facts(facts, said, known):
    out = []
    for f in facts:
        f = str(f or "").strip()
        if 8 < len(f) < 300 and not SHORT.search(f) and grounded(f, said) and not any(same(f, k) for k in list(known) + out):
            out.append(f)
    return out


def teachable(user, reply, log):
    """Échange dont on peut tirer une leçon : phrase comprise, et Jarvis n'a pas seulement demandé des précisions."""
    return bool(stt.clean(user)) and len(re.findall(r"\w+", user)) >= 3 and not (not log and UNCLEAR.search(reply or ""))


def _said(m):
    return re.sub(r"^\s*\[[^\]]*\]\s*", "", m or "")


def run_once():
    """Nettoyage unique de la mémoire existante. Renvoie le bilan (None si déjà fait)."""
    import brain, tools
    flag = DATA / "nettoyage_v1.json"
    if flag.exists():
        return None
    out = {"echanges": [], "notes": []}
    arch, keep = DATA / "archive.jsonl", []
    if arch.exists():
        for line in arch.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            (keep if stt.clean(e.get("user", "")) else out["echanges"]).append(e)
    good = [e.get("user", "") for e in keep]
    notes, left = tools.load_notes(), []
    for n in notes:
        t = n.get("note", "")
        why = "momentané" if SHORT.search(t) else "doublon" if any(same(t, k["note"]) for k in left) else \
            "nom jamais prononcé" if good and names(t) and not names(t) <= stems(" ".join(good)) else ""
        if why:
            out["notes"].append({**n, "raison": why})
        else:
            left.append(n)
    if out["echanges"] or out["notes"]:
        d = DATA / "sauvegardes"; d.mkdir(parents=True, exist_ok=True)
        (d / f"memoire-ecartee-{datetime.date.today().isoformat()}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    if out["echanges"]:
        arch.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in keep), encoding="utf-8")
        try:
            import memindex
            with memindex._lock:
                c = memindex._conn()
                bad = [r for r, u in c.execute("SELECT rowid, user FROM conv WHERE kind='echange'").fetchall() if not stt.clean(u)]
                c.executemany("DELETE FROM conv WHERE rowid=?", [(r,) for r in bad])
                c.commit(); c.close()
        except Exception as e:
            print(f"[mémoire] index : {e}", flush=True)
    if out["notes"]:
        tools.NOTES.write_text(json.dumps(left, ensure_ascii=False, indent=1), encoding="utf-8")
    h, i = [], 0
    while i < len(brain.HISTORY):
        m = brain.HISTORY[i]
        if m["role"] == "user" and not stt.clean(_said(m["content"])):
            i += 2 if i + 1 < len(brain.HISTORY) and brain.HISTORY[i + 1]["role"] == "assistant" else 1
            continue
        h.append(m); i += 1
    brain.HISTORY[:] = h
    brain.save_history()
    res = {"date": datetime.datetime.now().isoformat(timespec="minutes"), "echanges_ecartes": len(out["echanges"]), "echanges_gardes": len(keep),
           "notes_ecartees": len(out["notes"]), "notes_gardees": len(left)}
    flag.write_text(json.dumps(res), encoding="utf-8")
    print(f"[mémoire] nettoyage : {res}", flush=True)
    return res


def purge_inventions():
    """Une fois : retire les réponses sur les mails ou l'agenda données sans aucun outil (inventées), pour qu'elles ne reviennent pas comme souvenirs."""
    import brain
    flag, arch = DATA / "inventions_v1.json", DATA / "archive.jsonl"
    if flag.exists():
        return None
    keep, out = [], []
    if arch.exists():
        for line in arch.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                e = json.loads(line)
            except ValueError:
                continue
            faux = not e.get("actions") and brain.a_lire(e.get("user", ""))
            (out if faux else keep).append(e)
    if out:
        d = DATA / "sauvegardes"; d.mkdir(parents=True, exist_ok=True)
        (d / "reponses-inventees.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        arch.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in keep), encoding="utf-8")
        try:
            import memindex
            with memindex._lock:
                c = memindex._conn()
                c.executemany("DELETE FROM conv WHERE kind='echange' AND t=?", [(e.get("t", ""),) for e in out])
                c.commit(); c.close()
        except Exception as e:
            print(f"[mémoire] index : {e}", flush=True)
        mauvais = {str(e.get("reply", ""))[:200] for e in out}
        h = []
        for m in brain.HISTORY:
            if m["role"] == "assistant" and str(m["content"])[:200] in mauvais:
                if h and h[-1]["role"] == "user":
                    h.pop()
                continue
            h.append(m)
        brain.HISTORY[:] = h
        brain.save_history()
    flag.write_text(json.dumps({"retires": len(out)}), encoding="utf-8")
    print(f"[mémoire] réponses inventées retirées : {len(out)}", flush=True)
    return len(out)


# ---------- « Oublie tout sur X » : noms mal entendus qui revenaient sans cesse (25/12) ----------
NOMS = DATA / "noms_oublies.json"
_noms = {"m": -1, "l": []}


def noms_oublies():
    try:
        m = NOMS.stat().st_mtime
    except OSError:
        m = 0
    if m != _noms["m"]:
        try:
            _noms["l"] = json.loads(NOMS.read_text(encoding="utf-8")) if m else []
        except Exception:
            _noms["l"] = []
        _noms["m"] = m
    return _noms["l"]


def banni(texte):
    """Le texte parle-t-il d'un sujet que l'utilisateur a fait oublier ?"""
    l = noms_oublies()
    t = toolbox.plain(str(texte or "")) if l else ""
    return any(re.search(rf"\b{re.escape(n)}\b", t) for n in l)


def oublier_nom(nom):
    """Retire partout (notes, leçons, projets, conversations, journal, index) ce qui cite `nom`, et l'ignore ensuite. Copie gardée."""
    import brain, tools
    n = " ".join(toolbox.plain(nom).split()).strip(" .\"'")
    if len(n) < 4 or n in ("jarvis", perso.plain(perso.PRENOM), "maman", "telephone", "moto", "suisse", "mail", "mails", "lutte", "travail", "papa", "livre"):
        return "Trop court ou trop général pour tout effacer, monsieur. Donnez le nom complet."
    mot = re.compile(rf"\b{re.escape(n)}\b")
    cite = lambda x: bool(mot.search(toolbox.plain(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False))))
    ote, total = {}, 0
    for f in ("notes.json", "lessons.json"):
        p = DATA / f
        try:
            l = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        ote[f] = [x for x in l if cite(x)]
        if ote[f]:
            p.write_text(json.dumps([x for x in l if not cite(x)], ensure_ascii=False, indent=1), encoding="utf-8")
    p = DATA / "projects.json"
    try:
        pr = json.loads(p.read_text(encoding="utf-8"))
        ote["projects.json"] = [x for v in pr.values() for x in v.get("notes", []) if cite(x)]
        if ote["projects.json"]:
            for v in pr.values():
                v["notes"] = [x for x in v.get("notes", []) if not cite(x)]
            p.write_text(json.dumps(pr, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass
    p = DATA / "archive.jsonl"
    if p.exists():
        l = p.read_text(encoding="utf-8", errors="replace").splitlines()
        lit = lambda x: cite(json.loads(x)) if x.startswith("{") else cite(x)
        def dit(x):
            try:
                return lit(x)
            except ValueError:
                return cite(x)
        ote["archive.jsonl"] = [x for x in l if dit(x)]
        if ote["archive.jsonl"]:
            p.write_text("".join(x + "\n" for x in l if not dit(x)), encoding="utf-8")
    for p in (DATA / "journal").glob("*.txt"):
        l = p.read_text(encoding="utf-8", errors="replace").splitlines()
        if any(cite(x) for x in l):
            ote[p.name] = [x for x in l if cite(x)]
            p.write_text("\n".join(x for x in l if not cite(x)), encoding="utf-8")
    try:
        import memindex
        with memindex._lock:
            c = memindex._conn()
            for i, kind, u, r in c.execute("SELECT rowid, kind, user, reply FROM conv").fetchall():
                if not cite(u + " " + r):
                    continue
                total += 1
                if kind == "resume":
                    c.execute("UPDATE conv SET reply=? WHERE rowid=?", ("\n".join(x for x in r.splitlines() if not cite(x)), i))
                else:
                    c.execute("DELETE FROM conv WHERE rowid=?", (i,))
            c.commit(); c.close()
    except Exception as e:
        print(f"[mémoire] index : {type(e).__name__} : {e}", flush=True)
    brain.HISTORY[:] = [m for m in brain.HISTORY if not cite(str(m.get("content")))]
    brain.save_history()
    d = DATA / "sauvegardes"; d.mkdir(parents=True, exist_ok=True)
    (d / f"oubli-{re.sub('[^a-z0-9]+', '-', n)[:40]}.json").write_text(json.dumps(ote, ensure_ascii=False, indent=1), encoding="utf-8")
    NOMS.write_text(json.dumps(sorted(set(noms_oublies()) | {n}), ensure_ascii=False), encoding="utf-8")
    total = max(total, sum(len(x) for x in ote.values()))
    return f"C'est effacé, monsieur : {total} souvenir(s) sur « {nom.strip()} ». Je n'en parlerai plus."
