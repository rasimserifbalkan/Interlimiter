"""Gezinmedeki "Pro" sayfasi (talimat S5.16.4a, karar 2026-09-28).

Kullanici "Pro'da ne var?" sorusunun cevabini her zaman **ayni yerde** bulur, ama
hicbir sey onu takip etmez: bu sayfa yalnizca kullanici gezinmeden secince ya da
kilitli bir ozellikten "Pro'yu al" deyince acilir. Kendiliginden acilmaz.

Iki kural bu dosyada kodlanmistir:

1. **Icerik `ozellikler.py`'den URETILIR, elle yazilmaz.** Boylece kodda calismayan
   bir ozellik buraya hicbir zaman giremez ([M]: "Kodda calismayan ozellik Pro diye
   satilmaz ve siteye yazilmaz"). Yazilmamis Pro ozellikleri listede YOKTUR.
2. **Afis, animasyon, geri sayim, sahte aciliyet yok** (S5.16.6). Sayfa sade; diger
   bolumlerle ayni gorunumde.

Odeme ALINMAZ: "Pro'yu al" sistem tarayicisinda siteyi acar (S5.16.1).
"""
from PySide6.QtCore import QLocale, Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .. import ozellikler
from ..ceviri import D
from .gelkansoft_tema import BirincilDugme, Kart
from .gelkansoft_tema.bilesenler import alt_baslik_yazisi, baslik_yazisi
from .gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_12, BOSLUK_16

def _para(deger: str) -> str:
    """Fiyati kullanicinin dilindeki ondalik ayraciyla yazar (CLAUDE.md).

    Kanonik deger `ozellikler.py`'de noktali durur; Turkcede "14,99",
    Ingilizcede "14.99" gorunur.
    """
    return QLocale().toString(float(deger), "f", 2)


VAR = "✓"   # checkmark
YOK = "—"   # em dash


class ProSayfasi(QWidget):
    """Ucretsiz/Pro karsilastirmasi + fiyat + tek birincil dugme."""

    pro_al_istendi = Signal()
    lisans_istendi = Signal()

    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(0, BOSLUK_8, 0, 0)
        duzen.setSpacing(BOSLUK_12)

        kart = Kart()
        kart.duzen.setSpacing(BOSLUK_12)

        baslik = QLabel(D("pro.baslik", ad="Interlimiter"))
        baslik.setFont(baslik_yazisi(baslik))
        kart.duzen.addWidget(baslik)

        deger = QLabel(D("pro.deger"))
        deger.setWordWrap(True)
        kart.duzen.addWidget(deger)

        kart.duzen.addLayout(self._tablo())

        fiyat = QLabel(D("pro.fiyat",
                         fiyat=_para(ozellikler.FIYAT_USD),
                         cihaz=ozellikler.CIHAZ_SAYISI))
        fiyat.setFont(alt_baslik_yazisi(fiyat))
        fiyat.setWordWrap(True)
        kart.duzen.addWidget(fiyat)

        lansman = QLabel(D("pro.lansman", fiyat=_para(ozellikler.LANSMAN_FIYAT_USD)))
        lansman.setForegroundRole(QPalette.PlaceholderText)
        lansman.setWordWrap(True)
        kart.duzen.addWidget(lansman)

        self.al = BirincilDugme(D("menu.pro_al"))
        self.al.clicked.connect(self.pro_al_istendi)
        self.anahtarim_var = QPushButton(D("pro.anahtarim_var"))
        self.anahtarim_var.clicked.connect(self.lisans_istendi)
        dugmeler = QHBoxLayout()
        dugmeler.setSpacing(BOSLUK_8)
        dugmeler.addWidget(self.al)
        dugmeler.addWidget(self.anahtarim_var)
        dugmeler.addStretch(1)
        kart.duzen.addLayout(dugmeler)

        iade = QLabel(D("pro.iade", gun=ozellikler.IADE_GUN))
        iade.setForegroundRole(QPalette.PlaceholderText)
        iade.setWordWrap(True)
        kart.duzen.addWidget(iade)

        duzen.addWidget(kart)
        duzen.addStretch(1)

    def _tablo(self) -> QGridLayout:
        """Ucretsiz/Pro karsilastirmasi -- satirlar `ozellikler.py`'den uretilir.

        Yazilmamis Pro ozelligi buraya GIRMEZ: `calisan_pro_ozellikleri()` yalnizca
        `yazildi=True` olanlari verir.
        """
        izgara = QGridLayout()
        izgara.setHorizontalSpacing(BOSLUK_16)
        izgara.setVerticalSpacing(BOSLUK_8)
        izgara.setColumnStretch(0, 1)

        for sutun, anahtar in ((1, "durum.lisans_ucretsiz"), (2, "durum.lisans_pro")):
            basi = QLabel(D(anahtar))
            basi.setFont(alt_baslik_yazisi(basi))
            basi.setAlignment(Qt.AlignCenter)
            izgara.addWidget(basi, 0, sutun)

        satir = 1
        for o in ozellikler.OZELLIKLER:
            if o.pro and not o.yazildi:
                continue          # [M]: kodda calismayan ozellik listelenmez
            ad = QLabel(D(ozellikler.ad_anahtari(o)))
            ad.setWordWrap(True)
            izgara.addWidget(ad, satir, 0)
            for sutun, isaret in ((1, YOK if o.pro else VAR), (2, VAR)):
                hucre = QLabel(isaret)
                hucre.setAlignment(Qt.AlignCenter)
                if isaret == YOK:
                    hucre.setForegroundRole(QPalette.PlaceholderText)
                izgara.addWidget(hucre, satir, sutun)
            satir += 1

            if o.pro:
                fayda = QLabel(D(ozellikler.fayda_anahtari(o)))
                fayda.setWordWrap(True)
                fayda.setForegroundRole(QPalette.PlaceholderText)
                izgara.addWidget(fayda, satir, 0, 1, 3)
                satir += 1
        return izgara
