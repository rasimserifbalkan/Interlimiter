"""Sagdaki bilgi paneli: secili uygulamanin kurali, trafigi ve baglantilari.

Kullanici kural penceresini acmadan ne olup bittigini gorebilmeli: hangi limit
uygulaniyor, ne kadar veri gitti, hangi adreslere baglanti acik.

Renkler palet rolleriyle veriliyor, stylesheet yok: stylesheet'li widget
calisirken tema degisince eski renkte kaliyor (ortak tema README, S5.15.1).
"""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt
from PySide6.QtGui import QFont, QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ..ceviri import D
from . import bicim, gorsel
from .gelkansoft_tema.bilesenler import alt_baslik_yazisi

BASLIK_ANAHTARLARI = ("baglanti.protokol", "baglanti.uzak", "baglanti.durum")
BOS = "—"  # em dash


class BaglantiModeli(QAbstractTableModel):
    """(protokol, uzak adres, durum) uclulerinin duz listesi."""

    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        self._satirlar: list[tuple] = []

    def guncelle(self, satirlar: list[tuple]) -> None:
        # Liste degismediyse dokunma: her saniye reset etmek kaydirma
        # konumunu basa aliyor ve liste titriyor
        if satirlar == self._satirlar:
            return
        self.beginResetModel()
        self._satirlar = satirlar
        self.endResetModel()

    def rowCount(self, ebeveyn=QModelIndex()):  # noqa: N802
        return 0 if ebeveyn.isValid() else len(self._satirlar)

    def columnCount(self, ebeveyn=QModelIndex()):  # noqa: N802
        return 0 if ebeveyn.isValid() else len(BASLIK_ANAHTARLARI)

    def headerData(self, bolum, yon, rol=Qt.DisplayRole):  # noqa: N802
        if yon == Qt.Horizontal and rol == Qt.DisplayRole:
            return D(BASLIK_ANAHTARLARI[bolum])
        return None

    def data(self, indeks, rol=Qt.DisplayRole):
        if not indeks.isValid():
            return None
        if rol == Qt.DisplayRole:
            deger = self._satirlar[indeks.row()][indeks.column()]
            if indeks.column() == 2:
                # "ESTABLISHED" yerine "Bağlı": dar panelde okunur ve cevrilebilir.
                # Bilinmeyen durum kodu ham hâliyle gosterilir.
                anahtar = "baglanti." + str(deger).lower()
                cevrilmis = D(anahtar)
                return deger if cevrilmis == anahtar else cevrilmis
            return deger
        if rol == Qt.ToolTipRole:
            return "   ".join(str(x) for x in self._satirlar[indeks.row()])
        return None


def _baslik(metin: str) -> QLabel:
    etiket = QLabel(metin)
    yazi = QFont(etiket.font())
    yazi.setBold(True)
    etiket.setFont(yazi)
    return etiket


class BilgiPaneli(QWidget):
    """Durum tutmaz; ana pencere saniyede bir guncelle() ile besler."""

    GENISLIK = 300

    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        self.setMinimumWidth(240)

        self.ikon = QLabel()
        self.ad = QLabel()
        # S5.15.2 alt baslik basamagi (11 pt yari kalin); eskiden govde * 1.1 ile
        # standartta olmayan dorduncu bir boyut uretiliyordu.
        self.ad.setFont(alt_baslik_yazisi(self.ad))
        self.ad.setWordWrap(True)

        self.yol = QLabel()
        self.yol.setForegroundRole(QPalette.PlaceholderText)
        self.yol.setWordWrap(True)
        self.yol.setTextInteractionFlags(Qt.TextSelectableByMouse)

        self.durum = QLabel()

        self.kural_basligi = _baslik(D("panel.kural"))
        self.kural = QLabel()
        self.kural.setWordWrap(True)
        self.duzenle = QPushButton(D("panel.duzenle"))

        self.trafik_basligi = _baslik(D("panel.trafik"))
        self.trafik = QLabel()

        self.hizmet_basligi = _baslik(D("panel.hizmetler"))
        self.hizmetler = QLabel()
        self.hizmetler.setWordWrap(True)
        self.hizmetler.setForegroundRole(QPalette.PlaceholderText)

        self.baglanti_basligi = _baslik(D("panel.baglantilar", sayi=0))
        self.baglanti_modeli = BaglantiModeli(self)
        self.baglanti_tablosu = QTableView()
        t = self.baglanti_tablosu
        t.setModel(self.baglanti_modeli)
        t.setSelectionMode(QAbstractItemView.NoSelection)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setAlternatingRowColors(True)
        t.setShowGrid(False)
        t.setWordWrap(False)
        t.setTextElideMode(Qt.ElideMiddle)
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(24)
        t.horizontalHeader().setStretchLastSection(True)
        t.horizontalHeader().setHighlightSections(False)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        t.horizontalHeader().resizeSection(0, 48)
        t.horizontalHeader().resizeSection(1, 140)
        t.setMinimumHeight(120)

        self.bos_etiketi = QLabel(D("panel.secim_yok"))
        self.bos_etiketi.setWordWrap(True)
        self.bos_etiketi.setAlignment(Qt.AlignTop)
        self.bos_etiketi.setForegroundRole(QPalette.PlaceholderText)

        icerik = QWidget()
        duzen = QVBoxLayout(icerik)
        duzen.setContentsMargins(12, 12, 12, 12)
        duzen.setSpacing(8)
        for parca in (self.ikon, self.ad, self.yol, self.durum):
            duzen.addWidget(parca)
        duzen.addSpacing(4)
        duzen.addWidget(self.kural_basligi)
        duzen.addWidget(self.kural)
        duzen.addWidget(self.duzenle)
        duzen.addSpacing(4)
        duzen.addWidget(self.trafik_basligi)
        duzen.addWidget(self.trafik)
        duzen.addSpacing(4)
        duzen.addWidget(self.hizmet_basligi)
        duzen.addWidget(self.hizmetler)
        duzen.addSpacing(4)
        duzen.addWidget(self.baglanti_basligi)
        duzen.addWidget(self.baglanti_tablosu, 1)
        duzen.addWidget(self.bos_etiketi, 1)

        kaydirma = QScrollArea()
        kaydirma.setWidget(icerik)
        kaydirma.setWidgetResizable(True)
        kaydirma.setFrameShape(QFrame.NoFrame)
        dis_duzen = QVBoxLayout(self)
        dis_duzen.setContentsMargins(0, 0, 0, 0)
        dis_duzen.addWidget(kaydirma)

        self._bolumleri_goster(False)

    # --- besleme ---

    def _bolumleri_goster(self, acik: bool, hizmet_var: bool = False) -> None:
        for parca in (self.ikon, self.ad, self.yol, self.durum, self.kural_basligi,
                      self.kural, self.duzenle, self.trafik_basligi, self.trafik,
                      self.baglanti_basligi, self.baglanti_tablosu):
            parca.setVisible(acik)
        self.hizmet_basligi.setVisible(acik and hizmet_var)
        self.hizmetler.setVisible(acik and hizmet_var)
        self.bos_etiketi.setVisible(not acik)

    def guncelle(self, satir, ikon, hizmetler: list, baglantilar: list) -> None:
        if satir is None:
            self._bolumleri_goster(False)
            self.bos_etiketi.setText(D("panel.secim_yok"))
            self.baglanti_modeli.guncelle([])
            return

        self._bolumleri_goster(True, bool(hizmetler))
        self.ikon.setPixmap(ikon.pixmap(32, 32))
        self.ad.setText(satir["ad"])
        self.yol.setText(satir["yol"] or D("tablo.sistem_sureci"))
        self._durumu_yaz(satir)
        self._kurali_yaz(satir)
        self._trafigi_yaz(satir)

        if hizmetler:
            self.hizmetler.setText(", ".join(hizmetler))

        self.baglanti_basligi.setText(D("panel.baglantilar", sayi=len(baglantilar)))
        self.baglanti_modeli.guncelle(sorted(baglantilar))
        self.baglanti_tablosu.setVisible(bool(baglantilar))
        if not baglantilar:
            self.bos_etiketi.setText(D("panel.baglanti_yok"))
            self.bos_etiketi.setVisible(True)

    def _durumu_yaz(self, satir: dict) -> None:
        durum = satir.get("durum") or ""
        if not durum:
            self.durum.setVisible(False)
            return
        renk = gorsel.durum_renkleri().get(durum)
        self.durum.setText(D("durum." + durum))
        if renk is not None:
            palet = self.durum.palette()
            palet.setColor(QPalette.WindowText, renk)
            self.durum.setPalette(palet)
        self.durum.setVisible(True)

    def _kurali_yaz(self, satir: dict) -> None:
        if satir["engelli"]:
            self.kural.setText(D("ipucu.engelli"))
        elif satir["indirme_limiti"] or satir["yukleme_limiti"]:
            indirme = bicim.limit(satir["indirme_limiti"]) or BOS
            yukleme = bicim.limit(satir["yukleme_limiti"]) or BOS
            self.kural.setText(
                D("tablo.indirme_limiti") + ": " + indirme + "\n"
                + D("tablo.yukleme_limiti") + ": " + yukleme
            )
        else:
            self.kural.setText(D("panel.kural_yok"))

    def _trafigi_yaz(self, satir: dict) -> None:
        self.trafik.setText(
            D("tablo.indirme") + ": " + bicim.hiz_sifirli(satir["indirme_hiz"]) + "\n"
            + D("tablo.yukleme") + ": " + bicim.hiz_sifirli(satir["yukleme_hiz"]) + "\n"
            + D("tablo.toplam_indirilen") + ": " + (bicim.toplam(satir["toplam_indirme"]) or BOS)
            + "\n"
            + D("tablo.toplam_yuklenen") + ": " + (bicim.toplam(satir["toplam_yukleme"]) or BOS)
        )
