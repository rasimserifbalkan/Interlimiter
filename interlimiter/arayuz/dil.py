"""Secilen dili Qt tarafina uygular.

Dil degisince uc sey birden degismeli, yoksa arayuz karisir:
  1. Bizim metinlerimiz (ceviri modulu),
  2. Qt'nin kendi metinleri (Tamam/Iptal, dosya secici) ve sayi bicimi,
  3. Yerlesim yonu (Arapca sagdan sola).
"""
import os
import sys

import PySide6
from PySide6.QtCore import QLocale, Qt, QTranslator

from .. import ceviri

_cevirmen: QTranslator | None = None


def uygula(uygulama, kod: str) -> str:
    """Dili kur, gecerli dil kodunu dondur."""
    global _cevirmen

    kod = ceviri.dili_ayarla(kod)
    yerel = QLocale(ceviri.yerel_ayar(kod))
    # Sayi kutulari ve tablo ondalik ayracini buradan alir ("1,5" / "1.5")
    QLocale.setDefault(yerel)

    if _cevirmen is not None:
        uygulama.removeTranslator(_cevirmen)
        _cevirmen = None

    dizin = os.path.join(os.path.dirname(PySide6.__file__), "translations")
    cevirmen = QTranslator(uygulama)
    if cevirmen.load(yerel, "qtbase", "_", dizin):
        uygulama.installTranslator(cevirmen)
        _cevirmen = cevirmen
    elif kod != "en":
        # Ingilizce zaten Qt'nin govde dili, dosyasi yok. Digerlerinde eksikse
        # yalnizca Qt'nin kendi metinleri Ingilizce kalir, uygulama calisir.
        print(f"Qt cevirisi yuklenemedi ({kod}): {dizin}", file=sys.stderr)

    uygulama.setLayoutDirection(
        Qt.RightToLeft if ceviri.sagdan_sola(kod) else Qt.LeftToRight
    )
    return kod


def baslangic_dili() -> str:
    """Kayitli tercih, yoksa Windows'un dili, o da desteklenmiyorsa Ingilizce."""
    kayitli = ayarlar_dili()
    return kayitli if kayitli else ceviri.sistem_dili()


def ayarlar_dili() -> str | None:
    from .. import ayarlar

    kod = ayarlar.ayarlari_oku().get("dil")
    return kod if kod in ceviri.KODLAR else None
