"""Kurallar sekmesi: koyulan butun kurallar tek listede.

Etkinlik tablosunda kurallar trafik akan satirlarin arasinda kayboluyordu;
kullanici "neye limit koymustum" sorusunu bir hafta sonra soruyor. Bu sekme o
soruyu tek ekranda cevaplar ve duzenleme/silme buradan yapilir.
"""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from ..ceviri import D
from . import bicim, gorsel
from .gelkansoft_tema import ProRozeti

# (baslik anahtari, genislik)
KOLONLAR = (("tablo.uygulama", 240), ("kurallar.tur", 110),
            ("tablo.indirme_limiti", 130), ("tablo.yukleme_limiti", 130),
            ("tablo.konum", 320))
K_AD, K_TUR, K_IND, K_YUK, K_YOL = range(len(KOLONLAR))
ANAHTAR_ROLU = Qt.UserRole + 1
BOS = "—"


class KuralModeli(QAbstractTableModel):
    def __init__(self, ikon_saglayici, ebeveyn=None):
        super().__init__(ebeveyn)
        self._ikon = ikon_saglayici
        self._satirlar: list = []

    def guncelle(self, kurallar: list) -> None:
        yeni = sorted(kurallar, key=lambda k: (k.ad or "").lower())
        ozet = [(k.anahtar, k.ad, k.yol, k.engelli, k.indirme, k.yukleme) for k in yeni]
        if ozet == [(k.anahtar, k.ad, k.yol, k.engelli, k.indirme, k.yukleme)
                    for k in self._satirlar]:
            return  # degismediyse dokunma: secim ve kaydirma korunur
        self.beginResetModel()
        self._satirlar = yeni
        self.endResetModel()

    def kural(self, satir_no: int):
        return self._satirlar[satir_no] if 0 <= satir_no < len(self._satirlar) else None

    def rowCount(self, ebeveyn=QModelIndex()):  # noqa: N802
        return 0 if ebeveyn.isValid() else len(self._satirlar)

    def columnCount(self, ebeveyn=QModelIndex()):  # noqa: N802
        return 0 if ebeveyn.isValid() else len(KOLONLAR)

    def headerData(self, bolum, yon, rol=Qt.DisplayRole):  # noqa: N802
        if yon == Qt.Horizontal and rol == Qt.DisplayRole:
            return D(KOLONLAR[bolum][0])
        return None

    def data(self, indeks, rol=Qt.DisplayRole):
        if not indeks.isValid():
            return None
        kural = self._satirlar[indeks.row()]
        kolon = indeks.column()

        if rol == Qt.DisplayRole:
            if kolon == K_AD:
                return kural.ad
            if kolon == K_TUR:
                return D("durum.engelli") if kural.engelli else D("durum.limitli")
            if kolon == K_IND:
                return BOS if kural.engelli else (bicim.limit(kural.indirme) or BOS)
            if kolon == K_YUK:
                return BOS if kural.engelli else (bicim.limit(kural.yukleme) or BOS)
            return kural.yol or D("tablo.sistem_sureci")

        if rol == Qt.DecorationRole and kolon == K_AD:
            return self._ikon(kural.yol)

        if rol == Qt.ForegroundRole and kolon == K_TUR:
            renkler = gorsel.durum_renkleri()
            return renkler["engelli"] if kural.engelli else renkler["limitli"]

        if rol == ANAHTAR_ROLU:
            return kural.anahtar

        if rol == Qt.ToolTipRole:
            return kural.yol or D("ipucu.sistem_sureci")
        return None


class KurallarSekmesi(QWidget):
    """Secimi ve butonlari ana pencereye sinyalle bildirir; is mantigi burada yok."""

    duzenle_istendi = Signal(str)   # anahtar
    kaldir_istendi = Signal(str)    # anahtar
    hepsini_kaldir_istendi = Signal()
    profil_uygula_istendi = Signal(str)
    profil_kaydet_istendi = Signal()
    profil_sil_istendi = Signal(str)

    def __init__(self, ikon_saglayici, ebeveyn=None):
        super().__init__(ebeveyn)
        self.model = KuralModeli(ikon_saglayici, self)

        self.tablo = QTableView()
        t = self.tablo
        t.setModel(self.model)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setAlternatingRowColors(True)
        t.setShowGrid(False)
        t.setWordWrap(False)
        t.setTextElideMode(Qt.ElideMiddle)
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(34)
        t.horizontalHeader().setFixedHeight(32)
        t.horizontalHeader().setStretchLastSection(True)
        t.horizontalHeader().setHighlightSections(False)
        t.horizontalHeader().setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        for kolon, (_, genislik) in enumerate(KOLONLAR):
            t.horizontalHeader().resizeSection(kolon, genislik)
        t.doubleClicked.connect(lambda _: self._duzenle())
        t.selectionModel().selectionChanged.connect(lambda *_: self._butonlari_tazele())

        self.bos_etiketi = QLabel(D("kurallar.bos"), t.viewport())
        self.bos_etiketi.setAlignment(Qt.AlignCenter)
        self.bos_etiketi.setWordWrap(True)
        self.bos_etiketi.setForegroundRole(QPalette.PlaceholderText)

        self.duzenle = QPushButton(D("panel.duzenle"))
        self.duzenle.clicked.connect(self._duzenle)
        self.kaldir = QPushButton(D("eylem.kural_kaldir"))
        self.kaldir.clicked.connect(self._kaldir)
        self.hepsi = QPushButton(D("eylem.temizle"))
        self.hepsi.clicked.connect(self.hepsini_kaldir_istendi.emit)

        dugmeler = QHBoxLayout()
        dugmeler.setSpacing(8)
        dugmeler.addWidget(self.duzenle)
        dugmeler.addWidget(self.kaldir)
        dugmeler.addStretch(1)
        dugmeler.addWidget(self.hepsi)

        duzen = QVBoxLayout(self)
        duzen.setContentsMargins(0, 8, 0, 8)
        duzen.setSpacing(8)
        duzen.addLayout(self._profil_satiri())
        duzen.addWidget(self.tablo, 1)
        duzen.addLayout(dugmeler)
        self._butonlari_tazele()

    def _profil_satiri(self) -> QHBoxLayout:
        """Profiller (Pro): adlandirilmis kural kumeleri.

        Kurallar sayfasinda duruyor cunku profil, kurallarin adlandirilmis bir anlik
        goruntusu -- ayri bir yere koymak "bu neyin listesi" sorusunu doguruyordu.
        Pro kapaliyken gorunur ama pasif + rozet (S6.6).
        """
        self.profil_secici = QComboBox()
        self.profil_secici.setMinimumWidth(200)
        self.profil_uygula = QPushButton(D("profil.uygula"))
        self.profil_uygula.clicked.connect(self._profil_uygula)
        self.profil_kaydet = QPushButton(D("profil.kaydet"))
        self.profil_kaydet.clicked.connect(self.profil_kaydet_istendi.emit)
        self.profil_sil = QPushButton(D("profil.sil"))
        self.profil_sil.clicked.connect(self._profil_sil)
        self.profil_secici.currentIndexChanged.connect(lambda _: self._butonlari_tazele())

        satir = QHBoxLayout()
        satir.setSpacing(8)
        satir.addWidget(QLabel(D("profil.baslik")))
        satir.addWidget(self.profil_secici)
        satir.addWidget(self.profil_uygula)
        satir.addWidget(self.profil_kaydet)
        satir.addWidget(self.profil_sil)
        satir.addStretch(1)
        self.profil_rozeti = ProRozeti(self)
        self.profil_rozeti.setVisible(False)
        satir.addWidget(self.profil_rozeti)
        return satir

    def _secili_profil(self) -> str:
        return self.profil_secici.currentData() or ""

    def _profil_uygula(self) -> None:
        if self._secili_profil():
            self.profil_uygula_istendi.emit(self._secili_profil())

    def _profil_sil(self) -> None:
        if self._secili_profil():
            self.profil_sil_istendi.emit(self._secili_profil())

    def profilleri_ayarla(self, adlar: list, pro_acik: bool) -> None:
        """Ana pencere besler. Secim korunur; profil silinmisse bosa duser."""
        onceki = self._secili_profil()
        self.profil_secici.blockSignals(True)
        self.profil_secici.clear()
        self.profil_secici.addItem(D("profil.yok"), "")
        for ad in adlar:
            self.profil_secici.addItem(ad, ad)
        no = self.profil_secici.findData(onceki)
        self.profil_secici.setCurrentIndex(no if no >= 0 else 0)
        self.profil_secici.blockSignals(False)

        self._pro_acik = pro_acik
        self.profil_rozeti.setVisible(not pro_acik)
        if not pro_acik:
            kilitli = D("erisim.pro_kilitli", ad=D("profil.baslik"))
            for w in (self.profil_secici, self.profil_uygula,
                      self.profil_kaydet, self.profil_sil):
                w.setAccessibleName(kilitli)
                w.setToolTip(D("profil.pro"))
        self._butonlari_tazele()

    # --- besleme ---

    def guncelle(self, kurallar: list, mesgul: bool = False) -> None:
        self.model.guncelle(kurallar)
        bos = self.model.rowCount() == 0
        self.bos_etiketi.setVisible(bos)
        self.bos_etiketi.setGeometry(self.tablo.viewport().rect())
        self._mesgul = mesgul
        self._butonlari_tazele()

    def _secili_anahtar(self):
        satirlar = self.tablo.selectionModel().selectedRows()
        return satirlar[0].data(ANAHTAR_ROLU) if satirlar else None

    def _butonlari_tazele(self) -> None:
        mesgul = getattr(self, "_mesgul", False)
        secili = self._secili_anahtar() is not None
        pro = getattr(self, "_pro_acik", False)
        profil_secili = bool(self._secili_profil())
        self.profil_secici.setEnabled(pro and not mesgul)
        self.profil_kaydet.setEnabled(pro and not mesgul)
        self.profil_uygula.setEnabled(pro and not mesgul and profil_secili)
        self.profil_sil.setEnabled(pro and not mesgul and profil_secili)
        self.duzenle.setEnabled(secili and not mesgul)
        self.kaldir.setEnabled(secili and not mesgul)
        self.hepsi.setEnabled(self.model.rowCount() > 0 and not mesgul)

    def _duzenle(self) -> None:
        anahtar = self._secili_anahtar()
        if anahtar:
            self.duzenle_istendi.emit(anahtar)

    def _kaldir(self) -> None:
        anahtar = self._secili_anahtar()
        if anahtar:
            self.kaldir_istendi.emit(anahtar)

    def metinleri_tazele(self) -> None:
        self.duzenle.setText(D("panel.duzenle"))
        self.kaldir.setText(D("eylem.kural_kaldir"))
        self.hepsi.setText(D("eylem.temizle"))
        self.bos_etiketi.setText(D("kurallar.bos"))

    def resizeEvent(self, olay):  # noqa: N802
        super().resizeEvent(olay)
        self.bos_etiketi.setGeometry(self.tablo.viewport().rect())
