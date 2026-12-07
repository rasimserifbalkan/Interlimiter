"""WinDivert surucusunun hazir olup olmadigini kontrol eder.

Surucu yuklenemezse kullaniciya ne yapacagini soyleyen bir mesaj uretir --
"bir hata olustu" deyip birakmak burada ise yaramaz.
"""
import ctypes
import os

from ..ceviri import D


class SurucuHatasi(Exception):
    pass


def yonetici_mi() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _pydivert_var_mi() -> tuple[bool, str]:
    try:
        import pydivert  # noqa: F401
        from pydivert.consts import Layer
    except ImportError as e:
        return False, D("surucu.pydivert_yok", hata=e)

    if not hasattr(Layer, "FLOW"):
        return False, D("surucu.pydivert_eski")
    return True, ""


def durum() -> tuple[bool, str]:
    """(hazir_mi, mesaj) dondurur. Hazirsa mesaj bos degil, bilgi amacli."""
    if os.name != "nt":
        return False, D("surucu.yalniz_windows")

    if not yonetici_mi():
        return False, (
            D("surucu.yonetici")
        )

    tamam, mesaj = _pydivert_var_mi()
    if not tamam:
        return False, mesaj

    # Gercek sinav: surucuyu ac. Antivirus engellediyse ya da imza sorunu
    # varsa burada patlar.
    import pydivert
    from pydivert.consts import Flag, Layer

    try:
        with pydivert.WinDivert("false", layer=Layer.NETWORK, flags=Flag.SNIFF | Flag.RECV_ONLY):
            pass
    except Exception as e:
        return False, (
            D("surucu.yuklenemedi", hata=e)
        )

    return True, D("surucu.hazir", surum=getattr(pydivert, "__version__", "?"))


def zorunlu_kontrol() -> None:
    """Hazir degilse SurucuHatasi firlatir."""
    tamam, mesaj = durum()
    if not tamam:
        raise SurucuHatasi(mesaj)
