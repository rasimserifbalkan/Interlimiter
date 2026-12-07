"""Ilk acilis tanitimi (talimat S5.14.7).

Kurallar:
  - **En fazla 3 adim** ve **atlanabilir**.
  - **Ilk adim ise yarar bir sey yaptirir** (burada: uygulama ekleme).
  - Yonetici yetkisi / surucu gerekiyorsa nedeni tek cumleyle soylenir.
  - **Ilk acilista Pro teklifi, hesap acma, e-posta isteme YOK** -- bu pencerede
    Pro kelimesi bilerek gecmiyor.

Bir kez gosterilir; `ayarlar.json` icindeki bayrakla isaretlenir. Kullanici atlarsa da
isaretlenir: "atla" da bir cevaptir, tekrar sormak israr olur.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import ayarlar
from ..ceviri import D
from .gelkansoft_tema import BirincilDugme
from .gelkansoft_tema.bilesenler import baslik_yazisi
from .gelkansoft_tema import simge
from .gelkansoft_tema.belirtecler import BOSLUK_8, BOSLUK_12, BOSLUK_16, BOSLUK_24

BAYRAK = "karsilama_gosterildi"


def gosterilsin_mi() -> bool:
    return not ayarlar.ayarlari_oku().get(BAYRAK)


def gosterildi_isaretle() -> None:
    ayarlar.ayar_yaz(BAYRAK, True)


class Karsilama(QDialog):
    """Uc adim: ne yapar (+ hemen dene), neden yonetici, nerede calisir."""

    uygulama_ekle_istendi = Signal()
    baslangic_istendi = Signal(bool)

    def __init__(self, ebeveyn=None, baslangic_acik: bool = False):
        super().__init__(ebeveyn)
        self.setWindowTitle(D("karsilama.baslik"))
        self.setModal(True)
        self.setMinimumWidth(520)

        self.sayfalar = QStackedWidget()
        self.sayfalar.addWidget(self._adim1())
        self.sayfalar.addWidget(self._adim2())
        self.sayfalar.addWidget(self._adim3(baslangic_acik))

        self.atla = QPushButton(D("karsilama.atla"))
        self.atla.clicked.connect(self._bitir)
        self.geri = QPushButton(D("karsilama.geri"))
        self.geri.clicked.connect(self._geri)
        self.ileri = BirincilDugme(D("karsilama.ileri"))
        self.ileri.clicked.connect(self._ileri)

        dugmeler = QHBoxLayout()
        dugmeler.setSpacing(BOSLUK_8)
        dugmeler.addWidget(self.atla)
        dugmeler.addStretch(1)
        dugmeler.addWidget(self.geri)
        dugmeler.addWidget(self.ileri)

        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_24, BOSLUK_24, BOSLUK_24, BOSLUK_24)
        duzen.setSpacing(BOSLUK_16)
        duzen.addWidget(self.sayfalar, 1)
        duzen.addLayout(dugmeler)

        self.sayfalar.currentChanged.connect(lambda _: self._dugmeleri_tazele())
        self._dugmeleri_tazele()

    def _sayfa(self, simge_adi: str, baslik: str, metin: str) -> QWidget:
        sayfa = QWidget()
        duzen = QVBoxLayout(sayfa)
        duzen.setContentsMargins(0, 0, 0, 0)
        duzen.setSpacing(BOSLUK_12)

        ust = QHBoxLayout()
        ust.setSpacing(BOSLUK_12)
        ikon = QLabel()
        ikon.setPixmap(simge(simge_adi, 32).pixmap(32, 32))
        ust.addWidget(ikon, 0, Qt.AlignTop)
        baslik_etiketi = QLabel(baslik)
        baslik_etiketi.setFont(baslik_yazisi(baslik_etiketi))
        baslik_etiketi.setWordWrap(True)
        ust.addWidget(baslik_etiketi, 1)
        duzen.addLayout(ust)

        govde = QLabel(metin)
        govde.setWordWrap(True)
        duzen.addWidget(govde)
        duzen.addStretch(1)
        self._son_duzen = duzen
        return sayfa

    def _adim1(self) -> QWidget:
        sayfa = self._sayfa("arrow_sync", D("karsilama.adim1_baslik"), D("karsilama.adim1"))
        # S5.14.7: "ilk adim ise yarar bir sey yaptirir"
        dene = QPushButton(D("eylem.ekle"))
        dene.clicked.connect(self._hemen_ekle)
        satir = QHBoxLayout()
        satir.addWidget(dene)
        satir.addStretch(1)
        self._son_duzen.insertLayout(self._son_duzen.count() - 1, satir)
        return sayfa

    def _adim2(self) -> QWidget:
        return self._sayfa("shield", D("karsilama.adim2_baslik"), D("karsilama.adim2"))

    def _adim3(self, baslangic_acik: bool) -> QWidget:
        sayfa = self._sayfa("settings", D("karsilama.adim3_baslik"), D("karsilama.adim3"))
        self.baslangic = QCheckBox(D("eylem.baslangic"))
        self.baslangic.setChecked(baslangic_acik)
        satir = QHBoxLayout()
        satir.addWidget(self.baslangic)
        satir.addStretch(1)
        self._son_duzen.insertLayout(self._son_duzen.count() - 1, satir)
        return sayfa

    # --- gezinme ---

    def _dugmeleri_tazele(self) -> None:
        no = self.sayfalar.currentIndex()
        son = no == self.sayfalar.count() - 1
        self.geri.setEnabled(no > 0)
        self.ileri.setText(D("karsilama.bitti") if son else D("karsilama.ileri"))
        self.atla.setVisible(not son)

    def _geri(self) -> None:
        self.sayfalar.setCurrentIndex(max(0, self.sayfalar.currentIndex() - 1))

    def _ileri(self) -> None:
        no = self.sayfalar.currentIndex()
        if no == self.sayfalar.count() - 1:
            self.baslangic_istendi.emit(self.baslangic.isChecked())
            self._bitir()
            return
        self.sayfalar.setCurrentIndex(no + 1)

    def _hemen_ekle(self) -> None:
        self._bitir()
        self.uygulama_ekle_istendi.emit()

    def _bitir(self) -> None:
        # "Atla" da bir cevaptir: tekrar sormak israr olur (S5.16.6 nagging).
        gosterildi_isaretle()
        self.accept()
