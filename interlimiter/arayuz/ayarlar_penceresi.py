"""Ayarlar penceresi (talimat S5.10, S5.15.3).

S5.15.3 duzeni: "Windows 11 Ayarlar duzeni -- sol bolum listesi, sagda gruplanmis
ayarlar (grup basligi + aciklama + kontrol); **degisiklik hemen uygulanir, 'Uygula'
dugmesi yok** (yeniden baslatma gerekiyorsa soylenir)."

Bu pencereden once dil ve birim Araclar menusunde alt menuydu; S5.10 "her uründe
Ayarlar penceresi" istiyor ve dagitilmis ayarlar "nereden degistiriyordum" sorusunu
doguruyordu.

Pencere DEGER TUTMAZ: her kontrol degisince ana pencerenin ilgili metodunu cagirir,
kaydetme ve uygulama orada -- iki yerde iki ayri kaydetme mantigi olmasin.
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import ceviri
from ..ceviri import D
from . import bicim
from .gelkansoft_tema import Kart
from .gelkansoft_tema.bilesenler import alt_baslik_yazisi
from .gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_12, BOSLUK_16


def _aciklama(metin: str) -> QLabel:
    from PySide6.QtGui import QPalette

    etiket = QLabel(metin)
    etiket.setWordWrap(True)
    etiket.setForegroundRole(QPalette.PlaceholderText)
    return etiket


class AyarlarPenceresi(QDialog):
    """Sol bolum listesi + sagda gruplanmis ayarlar. "Uygula" dugmesi YOK."""

    GEZINME_GENISLIK = 148

    def __init__(self, pencere):
        super().__init__(pencere)
        self.pencere = pencere
        self.setWindowTitle(D("ayarlar.baslik"))
        self.setModal(True)
        self.setMinimumWidth(560)

        self.bolumler = QListWidget()
        self.bolumler.setFixedWidth(self.GEZINME_GENISLIK)
        self.bolumler.setFrameShape(QListWidget.NoFrame)
        self.icerik = QStackedWidget()
        for anahtar, kurucu in (("ayarlar.genel", self._genel),
                                ("ayarlar.gorunum", self._gorunum),
                                ("ayarlar.baslangic", self._baslangic)):
            self.bolumler.addItem(D(anahtar))
            self.icerik.addWidget(kurucu())
        self.bolumler.currentRowChanged.connect(self.icerik.setCurrentIndex)
        self.bolumler.setCurrentRow(0)

        govde = QHBoxLayout()
        govde.setSpacing(BOSLUK_12)
        govde.addWidget(self.bolumler)
        govde.addWidget(self.icerik, 1)

        # S5.15.3: "Uygula" yok. Kapatma dugmesi var cunku pencere kipli.
        dugmeler = QDialogButtonBox(QDialogButtonBox.Close)
        dugmeler.button(QDialogButtonBox.Close).setText(D("genel.kapat"))
        dugmeler.rejected.connect(self.accept)

        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_16, BOSLUK_16, BOSLUK_16, BOSLUK_16)
        duzen.setSpacing(BOSLUK_16)
        duzen.addLayout(govde, 1)
        duzen.addWidget(dugmeler)

    # --- bolumler ---

    def _kart(self, baslik: str, aciklama: str) -> Kart:
        kart = Kart(baslik)
        if aciklama:
            kart.duzen.addWidget(_aciklama(aciklama))
        return kart

    def _sayfa(self, *kartlar) -> QWidget:
        sayfa = QWidget()
        duzen = QVBoxLayout(sayfa)
        duzen.setContentsMargins(0, 0, 0, 0)
        duzen.setSpacing(BOSLUK_12)
        for kart in kartlar:
            duzen.addWidget(kart)
        duzen.addStretch(1)
        return sayfa

    def _genel(self) -> QWidget:
        dil_karti = self._kart(D("ayarlar.dil"), D("ayarlar.dil_aciklama"))
        self.dil = QComboBox()
        for kod, ad, _ in ceviri.DILLER:
            self.dil.addItem(ad, kod)
        no = self.dil.findData(ceviri.aktif_dil())
        self.dil.setCurrentIndex(max(no, 0))
        self.dil.currentIndexChanged.connect(self._dil_degisti)
        dil_karti.duzen.addWidget(self.dil)

        birim_karti = self._kart(D("birim.menu"), D("ayarlar.birim_aciklama"))
        self.birim = QComboBox()
        self.birim.addItem(D("birim.oto"), bicim.OTOMATIK)
        for kod, (anahtar, _) in bicim.SABIT_BIRIMLER.items():
            self.birim.addItem(D(anahtar) + D("birim.sn"), kod)
        no = self.birim.findData(bicim.secili_birim())
        self.birim.setCurrentIndex(max(no, 0))
        self.birim.currentIndexChanged.connect(self._birim_degisti)
        birim_karti.duzen.addWidget(self.birim)

        return self._sayfa(dil_karti, birim_karti)

    def _gorunum(self) -> QWidget:
        tema = self._kart(D("ayarlar.tema"), D("ayarlar.tema_aciklama"))
        self.panel = QCheckBox(D("panel.goster"))
        self.panel.setChecked(self.pencere._panel_acik)
        self.panel.toggled.connect(self.pencere.eylem_panel.setChecked)
        gorunum = self._kart(D("ayarlar.pencere"), "")
        gorunum.duzen.addWidget(self.panel)
        return self._sayfa(tema, gorunum)

    def _baslangic(self) -> QWidget:
        kart = self._kart(D("ayarlar.baslangic"), D("ayarlar.baslangic_aciklama"))
        self.baslangic = QCheckBox(D("eylem.baslangic"))
        self.baslangic.setChecked(self.pencere.eylem_baslangic.isChecked())
        self.baslangic.setEnabled(self.pencere.eylem_baslangic.isEnabled())
        self.baslangic.toggled.connect(self.pencere.eylem_baslangic.setChecked)
        kart.duzen.addWidget(self.baslangic)
        return self._sayfa(kart)

    # --- degisiklikler ANINDA uygulanir ---

    def _dil_degisti(self, _no: int) -> None:
        kod = self.dil.currentData()
        if kod and kod != ceviri.aktif_dil():
            # Dil degisimi pencereyi yeniden kuruyor; bu pencere de kapanmali
            self.accept()
            self.pencere._dili_degistir(kod)

    def _birim_degisti(self, _no: int) -> None:
        kod = self.birim.currentData()
        if kod:
            self.pencere._birimi_degistir(kod)

    def keyPressEvent(self, olay):  # noqa: N802 (Qt adlandirmasi)
        """Esc kapatir (S5.14.4). Enter bir sey uygulamaz: zaten anlik uygulaniyor."""
        if olay.key() in (Qt.Key_Return, Qt.Key_Enter):
            olay.accept()
            return
        super().keyPressEvent(olay)
