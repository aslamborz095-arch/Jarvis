"""Appareils autour du PC : découverte Wi-Fi (réseau local) et Bluetooth, connexion, puis actions.

Wi-Fi : table ARP + balayage ping du réseau /24 + SSDP/UPnP (TV, box, enceintes) + mDNS (Chromecast, AirPlay,
imprimantes, Philips Hue, ESPHome, Shelly…) + ports ouverts courants.
Bluetooth : BLE via bleak (montres, bracelets, capteurs, ampoules) + appareils Bluetooth classiques appairés à Windows.
Actions : Chromecast / Google TV (lire une URL, pause, volume), UPnP (lecture sur TV/enceinte DLNA), Android en Wi-Fi
(ADB : touches, texte, ouvrir un lien/une appli), BLE (services, lecture, écriture), HTTP (Shelly, Tasmota, ESPHome,
WLED, API locale), réveil à distance (Wake-on-LAN).
"""
import concurrent.futures as cf
import ipaddress, json, os, pathlib, re, socket, subprocess, time

BASE = pathlib.Path(__file__).parent
SAVED = BASE / "data" / "devices.json"
NOWIN = 0x08000000 if os.name == "nt" else 0
PORTS = {22: "ssh", 80: "web", 443: "web-https", 554: "camera-rtsp", 5555: "android-adb", 8008: "chromecast",
         8009: "chromecast", 8060: "roku", 8001: "samsung-tv", 3000: "lg-tv", 1400: "sonos", 9100: "imprimante", 1883: "mqtt",
         6053: "esphome", 7000: "airplay", 62078: "iphone"}
MDNS_TYPES = ["_googlecast._tcp.local.", "_airplay._tcp.local.", "_raop._tcp.local.", "_hue._tcp.local.", "_ipp._tcp.local.",
              "_printer._tcp.local.", "_esphomelib._tcp.local.", "_shelly._tcp.local.", "_hap._tcp.local.", "_spotify-connect._tcp.local.",
              "_androidtvremote2._tcp.local.", "_adb-tls-connect._tcp.local.", "_sonos._tcp.local.", "_http._tcp.local.", "_wled._tcp.local."]


def _need(mod, pkg):
    """Installe un module à la première utilisation (hors requirements : une mise à jour ne doit jamais casser le démarrage)."""
    import importlib, sys
    try:
        return importlib.import_module(mod)
    except Exception:
        exe = sys.executable.replace("pythonw.exe", "python.exe")
        subprocess.run([exe, "-m", "pip", "install", "-q", pkg], capture_output=True, timeout=300, creationflags=NOWIN)
        importlib.invalidate_caches()
        return importlib.import_module(mod)


def _load():
    try:
        return json.loads(SAVED.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save(d):
    SAVED.parent.mkdir(exist_ok=True)
    SAVED.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


def _local_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.1.1", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def _ping(ip):
    cmd = ["ping", "-n", "1", "-w", "400", ip] if os.name == "nt" else ["ping", "-c", "1", "-W", "1", ip]
    try:
        return subprocess.run(cmd, capture_output=True, timeout=3, creationflags=NOWIN).returncode == 0
    except Exception:
        return False


def _arp():
    out = {}
    try:
        txt = subprocess.run(["arp", "-a"], capture_output=True, text=True, errors="replace", timeout=10, creationflags=NOWIN).stdout
        for ip, mac in re.findall(r"(\d+\.\d+\.\d+\.\d+)\s+([0-9a-fA-F]{2}(?:[-:][0-9a-fA-F]{2}){5})", txt):
            if not ip.endswith(".255") and not ip.startswith(("224.", "239.", "255.")):
                out[ip] = mac.replace("-", ":").lower()
    except Exception:
        pass
    return out


def _ports(ip):
    found = []
    for p in PORTS:
        s = socket.socket()
        s.settimeout(0.25)
        try:
            if s.connect_ex((ip, p)) == 0:
                found.append(p)
        except Exception:
            pass
        finally:
            s.close()
    return found


def _ssdp(wait=2.5):
    """UPnP : TV, box, enceintes, consoles répondent à M-SEARCH."""
    msg = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\nMX: 2\r\nST: ssdp:all\r\n\r\n").encode()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(0.5)
    res = {}
    try:
        s.sendto(msg, ("239.255.255.250", 1900))
        end = time.time() + wait
        while time.time() < end:
            try:
                data, (ip, _) = s.recvfrom(4096)
            except socket.timeout:
                continue
            t = data.decode(errors="ignore")
            loc = re.search(r"(?im)^location:\s*(\S+)", t)
            srv = re.search(r"(?im)^server:\s*(.+)$", t)
            st = re.search(r"(?im)^st:\s*(\S+)", t)
            d = res.setdefault(ip, {"upnp": set()})
            if loc:
                d["location"] = loc.group(1)
            if srv:
                d["server"] = srv.group(1).strip()[:80]
            if st:
                d["upnp"].add(st.group(1).split(":")[-2] if ":" in st.group(1) else st.group(1))
    except Exception:
        pass
    finally:
        s.close()
    for ip, d in res.items():   # nom lisible (friendlyName) depuis la description UPnP
        d["upnp"] = sorted(x for x in d["upnp"] if x and len(x) < 40)[:6]
        if d.get("location"):
            try:
                import httpx
                x = httpx.get(d["location"], timeout=2).text
                n = re.search(r"<friendlyName>([^<]+)", x)
                m = re.search(r"<modelName>([^<]+)", x)
                d["name"] = (n.group(1) if n else "") + (f" ({m.group(1)})" if m else "")
            except Exception:
                pass
    return res


def _mdns(wait=3):
    try:
        from zeroconf import Zeroconf, ServiceBrowser
    except Exception:
        return {}
    res = {}

    class L:
        def add_service(self, zc, t, name):
            try:
                i = zc.get_service_info(t, name, 1500)
                if i:
                    for a in i.parsed_addresses():
                        if ":" in a:
                            continue
                        d = res.setdefault(a, {"mdns": []})
                        props = {k.decode(errors="ignore"): (v or b"").decode(errors="ignore") for k, v in (i.properties or {}).items()}
                        nm = props.get("fn") or props.get("md") or name.split("." + t)[0]
                        d["mdns"].append(t.split(".")[0].lstrip("_"))
                        d.setdefault("name", nm[:60])
            except Exception:
                pass

        def update_service(self, *a):
            pass

        def remove_service(self, *a):
            pass
    zc = Zeroconf()
    try:
        ServiceBrowser(zc, MDNS_TYPES, L())
        time.sleep(wait)
    finally:
        zc.close()
    return res


def _guess(d):
    tags = " ".join(d.get("mdns", []) + d.get("upnp", []) + [PORTS.get(p, "") for p in d.get("ports", [])] + [d.get("server", ""), d.get("name", "")]).lower()
    for kw, kind in (("googlecast", "chromecast"), ("chromecast", "chromecast"), ("android-adb", "android"), ("adb-tls", "android"),
                     ("androidtv", "android-tv"), ("airplay", "apple"), ("raop", "apple"), ("iphone", "iphone"), ("hue", "philips-hue"),
                     ("sonos", "sonos"), ("esphome", "esphome"), ("shelly", "shelly"), ("wled", "wled"), ("roku", "roku"),
                     ("samsung", "samsung-tv"), ("lg-tv", "lg-tv"), ("webos", "lg-tv"), ("[lg]", "lg-tv"), ("lg tv", "lg-tv"), ("mediarenderer", "upnp-media"),
                     ("ipp", "imprimante"), ("printer", "imprimante"), ("imprimante", "imprimante"), ("camera", "camera"),
                     ("internetgateway", "box-routeur"), ("web", "web")):
        if kw in tags:
            return kind
    return "inconnu"


def scan_wifi(deep=True):
    me = _local_ip()
    net = ipaddress.ip_network(me + "/24", strict=False)
    with cf.ThreadPoolExecutor(64) as ex:
        fut_s, fut_m = ex.submit(_ssdp), ex.submit(_mdns)
        if deep:
            list(ex.map(_ping, [str(h) for h in net.hosts() if str(h) != me]))
        ssdp, mdns = fut_s.result(), fut_m.result()
    arp = _arp()
    ips = sorted({*arp, *ssdp, *mdns} - {me}, key=lambda x: tuple(int(p) for p in x.split(".")) if x.count(".") == 3 else (999,))
    ips = [i for i in ips if ipaddress.ip_address(i) in net]
    devs = {}
    with cf.ThreadPoolExecutor(32) as ex:
        ports = dict(zip(ips, ex.map(_ports, ips)))
    for ip in ips:
        d = {"ip": ip, "mac": arp.get(ip, ""), "ports": ports.get(ip, []), **ssdp.get(ip, {}), **mdns.get(ip, {})}
        if "name" not in d:
            try:
                d["name"] = socket.gethostbyaddr(ip)[0][:60]
            except Exception:
                pass
        d["type"] = _guess(d)
        d.pop("location", None)
        devs[ip] = d
    return me, devs


def scan_bluetooth(seconds=6):
    out = []
    try:
        import asyncio
        from bleak import BleakScanner

        async def go():
            return await BleakScanner.discover(timeout=seconds, return_adv=True)
        for addr, (dev, adv) in asyncio.run(go()).items():
            out.append({"address": addr, "name": dev.name or adv.local_name or "", "rssi": adv.rssi, "type": "ble",
                        "services": len(adv.service_uuids or [])})
        out.sort(key=lambda x: -(x["rssi"] or -999))
    except Exception as e:
        out.append({"erreur": f"BLE indisponible ({type(e).__name__}: {str(e)[:80]}). Bluetooth du PC allumé ?"})
    if os.name == "nt":   # appareils Bluetooth classiques déjà appairés (écouteurs, enceintes, manettes…)
        try:
            ps = ("Get-PnpDevice -Class Bluetooth | Where-Object {$_.FriendlyName -notmatch 'Enumerator|Adapter|Radio|Microsoft|Intel|Realtek|Service'} "
                  "| Select-Object FriendlyName,Status | ConvertTo-Json -Compress")
            r = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8;" + ps], capture_output=True,
                               encoding="utf-8", errors="replace", timeout=20, creationflags=NOWIN)
            items = json.loads(r.stdout or "[]")
            for x in items if isinstance(items, list) else [items]:
                out.append({"name": x.get("FriendlyName"), "type": "bluetooth-appairé", "connecté": x.get("Status") == "OK"})
        except Exception:
            pass
    return out


# ------------------------------------------------------------------ outils

def devices_scan(kind: str = "all", quick: bool = False):
    """Liste les appareils joignables en Wi-Fi (réseau local) et/ou Bluetooth."""
    kind = (kind or "all").lower()
    lines, known = [], _load()
    if kind in ("all", "wifi", "reseau", "réseau"):
        me, devs = scan_wifi(deep=not quick)
        lines.append(f"Wi-Fi (PC {me}) : {len(devs)} appareil(s)")
        for d in devs.values():
            tag = next((k for k, v in known.items() if v.get("ip") == d["ip"]), "")
            lines.append(f"- {d['ip']} {d.get('name', '?')} — {d['type']}" + (f" ports {d['ports']}" if d["ports"] else "")
                         + (f" mac {d['mac']}" if d.get("mac") else "") + (f" [enregistré : {tag}]" if tag else ""))
            known.setdefault("_last_scan", {})[d["ip"]] = {k: d.get(k) for k in ("name", "type", "mac", "ports")}
    if kind in ("all", "bluetooth", "ble", "bt"):
        bt = scan_bluetooth()
        lines.append(f"Bluetooth : {len(bt)} appareil(s)")
        for d in bt:
            lines.append("- " + ", ".join(f"{k}={v}" for k, v in d.items() if v not in (None, "")))
    _save(known)
    lines.append("Pour agir : device_connect(nom, cible) puis device_action. Types gérés : chromecast, android, upnp-media, ble, http (shelly/tasmota/esphome/wled), wol.")
    return "\n".join(lines)


def device_connect(name: str, target: str, kind: str = ""):
    """Enregistre un appareil sous un nom (« tv salon ») et teste la liaison. target = IP, IP:port, adresse BLE ou MAC."""
    d = _load()
    last = d.get("_last_scan", {}).get(target.split(":")[0], {})
    kind = (kind or last.get("type") or ("ble" if re.fullmatch(r"([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}|[0-9A-Fa-f-]{36}", target) else "http")).lower()
    info = {"target": target, "kind": kind, "ip": target.split(":")[0], "mac": last.get("mac", ""), "label": last.get("name", "")}
    msg = "enregistré"
    if kind in ("android", "android-tv"):
        import phone
        hp = target if ":" in target else target + ":5555"
        msg = phone.adb("connect", hp, timeout=15)
        if "android-tv" == kind and "connected" not in msg.lower():
            msg += " (sur la TV : Paramètres → Système → Options pour les développeurs → Débogage réseau/ADB activé)"
        info["target"] = hp
    elif kind == "chromecast":
        try:
            cc = _cast(info)
            msg = f"Chromecast prêt : {cc.cast_info.friendly_name}"
        except Exception as e:
            msg = f"enregistré, test Chromecast impossible : {e}"
    elif kind == "ble":
        msg = ble_services(target)
    elif kind == "lg-tv":
        msg = _lg(info, "status", "", d)
    elif kind == "samsung-tv":
        msg = _samsung(info, "status", "")
    d[name.lower().strip()] = info
    _save(d)
    return f"{name} ({kind}, {info['target']}) : {msg}"[:3000]


def _cast(info):
    import pychromecast
    cc = pychromecast.get_chromecast_from_host((info["ip"], 8009, None, None, None))
    cc.wait(timeout=10)
    return cc


def _upnp_play(ip, url):
    """Envoie une URL média à un lecteur UPnP/DLNA (TV, enceinte)."""
    import httpx
    me, devs = None, _ssdp(2)
    loc = devs.get(ip, {}).get("location")
    if not loc:
        return "Pas de lecteur UPnP trouvé à cette adresse."
    x = httpx.get(loc, timeout=4).text
    m = re.search(r"AVTransport:1</serviceType>.*?<controlURL>([^<]+)", x, re.S)
    if not m:
        return "Cet appareil n'accepte pas la lecture UPnP (AVTransport absent)."
    ctrl = httpx.URL(loc).join(m.group(1))

    def soap(action, body):
        env = ('<?xml version="1.0"?><s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
               's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
               f'<u:{action} xmlns:u="urn:schemas-upnp-org:service:AVTransport:1"><InstanceID>0</InstanceID>{body}</u:{action}>'
               '</s:Body></s:Envelope>')
        return httpx.post(ctrl, content=env, timeout=6, headers={"Content-Type": 'text/xml; charset="utf-8"',
                          "SOAPACTION": f'"urn:schemas-upnp-org:service:AVTransport:1#{action}"'}).status_code
    a = soap("SetAVTransportURI", f"<CurrentURI>{url}</CurrentURI><CurrentURIMetaData></CurrentURIMetaData>")
    b = soap("Play", "<Speed>1</Speed>")
    return f"Lecture envoyée (UPnP {a}/{b})."


def _wol(mac):
    m = bytes.fromhex(re.sub(r"[^0-9a-fA-F]", "", mac))
    if len(m) != 6:
        return "Adresse MAC invalide."
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
    s.sendto(b"\xff" * 6 + m * 16, ("255.255.255.255", 9))
    s.close()
    return "Signal de réveil envoyé (l'appareil doit avoir Wake-on-LAN activé)."


ANDROID_KEYS = {"accueil": "KEYCODE_HOME", "home": "KEYCODE_HOME", "retour": "KEYCODE_BACK", "back": "KEYCODE_BACK",
                "play": "KEYCODE_MEDIA_PLAY_PAUSE", "pause": "KEYCODE_MEDIA_PLAY_PAUSE", "volume+": "KEYCODE_VOLUME_UP",
                "volume-": "KEYCODE_VOLUME_DOWN", "muet": "KEYCODE_VOLUME_MUTE", "veille": "KEYCODE_SLEEP", "reveil": "KEYCODE_WAKEUP",
                "power": "KEYCODE_POWER", "haut": "KEYCODE_DPAD_UP", "bas": "KEYCODE_DPAD_DOWN", "gauche": "KEYCODE_DPAD_LEFT",
                "droite": "KEYCODE_DPAD_RIGHT", "ok": "KEYCODE_DPAD_CENTER", "suivant": "KEYCODE_MEDIA_NEXT", "precedent": "KEYCODE_MEDIA_PREVIOUS"}


def device_action(name: str, action: str, value: str = ""):
    """Agit sur un appareil enregistré. Actions selon le type :
    chromecast : play_url (value=URL média), pause, play, stop, volume (0-100), status
    android / android-tv : key (accueil, retour, play, volume+, volume-, ok, haut/bas/gauche/droite, power…), text, open (URL ou paquet), screenshot
    upnp-media : play_url
    ble : services, read (value=uuid), write (value="uuid=hex")
    http (shelly, tasmota, esphome, wled…) : get (value=chemin ou URL), post (value="chemin|json"), on, off, toggle
    lg-tv / samsung-tv : on, off, volume, muet, key (accueil, retour, ok, haut…, volume+, chaine+), app (youtube, netflix, prime, disney, URL), message (LG), play, pause
    tout appareil avec MAC : wake (Wake-on-LAN)"""
    d = _load()
    info = d.get(name.lower().strip())
    if not info:
        hits = [k for k in d if not k.startswith("_") and name.lower() in k]
        info = d.get(hits[0]) if hits else None
    if not info:
        return f"Appareil « {name} » inconnu. Enregistrés : {', '.join(k for k in d if not k.startswith('_')) or 'aucun'} (device_connect)."
    k, a, v = info["kind"], action.lower().strip(), (value or "").strip()
    if a in ("wake", "wol", "reveille", "allume"):
        if info.get("mac"):
            return _wol(info["mac"])
    if k == "chromecast":
        cc = _cast(info)
        mc = cc.media_controller
        if a == "play_url":
            typ = "video/mp4" if re.search(r"\.(mp4|m3u8|webm|mov)", v, re.I) else "audio/mpeg" if re.search(r"\.(mp3|aac|ogg|wav)", v, re.I) else "image/jpeg" if re.search(r"\.(jpe?g|png)", v, re.I) else "video/mp4"
            mc.play_media(v, typ)
            mc.block_until_active(10)
            return f"Lecture lancée sur {cc.cast_info.friendly_name}."
        if a in ("pause", "play", "stop"):
            getattr(mc, a)()
            return f"{a} envoyé."
        if a == "volume":
            cc.set_volume(max(0, min(100, int(float(v or 50)))) / 100)
            return f"Volume {v} %."
        return f"{cc.cast_info.friendly_name} : appli {cc.app_display_name or 'aucune'}, volume {round(cc.status.volume_level * 100)} %, média {mc.status.title or '—'}"
    if k in ("android", "android-tv"):
        import phone
        t = info["target"]
        if a == "key":
            return phone.adb("-s", t, "shell", "input", "keyevent", ANDROID_KEYS.get(v.lower(), v.upper() if v.upper().startswith("KEYCODE") else "KEYCODE_" + v.upper())) or "Touche envoyée."
        if a == "text":
            return phone.adb("-s", t, "shell", "input", "text", v.replace(" ", "%s")) or "Texte tapé."
        if a == "open":
            if "://" in v:
                return phone.adb("-s", t, "shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", v) or "Lien ouvert."
            return phone.adb("-s", t, "shell", "monkey", "-p", v, "-c", "android.intent.category.LAUNCHER", "1")[:300]
        if a == "screenshot":
            p = pathlib.Path.home() / "Documents" / "Jarvis" / "Photos" / f"{name}-{int(time.time())}.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            r = subprocess.run([phone.adb_path(), "-s", t, "exec-out", "screencap", "-p"], capture_output=True, timeout=30, creationflags=NOWIN)
            p.write_bytes(r.stdout)
            return f"Capture : {p}"
        return "Actions Android : key, text, open, screenshot."
    if k == "lg-tv":
        r = _lg(info, a, v, d)
        _save(d)
        return r
    if k == "samsung-tv":
        return _samsung(info, a, v)
    if k == "upnp-media" or (a == "play_url" and k not in ("ble",)):
        return _upnp_play(info["ip"], v)
    if k == "ble":
        if a == "services":
            return ble_services(info["target"])
        return ble_io(info["target"], a, v)
    # HTTP local (Shelly, Tasmota, ESPHome, WLED, toute API)
    import httpx
    host = "http://" + info["target"] if "://" not in info["target"] else info["target"]
    if a in ("on", "off", "toggle"):
        for path in (f"/relay/0?turn={a}", f"/cm?cmnd=Power%20{a.upper()}", f"/light/0?turn={a}", f"/win&T={'1' if a == 'on' else '0' if a == 'off' else '2'}"):
            try:
                r = httpx.get(host + path, timeout=4)
                if r.status_code == 200:
                    return f"{a} envoyé ({path}) : {r.text[:200]}"
            except Exception:
                continue
        return "Aucune commande on/off reconnue : précise le chemin avec action=get."
    if a in ("get", "post"):
        url = v.split("|")[0]
        url = url if url.startswith("http") else host + "/" + url.lstrip("/")
        r = httpx.get(url, timeout=8) if a == "get" else httpx.post(url, json=json.loads(v.split("|", 1)[1] or "{}"), timeout=8)
        return f"{r.status_code} : {r.text[:1500]}"
    return "Action inconnue pour ce type. Voir la description de device_action."


TV_KEYS = {"accueil": ("HOME", "KEY_HOME"), "retour": ("BACK", "KEY_RETURN"), "ok": ("ENTER", "KEY_ENTER"), "haut": ("UP", "KEY_UP"),
           "bas": ("DOWN", "KEY_DOWN"), "gauche": ("LEFT", "KEY_LEFT"), "droite": ("RIGHT", "KEY_RIGHT"), "menu": ("MENU", "KEY_MENU"),
           "chaine+": ("CHANNELUP", "KEY_CHUP"), "chaine-": ("CHANNELDOWN", "KEY_CHDOWN"), "volume+": ("VOLUMEUP", "KEY_VOLUP"),
           "volume-": ("VOLUMEDOWN", "KEY_VOLDOWN"), "muet": ("MUTE", "KEY_MUTE"), "play": ("PLAY", "KEY_PLAY"), "pause": ("PAUSE", "KEY_PAUSE"),
           "source": ("INPUT", "KEY_SOURCE"), "info": ("INFO", "KEY_INFO")}
LG_APPS = {"youtube": "youtube.leanback.v4", "netflix": "netflix", "prime": "amazon", "disney": "com.disney.disneyplus-prod",
           "navigateur": "com.webos.app.browser", "live": "com.webos.app.livetv", "spotify": "spotify-beehive", "twitch": "twitch"}


def _lg(info, a, v, store):
    """TV LG webOS. 1re connexion : accepter la demande sur l'écran de la TV (clé gardée ensuite)."""
    import asyncio
    try:
        WebOsClient = _need("aiowebostv", "aiowebostv").WebOsClient
    except Exception as e:
        return f"Installation du pilote LG impossible : {e}"
    if a in ("on", "allume") and info.get("mac"):
        return _wol(info["mac"]) + " (TV LG : « Allumer via Wi-Fi » doit être activé dans Réglages → Connexion)."

    async def go():
        c = WebOsClient(info["ip"], info.get("key"))
        await c.connect()
        try:
            if c.client_key and c.client_key != info.get("key"):
                info["key"] = c.client_key
            if a in ("status", "test"):
                st = getattr(c, "tv_state", c)
                return f"TV LG connectée. Appli : {getattr(st, 'current_app_id', '?')}, volume {getattr(st, 'volume', '?')}."
            if a in ("off", "eteins", "power_off"):
                await c.power_off(); return "TV éteinte."
            if a == "volume":
                await c.set_volume(int(float(v or 15))); return f"Volume {v}."
            if a in ("muet", "mute"):
                await c.set_mute(True); return "Son coupé."
            if a in ("key", "touche"):
                await c.button(TV_KEYS.get(v.lower(), (v.upper(),))[0]); return "Touche envoyée."
            if a in ("app", "open", "lance"):
                if "://" in v:
                    await c.launch_app_with_params("com.webos.app.browser", {"target": v}); return "Lien ouvert dans le navigateur de la TV."
                await c.launch_app(LG_APPS.get(v.lower(), v)); return f"{v} lancé."
            if a in ("message", "toast"):
                await c.send_message(v); return "Message affiché sur la TV."
            if a in ("play", "pause", "stop"):
                await getattr(c, a)(); return f"{a} envoyé."
            if a == "source":
                await c.set_input(v); return f"Source {v}."
            if a == "apps":
                apps = await c.get_apps()
                return ", ".join(f"{x.get('title')}={x.get('id')}" for x in apps[:40])
            return "Actions TV LG : on, off, volume, muet, key, app (youtube, netflix, URL…), message, play, pause, source, apps."
        finally:
            await c.disconnect()
    try:
        return asyncio.run(go())
    except Exception as e:
        return f"TV LG injoignable ({type(e).__name__}: {str(e)[:120]}). TV allumée ? 1re fois : accepte la demande sur la TV."


def _samsung(info, a, v):
    """TV Samsung (Tizen). 1re connexion : autoriser sur l'écran de la TV (jeton gardé)."""
    try:
        SamsungTVWS = _need("samsungtvws", "samsungtvws").SamsungTVWS
    except Exception as e:
        return f"Installation du pilote Samsung impossible : {e}"
    if a in ("on", "allume") and info.get("mac"):
        return _wol(info["mac"])
    tok = BASE / "data" / f"samsung-{info['ip']}.token"
    try:
        tv = SamsungTVWS(host=info["ip"], port=8002, token_file=str(tok), name="Jarvis", timeout=8)
        if a in ("status", "test"):
            return f"TV Samsung : {tv.rest_device_info().get('device', {}).get('name', 'connectée')}."
        if a in ("off", "eteins"):
            tv.send_key("KEY_POWER"); return "TV éteinte."
        if a in ("key", "touche"):
            tv.send_key(TV_KEYS.get(v.lower(), (None, v.upper() if v.upper().startswith("KEY_") else "KEY_" + v.upper()))[1]); return "Touche envoyée."
        if a == "volume":
            return "Volume exact non géré sur Samsung : utilise key volume+ / volume-."
        if a in ("app", "open", "lance"):
            if "://" in v:
                tv.open_browser(v); return "Lien ouvert."
            apps = {"youtube": "111299001912", "netflix": "3201907018807", "prime": "3201910019365", "disney": "3201901017640", "spotify": "3201606009684"}
            tv.run_app(apps.get(v.lower(), v)); return f"{v} lancé."
        return "Actions TV Samsung : on, off, key, app (youtube, netflix, URL…)."
    except Exception as e:
        return f"TV Samsung injoignable ({type(e).__name__}: {str(e)[:120]}). 1re fois : autorise Jarvis sur la TV."


def ble_services(address):
    try:
        import asyncio
        from bleak import BleakClient

        async def go():
            async with BleakClient(address, timeout=15) as c:
                out = []
                for s in c.services:
                    for ch in s.characteristics:
                        out.append(f"{ch.uuid} [{','.join(ch.properties)}] {ch.description}")
                return out
        return "Caractéristiques BLE :\n" + "\n".join(asyncio.run(go())[:60])
    except Exception as e:
        return f"Connexion BLE impossible : {type(e).__name__} {str(e)[:150]}"


def ble_io(address, action, value):
    try:
        import asyncio
        from bleak import BleakClient

        async def go():
            async with BleakClient(address, timeout=15) as c:
                if action == "read":
                    b = await c.read_gatt_char(value)
                    txt = bytes(b).decode("utf-8", "ignore")
                    return f"hex={bytes(b).hex()} texte={txt!r}" + (f" valeur={b[0]}" if len(b) == 1 else "")
                if action == "write":
                    u, h = value.split("=", 1)
                    await c.write_gatt_char(u.strip(), bytes.fromhex(h.strip()), response=True)
                    return "Écrit."
                return "Actions BLE : services, read, write."
        return asyncio.run(go())
    except Exception as e:
        return f"Erreur BLE : {type(e).__name__} {str(e)[:150]}"


def device_list():
    d = _load()
    items = [f"- {k} : {v['kind']} {v['target']} {v.get('label', '')}" for k, v in d.items() if not k.startswith("_")]
    return "\n".join(items) or "Aucun appareil enregistré (devices_scan puis device_connect)."


def bluetooth_settings():
    """Ouvre les paramètres Bluetooth de Windows (appairage d'un nouvel appareil classique : écouteurs, enceinte…)."""
    os.startfile("ms-settings:bluetooth") if os.name == "nt" else None
    return "Paramètres Bluetooth ouverts. Mets l'appareil en mode appairage puis « Ajouter un appareil » (ou screen_task pour le faire à ta place)."


S = {"type": "string"}
SPECS = [
    ("devices_scan", "Cherche les appareils autour : Wi-Fi (TV, Chromecast, box, enceintes, imprimantes, prises connectées, téléphones…) "
     "et Bluetooth (montres, bracelets, écouteurs, capteurs). kind = all | wifi | bluetooth ; quick = sans balayage complet.",
     {"type": "object", "properties": {"kind": S, "quick": {"type": "boolean"}}}),
    ("device_connect", "Enregistre un appareil sous un nom et teste la liaison (Android/Android TV en ADB Wi-Fi, Chromecast, BLE, HTTP). "
     "target = IP, IP:port ou adresse Bluetooth ; kind facultatif (chromecast, android, android-tv, lg-tv, samsung-tv, upnp-media, ble, http).",
     {"type": "object", "properties": {"name": S, "target": S, "kind": S}, "required": ["name", "target"]}),
    ("device_action", device_action.__doc__.replace("\n    ", " "),
     {"type": "object", "properties": {"name": S, "action": S, "value": S}, "required": ["name", "action"]}),
    ("device_list", "Liste les appareils enregistrés.", {"type": "object", "properties": {}}),
    ("bluetooth_settings", "Ouvre les paramètres Bluetooth de Windows pour appairer un appareil classique.", {"type": "object", "properties": {}}),
]
FUNCS = {"devices_scan": devices_scan, "device_connect": device_connect, "device_action": device_action,
         "device_list": device_list, "bluetooth_settings": bluetooth_settings}
DANGEROUS = set()
