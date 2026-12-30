"""Liste des programmes en cours, en un seul appel à Windows (quelques millisecondes). psutil interroge chaque programme un par un : 17 s mesurées sur le PC chargé (30/12)."""
import os


def _windows():
    import ctypes, struct
    f, n = ctypes.windll.ntdll.NtQuerySystemInformation, 1 << 20
    f.argtypes, f.restype = [ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)], ctypes.c_long
    for _ in range(6):
        b, lu = ctypes.create_string_buffer(n), ctypes.c_ulong()
        r = f(5, b, n, ctypes.byref(lu)) & 0xFFFFFFFF      # 5 : SystemProcessInformation
        if r != 0xC0000004:      # tampon trop petit
            break
        n = max(n * 2, lu.value + 65536)
    if r:
        raise OSError(f"NtQuerySystemInformation {r:#x}")
    d, base, o, L = b.raw, ctypes.addressof(b), 0, []
    while True:
        suite, = struct.unpack_from("<I", d, o)
        user, noyau = struct.unpack_from("<qq", d, o + 40)
        lg, = struct.unpack_from("<H", d, o + 56)
        ptr, = struct.unpack_from("<Q", d, o + 64)
        pid, = struct.unpack_from("<Q", d, o + 80)
        rss, = struct.unpack_from("<Q", d, o + 144)
        p = ptr - base
        nom = d[p:p + lg].decode("utf-16-le", "replace") if ptr and 0 <= p <= n - lg else "System Idle Process" if not pid else ""
        L.append((pid, nom, rss, (user + noyau) / 1e7))
        if not suite:
            return L
        o += suite


def liste():
    """[(numéro, nom, octets de mémoire, secondes de processeur)]"""
    import struct
    if os.name == "nt" and struct.calcsize("P") == 8:
        try:
            return _windows()
        except Exception as e:
            print(f"[taches] appel direct impossible, psutil : {type(e).__name__} {e}", flush=True)
    import psutil
    L = []
    for p in psutil.process_iter(["pid", "name", "memory_info", "cpu_times"]):
        i = p.info
        if i["name"]:
            L.append((i["pid"], i["name"], i["memory_info"].rss if i["memory_info"] else 0, sum(i["cpu_times"][:2]) if i["cpu_times"] else 0))
    return L


def mesure(pause=1.0):
    """[(nom, octets, % du processeur entier)], une ligne par programme en cours."""
    import time
    a, t = {x[0]: x[3] for x in liste()}, time.perf_counter()
    time.sleep(pause)
    b, d, n = liste(), time.perf_counter() - t, os.cpu_count() or 1
    return [(nom, rss, max(0, s - a.get(pid, s)) / d / n * 100) for pid, nom, rss, s in b if nom != "System Idle Process"]
