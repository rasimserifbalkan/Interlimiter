"""Lisans sayfasi (talimat S6.5) -- her Gelkansoft uruninde ayni bolumler.

Anahtar girme, durum, kullanilan/toplam cihaz, "Bu bilgisayardan kaldir",
"Anahtarimi kaybettim", "Pro'yu al".

**Ag cagrisi burada YAPILMAZ.** Sayfa yalnizca sinyal yayar; etkinlestirme ve birakma
ana pencerede `isci.py` uzerinden arka planda calisir -- ortak istemcinin kendi
dosyasi da "Blocking: call off the UI thread" diyor. Arayuz thread'inde cagrilsaydi
sunucu yavas cevap verdiginde pencere donardi (zaman asimi 10 sn).

Durum metni ortak istemcinin `Durum` kodundan uretilir; ceviri anahtari
`lisans.durum.<kod>`. Kod ne donerse o gosterilir: sunucu yokken "ulasilamadi",
anahtar bozuksa "gecersiz" -- sahte basari verilmez.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .. import ozellikler
from ..ceviri import D
from .gelkansoft_tema import BirincilDugme, Kart
from .gelkansoft_tema.bilesenler import alt_baslik_yazisi, baslik_yazisi
from .gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_12


class LisansSayfasi(QWidget):
    """Durum tutmaz; ana pencere `tazele()` ile besler."""

    etkinlestir_istendi = Signal(str)
    birak_istendi = Signal()
    pro_al_istendi = Signal()
    adres_istendi = Signal(str)

    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(0, BOSLUK_8, 0, 0)
        duzen.setSpacing(BOSLUK_12)

        kart = Kart()
        kart.duzen.setSpacing(BOSLUK_12)

        baslik = QLabel(D("lisans.baslik"))
        baslik.setFont(baslik_yazisi(baslik))
        kart.duzen.addWidget(baslik)

        self.durum = QLabel()
        self.durum.setFont(alt_baslik_yazisi(self.durum))
        self.durum.setWordWrap(True)
        kart.duzen.addWidget(self.durum)

        self.ayrinti = QLabel()
        self.ayrinti.setForegroundRole(QPalette.PlaceholderText)
        self.ayrinti.setWordWrap(True)
        kart.duzen.addWidget(self.ayrinti)

        self.anahtar = QLineEdit()
        self.anahtar.setPlaceholderText(D("lisans.anahtar_ipucu"))
        self.anahtar.setClearButtonEnabled(True)
        # Yapistirmada bosluk/satir sonu temizlenir (S6.5): e-postadan kopyalanan
        # anahtar cogu zaman sonunda satir sonu ya da bosluk tasiyor.
        self.anahtar.textChanged.connect(self._anahtar_temizle)
        self.anahtar.returnPressed.connect(self._etkinlestir)

        self.etkinlestir = BirincilDugme(D("lisans.etkinlestir"))
        self.etkinlestir.clicked.connect(self._etkinlestir)
        anahtar_satiri = QHBoxLayout()
        anahtar_satiri.setSpacing(BOSLUK_8)
        anahtar_satiri.addWidget(self.anahtar, 1)
        anahtar_satiri.addWidget(self.etkinlestir)
        kart.duzen.addLayout(anahtar_satiri)

        self.kaldir = QPushButton(D("lisans.kaldir"))
        self.kaldir.clicked.connect(self.birak_istendi)
        self.al = QPushButton(D("menu.pro_al"))
        self.al.clicked.connect(self.pro_al_istendi)
        alt_satir = QHBoxLayout()
        alt_satir.setSpacing(BOSLUK_8)
        alt_satir.addWidget(self.kaldir)
        alt_satir.addWidget(self.al)
        alt_satir.addStretch(1)
        kart.duzen.addLayout(alt_satir)

        self.kayip = QLabel(
            '<a href="kayip">' + D("lisans.kayip") + "</a>")
        self.kayip.linkActivated.connect(lambda _: self.adres_istendi.emit(D("lisans.kayip_adres")))
        kart.duzen.addWidget(self.kayip)

        duzen.addWidget(kart)
        duzen.addStretch(1)

    def _anahtar_temizle(self, metin: str) -> None:
        temiz = "".join(metin.split())
        if temiz != metin:
            self.anahtar.setText(temiz)   # imlec sona gider; yapistirmada sorun degil

    def _etkinlestir(self) -> None:
        anahtar = self.anahtar.text().strip()
        if anahtar:
            self.etkinlestir_istendi.emit(anahtar)

    def mesgul_ayarla(self, mesgul: bool) -> None:
        """Sunucu beklenirken dugmeler kilitli: iki kez gonderilmesin."""
        self.etkinlestir.setEnabled(not mesgul)
        self.kaldir.setEnabled(not mesgul)

    def anahtari_doldur(self, anahtar: str) -> None:
        """Tek tik etkinlestirme bagindan gelen anahtari alana yaz (S5.16.5).

        YALNIZ doldurur; etkinlestirmeyi kullanici baslatir.

        Imlec BASA alinir: `setText` imleci sona koyuyor ve alan uzun anahtarin
        SONUNU gosteriyordu (30 Eylul 2026, kurulu 1.0.4'te goruldu). Kullanici
        kendi anahtarini onunden tanir; kuyrugunu gorunce dogru anahtar mi diye
        emin olamiyor.
        """
        self.anahtar.setText(anahtar)
        self.anahtar.setCursorPosition(0)
        self.anahtar.setFocus()

    def tazele(self, sonuc, mesaj: str = "") -> None:
        """sonuc: ortak istemcinin `Sonuc` nesnesi. mesaj: son islemin sonucu (varsa)."""
        self.durum.setText(D("lisans.durum." + sonuc.durum.value))

        parcalar = []
        if sonuc.koltuk:
            parcalar.append(D("lisans.cihaz", kullanilan=sonuc.koltuk,
                              toplam=ozellikler.CIHAZ_SAYISI))
        if mesaj:
            parcalar.append(mesaj)
        self.ayrinti.setText("   ·   ".join(parcalar))
        self.ayrinti.setVisible(bool(parcalar))

        pro = sonuc.durum.pro
        self.al.setVisible(not pro)
        # "Bu bilgisayardan kaldir" yalniz gercekten bir anahtar varken anlamli
        self.kaldir.setVisible(sonuc.durum.value not in ("ucretsiz", "yapilandirilmamis"))
        self.setLayoutDirection(Qt.LayoutDirectionAuto)
