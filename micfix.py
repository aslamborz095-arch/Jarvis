"""Réparation du micro Windows, lancée dans un processus à part (wake.fix_mic) : un plantage de la bibliothèque audio (COM) n'arrête plus Jarvis."""
import os, subprocess, sys


def fix_mic():
    """Répare seul le micro Windows : accès des applis de bureau autorisé, micros réactivés et volume à 100 %."""
    if os.name != "nt":
        return ""
    done = []
    try:
        import winreg
        for sub in (r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone",
                    r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone\NonPackaged"):
            k = winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, sub, 0, winreg.KEY_SET_VALUE)
            winreg.SetValueEx(k, "Value", 0, winreg.REG_SZ, "Allow"); winreg.CloseKey(k)
        done.append("accès micro autorisé")
    except Exception as e:
        done.append(f"accès: {e}"[:80])
    try:
        try:
            import pycaw  # noqa
        except ImportError:
            subprocess.run([sys.executable.replace("pythonw.exe", "python.exe"), "-m", "pip", "install", "-q", "pycaw"],
                           capture_output=True, creationflags=0x08000000)
        import comtypes
        from ctypes import cast, POINTER
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        comtypes.CoInitialize()
        n = 0
        mics = []
        try:
            from pycaw.constants import EDataFlow, DEVICE_STATE
            enum = AudioUtilities.GetDeviceEnumerator()
            col = enum.EnumAudioEndpoints(EDataFlow.eCapture.value, DEVICE_STATE.ACTIVE.value)
            mics = [col.Item(i) for i in range(col.GetCount())]
        except Exception:
            m = AudioUtilities.GetMicrophone()
            mics = [m] if m else []
        for m in mics:
            try:
                v = cast(m.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None), POINTER(IAudioEndpointVolume))
                v.SetMute(0, None); v.SetMasterVolumeLevelScalar(1.0, None); n += 1
            except Exception:
                pass
        done.append(f"{n} micro(s) réactivé(s) à 100 %")
    except Exception as e:
        done.append(f"volume: {e}"[:80])
    return " ; ".join(done)


if __name__ == "__main__":
    out = fix_mic()
    sys.stdout.buffer.write(out.encode("utf-8")); sys.stdout.flush()
    os._exit(0)          # sans nettoyage COM : c'est lui qui plante
