"""Contrôle de sécurité du PC : antivirus, pare-feu, mises à jour, accès à distance. Lecture seule, aucun réglage modifié (31/12)."""
import datetime, os, re

CV = r"SOFTWARE\Microsoft\Windows\CurrentVersion"


def _val(cle, nom):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, cle, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            return winreg.QueryValueEx(k, nom)[0]
    except OSError:
        return None


def _sous(cle):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, cle, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            return [winreg.EnumKey(k, i) for i in range(winreg.QueryInfoKey(k)[0])]
    except OSError:
        return []


def _date(n):
    """Heure Windows (centaines de nanosecondes depuis 1601) → date."""
    return datetime.date(1601, 1, 1) + datetime.timedelta(days=n // 864_000_000_000) if n else None


def lire():
    """Tout vient du registre : une seconde. PowerShell dépassait 75 s sur le PC chargé (31/12)."""
    import psutil
    d, df = {}, r"SOFTWARE\Microsoft\Windows Defender"
    try:
        marche = psutil.win_service_get("WinDefend").status() == "running"
        coupe = _val(df + r"\Real-Time Protection", "DisableRealtimeMonitoring") == 1 or _val(r"SOFTWARE\Policies\Microsoft\Windows Defender\Real-Time Protection", "DisableRealtimeMonitoring") == 1
        d["temps_reel"] = marche and not coupe
    except Exception:
        pass      # non lu : dit tel quel, jamais supposé
    if isinstance(v := _val(df + r"\Signature Updates", "SignaturesLastUpdated"), bytes) and (j := _date(int.from_bytes(v[:8], "little"))):
        d["age"] = max(0, (datetime.date.today() - j).days)
    av = r"SOFTWARE\Microsoft\Security Center\Provider\Av"
    d["autres"] = [n for k in _sous(av) if (n := _val(av + "\\" + k, "DISPLAYNAME"))]
    pf = r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy"
    e = {n: _val(pf + "\\" + k, "EnableFirewall") for n, k in (("Private", "StandardProfile"), ("Public", "PublicProfile"), ("Domain", "DomainProfile"))}
    d["pf_lu"], d["parefeu"] = any(v is not None for v in e.values()), [n for n, v in e.items() if v == 0]
    paq, dates = CV + r"\Component Based Servicing\Packages", []
    for k in _sous(paq):
        if k.startswith("Package_for_RollupFix") and (h := _val(paq + "\\" + k, "InstallTimeHigh")) is not None:
            dates.append(_date((h << 32) + (_val(paq + "\\" + k, "InstallTimeLow") or 0)))
    if dates := [x for x in dates if x]:
        d["maj"] = max(dates).isoformat()
    d["redemarrer"] = bool(_sous(CV + r"\WindowsUpdate\Auto Update") and "RebootRequired" in _sous(CV + r"\WindowsUpdate\Auto Update"))
    d["uac"], d["bureau_distant"] = _val(CV + r"\Policies\System", "EnableLUA"), _val(r"SYSTEM\CurrentControlSet\Control\Terminal Server", "fDenyTSConnections")
    d["build"] = int(_val(r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "CurrentBuildNumber") or 0)
    return d


def bilan(d, auj=None):
    """→ (à corriger, à surveiller, en ordre) ; ce qui n'a pas pu être lu est dit, jamais supposé bon."""
    auj = auj or datetime.date.today()
    R, S, V, nul = [], [], [], []
    autres = [x for x in d.get("autres") or [] if x and not re.search(r"(?i)defender", x)]
    if d.get("temps_reel"):
        V.append("antivirus Windows actif")
    elif autres:
        V.append(f"antivirus présent : {', '.join(autres[:2])}")
        S.append(f"Vérifiez que {autres[0]} est bien à jour : ouvrez-le une fois.")
    elif d.get("temps_reel") is False:
        R.append("Aucun antivirus actif. Sécurité Windows, « Protection contre les virus », activez la protection en temps réel.")
    else:
        nul.append("l'antivirus")
    if d.get("temps_reel") and d.get("age") is not None:
        if d["age"] > 7:
            R.append(f"Définitions de virus vieilles de {d['age']} jours. Sécurité Windows, « Rechercher les mises à jour ».")
        else:
            V.append("définitions de virus récentes")
        if (d.get("analyse") or 0) > 30:
            S.append("Aucune analyse rapide depuis plus d'un mois. Sécurité Windows, « Analyse rapide » : dix minutes.")
    if d.get("pf_lu"):
        noms = {"Domain": "domaine", "Private": "privé", "Public": "public"}
        (R.append(f"Pare-feu coupé sur le réseau {' et '.join(noms.get(x, x) for x in d['parefeu'])}. Sécurité Windows, « Pare-feu et protection réseau », activez-le.") if d.get("parefeu") else V.append("pare-feu actif"))
    else:
        nul.append("le pare-feu")
    try:
        j = (auj - datetime.date.fromisoformat(d.get("maj") or "")).days
        (R.append(f"Dernière mise à jour de Windows il y a {j} jours. Paramètres, « Windows Update ».") if j > 45 else V.append("Windows mis à jour récemment"))
    except ValueError:
        nul.append("la date des mises à jour")
    if d.get("redemarrer"):
        S.append("Une mise à jour attend un redémarrage.")
    if d.get("build") and d["build"] < 22000:
        recent = "Windows mis à jour récemment" in V
        S.append("Vous êtes sous Windows 10. Une mise à jour récente est installée : le PC semble inscrit aux correctifs prolongés, gratuits jusqu'au 12 octobre 2027. Après cette date, il faudra Windows 11 ou un autre PC." if recent else "Vous êtes sous Windows 10. Il ne reçoit des correctifs que si le PC est inscrit aux mises à jour de sécurité étendues, gratuites pour les particuliers, jusqu'au 12 octobre 2027. Vérifiez : Paramètres, « Windows Update », lien « S'inscrire ».")
    if d.get("uac") == 0:
        R.append("Le contrôle de compte Windows est coupé : un programme peut tout modifier sans demander.")
    elif d.get("uac") == 1:
        V.append("demande d'autorisation des programmes active")
    if d.get("bureau_distant") == 0:
        S.append("Le Bureau à distance est ouvert. Si vous ne vous en servez pas : Paramètres, Système, « Bureau à distance », désactivez.")
    elif d.get("bureau_distant") == 1:
        V.append("Bureau à distance fermé")
    return R, S, V, nul


def pc_security():
    if os.name != "nt":
        return "Contrôle de sécurité possible seulement sur le PC Windows."
    try:
        d = lire()
    except Exception as x:
        print(f"[protection] {type(x).__name__}", flush=True)
        d = {}
    if not d:
        return "Windows n'a pas répondu au contrôle de sécurité. Redemandez-moi dans quelques minutes."
    return texte(*bilan(d))


def texte(R, S, V, nul):
    t = [f"Sécurité du PC : {len(R)} point{'s' if len(R) > 1 else ''} à corriger." if R else "Sécurité du PC : rien d'urgent." if not nul else "Sécurité du PC : rien d'urgent dans ce que j'ai pu lire."]
    if R:
        t.append("À corriger :\n" + "\n".join("- " + x for x in R))
    if S:
        t.append("À surveiller :\n" + "\n".join("- " + x for x in S))
    if V:
        t.append("En ordre : " + ", ".join(V) + ".")
    if nul:
        t.append("Pas pu lire : " + ", ".join(nul) + ".")
    return "\n".join(t + ["Je n'ai rien modifié."])


SPECS = [("pc_security", "Contrôle de sécurité du PC, lecture seule : antivirus, pare-feu, mises à jour de Windows, accès à distance. Dit ce qui est à corriger et où.", {"type": "object", "properties": {}, "required": []})]
FUNCS = {"pc_security": pc_security}
DANGEROUS = set()
