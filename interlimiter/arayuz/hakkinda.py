"""Hakkinda penceresi: urun kimligi, surum, destek ve yasal baglantilar.

urun-standardi.md A.1 gereklilikleri: urun adi, surum (tek kaynaktan),
(c) Gelkansoft, destek e-postasi, gizlilik ve ucuncu taraf lisanslar
baglantilari, "Destek icin log klasorunu ac".

Surum ayarlar.SURUM'dan okunur -- ikinci bir yere yazilmaz.

Baglanti adresleri dil dosyalarindan geliyor, kodda dil kontrolu yok: site
bugun TR + EN, diger sekiz dilin dosyasinda Ingilizce adres yazili. Site baska
bir dile cevrilirse yalnizca o dilin JSON'u degisir.
"""
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from .. import ayarlar, gunluk, yollar
from ..ceviri import D
from . import gorsel

DESTEK_EPOSTA = "support@gelkansoft.com"


class HakkindaPenceresi(QDialog):
    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        self.setWindowTitle(D("hakkinda.baslik", ad=ayarlar.UYGULAMA_ADI))
        self.setModal(True)

        duzen = QVBoxLayout(self)
        duzen.setSpacing(12)

        # --- kimlik ---
        simge = QLabel()
        simge.setPixmap(gorsel.uygulama_ikonu().pixmap(48, 48))
        ad = QLabel(f"<b>{ayarlar.UYGULAMA_ADI}</b>")
        surum = QLabel(D("hakkinda.surum", surum=ayarlar.SURUM))
        telif = QLabel(f"© 2026 {ayarlar.SAGLAYICI}")

        bas = QHBoxLayout()
        bas.addWidget(simge)
        yazi = QVBoxLayout()
        yazi.addWidget(ad)
        yazi.addWidget(surum)
        yazi.addWidget(telif)
        bas.addLayout(yazi)
        bas.addStretch(1)
        duzen.addLayout(bas)

        duzen.addWidget(QLabel(D("hakkinda.aciklama")))

        # S5.16.8: tek cumlelik guven bildirimi. Iddia mimariyle birebir ve
        # testlerle dogrulanmis: urun kodunda ag cagrisi yok (test_telemetri_yok),
        # ortak istemcinin govdesi yalniz {anahtar, urun, makine_ozeti}.
        gizlilik = QLabel(D("hakkinda.gizlilik_cumlesi"))
        gizlilik.setWordWrap(True)
        duzen.addWidget(gizlilik)

        # --- destek ve baglantilar ---
        destek = QLabel(
            D("hakkinda.destek", adres=f'<a href="mailto:{DESTEK_EPOSTA}">{DESTEK_EPOSTA}</a>')
        )
        destek.setOpenExternalLinks(True)
        duzen.addWidget(destek)

        for anahtar, adres_anahtari in (
            ("hakkinda.gizlilik", "hakkinda.gizlilik_adres"),
            ("hakkinda.lisanslar", "hakkinda.lisanslar_adres"),
        ):
            bag = QLabel(f'<a href="{D(adres_anahtari)}">{D(anahtar)}</a>')
            bag.setOpenExternalLinks(True)
            bag.setTextInteractionFlags(Qt.TextBrowserInteraction)
            duzen.addWidget(bag)

        # --- log klasoru ---
        self.log_dugmesi = QPushButton(D("hakkinda.log_klasoru"))
        self.log_dugmesi.setToolTip(D("hakkinda.log_klasoru_ipucu"))
        self.log_dugmesi.clicked.connect(self._logu_ac)
        duzen.addWidget(self.log_dugmesi)

        kutu = QDialogButtonBox(QDialogButtonBox.Close)
        kutu.rejected.connect(self.reject)
        duzen.addWidget(kutu)

    def _logu_ac(self) -> None:
        if not gunluk.klasoru_ac():
            # Explorer acilamadiysa en azindan yolu panoya degil, varsayilan
            # tarayici/dosya yoneticisine devret
            QDesktopServices.openUrl(QUrl.fromLocalFile(yollar.VERI_DIZINI))
