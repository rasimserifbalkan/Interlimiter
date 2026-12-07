"""Yerlesik cevrimdisi yardim (talimat S5.14.6). **CHM KULLANILMAZ.**

Neden CHM degil: Microsoft HTML Help 2000'lerin ortasindan beri gelistirilmiyor;
internetten inen CHM "Mark of the Web" yuzunden bos aciliyor; Outlook engelliyor ve
bicim kotu amacli yazilim tasiyicisi olarak biliniyor.

Kaynak: `interlimiter/yardim/<dil>/*.md`, program icinde `QTextBrowser` ile gosterilir.
Qt Markdown'i kendisi ciziyor -- **ek bagimlilik yok, JavaScript yok**.

F1 **baglama duyarli**: acik olan bolume gore konu secilir (S5.14.6).
"""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QListWidget,
    QTextBrowser,
    QVBoxLayout,
)

from .. import ceviri
from ..ceviri import D
from .gelkansoft_tema.belirtecler import BOSLUK_12, BOSLUK_16

KLASOR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "yardim")
YEDEK_DIL = "en"

# (dosya adi, baslik ceviri anahtari) -- sira ekranda gorunen siradir.
KONULAR = (
    ("baslarken", "yardim.baslarken"),
    ("limit-ve-engel", "yardim.limit"),
    ("kurallar-ve-profiller", "yardim.kurallar"),
    ("pro", "yardim.pro"),
    ("lisans", "yardim.lisans"),
    ("kisayollar", "yardim.kisayollar"),
    ("gizlilik", "yardim.gizlilik"),
    ("sorun-giderme", "yardim.sorun"),
)


def konu_dosyasi(ad: str, dil: str | None = None) -> str | None:
    """Konunun dosya yolu: once kullanicinin dili, yoksa Ingilizce."""
    dil = dil or ceviri.aktif_dil()
    for kod in (dil, YEDEK_DIL):
        yol = os.path.join(KLASOR, kod, ad + ".md")
        if os.path.isfile(yol):
            return yol
    return None


def konu_metni(ad: str) -> str:
    yol = konu_dosyasi(ad)
    if yol is None:
        return D("yardim.bulunamadi")
    try:
        with open(yol, encoding="utf-8") as d:
            return d.read()
    except OSError:
        return D("yardim.bulunamadi")


class YardimPenceresi(QDialog):
    """Solda konu listesi, sagda metin. Kipsiz: kullanici yardimi acik tutabilsin."""

    def __init__(self, ebeveyn=None, konu: str = "baslarken"):
        super().__init__(ebeveyn)
        self.setWindowTitle(D("yardim.baslik"))
        self.resize(820, 600)

        self.konular = QListWidget()
        self.konular.setFixedWidth(200)
        self.konular.setFrameShape(QListWidget.NoFrame)
        for ad, anahtar in KONULAR:
            self.konular.addItem(D(anahtar))
        self.konular.currentRowChanged.connect(self._konu_degisti)

        self.metin = QTextBrowser()
        self.metin.setOpenExternalLinks(True)   # site baglantilari tarayicida
        self.metin.setOpenLinks(False)
        self.metin.anchorClicked.connect(self._bag_tiklandi)

        govde = QHBoxLayout()
        govde.setSpacing(BOSLUK_12)
        govde.addWidget(self.konular)
        govde.addWidget(self.metin, 1)

        dugmeler = QDialogButtonBox(QDialogButtonBox.Close)
        dugmeler.button(QDialogButtonBox.Close).setText(D("genel.kapat"))
        dugmeler.rejected.connect(self.close)

        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(BOSLUK_16, BOSLUK_16, BOSLUK_16, BOSLUK_16)
        duzen.setSpacing(BOSLUK_16)
        duzen.addLayout(govde, 1)
        duzen.addWidget(dugmeler)

        self.konuya_git(konu)

    def konuya_git(self, ad: str) -> None:
        """F1 baglama duyarli: acik bolumun konusu secilir."""
        adlar = [a for a, _ in KONULAR]
        self.konular.setCurrentRow(adlar.index(ad) if ad in adlar else 0)

    def _konu_degisti(self, satir: int) -> None:
        if 0 <= satir < len(KONULAR):
            self.metin.setMarkdown(konu_metni(KONULAR[satir][0]))
            self.metin.verticalScrollBar().setValue(0)

    def _bag_tiklandi(self, adres) -> None:
        """Ic baglantilar konuya gider, dis baglantilar tarayicida acilir."""
        if adres.isRelative():
            self.konuya_git(adres.toString().removesuffix(".md"))
            return
        QDesktopServices.openUrl(adres)

    def keyPressEvent(self, olay):  # noqa: N802 (Qt adlandirmasi)
        if olay.key() == Qt.Key_Escape:
            self.close()
            return
        super().keyPressEvent(olay)
