"""Autotest après mise à jour : Jarvis vérifie lui-même ses outils récents sur le PC (sans IA, sans internet, sans rien envoyer).

Lancé 4 minutes après un démarrage quand la version a changé, ou à la demande (GET /api/selftest?run=1, outil selftest_run).
Résultats : data/selftest.json (+ journal [selftest]). Un échec est signalé à l'écran et à l'auto-évolution.
Fichiers de test créés dans un dossier temporaire supprimé à la fin.
"""
import json, pathlib, shutil, tempfile, threading, time, traceback

BASE = pathlib.Path(__file__).parent
FILE = BASE / "data" / "selftest.json"


def _tests(tmp):
    from PIL import Image
    img = tmp / "test.jpg"
    Image.new("RGB", (640, 480), "orange").save(img)

    def tools_import():
        import tools
        assert len(tools.SPECS) > 50 and all(n in tools.FUNCS for n, _, _ in tools.SPECS)
        return f"{len(tools.SPECS)} outils"

    def reminders():
        import proactive, datetime
        now = datetime.datetime(2026, 12, 10, 16, 0)
        assert proactive.parse_when("demain 9h", now).hour == 9 and proactive.parse_when("+30m", now).minute == 30
        return "dates comprises"

    def images():
        import imagetools
        old, imagetools.ROOT = imagetools.ROOT, tmp
        try:
            r = imagetools.image_edit(str(img), "recadrer", "story")
            assert "1080x1920" in r, r
            r = imagetools.image_edit(str(img), "texte", "Jarvis")
            assert "retouchée" in r, r
        finally:
            imagetools.ROOT = old
        return "recadrage + texte"

    def pdf_qr():
        import pdftools
        old, pdftools.ROOT = pdftools.ROOT, tmp
        try:
            r = pdftools.pdf_tool("images", f"{img}|{img}")
            assert "2 page" in r, r
            f = r.split(": ", 1)[1].split(" (")[0]
            assert "1 page" in pdftools.pdf_tool("extraire", f, "2"), "extraction"
            assert "QR code créé" in pdftools.qr_code("https://example.org", name="test")
        finally:
            pdftools.ROOT = old
        return "PDF + QR"

    def ffmpeg():
        import videomaker, subprocess
        ff = videomaker._ffmpeg()
        out = subprocess.run([ff, "-version"], capture_output=True, text=True, timeout=60, creationflags=videomaker.NOWIN).stdout
        assert "ffmpeg" in out.lower()
        has_text = "drawtext" in subprocess.run([ff, "-hide_banner", "-filters"], capture_output=True, text=True, timeout=60,
                                                creationflags=videomaker.NOWIN).stdout
        return out.split("\n")[0][:60] + ("" if has_text else " — SANS drawtext (pas de sous-titres)")

    def video_cut():
        import videomaker, subprocess
        ff = videomaker._ffmpeg()
        o = tmp / "v.mp4"
        subprocess.run([ff, "-y", "-loop", "1", "-i", str(img), "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", "1",
                        "-vf", "scale=540:960,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-c:a", "aac", "-shortest", str(o)],
                       capture_output=True, timeout=180, creationflags=videomaker.NOWIN)
        assert o.exists() and o.stat().st_size > 1000
        return "encodage H.264 OK"

    def translate():
        import translate, voice
        assert translate._lang("anglais") == "anglais" and translate._lang("English") == "anglais"
        f = voice.tts("Good evening, sir.", "en-GB-RyanNeural")
        return "voix anglaise OK" if f else "voix anglaise indisponible (hors ligne ?)"

    def devices():
        import devices
        ip = devices._local_ip()
        assert ip.count(".") == 3
        return f"IP {ip}"

    def media():
        import mediasum
        assert mediasum.YT.search("https://youtu.be/dQw4w9WgXcQ").group(1) == "dQw4w9WgXcQ"
        return "liens YouTube reconnus"

    def shopping():
        import shopping
        assert shopping.PRICE.findall("1 299,00 €")
        return "prix reconnus"

    def daily_tools():
        import pctools, watchers, money
        assert len(pctools.password_generate(16).split()[0]) == 16
        assert "Aperçu" in pctools.organize_folder(str(tmp))
        assert watchers._num("1 299,00") == 1299.0 and money._cat("plein essence", "") == "essence"
        return "mots de passe, rangement, budget, surveillance"

    def tool_choice():
        import brain, json
        pick = lambda q, local=False: brain.select_tools([{"role": "user", "content": q}], (), local)
        for q, n in (("Qui est le président de la Suisse ?", "web_search"), ("Mets le volume à 40", "pc_settings"),
                     ("Rappelle-moi demain à 9h d'appeler le garage", "remind"), ("Envoie un mail à Paul", "gmail_send"),
                     ("J'ai dépensé 12 € en essence", "expense_add")):
            for local in (False, True):
                assert n in [s[0] for s in pick(q, local)], f"{n} absent ({'local' if local else 'en ligne'}) : {q}"
        size = len(json.dumps(brain._local_body([{"role": "user", "content": "x " * 9000}] * 9), ensure_ascii=False)) // 3
        assert size < 5500, f"requête locale trop grosse : {size} jetons"
        return f"bons outils, requête locale ≤ {size} jetons"

    def instant_rules():
        import instant
        assert "84" in instant.answer("Combien font 12 fois 7 ?")
        assert not instant.answer("Rappelle-moi tous les jours à 9h de boire") and not instant.answer("Combien fait un chat")
        return "calcul instantané, phrases ambiguës laissées à l'IA"

    return [instant_rules, tool_choice, tools_import, reminders, images, pdf_qr, ffmpeg, video_cut, translate, devices, media, shopping, daily_tools]


def run():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="jarvis-selftest-"))
    res, t0 = {}, time.time()
    try:
        for fn in _tests(tmp):
            t = time.time()
            try:
                res[fn.__name__] = {"ok": True, "info": str(fn() or "")[:160], "ms": int((time.time() - t) * 1000)}
            except Exception as e:
                res[fn.__name__] = {"ok": False, "info": f"{type(e).__name__}: {str(e)[:200]}",
                                    "where": traceback.format_exc().strip().split("\n")[-3][:200], "ms": int((time.time() - t) * 1000)}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    try:
        import updater
        ver = updater.current()[:7]
    except Exception:
        ver = "?"
    out = {"version": ver, "date": time.strftime("%d/%m %H:%M"), "s": round(time.time() - t0, 1), "results": res,
           "failed": [k for k, v in res.items() if not v["ok"]]}
    FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[selftest] {ver} : {len(res) - len(out['failed'])}/{len(res)} OK" + (f" — échecs : {', '.join(out['failed'])}" if out["failed"] else ""), flush=True)
    if out["failed"]:
        try:
            import wake
            wake.push("notice", text=f"Autotest : {len(out['failed'])} outil(s) en échec ({', '.join(out['failed'])})")
        except Exception:
            pass
    return out


def last():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def start():
    def later():
        time.sleep(240)
        try:
            import updater
            if last().get("version") != updater.current()[:7]:
                run()
        except Exception as e:
            print(f"[selftest] impossible : {e}", flush=True)
    threading.Thread(target=later, daemon=True).start()


def selftest_run():
    o = run()
    lines = [f"{'✓' if v['ok'] else '✗'} {k} : {v['info']}" for k, v in o["results"].items()]
    return f"Autotest {o['version']} ({o['s']} s) : {len(lines) - len(o['failed'])}/{len(lines)} OK\n" + "\n".join(lines)


SPECS = [("selftest_run", "Lance l'autotest des outils de Jarvis (images, PDF, QR, vidéo, traduction, appareils…) et donne le résultat.",
          {"type": "object", "properties": {}})]
FUNCS = {"selftest_run": selftest_run}
DANGEROUS = set()
