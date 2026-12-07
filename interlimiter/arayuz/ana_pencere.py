"""Ana pencere: uygulama tablosu, kural ekrani, canli grafik, tepsi ikonu.

Uzun islemler (netsh, schtasks) Isci'de calisir; arayuz thread'i yalnizca
cizer. Tablo model/view ile kurulu, satirlar imlecin altindan kaymaz.
"""
import collections
import os
import subprocess
import time

from PySide6.QtCore import QByteArray, QFileInfo, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QAction,
    QActionGroup,
    QDesktopServices,
    QKeySequence,
    QPalette,
    QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QFileDialog,
    QFileIconProvider,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QInputDialog,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QSplitter,
    QStackedWidget,
    QStyle,
    QSystemTrayIcon,
    QTableView,
    QToolBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import (ayarlar, ceviri, gunluk, kota, kullanim_deposu,
                kurallar as kurallar_modulu, ozellikler,
                profiller as profiller_modulu, yollar,
                zamanlama as zamanlama_modulu)
from ..lisans_istemcisi import etkinlestirme
from ..lisans_istemcisi import lisans as lisans_modulu
from ..sistem import guvenlik_duvari, otomatik_baslat
from ..ceviri import D
from . import bicim, dil, gorsel
from .gelkansoft_tema import simge
from .gelkansoft_tema import BirincilDugme, IstatistikKutusu, Kart
from .gezinme import Gezinme
from .lisans_sayfasi import LisansSayfasi
from .pro_sayfasi import ProSayfasi
from .bilgi_paneli import BilgiPaneli
from .hiz_grafigi import HizGrafigi
from .isci import Isci
from .kural_dialog import KuralDialog
from .kurallar_sekmesi import KurallarSekmesi
from .tablo_modeli import (
    ANAHTAR_ROLU,
    TOPLAM_ANAHTAR,
    K_AD,
    K_DURUM,
    K_IND,
    K_IND_LIM,
    K_KOTA,
    K_T_IND,
    K_T_YUK,
    K_YOL,
    KOLONLAR,
    K_YUK,
    K_YUK_LIM,
    DurumDelegesi,
    FiltreModeli,
    UygulamaModeli,
)

# Varsayilan gizli sutunlar: ilk bakista kalabaliktan cok bilgi kayboluyordu.
# Baslik sag tik menusunden acilabilir (tercih kaydedilmez).
GIZLI_KOLONLAR = (K_T_IND, K_T_YUK, K_YOL)

# Pencerenin sol/sag kenar boslugu: arac cubugu, tablo ve grafik ayni hizada
KENAR_BOSLUK = 10




class _Tablo(QTableView):
    """Bos durum kutusunu ortalar ve imlecin GERCEKTEN kullanimda olup
    olmadigini izler.

    Yalnizca "imlec tablonun uzerinde mi" diye bakmak yetmiyordu: imlec tablonun
    uzerinde park etmisse satir ekleme kalici olarak donuyor ve liste hic
    dolmuyordu (olculdu: paketlenmis surumde tablo bos kaldi). Kullanimda
    saymak icin son fare hareketinin uzerinden cok gecmemis olmali.
    """

    IMLEC_AKTIF_SN = 2.5

    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        self._son_hareket = 0.0
        self.setMouseTracking(True)  # dugmeye basilmadan da hareket bildirilsin
        self.bos_kutu = QWidget(self.viewport())
        duzen = QVBoxLayout(self.bos_kutu)
        duzen.setSpacing(16)
        duzen.setContentsMargins(40, 0, 40, 0)
        duzen.addStretch(1)

        self.bos_ikon = QLabel(alignment=Qt.AlignCenter)
        duzen.addWidget(self.bos_ikon)

        self.bos_etiketi = QLabel(alignment=Qt.AlignCenter)
        self.bos_etiketi.setWordWrap(True)
        # Renk stylesheet ile DEGIL palet rolu ile: stylesheet'li widget calisirken
        # degisen paleti almiyor, Windows koyu temaya gecince eski renkte kaliyordu
        self.bos_etiketi.setForegroundRole(QPalette.PlaceholderText)
        duzen.addWidget(self.bos_etiketi)

        self.bos_dugme = QPushButton(D("eylem.ekle"))
        self.bos_dugme.setMinimumHeight(32)
        dugme_satiri = QHBoxLayout()
        dugme_satiri.addStretch(1)
        dugme_satiri.addWidget(self.bos_dugme)
        dugme_satiri.addStretch(1)
        duzen.addLayout(dugme_satiri)
        duzen.addStretch(1)

        self.bos_kutu.hide()

    def bos_ikonu_tazele(self) -> None:
        """Simge rengi etkin temanin metin renginden gelir; tema degisince yenilenir."""
        self.bos_ikon.setPixmap(simge("arrow_sync", 48).pixmap(48, 48))

    def resizeEvent(self, olay):  # noqa: N802
        super().resizeEvent(olay)
        self.bos_kutu.setGeometry(self.viewport().rect())

    def mouseMoveEvent(self, olay):  # noqa: N802
        self.imleci_isaretle()
        super().mouseMoveEvent(olay)

    def enterEvent(self, olay):  # noqa: N802
        self.imleci_isaretle()
        super().enterEvent(olay)

    def imleci_isaretle(self) -> None:
        """Kullanici tabloyla az once etkilesti. Testler de bunu cagirir."""
        self._son_hareket = time.monotonic()

    def imlec_kullanimda_mi(self) -> bool:
        return (self.underMouse()
                and time.monotonic() - self._son_hareket < self.IMLEC_AKTIF_SN)


class AnaPencere(QMainWindow):
    def __init__(self, motor):
        super().__init__()
        self.motor = motor
        self.isci = Isci(self)
        self._cikiliyor = False
        self._yeniden_kuruluyor = False
        self._menu_acik = False
        self._balon_gosterildi = False
        self._ikon_saglayici = QFileIconProvider()
        self._ikon_onbellek = {}
        self._tepsi_durumu = None
        self._tepsi_ipucu = None        # en son YAZILAN metin
        self._tepsi_ipucu_an = 0.0      # en son yazma ani (monotonic)
        self._tepsi_ipucu_bekleyen = None
        self._tepsi_ipucu_zamanlayici = None
        tercihler = ayarlar.ayarlari_oku()
        self._panel_acik = bool(tercihler.get("panel_acik", True))
        bicim.birim_ayarla(tercihler.get("birim", bicim.OTOMATIK))
        # Secim yokken grafikte toplam trafik gosterilir; bos alan birakmaktan iyi
        self._toplam = (0.0, 0.0)
        self._toplam_gecmis = collections.deque(maxlen=ayarlar.GRAFIK_ORNEK)

        # Kota (Pro). Sayaclar Pro KAPALIYKEN de okunur/yazilir: Pro yeniden
        # acilinca kullanici kaldigi yerden devam etmeli (urun-standardi B.1-8,
        # "Pro kapaninca veri silinmez"). Uygulama ise yalniz Pro acikken yapilir.
        self.kota_deposu = kullanim_deposu.KullanimDeposu()
        self.kota = kota.Denetleyici(self.kota_deposu)
        self.zamanlama = zamanlama_modulu.Denetleyici()
        self.profiller = profiller_modulu.ProfilDeposu()
        self._yardim = None   # kipsiz yardim penceresi; ikinci kez acilmasin

        self.setWindowTitle(ayarlar.UYGULAMA_ADI)
        self.setWindowIcon(gorsel.uygulama_ikonu())
        # S5.14.3: en kucuk 800x600 etkili cozunurlukte kullanilabilir olmali.
        # Yukseklik 560: 600 px'lik ekranda gorev cubugu icin yer kalsin.
        self.setMinimumSize(800, 560)
        self.resize(1180, 700)
        self._geometriyi_yukle()

        self.model = UygulamaModeli(self._ikon, self)
        self.filtre = FiltreModeli(self)
        self.filtre.setSourceModel(self.model)

        self._tabloyu_kur()
        self._eylemleri_kur()
        self._menu_cubugunu_kur()
        self._arac_cubugunu_kur()
        self._kisayollari_kur()
        self._tepsiyi_kur()
        self._durum_cubugunu_kur()

        self.grafik = HizGrafigi()
        self.grafik_kart = Kart()
        self.grafik_kart.duzen.addWidget(self.grafik)
        bolucu = self.bolucu = QSplitter(Qt.Vertical)
        bolucu.addWidget(self.tablo)
        bolucu.addWidget(self.grafik_kart)
        bolucu.setStretchFactor(0, 4)
        bolucu.setStretchFactor(1, 1)
        bolucu.setChildrenCollapsible(False)
        # Grafik acilista tablonun alanini yemesin; kullanici yine de surukleyebilir
        bolucu.setSizes([480, 180])

        # Icerik pencere kenarina yapismasin: ilk sutunun ikonlari ve baslik
        # metni cerceveye degiyordu. Kenar boslugu arac cubuguyla ayni (10px)
        # ki "Uygulama ekle" ikonu ile tablonun ilk ikonu ayni hizada dursun.
        # Etkinlik sekmesi: solda tablo+grafik, sagda bilgi paneli
        self.panel = BilgiPaneli()
        self.panel.duzenle.clicked.connect(self._kurali_duzenle)
        self.panel_kart = Kart()
        self.panel_kart.duzen.addWidget(self.panel)
        self.yatay_bolucu = QSplitter(Qt.Horizontal)
        self.yatay_bolucu.addWidget(bolucu)
        self.yatay_bolucu.addWidget(self.panel_kart)
        self.yatay_bolucu.setStretchFactor(0, 4)
        self.yatay_bolucu.setStretchFactor(1, 1)
        self.yatay_bolucu.setChildrenCollapsible(False)
        self.yatay_bolucu.setSizes([880, BilgiPaneli.GENISLIK])

        self.kurallar_sekmesi = KurallarSekmesi(self._ikon)
        self.kurallar_sekmesi.duzenle_istendi.connect(self._kurali_anahtarla_duzenle)
        self.kurallar_sekmesi.kaldir_istendi.connect(self._kurali_anahtarla_sifirla)
        self.kurallar_sekmesi.hepsini_kaldir_istendi.connect(self._hepsini_temizle)
        self.kurallar_sekmesi.profil_uygula_istendi.connect(self._profili_uygula)
        self.kurallar_sekmesi.profil_kaydet_istendi.connect(self._profili_kaydet)
        self.kurallar_sekmesi.profil_sil_istendi.connect(self._profili_sil)

        # Ust ozet kutulari: ayni sayilar tabloda da var ama orada satir basina;
        # burada "su an toplam ne oluyor" tek bakista okunuyor (S5.15.3 gruplama).
        self.ist_indirme = IstatistikKutusu(D("tablo.indirme"))
        self.ist_yukleme = IstatistikKutusu(D("tablo.yukleme"))
        self.ist_kural = IstatistikKutusu(D("sekme.kurallar"))
        ozet_satiri = QHBoxLayout()
        ozet_satiri.setSpacing(8)
        for kutu in (self.ist_indirme, self.ist_yukleme, self.ist_kural):
            ozet_satiri.addWidget(kutu, 1)

        etkinlik = QWidget()
        etkinlik_duzen = QVBoxLayout(etkinlik)
        etkinlik_duzen.setContentsMargins(0, 8, 0, 0)
        etkinlik_duzen.setSpacing(8)
        etkinlik_duzen.addLayout(ozet_satiri)
        etkinlik_duzen.addWidget(self.yatay_bolucu, 1)

        # S5.15.3: uc ve uzeri bolumlu ana pencerede solda gezinme listesi,
        # sagda icerik. Ucuncu hedef (Pro / Lisans) eklenince sekme cubugu bu
        # kalibi karsilamaz oldu.
        self.pro_sayfasi = ProSayfasi()
        self.lisans_sayfasi = LisansSayfasi()
        self.icerik = QStackedWidget()
        for sayfa in (etkinlik, self.kurallar_sekmesi, self.pro_sayfasi, self.lisans_sayfasi):
            self.icerik.addWidget(sayfa)

        self.gezinme = Gezinme()
        self.gezinme.ekle("arrow_sync", D("sekme.etkinlik"))
        self.gezinme.ekle("document", D("sekme.kurallar"))
        self.gezinme.ekle("star", D("gezinme.pro"))   # Pro alininca "Lisans" olur
        self.gezinme.currentRowChanged.connect(self._gezinme_degisti)
        self.gezinme.setCurrentRow(0)

        self.pro_sayfasi.pro_al_istendi.connect(self._pro_sitesini_ac)
        self.pro_sayfasi.lisans_istendi.connect(self._lisansi_ac)
        self.lisans_sayfasi.pro_al_istendi.connect(self._pro_sitesini_ac)
        self.lisans_sayfasi.adres_istendi.connect(self._adresi_ac)
        self.lisans_sayfasi.etkinlestir_istendi.connect(self._lisansi_etkinlestir)
        self.lisans_sayfasi.birak_istendi.connect(self._lisansi_birak)

        self.panel_kart.setVisible(self._panel_acik)
        self._baglanti_toplamayi_tazele()

        govde = QWidget()
        govde_duzen = QHBoxLayout(govde)
        govde_duzen.setContentsMargins(KENAR_BOSLUK, 0, KENAR_BOSLUK, 0)
        govde_duzen.setSpacing(8)
        govde_duzen.addWidget(self.gezinme)
        govde_duzen.addWidget(self.icerik, 1)
        self.setCentralWidget(govde)

        self.isci.mesgul_degisti.connect(self._mesgul_degisti)
        # S5.14.7 ilk acilis: pencere gorundukten SONRA, bir kez. Zamanlayiciyla
        # cunku __init__ icinde kipli pencere acmak ana pencereyi yarim birakir.
        QTimer.singleShot(400, self._karsilamayi_goster)
        # Ikonlar palet renginde cizildigi icin tema degisiminde yeniden cizilmeli.
        # Sinyal UYGULAMA omurlu; lambda baglanirsa bu pencereye guclu referans
        # tutar: dil degisiminde yeni pencere kuruluyor, eskisi silinemiyor ve
        # tema degisince silinmis widget uzerinde calisip RuntimeError atiyor.
        # Bagli metot + _yeniden_kur icinde acik disconnect ile cozuluyor.
        self._tema_sinyali = QApplication.instance().styleHints().colorSchemeChanged
        self._tema_sinyali.connect(self._tema_degisti)
        self._ikonlari_tazele()

        self.zamanlayici = QTimer(self)
        self.zamanlayici.timeout.connect(self.tazele)
        self.zamanlayici.start(ayarlar.GUNCELLEME_MS)

        # Acilistaki yavas sorgular arayuzu bekletmesin ve butonlari kilitlemesin.
        # Butunluk dogrulamasi EN BASTA: 16 MB'lik exe okunup SHA-256 + Ed25519
        # kosuyor (bu makinede ~85 ms). Onbellek bos oldugu icin ilk soran
        # odemis oluyordu ve o soran `tazele()` icindeki `kullanilabilir()`,
        # yani Qt ana thread'i. Isci once sorarsa onbellek dolu geliyor.
        # CLAUDE.md: "uzun isler arayuz is parcaciginda calismaz".
        self.isci.calistir(ozellikler.butunluk_onbellegini_isit,
                           lambda _sonuc, _hata: None, arka_plan=True)
        self._bag_yuvasini_kur()
        self.isci.calistir(otomatik_baslat.acik_mi, self._baslangic_durumu_geldi, arka_plan=True)
        self.isci.calistir(self.motor.kurallari_senkronla, self._senkron_bitti, arka_plan=True)
        self.tazele()

    # ------------------------------------------------------------------ kurulum

    def _tabloyu_kur(self) -> None:
        t = self.tablo = _Tablo()
        t.setModel(self.filtre)
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.SingleSelection)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.setAlternatingRowColors(True)
        t.setSortingEnabled(True)
        t.sortByColumn(K_IND, Qt.DescendingOrder)
        t.setWordWrap(False)
        # Uzun yollarda exe adi gorunur kalsin: "C:\Program ...\chrome.exe"
        t.setTextElideMode(Qt.ElideMiddle)
        t.setShowGrid(False)
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(34)
        t.setContextMenuPolicy(Qt.CustomContextMenu)
        t.customContextMenuRequested.connect(self._menu_goster)
        t.doubleClicked.connect(lambda _: self._kurali_duzenle())
        t.bos_dugme.clicked.connect(self._uygulama_ekle)
        self._durum_delegesi = DurumDelegesi(t)
        t.setItemDelegateForColumn(K_DURUM, self._durum_delegesi)

        baslik = t.horizontalHeader()
        baslik.setFixedHeight(32)
        baslik.setStretchLastSection(True)
        baslik.setHighlightSections(False)
        baslik.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        for kolon, genislik in ((K_AD, 240), (K_IND, 110), (K_YUK, 110), (K_IND_LIM, 130),
                                (K_YUK_LIM, 130), (K_KOTA, 120), (K_DURUM, 110),
                                (K_T_IND, 130), (K_T_YUK, 130)):
            baslik.resizeSection(kolon, genislik)
        baslik.setSectionResizeMode(QHeaderView.Interactive)
        for kolon in GIZLI_KOLONLAR:
            t.setColumnHidden(kolon, True)
        baslik.setContextMenuPolicy(Qt.CustomContextMenu)
        baslik.customContextMenuRequested.connect(self._kolon_menusu)

        t.selectionModel().selectionChanged.connect(self._secim_degisti)

    def _secim_degisti(self, *_) -> None:
        self._eylemleri_tazele()
        self._paneli_tazele()

    def _kolon_menusu(self, konum) -> None:
        """Baslik sag tik: sutun goster/gizle."""
        menu = QMenu(self)
        for kolon, (baslik_anahtari, _, _) in enumerate(KOLONLAR):
            eylem = menu.addAction(D(baslik_anahtari))
            eylem.setCheckable(True)
            eylem.setChecked(not self.tablo.isColumnHidden(kolon))
            eylem.setEnabled(kolon != K_AD)  # uygulama adi her zaman gorunur
            eylem.toggled.connect(
                lambda acik, k=kolon: self.tablo.setColumnHidden(k, not acik)
            )
        self._menu_acik = True
        try:
            menu.exec(self.tablo.horizontalHeader().mapToGlobal(konum))
        finally:
            self._menu_acik = False

    def _ikon_std(self, ad: str):
        return self.style().standardIcon(getattr(QStyle.StandardPixmap, ad))

    def _eylemleri_kur(self) -> None:
        self.eylem_ekle = QAction(simge("add"), D("eylem.ekle"), self)
        self.eylem_ekle.setShortcut(QKeySequence("Ctrl+N"))
        self.eylem_ekle.setToolTip(D("eylem.ekle.ipucu"))
        self.eylem_ekle.triggered.connect(self._uygulama_ekle)

        self.eylem_kural = QAction(simge("edit"), D("eylem.kural"), self)
        self.eylem_kural.setToolTip(D("eylem.kural.ipucu"))
        self.eylem_kural.triggered.connect(self._kurali_duzenle)

        self.eylem_engel = QAction(simge("shield"), D("eylem.kes"), self)
        self.eylem_engel.triggered.connect(self._engeli_degistir)

        self.eylem_sifirla = QAction(simge("prohibited"), D("eylem.kural_kaldir"), self)
        self.eylem_sifirla.setToolTip(D("eylem.kural_kaldir.ipucu"))
        self.eylem_sifirla.triggered.connect(self._kurali_sifirla)

        self.eylem_konum = QAction(simge("folder_open"), D("eylem.konum"), self)
        self.eylem_konum.triggered.connect(self._konumu_ac)

        self.eylem_temizle = QAction(simge("delete"), D("eylem.temizle"), self)
        self.eylem_temizle.setToolTip(D("eylem.temizle.ipucu"))
        self.eylem_temizle.triggered.connect(self._hepsini_temizle)

        # Ana salterler: kurallari silmeden gecici durdurma
        self.eylem_limitler = QAction(D("salter.limitler"), self)
        self.eylem_limitler.setCheckable(True)
        self.eylem_limitler.setChecked(self.motor.limitler_acik)
        self.eylem_limitler.setToolTip(D("salter.limitler.ipucu"))
        self.eylem_limitler.toggled.connect(self._limitleri_degistir)

        self.eylem_engeller = QAction(D("salter.engeller"), self)
        self.eylem_engeller.setCheckable(True)
        self.eylem_engeller.setChecked(self.motor.engeller_acik)
        self.eylem_engeller.setToolTip(D("salter.engeller.ipucu"))
        self.eylem_engeller.toggled.connect(self._engelleri_degistir)

        self.eylem_panel = QAction(D("panel.goster"), self)
        self.eylem_panel.setCheckable(True)
        self.eylem_panel.setChecked(self._panel_acik)
        self.eylem_panel.toggled.connect(self._paneli_degistir)

        self.eylem_baslangic = QAction(D("eylem.baslangic"), self)
        self.eylem_baslangic.setCheckable(True)
        self.eylem_baslangic.setEnabled(False)  # durum isciden gelene kadar
        self.eylem_baslangic.toggled.connect(self._baslangici_degistir)

    def _menu_cubugunu_kur(self) -> None:
        """Talimat S5.14.1: her komut menuden de erisilebilir; arac cubugu ve
        kisayol tek yol olmaz. Erisim tuslari (&) ayni menude tekrar etmez."""
        cubuk = self.menuBar()

        dosya = cubuk.addMenu(D("menu.dosya"))
        dosya.addAction(self.eylem_ekle)
        dosya.addSeparator()
        dosya.addAction(self.eylem_temizle)
        dosya.addSeparator()
        cikis = dosya.addAction(D("menu.cikis"), self._cikis)
        cikis.setShortcut(QKeySequence.Quit)

        duzen = cubuk.addMenu(D("menu.duzen"))
        duzen.addAction(self.eylem_kural)
        duzen.addAction(self.eylem_engel)
        duzen.addAction(self.eylem_sifirla)
        duzen.addSeparator()
        duzen.addAction(self.eylem_konum)

        gorunum = cubuk.addMenu(D("menu.gorunum"))
        gorunum.addAction(self.eylem_panel)
        gorunum.addSeparator()
        ara = gorunum.addAction(D("menu.ara"), self._aramaya_odaklan)
        ara.setShortcut(QKeySequence("Ctrl+F"))

        araclar = cubuk.addMenu(D("menu.araclar"))
        araclar.addAction(self.eylem_limitler)
        araclar.addAction(self.eylem_engeller)
        araclar.addSeparator()
        # S5.14.1: "Araclar: urunun araclari - ayirac - Ayarlar". Dil ve birim
        # eskiden burada alt menuydu; S5.10 Ayarlar PENCERESI istiyor ve dagitilmis
        # ayar "nereden degistiriyordum" sorusunu doguruyordu. Ucnokta ALMAZ.
        araclar.addAction(D("ayarlar.baslik"), self._ayarlari_ac)

        yardim = cubuk.addMenu(D("menu.yardim"))
        # Yerlesik yardim ve lisans penceresi henuz yazilmadi: gizlemek yerine
        # pasif gosteriliyor (S5.14.1), kullanici nerede olacagini goruyor.
        kilavuz = yardim.addAction(D("menu.kilavuz"), self._yardimi_ac)
        kilavuz.setShortcut(QKeySequence.HelpContents)   # F1
        yardim.addAction(D("menu.sss"), lambda: self._adresi_ac(D("menu.sss_adres")))
        yardim.addSeparator()
        yardim.addAction(D("menu.lisans"), self._lisansi_ac)
        # S5.16.4a: Yardim -> "Pro'yu al" gezinmedeki Pro SAYFASINI acar; odeme
        # o sayfadaki dugmeyle, tarayicida (S5.16.1: uygulama odeme almaz).
        yardim.addAction(D("menu.pro_al"), self._proyu_ac)
        yardim.addSeparator()
        yardim.addAction(D("hakkinda.log_klasoru"), self._log_klasorunu_ac)
        yardim.addAction(D("menu.destek"), lambda: self._adresi_ac(D("menu.destek_adres")))
        yardim.addSeparator()
        yardim.addAction(D("menu.hakkinda", ad=ayarlar.UYGULAMA_ADI),
                         self._hakkinda_goster)

    def _adresi_ac(self, adres: str) -> None:
        QDesktopServices.openUrl(QUrl(adres))

    def _log_klasorunu_ac(self) -> None:
        if not gunluk.klasoru_ac():
            QDesktopServices.openUrl(QUrl.fromLocalFile(yollar.VERI_DIZINI))

    # ------------------------------------------------------- pencere konumu (S5.14.3)

    def _geometriyi_yukle(self) -> None:
        """Kayitli konum/boyut. Ekran degistiyse gorunur alana getirilir."""
        ham = ayarlar.ayarlari_oku().get("pencere_geometri")
        if not isinstance(ham, str) or not ham:
            return
        try:
            veri = QByteArray.fromBase64(ham.encode("ascii"))
        except (UnicodeEncodeError, ValueError):
            return
        if not veri or not self.restoreGeometry(veri):
            return
        self._gorunur_alana_getir()

    def _gorunur_alana_getir(self) -> None:
        """Coklu monitor: kayitli konum artik yoksa pencere kaybolmasin.

        Disaridaki monitor cikarilinca kayitli koordinatlar hicbir ekrana dusmez ve
        pencere gorunmez olur -- kullanici programi acamadigini sanir.
        """
        cerceve = self.frameGeometry()
        for ekran in QApplication.screens():
            if ekran.availableGeometry().intersects(cerceve):
                return
        birincil = QApplication.primaryScreen()
        if birincil is not None:
            cerceve.moveCenter(birincil.availableGeometry().center())
            self.move(cerceve.topLeft())

    def _geometriyi_kaydet(self) -> None:
        if self.isMinimized():
            return   # kucultulmus pencerenin geometrisi saklanmaz
        ayarlar.ayar_yaz("pencere_geometri",
                         bytes(self.saveGeometry().toBase64()).decode("ascii"))

    def _cikis(self) -> None:
        gunluk.g().info("cikis sebep=%s", "pencere_menusu")
        # Kota sayaclari diske: normalde araliklarla yaziliyor, cikista aralik beklenmez
        # yoksa son dakikalarin kullanimi kaybolur ve kota yanlis "kalan" gosterir.
        self._geometriyi_kaydet()
        self.kota_deposu.kaydet(zorla=True)
        # Bekleyen isci isi varken pencere yok olursa Qt "Signal source has been
        # deleted" atiyor (olculdu). Kisa bekleme: netsh cagrilari zaten saniyenin
        # altinda, takilirsa yine de cikilir.
        self.isci.bekle(3000)
        self.tepsi.hide()
        QApplication.instance().quit()

    def _arac_cubugunu_kur(self) -> None:
        cubuk = self.arac_cubugu = QToolBar(D("cubuk.ad"))
        cubuk.setMovable(False)
        cubuk.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        cubuk.setIconSize(QSize(20, 20))
        # Aralik stylesheet ile degil yerlesimle: bkz. _Tablo.bos_etiketi notu
        cubuk.layout().setSpacing(8)
        cubuk.layout().setContentsMargins(KENAR_BOSLUK, 8, KENAR_BOSLUK, 8)
        self.addToolBar(cubuk)

        # S5.15.3 pencere basina tek birincil dugme. Eylem menude ve Ctrl+N'de
        # duruyor; arac cubugunda vurgu dolgulu dugme olarak gorunuyor.
        self.ekle_dugmesi = BirincilDugme(D("eylem.ekle"))
        self.ekle_dugmesi.setToolTip(D("eylem.ekle.ipucu"))
        self.ekle_dugmesi.clicked.connect(self._uygulama_ekle)
        cubuk.addWidget(self.ekle_dugmesi)
        cubuk.addAction(self.eylem_kural)
        cubuk.addAction(self.eylem_engel)
        cubuk.addSeparator()

        self.arama = QLineEdit()
        self.arama.setPlaceholderText(D("cubuk.ara"))
        self.arama.setClearButtonEnabled(True)
        self.arama.setFixedWidth(240)
        self.arama.setMinimumHeight(32)
        self.arama_ikonu = self.arama.addAction(simge("search", 16),
                                                QLineEdit.LeadingPosition)
        # S5.14.4: her kontrolun erisilebilir adi olmali. Arama kutusunun yalniz
        # yer tutucu metni var; ekran okuyucu onu ad olarak okumayabiliyor.
        self.arama.setAccessibleName(D("cubuk.ara"))
        self.tablo.setAccessibleName(D("sekme.etkinlik"))
        self.arama.textChanged.connect(self._arama_degisti)
        cubuk.addWidget(self.arama)

        self.yalniz_etkin = QCheckBox(D("cubuk.yalniz_etkin"))
        self.yalniz_etkin.setChecked(True)
        self.yalniz_etkin.setToolTip(
            D("cubuk.yalniz_etkin.ipucu")
        )
        self.yalniz_etkin.toggled.connect(self._yalniz_etkin_degisti)
        cubuk.addWidget(self.yalniz_etkin)

        bosluk = QWidget()
        bosluk.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        cubuk.addWidget(bosluk)

        for eylem in (self.eylem_limitler, self.eylem_engeller):
            kutu = QCheckBox(eylem.text())
            kutu.setToolTip(eylem.toolTip())
            kutu.setChecked(eylem.isChecked())
            kutu.toggled.connect(eylem.setChecked)
            eylem.toggled.connect(kutu.setChecked)
            cubuk.addWidget(kutu)
        cubuk.addSeparator()

        # Disli: sik kullanilan iki salter + Ayarlar penceresi. Dil/birim artik
        # pencerede (S5.10); burada tekrarlanmiyor ki iki yerden degistirilen ayar
        # olmasin.
        ayar_menusu = QMenu(self)
        ayar_menusu.addAction(self.eylem_baslangic)
        ayar_menusu.addAction(self.eylem_panel)
        ayar_menusu.addSeparator()
        ayar_menusu.addAction(D("ayarlar.baslik"), self._ayarlari_ac)
        ayar_menusu.addAction(D("cubuk.hakkinda"), self._hakkinda_goster)
        self.ayar_dugmesi = ayar_dugmesi = QToolButton()
        ayar_dugmesi.setText(D("cubuk.ayarlar"))
        ayar_dugmesi.setIcon(simge("settings"))
        ayar_dugmesi.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        ayar_dugmesi.setMenu(ayar_menusu)
        ayar_dugmesi.setPopupMode(QToolButton.InstantPopup)
        cubuk.addWidget(ayar_dugmesi)
        # "Tum kurallari kaldir" bilerek arac cubugunda DEGIL: yikici islem orada
        # one cikmamali ve birincil dugme geldikten sonra cubuk 1100 px'te tasip
        # onu gizli tasma menusune dusuruyordu. Dosya menusunde duruyor.

    def _karsilamayi_goster(self) -> None:
        """Ilk acilis tanitimi; bir kez. Pro teklifi ICERMEZ (S5.14.7)."""
        from .karsilama import Karsilama, gosterilsin_mi

        if not gosterilsin_mi():
            return
        pencere = Karsilama(self, self.eylem_baslangic.isChecked())
        pencere.uygulama_ekle_istendi.connect(self._uygulama_ekle)
        pencere.baslangic_istendi.connect(self.eylem_baslangic.setChecked)
        pencere.exec()

    def _yardimi_ac(self) -> None:
        """F1 BAGLAMA DUYARLI (S5.14.6): acik bolumun konusu secili acilir."""
        from .yardim_penceresi import YardimPenceresi

        satir = self.gezinme.currentRow()
        if satir == 1:
            konu = "kurallar-ve-profiller"
        elif satir == 2:
            konu = "lisans" if ozellikler.pro_mu() else "pro"
        else:
            konu = "limit-ve-engel"
        if self._yardim is None:
            self._yardim = YardimPenceresi(self, konu)
        else:
            self._yardim.konuya_git(konu)
        self._yardim.show()
        self._yardim.raise_()
        self._yardim.activateWindow()

    def _ayarlari_ac(self) -> None:
        """S5.10 / S5.15.3: dil, birim, gorunum ve baslangic tek pencerede."""
        from .ayarlar_penceresi import AyarlarPenceresi

        AyarlarPenceresi(self).exec()

    def _hakkinda_goster(self) -> None:
        from .hakkinda import HakkindaPenceresi

        HakkindaPenceresi(self).exec()

    def _birim_menusunu_kur(self, ayar_menusu: QMenu) -> None:
        """Ayarlar > Birim: hizlar otomatik olceklensin ya da tek birime sabitlensin."""
        menu = ayar_menusu.addMenu(D("birim.menu"))
        grup = QActionGroup(self)
        grup.setExclusive(True)
        secenekler = [(bicim.OTOMATIK, D("birim.oto"))]
        secenekler += [(kod, D(anahtar) + D("birim.sn"))
                       for kod, (anahtar, _) in bicim.SABIT_BIRIMLER.items()]
        aktif = bicim.secili_birim()
        for kod, ad in secenekler:
            eylem = menu.addAction(ad)
            eylem.setCheckable(True)
            eylem.setChecked(kod == aktif)
            eylem.triggered.connect(lambda _tik=False, k=kod: self._birimi_degistir(k))
            grup.addAction(eylem)
        self._birim_menusu = menu  # cop toplayicisi silmesin

    def _birimi_degistir(self, kod: str) -> None:
        bicim.birim_ayarla(kod)
        ayarlar.ayar_yaz("birim", kod)
        self.tazele(zorla=True)

    def _paneli_degistir(self, acik: bool) -> None:
        self._panel_acik = acik
        self.panel_kart.setVisible(acik)
        ayarlar.ayar_yaz("panel_acik", acik)
        self._baglanti_toplamayi_tazele()
        self.tazele(zorla=True)

    def _baglanti_toplamayi_tazele(self) -> None:
        """Baglanti listesi pahali: yalnizca panel gercekten gorunurken topla."""
        gorunur = self._panel_acik and self.icerik.currentIndex() == 0
        self.motor.baglanti_toplama(gorunur)

    def _dil_menusunu_kur(self, ayar_menusu: QMenu) -> None:
        """Ayarlar > Dil. Diller kendi adlariyla yazilir (Deutsch, Русский...)."""
        menu = ayar_menusu.addMenu(D("ayarlar.dil"))
        grup = QActionGroup(self)
        grup.setExclusive(True)
        aktif = ceviri.aktif_dil()
        for kod, ad, _ in ceviri.DILLER:
            eylem = menu.addAction(ad)
            eylem.setCheckable(True)
            eylem.setChecked(kod == aktif)
            eylem.triggered.connect(lambda _tik=False, k=kod: self._dili_degistir(k))
            grup.addAction(eylem)
        self._dil_menusu = menu  # cop toplayicisi silmesin

    def _dili_degistir(self, kod: str) -> None:
        if kod == ceviri.aktif_dil():
            return
        ayarlar.ayar_yaz("dil", kod)
        dil.uygula(QApplication.instance(), kod)
        self._yeniden_kur()

    def _yeniden_kur(self) -> None:
        """Pencereyi yeni dille bastan kur.

        Qt'de hazir widget'larin metnini tek tek degistirmek (retranslateUi)
        her yeni metinde unutulmaya acik. Pencereyi yeniden kurmak hem kisa
        hem eksiksiz; motor calismaya devam ettigi icin trafik kesilmez.
        """
        self._yeniden_kuruluyor = True
        yeni = AnaPencere(self.motor)
        yeni.setGeometry(self.geometry())
        yeni.show()
        # Eskisini kapat: zamanlayici ve tepsi ikonu iki kez calismasin
        self.zamanlayici.stop()
        self.tepsi.hide()
        # Suren isi beklemeden silmek KILITLENIYOR (olculdu): isci havuzu bu
        # pencerenin cocugu, yok edilirken arayuz thread'ini bloklayip isin
        # bitmesini bekliyor; is ise sonucunu ayni thread'e kuyrukluyor.
        self.isci.bekle()
        # Uygulama omurlu sinyalden cik: yoksa silinen pencere sinyal almaya
        # devam eder
        self._tema_sinyali.disconnect(self._tema_degisti)
        self.close()
        # Uygulama nesnesinde tut: yerel degisken biterse pencere silinir
        QApplication.instance().ana_pencere = yeni
        self.deleteLater()

    def _kisayollari_kur(self) -> None:
        QShortcut(QKeySequence("Ctrl+F"), self, activated=self._aramaya_odaklan)
        # Tablo odaktayken: Enter duzenler, Del kurali kaldirir
        for tus in (Qt.Key_Return, Qt.Key_Enter):
            QShortcut(QKeySequence(tus), self.tablo, activated=self._kurali_duzenle,
                      context=Qt.WidgetShortcut)
        QShortcut(QKeySequence(Qt.Key_Delete), self.tablo, activated=self._kurali_sifirla,
                  context=Qt.WidgetShortcut)
        QShortcut(QKeySequence(Qt.Key_Escape), self.arama, activated=self.arama.clear,
                  context=Qt.WidgetShortcut)

    def _tepsiyi_kur(self) -> None:
        self.tepsi = QSystemTrayIcon(gorsel.uygulama_ikonu(), self)
        self.tepsi.setToolTip(ayarlar.UYGULAMA_ADI)
        menu = QMenu()
        # Sira ve bicim talimat S5.14.2: "Ac" kalin ve varsayilan, sonra
        # duraklatma anahtarlari, sonra ayar, en altta Cikis.
        goster = menu.addAction(D("tepsi.goster"))
        goster.triggered.connect(self._pencereyi_goster)
        menu.setDefaultAction(goster)
        yazi = goster.font()
        yazi.setBold(True)
        goster.setFont(yazi)
        menu.addSeparator()
        menu.addAction(self.eylem_limitler)
        menu.addAction(self.eylem_engeller)
        menu.addSeparator()
        menu.addAction(self.eylem_baslangic)
        # S5.14.2 (30 Eylul 2026'da eklendi): Ayarlar ile Cikis ARASINDA sabit
        # bir Pro satiri. Kullanici menuyu kendi aciyor, yani nag degil; balon
        # ya da bildirim TETIKLEMEZ (S5.16.4 "bildirimle teklif asla").
        # Sabit metin: simge, renk, sayac yok. Pro alininca "Lisans: Pro" olup
        # Lisans sayfasini acar -- teklif alani kalmaz (S5.16.4a).
        self.eylem_tepsi_pro = menu.addAction(D("tepsi.pro_al"))
        self.eylem_tepsi_pro.triggered.connect(self._tepsiden_pro)
        menu.addSeparator()
        cik = menu.addAction(D("tepsi.cikis"))
        # triggered(checked) bir bool geciriyor; sebep ezilmesin diye lambda.
        cik.triggered.connect(lambda: self._gercekten_cik("tepsi_menusu"))
        self.tepsi.setContextMenu(menu)
        self._tepsi_menusu = menu  # cop toplayicisi silmesin
        self.tepsi.activated.connect(self._tepsi_tiklandi)
        self.tepsi.show()

    def _durum_cubugunu_kur(self) -> None:
        # S5.14.3: durum cubugunda lisans durumu (Ucretsiz / Pro). Kalici widget
        # olarak eklendi ki showMessage() gecici mesaj gosterirken kaybolmasin.
        self.lisans_ikonu = QLabel()
        self.lisans_ikonu.setContentsMargins(8, 0, 4, 0)
        self.lisans_etiketi = QLabel()
        self.lisans_etiketi.setContentsMargins(0, 0, 8, 0)
        # S5.16.4: durum cubugundaki "Ucretsiz" etiketi TIKLANABILIR olmali.
        # Kendiliginden hicbir sey acmaz; yalnizca kullanici tiklarsa Pro sayfasi.
        self.lisans_etiketi.linkActivated.connect(self._proyu_ac)
        self.statusBar().addPermanentWidget(self.lisans_ikonu)
        self.statusBar().addPermanentWidget(self.lisans_etiketi)

        self.hata_ikonu = QLabel()
        self.hata_ikonu.setContentsMargins(8, 0, 0, 0)
        self.hata_ikonu.hide()
        self.hata_etiketi = QLabel()
        self.hata_etiketi.setForegroundRole(QPalette.BrightText)
        self.hata_etiketi.setContentsMargins(8, 0, 8, 0)
        self.hata_etiketi.hide()
        self.statusBar().addPermanentWidget(self.hata_ikonu)
        self.ozet_etiketi = QLabel()
        self.ozet_etiketi.setContentsMargins(8, 0, 8, 0)
        # Metin her saniye genislik degistiriyor; sabit alan olmazsa durum cubugu
        # bir tik geriden gelip sonu kesiyordu ("1 limi") ve yazi titriyordu
        self.ozet_etiketi.setMinimumWidth(320)
        self.ozet_etiketi.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.statusBar().addPermanentWidget(self.hata_etiketi)
        self.statusBar().addPermanentWidget(self.ozet_etiketi)
        self.statusBar().setSizeGripEnabled(False)
        self._lisans_durumunu_tazele()

    def _lisans_durumunu_tazele(self) -> None:
        """Lisans gostergesi. Karar ozellikler.py'den gelir, burada hesaplanmaz ([M]).

        S5.16.4 durum cubugundaki "Ucretsiz" etiketini **tiklanabilir** istiyor;
        Pro kapaliyken etiket bag olarak ciziliyor ve tiklayinca gezinmedeki Pro
        sayfasi aciliyor. Kendiliginden HICBIR SEY acilmiyor.

        Standart orada "popover" diyor; ayri bir popover yazilmadi, cunku icerigi
        Pro sayfasinin aynisi olurdu ve o sayfa `ozellikler.py`'den uretiliyor.
        Ikinci bir elle yazilmis ozellik listesi [M] riski (S5.16.3 "uydurma ozellik"):
        kodda olmayan bir satir oraya sizabilirdi. Tek kaynak korunuyor.

        Pro acikken etiket duz metin: teklif alani kalmaz (S5.16.4a).
        """
        # Pro yalnizca gecerli lisans anahtariyla acilir; kaynaktan calistirmak
        # Pro ACMAZ (ozellikler._derlenmis_sayilsin). Bu yuzden burada gelistirici
        # dali yok -- olsaydi hic calismayan olu kod olurdu.
        pro = ozellikler.pro_mu()
        metin = D("durum.lisans_pro") if pro else D("durum.lisans_ucretsiz")
        ipucu = D("durum.lisans_pro_ipucu") if pro else D("durum.lisans_ucretsiz_ipucu")
        # Pro kapaliyken bag, acikken duz metin (S5.16.4 / S5.16.4a).
        self.lisans_etiketi.setText(metin if pro else f'<a href="pro">{metin}</a>')
        self.lisans_etiketi.setToolTip(ipucu)
        self.lisans_ikonu.setToolTip(ipucu)
        self.lisans_ikonu.setPixmap(simge("shield", 16, dolu=pro).pixmap(16, 16))

        # S5.16.4a: Pro alininca gezinmedeki "Pro" ogesi "Lisans"a doner ve teklif
        # alani kalmaz. Koruma, kurulus sirasi yuzunden: bu metot durum cubugu
        # kurulurken de cagriliyor, gezinme daha sonra olusuyor.
        gezinme = getattr(self, "gezinme", None)
        if gezinme is not None:
            gezinme.oge_ayarla(2, "key" if pro else "star",
                               D("gezinme.lisans") if pro else D("gezinme.pro"))
        # Tepsi satiri da doner (S5.14.2): Pro'da "Lisans: Pro".
        tepsi_pro = getattr(self, "eylem_tepsi_pro", None)
        if tepsi_pro is not None:
            tepsi_pro.setText(D("tepsi.lisans_pro") if pro else D("tepsi.pro_al"))
        if getattr(self, "lisans_sayfasi", None) is not None:
            self._lisans_sayfasini_tazele()
            # Pro etkinlestigi anda Pro sayfasinda duruluyorsa teklif alani
            # kalmamali (S5.16.4a): sayfa Lisans'a doner.
            if pro and self.icerik.currentWidget() is self.pro_sayfasi:
                self.icerik.setCurrentWidget(self.lisans_sayfasi)

    # ----------------------------------------------------------------- tazeleme

    def _tema_degisti(self, _sema) -> None:
        """colorSchemeChanged yuvasi. Sinyal bir arguman gonderiyor."""
        self._ikonlari_tazele()

    def _ikonlari_tazele(self) -> None:
        """Ortak simgeler etkin metin renginde uretilir: tema degisince yenilenmeli.

        Ekle/Duzenle/Kurali kaldir/Temizle bir sure SIMGESIZ kalmisti: ortak temada
        o simgeler yoktu ve S5.15.5 eksik simgenin yerel cizilmesini yasakliyor.
        Ortak tema v1.1.0 ile add/edit/prohibited/delete geldi, baglandilar.
        """
        self.eylem_konum.setIcon(simge("folder_open"))
        self.eylem_ekle.setIcon(simge("add"))
        self.eylem_kural.setIcon(simge("edit"))
        self.eylem_sifirla.setIcon(simge("prohibited"))
        self.eylem_temizle.setIcon(simge("delete"))
        self.ayar_dugmesi.setIcon(simge("settings"))
        self.arama_ikonu.setIcon(simge("search", 16))
        self.hata_ikonu.setPixmap(simge("warning", 16).pixmap(16, 16))
        self._lisans_durumunu_tazele()   # kalkan simgesi de metin renginde uretiliyor
        gezinme = getattr(self, "gezinme", None)
        if gezinme is not None:
            gezinme.simgeleri_tazele()
        self.tablo.bos_ikonu_tazele()
        self._tepsi_durumu = None  # rozet yeni renklerle yeniden cizilsin
        self._eylemleri_tazele()   # engel ikonu duruma gore

    def _ikon(self, yol):
        anahtar = yol or ""
        ikon = self._ikon_onbellek.get(anahtar)
        if ikon is None:
            if yol and os.path.isfile(yol):
                ikon = self._ikon_saglayici.icon(QFileInfo(yol))
            else:
                ikon = self._ikon_std("SP_ComputerIcon")
            self._ikon_onbellek[anahtar] = ikon
        return ikon

    def _tablo_mesgul_mu(self) -> bool:
        """Kullanici tabloyla etkilesimdeyken satirlar yer degistirmesin.

        Tablo henuz bossa asla mesgul sayilmaz: ilk dolus her halukarda
        gerceklesmeli, yoksa imlec pencerenin uzerinde duruyorsa liste sonsuza
        kadar bos kalir (olculdu).
        """
        if self.model.rowCount() <= 1:  # yalnizca toplam satiri
            return False
        return (self._menu_acik
                or self.tablo.imlec_kullanimda_mi()
                or QApplication.activePopupWidget() is not None)

    def tazele(self, zorla: bool = False) -> None:
        # Kullanici tablodayken satirlar yer degistirmesin: ne yeniden siralama,
        # ne filtre, ne de satir ekleme/cikarma. Yalnizca degerler akar.
        # zorla: kullanicinin kendi eyleminin sonucu hemen gorunsun.
        mesgul = not zorla and self._tablo_mesgul_mu()
        satirlar = self.motor.anlik_durum()
        # Toplam, modelden degil motordan: model yapisal guncelleme ertelenirken
        # yeni uygulamalari henuz icermiyor olabilir
        self._toplam = (sum(s["indirme_hiz"] for s in satirlar),
                        sum(s["yukleme_hiz"] for s in satirlar))
        self._toplam_gecmis.append(self._toplam)
        self._kotayi_denetle(satirlar)   # toplam satiri eklenmeden: gercek uygulamalar
        satirlar.insert(0, self._toplam_satiri(satirlar))
        self.model.guncelle(satirlar, yapisal=not mesgul)
        if not mesgul:
            self.filtre.yeniden_uygula()
        self._bos_durumu_tazele()
        self._grafigi_tazele()
        self._paneli_tazele()
        self._kurallari_tazele()
        self._ozeti_tazele()
        self._eylemleri_tazele()

    def _kotayi_denetle(self, satirlar: list[dict]) -> None:
        """Kota (Pro): sayaclari besle, gereken degisimi uygula.

        Pro kapaliyken HIC calismaz -- kota tanimlari silinmez, yalnizca uygulanmaz
        (urun-standardi B.1-8: "Pro kapanınca veri silinmez").

        Zamanlayicinin cogu turunda `degisimler` bos doner ve hicbir sey cagrilmaz;
        yavas olan (`netsh`) yalniz durum degisince ve isci uzerinden calisir
        (satis/surumler.md S6 tuzak 3).
        """
        sayaclar = {s["anahtar"]: s["toplam_indirme"] + s["toplam_yukleme"]
                    for s in satirlar}
        kurallar = self.motor.kurallar.hepsi()

        # 1) Zamanlama: hangi kural su an gecerli. Kotadan ONCE, cunku aralik
        #    disindaki kuralin kotasi da uygulanmaz.
        if ozellikler.kullanilabilir("zamanlama"):
            for degisim in self.zamanlama.degerlendir(kurallar):
                self._zamanlama_degisimini_uygula(degisim)
        etkinler = {a for a in kurallar if self.zamanlama.etkin_mi(a)}

        # 2) Kota
        if ozellikler.kullanilabilir("kota"):
            degisimler, uyarilar = self.kota.degerlendir(
                kurallar, sayaclar, etkin_kurallar=etkinler)
            for degisim in degisimler:
                self._kota_degisimini_uygula(degisim)
            for anahtar, karar in uyarilar:
                self._kota_uyarisi(anahtar, karar)
        else:
            # Pro kapali: sayac ve gosterim guncel kalir, EYLEM ALINMAZ.
            # Sayaci durdurmak Pro acilinca yanlis "kalan" gostermek olurdu.
            self.kota.sayaclari_guncelle(kurallar, sayaclar)
        self._kota_sutununu_doldur(satirlar, kurallar)
        self.kota_deposu.kaydet()   # araliktan once cagrilirsa kendi yazmaz

    def _kota_sutununu_doldur(self, satirlar: list[dict],
                              kurallar_haritasi: dict | None = None) -> None:
        """Tablodaki "Kota" sutununun metni ve siralama degeri.

        Pro kapaliyken de doldurulur: kullanicinin kurdugu kota gorunur kalir
        (S6.6 "gizlemek yok"), yalnizca uygulanmaz.
        """
        kurallar_haritasi = kurallar_haritasi or {}
        for s in satirlar:
            kural = kurallar_haritasi.get(s["anahtar"])
            s["zamanlama_disi"] = bool(
                kural is not None and kural.zamanli_mi
                and not self.zamanlama.etkin_mi(s["anahtar"]))
            etki = self.kota.etki(s["anahtar"])
            s["kota_engelli"] = etki.engelle
            s["kota_yavas"] = bool(etki.indirme or etki.yukleme)
            karar = self.kota.karar(s["anahtar"])
            if karar is None or not karar.sinir:
                s["kota_metin"], s["kota_yuzde"] = "", -1.0
                continue
            s["kota_metin"] = D("tablo.kota_deger",
                                kullanilan=bicim.boyut(karar.kullanilan),
                                sinir=bicim.boyut(karar.sinir))
            s["kota_yuzde"] = float(karar.yuzde)

    def _zamanlama_degisimini_uygula(self, degisim) -> None:
        """Aralik basladi ya da bitti: kuralin etkisini geri ver / kaldir.

        Kullanicinin kuralina DOKUNULMAZ; yalniz motora uygulanan sey degisir.
        Aralik disinda limit sifirlanir ve varsa engel guvenlik duvarindan kalkar.
        """
        kural = self.motor.kurallar.al(degisim.anahtar)
        if kural is None:
            return
        gunluk.g().info("zamanlama sinir gecisi etkin=%s", degisim.etkin)

        # Limit bellekte: hizli, dogrudan. Bir sinir gecisi = BIR mod degisimi.
        if degisim.etkin:
            self.motor.limit_ayarla(degisim.anahtar, kural.indirme, kural.yukleme)
        else:
            self.motor.limit_ayarla(degisim.anahtar, 0, 0)

        # Engel yavas (netsh): yalniz kullanicinin engeli varsa ve isci uzerinden
        if kural.engelli and kural.yol:
            yol, engelle = kural.yol, degisim.etkin
            self.isci.calistir(
                lambda: self.motor.gecici_engel(yol, engelle),
                lambda sonuc, hata, e=engelle: self._kota_engeli_bitti("", e, sonuc, hata),
                arka_plan=True)

    def _kota_degisimini_uygula(self, degisim) -> None:
        """Hizli olan burada, yavas olan iscide."""
        kural = self.motor.kurallar.al(degisim.anahtar)
        if degisim.limit_degisti and kural is not None:
            # Bellekte: motorun kendi limiti, kurala dokunmadan
            self.motor.limit_ayarla(degisim.anahtar,
                                    degisim.yeni.indirme or kural.indirme,
                                    degisim.yeni.yukleme or kural.yukleme)
        if degisim.engel_degisti and degisim.yol:
            yol, engelle = degisim.yol, degisim.yeni.engelle
            self.isci.calistir(
                lambda: self.motor.gecici_engel(yol, engelle),
                lambda sonuc, hata, a=degisim.ad, e=engelle: self._kota_engeli_bitti(a, e, sonuc, hata),
                arka_plan=True)

    def _kota_engeli_bitti(self, ad: str, engellendi: bool, sonuc, hata) -> None:
        if hata is not None or (sonuc and not sonuc[0]):
            gunluk.g().warning("kota engeli uygulanamadi engelle=%s", engellendi)
            return
        gunluk.g().info("kota engeli engelle=%s", engellendi)
        self.tazele(zorla=True)

    def _kota_uyarisi(self, anahtar: str, karar) -> None:
        """Asim uyarisi: donem basina BIR kez, tepsi bildirimiyle.

        Bu bir Pro TEKLIFI degil, kullanicinin kendi kurdugu kotanin haberi --
        S5.14.5 "bildirim yalniz kullanicinin isine yarayan olay icin" kapsaminda.
        """
        kural = self.motor.kurallar.al(anahtar)
        if kural is None or not self.tepsi.isVisible():
            return
        self.tepsi.showMessage(
            D("kota.uyari_baslik"),
            D("kota.uyari", ad=kural.ad, yuzde=karar.yuzde,
              kalan=bicim.boyut(karar.kalan)),
            self.tepsi.icon(), 8000)

    def _toplam_satiri(self, satirlar: list[dict]) -> dict:
        """Tablonun en ustunde duran bilgisayar satiri: toplam hiz ve toplam trafik."""
        indirme, yukleme = self._toplam
        return {
            "anahtar": TOPLAM_ANAHTAR,
            "ad": os.environ.get("COMPUTERNAME", D("toplam.ad")),
            "yol": None,
            "indirme_hiz": indirme,
            "yukleme_hiz": yukleme,
            "toplam_indirme": sum(s["toplam_indirme"] for s in satirlar),
            "toplam_yukleme": sum(s["toplam_yukleme"] for s in satirlar),
            "sessiz_sn": 0.0,
            "kurali_var": False,
            "engelli": False,
            "indirme_limiti": 0,
            "yukleme_limiti": 0,
        }

    def _bos_durumu_tazele(self) -> None:
        kutu = self.tablo.bos_kutu
        if self.filtre.uygulama_sayisi() > 0:
            kutu.hide()
            return
        # Buton yalnizca "hic trafik yok" durumunda anlamli: digerlerinde
        # kullanicinin yapmasi gereken sey aramayi/filtreyi degistirmek.
        dugme = False
        if self.arama.text().strip():
            metin = D("bos.arama")
        elif self.yalniz_etkin.isChecked() and self.model.rowCount() > 0:
            metin = D("bos.etkin_yok")
        else:
            metin = D("bos.trafik_yok")
            dugme = True
        self.tablo.bos_etiketi.setText(metin)
        self.tablo.bos_dugme.setVisible(dugme)
        kutu.setGeometry(self.tablo.viewport().rect())
        kutu.show()

    def _secili_anahtar(self) -> str | None:
        satirlar = self.tablo.selectionModel().selectedRows()
        return satirlar[0].data(ANAHTAR_ROLU) if satirlar else None

    def _secili_satir(self) -> dict | None:
        """Secili uygulama satiri. Toplam satiri bir uygulama degildir: kural
        konamaz, o yuzden secili sayilmaz."""
        anahtar = self._secili_anahtar()
        if not anahtar or anahtar == TOPLAM_ANAHTAR:
            return None
        return self.model.satir(anahtar)

    def _paneli_tazele(self) -> None:
        if not self._panel_acik:
            return
        satir = self._secili_satir()
        anahtar = satir["anahtar"] if satir else None
        self.panel.guncelle(
            satir,
            self._ikon(satir["yol"]) if satir else None,
            self.motor.hizmetler(anahtar) if anahtar else [],
            self.motor.baglantilar(anahtar) if anahtar else [],
        )

    def _kurallari_tazele(self) -> None:
        if self.icerik.currentIndex() != 1:
            return  # gorunmeyen bolumu her saniye guncellemenin anlami yok
        self.kurallar_sekmesi.guncelle(list(self.motor.kurallar.hepsi().values()),
                                       self.isci.mesgul_mu())
        self.kurallar_sekmesi.profilleri_ayarla(
            self.profiller.adlar(), ozellikler.kullanilabilir("profiller"))

    # ----------------------------------------------------------------- profiller

    def _onay(self, metin: str, evet_metni: str) -> bool:
        """Sonucu buyuk islemde onay (S5.14.5). Varsayilan dugme IPTAL."""
        kutu = QMessageBox(self)
        kutu.setIcon(QMessageBox.Warning)
        kutu.setWindowTitle(ayarlar.UYGULAMA_ADI)
        kutu.setText(metin)
        evet = kutu.addButton(evet_metni, QMessageBox.AcceptRole)
        iptal = kutu.addButton(D("genel.iptal"), QMessageBox.RejectRole)
        kutu.setDefaultButton(iptal)
        kutu.exec()
        return kutu.clickedButton() is evet

    def _profili_uygula(self, ad: str) -> None:
        """Kural kumesini degistirir. YAVAS (kural basina netsh): iscide calisir."""
        if self.isci.mesgul_mu():
            return
        # Mevcut kurallar kaybolacak: sonucu buyuk islem, onay sorulur
        if self.motor.kurallar.hepsi() and not self._onay(
                D("profil.uygula_onay", ad=ad), D("profil.uygula_evet")):
            return
        profil = self.profiller.al(ad)
        self.isci.calistir(lambda: self.motor.profili_uygula(profil), self._sonuc)

    def _profili_kaydet(self) -> None:
        ad, tamam = QInputDialog.getText(self, D("profil.ad_baslik"), D("profil.ad_sor"))
        ad = (ad or "").strip()
        if not tamam or not profiller_modulu.ad_gecerli_mi(ad):
            return
        if self.profiller.var_mi(ad) and not self._onay(
                D("profil.uzerine_onay", ad=ad), D("profil.uzerine_evet")):
            return
        if not self.profiller.yaz(ad, self.motor.kurallar.hepsi()):
            self.statusBar().showMessage(
                D("profil.dolu", sayi=profiller_modulu.EN_COK_PROFIL), 6000)
            return
        self.statusBar().showMessage(D("profil.anlik"), 6000)
        self.tazele(zorla=True)

    def _profili_sil(self, ad: str) -> None:
        if self._onay(D("profil.sil_onay", ad=ad), D("profil.sil_evet")):
            self.profiller.sil(ad)
            self.tazele(zorla=True)

    def _kurali_anahtarla_duzenle(self, anahtar: str) -> None:
        kural = self.motor.kurallar.al(anahtar)
        if kural is not None and not self.isci.mesgul_mu():
            self._kural_dialogu(anahtar, kural.ad, kural.yol)

    def _kurali_anahtarla_sifirla(self, anahtar: str) -> None:
        if not self.isci.mesgul_mu():
            self.isci.calistir(lambda: self.motor.kurali_sifirla(anahtar), self._sonuc)

    def _grafigi_tazele(self) -> None:
        satir = self._secili_satir()
        if satir is None:
            self.grafik.veri_ayarla(list(self._toplam_gecmis), D("grafik.toplam"))
            return
        self.grafik.veri_ayarla(self.motor.sayac.gecmis_al(satir["anahtar"]), satir["ad"])

    def _ozeti_tazele(self) -> None:
        indirme, yukleme = self._toplam
        # Sayim kurali ve gerekcesi `kurallar.sayimlar()` icinde -- arayuzde
        # degil, cunku burada dururken test ancak bir kopyasini sinayabiliyordu.
        sayi = kurallar_modulu.sayimlar(self.motor.kurallar.hepsi().values())

        kural_ipucu = "   ·   ".join(
            p for p in (D("ozet.limit", sayi=sayi["limit"]) if sayi["limit"] else "",
                        D("ozet.engel", sayi=sayi["engel"]) if sayi["engel"] else "",
                        D("ozet.kota", sayi=sayi["kota"]) if sayi["kota"] else "") if p)
        self.ist_indirme.ayarla(bicim.hiz_sifirli(indirme))
        self.ist_yukleme.ayarla(bicim.hiz_sifirli(yukleme))
        self.ist_kural.ayarla(str(sayi["kutu"]), kural_ipucu)

        # Durum cubugu hizi TEKRAR ETMEZ: ayni sayi ust kutularda duruyor.
        # Burada yalniz kural ozeti kalir (S5.14.3 "suruyor olan is").
        self.ozet_etiketi.setText(kural_ipucu)

        s = self.motor.saglik()
        mod = D("tani.mod.divert") if s["mod"] == "divert" else D("tani.mod.sniff")
        self.ozet_etiketi.setToolTip("\n".join((
            D("tani.baslik"),
            D("tani.mod", mod=mod),
            D("tani.paket", sayi=f"{s['islenen_paket']:,}"),
            D("tani.kuyruk", sayi=s["bekleyen_kuyruk"]),
            D("tani.dusurulen", sayi=s["dusurulen"]),
        )))

        hata = s["motor_hatasi"] or s["izleyici_hatasi"]
        if hata:
            self.hata_etiketi.setText(D("durum.surucu_hatasi"))
            self.hata_etiketi.setToolTip(hata)
            self.hata_ikonu.setToolTip(hata)
            self.hata_etiketi.show()
            self.hata_ikonu.show()
        else:
            self.hata_etiketi.hide()
            self.hata_ikonu.hide()

        tepsi_metin = f"{ayarlar.UYGULAMA_ADI}\n↓ {bicim.hiz_sifirli(indirme)}   ↑ {bicim.hiz_sifirli(yukleme)}"
        if kural_ipucu:
            tepsi_metin += "\n" + kural_ipucu.replace("   ·   ", " · ")
        self._tepsi_ipucunu_yaz(tepsi_metin)
        self._tepsi_rozetini_tazele(sayi["limit"], sayi["engel"])

    def _tepsi_ipucunu_yaz(self, metin: str) -> None:
        """Tepsi ipucunu SEYREK yaz: degistiyse ve en sik `TEPSI_IPUCU_MS`de bir.

        `setToolTip` -> `Shell_NotifyIcon`, yani kabuk/COM cagrisi. Tazeleme
        zamanlayicisi saniyede bir cagirdigi ve ipucu canli hiz tasidigi icin
        metin her tikte degisiyordu: gunde ~86.400 kabuk cagrisi. Bir tik
        pencereye gelen GIRDI-ESZAMANLI bir mesajin islenmesine denk gelirse
        disari cagri `RPC_E_CANTCALLOUT_ININPUTSYNCCALL` (0x8001010D) ile
        reddediliyor ve faulthandler `cokme.log`a 2 KB'lik "Windows fatal
        exception" yaziyor. Program COKMUYOR (COM hatayi kod olarak donduruyor,
        o tikte ipucu guncellenmiyor) ama destek `cokme.log`a bakinca cokme
        sanabiliyor. Olculdu: 30 Eylul 2026, kurulu 1.0.4, gunde 2 kayit.

        Son deger kaybolmaz: aralik dolmadan gelen degisiklik ERTELENIR ve sure
        dolunca en son metin yazilir.
        """
        if metin == self._tepsi_ipucu:
            return
        simdi = time.monotonic()
        gecen = simdi - self._tepsi_ipucu_an
        kalan = ayarlar.TEPSI_IPUCU_MS / 1000 - gecen
        if kalan > 0:
            self._tepsi_ipucu_bekleyen = metin
            if self._tepsi_ipucu_zamanlayici is None:
                self._tepsi_ipucu_zamanlayici = QTimer(self)
                self._tepsi_ipucu_zamanlayici.setSingleShot(True)
                self._tepsi_ipucu_zamanlayici.timeout.connect(self._tepsi_ipucunu_bosalt)
            if not self._tepsi_ipucu_zamanlayici.isActive():
                self._tepsi_ipucu_zamanlayici.start(int(kalan * 1000) + 1)
            return
        self._tepsi_ipucu = metin
        self._tepsi_ipucu_an = simdi
        self._tepsi_ipucu_bekleyen = None
        self.tepsi.setToolTip(metin)

    def _tepsi_ipucunu_bosalt(self) -> None:
        """Ertelenen ipucu: bekleyen SON metni yaz."""
        metin = self._tepsi_ipucu_bekleyen
        if metin is None or metin == self._tepsi_ipucu:
            return
        self._tepsi_ipucu = metin
        self._tepsi_ipucu_an = time.monotonic()
        self._tepsi_ipucu_bekleyen = None
        self.tepsi.setToolTip(metin)

    def _tepsi_rozetini_tazele(self, limit: int, engel: int) -> None:
        """Tepsi ikonuna durum noktasi. Ikon yalnizca durum degisince yeniden cizilir."""
        durum = "engelli" if engel else ("limitli" if limit else "")
        if durum == self._tepsi_durumu:
            return
        self._tepsi_durumu = durum
        renk = gorsel.durum_renkleri()[durum] if durum else None
        self.tepsi.setIcon(gorsel.uygulama_ikonu(renk))

    def _eylemleri_tazele(self) -> None:
        satir = self._secili_satir()
        mesgul = self.isci.mesgul_mu()
        secili = satir is not None

        self.eylem_kural.setEnabled(secili and not mesgul)
        self.eylem_konum.setEnabled(secili and bool(satir and satir["yol"]))
        self.eylem_sifirla.setEnabled(secili and not mesgul and satir["kurali_var"])
        self.eylem_ekle.setEnabled(not mesgul)
        self.ekle_dugmesi.setEnabled(not mesgul)
        self.eylem_temizle.setEnabled(not mesgul and bool(self.motor.kurallar.hepsi()))

        engelli = bool(satir and satir["engelli"])
        self.eylem_engel.setText(D("eylem.ac") if engelli else D("eylem.kes"))
        self.eylem_engel.setIcon(simge("checkmark_circle" if engelli else "shield"))
        self.eylem_engel.setEnabled(secili and not mesgul and bool(satir and satir["yol"]))
        self.eylem_engel.setToolTip(
            D("eylem.ac.ipucu") if engelli else D("eylem.kes.ipucu")
        )

    # ------------------------------------------------------------------ eylemler

    def _sistem_dosyasi_onayi(self, ad: str, yol: str) -> bool:
        if not guvenlik_duvari.sistem_dosyasi_mi(yol):
            return True
        kutu = QMessageBox(self)
        kutu.setIcon(QMessageBox.Warning)
        kutu.setWindowTitle(D("sistem.baslik"))
        kutu.setText(D("sistem.metin", ad=ad))
        kutu.setInformativeText(
            D("sistem.aciklama")
        )
        engelle = kutu.addButton(D("sistem.engelle"), QMessageBox.DestructiveRole)
        iptal = kutu.addButton(D("genel.iptal"), QMessageBox.RejectRole)
        kutu.setDefaultButton(iptal)
        kutu.exec()
        return kutu.clickedButton() is engelle

    def _kural_dialogu(self, anahtar: str, ad: str, yol: str | None) -> None:
        kural = self.motor.kurallar.al(anahtar)
        dialog = KuralDialog(
            ad, yol, self._ikon(yol),
            engelli=bool(kural and kural.engelli),
            indirme=kural.indirme if kural else 0,
            yukleme=kural.yukleme if kural else 0,
            ebeveyn=self,
            kural=kural,
            kota_kullanilan=self.kota_deposu.kullanim.toplam(anahtar),
            pro_acik=ozellikler.kullanilabilir("kota"),
        )
        dialog.pro_istendi.connect(self._proyu_ac)
        if dialog.exec() != KuralDialog.Accepted:
            return
        engelli, indirme, yukleme = dialog.degerler()
        kota = dialog.kota_degerleri()
        zamanlama = dialog.zamanlama_degerleri()
        yeni_engel = engelli and not (kural and kural.engelli)
        if yeni_engel and yol and not self._sistem_dosyasi_onayi(ad, yol):
            return
        self.isci.calistir(
            lambda: self.motor.kural_uygula(anahtar, yol, ad, engelli, indirme,
                                           yukleme, kota, zamanlama),
            self._sonuc,
        )

    # ------------------------------------------------------------ gezinme ve lisans

    def _gezinme_degisti(self, satir: int) -> None:
        """Ucuncu hedef Pro durumuna gore degisir (S5.16.4a)."""
        if satir < 0:
            return
        if satir == 2:
            self.icerik.setCurrentWidget(
                self.lisans_sayfasi if ozellikler.pro_mu() else self.pro_sayfasi)
            self._lisans_sayfasini_tazele()
        else:
            self.icerik.setCurrentIndex(satir)
        # Arac cubugu TABLOYA ait (uygulama ekle, ara, filtre): Pro/Lisans
        # sayfasinda hem anlamsiz hem de S5.15.3'u bozardi -- o sayfalarin kendi
        # birincil dugmesi var ve "pencere basina tek birincil dugme" gecerli.
        self.arac_cubugu.setVisible(satir < 2)
        self._baglanti_toplamayi_tazele()

    def etkinlestirme_bagini_isle(self, anahtar: str) -> None:
        """Tek tik etkinlestirme bagi geldi (S5.16.5 [M]).

        Lisans sayfasi anahtar DOLU aciliyor ve pencere one geliyor.
        **Etkinlestirme CAGRILMIYOR:** kullanici "Etkinlestir"e kendisi basar.
        Sebep standartta yazili -- baska bir site de bu semayi tetikleyebilir,
        yani gelen anahtar kullanicinin istedigi anlamina gelmiyor.

        Gunluge anahtar yazilmaz (main._baglanti_anahtari yalniz "alindi" yazar).
        """
        if not anahtar:
            return
        self._pencereyi_goster()
        self._lisansi_ac()
        self.lisans_sayfasi.anahtari_doldur(anahtar)

    def _bag_yuvasini_kur(self) -> None:
        """Ikinci ornegin ilettigi bagi dinle (S5.16.5: "yeni surec kalmaz").

        Sema komutu kurulu exe'yi aciyor; manifest yonetici istedigi icin UAC
        istemi bizim kodumuzdan ONCE cikiyor. Ikinci surec bagi buraya iletip
        hemen cikiyor, ortada fazladan pencere ya da surec kalmiyor.
        """
        from PySide6.QtNetwork import QLocalServer

        from ..main import BORU_ADI

        QLocalServer.removeServer(BORU_ADI)          # onceki cokmeden kalan boru
        self._bag_sunucusu = QLocalServer(self)
        self._bag_sunucusu.newConnection.connect(self._bag_geldi)
        if not self._bag_sunucusu.listen(BORU_ADI):
            gunluk.g().warning("bag yuvasi acilamadi")

    def _bag_geldi(self) -> None:
        """Yeni baglanti: veriyi SINYALLE oku.

        `waitForReadyRead` kullanilmiyor -- ic ice event loop acinca ayni surecte
        (ve testte) veri gelmeden False donuyor, bag sessizce dusuyordu (olculdu).
        """
        yuva = self._bag_sunucusu.nextPendingConnection()
        if yuva is None:
            return
        self._bag_yuvalari = getattr(self, "_bag_yuvalari", [])
        self._bag_yuvalari.append(yuva)       # cop toplayici silmesin
        yuva.readyRead.connect(lambda y=yuva: self._bag_okundu(y))
        yuva.disconnected.connect(lambda y=yuva: self._bag_yuvalari.remove(y)
                                  if y in self._bag_yuvalari else None)

    def _bag_okundu(self, yuva) -> None:
        try:
            anahtar = bytes(yuva.readAll()).decode("ascii", "ignore").strip()
        except Exception:      # noqa: BLE001 -- bozuk bag yok sayilir
            anahtar = ""
        if anahtar:
            gunluk.g().info("etkinlestirme_bagi alindi")
            self.etkinlestirme_bagini_isle(anahtar)

    def _tepsiden_pro(self) -> None:
        """Tepsi menusundeki Pro satiri (S5.14.2).

        Pencere gizliyse once gosteriliyor: yoksa sayfa acilir ama kullanici
        hicbir sey gormezdi. Pro acikken ayni satir Lisans sayfasini aciyor.
        """
        self._pencereyi_goster()
        if ozellikler.pro_mu():
            self._lisansi_ac()
        else:
            self._proyu_ac()

    def _proyu_ac(self) -> None:
        """Pro sayfasi: kilitli ozellikten, Yardim menusunden ya da gezinmeden."""
        self.gezinme.setCurrentRow(2)
        self.icerik.setCurrentWidget(self.pro_sayfasi)

    def _lisansi_ac(self) -> None:
        """"Zaten anahtarim var" ve Yardim -> Lisans: Pro kapali olsa da bu sayfa."""
        self.gezinme.setCurrentRow(2)
        self.icerik.setCurrentWidget(self.lisans_sayfasi)
        self._lisans_sayfasini_tazele()

    def _pro_sitesini_ac(self) -> None:
        """Odeme UYGULAMADA alinmaz (S5.16.1): sistem tarayicisinda site acilir."""
        self._adresi_ac(D("menu.pro_adres"))

    def _lisans_sayfasini_tazele(self, mesaj: str = "") -> None:
        self.lisans_sayfasi.tazele(ozellikler.lisans_sonucu(), mesaj)

    def _lisansi_etkinlestir(self, anahtar: str) -> None:
        """Ag cagrisi ISCIDE: ortak istemci "call off the UI thread" diyor,
        zaman asimi 10 sn -- arayuz thread'inde pencere donardi."""
        self.lisans_sayfasi.mesgul_ayarla(True)
        makine = ozellikler.makine_ozeti()
        self.isci.calistir(
            lambda: etkinlestirme.etkinlestir(anahtar, makine),
            lambda sonuc, hata, a=anahtar: self._etkinlestirme_bitti(a, sonuc, hata),
        )

    def _etkinlestirme_bitti(self, anahtar: str, cevap, hata) -> None:
        self.lisans_sayfasi.mesgul_ayarla(False)
        if hata is not None or cevap is None or cevap.ulasilamadi:
            # Sunucu yoksa DURUM DEGISMEZ ve sahte basari verilmez
            # HTTP kodu da yaziliyor (ortak istemci 1.1.1): "ulasilamadi" tek
            # basina teshis ettirmiyor. Cloudflare'in User-Agent'siz istekleri
            # 403 ile reddetmesi tam bu yuzden gorunmuyordu -- hata "ag yok" gibi
            # okunuyordu. Kod teknik bilgi, kullanici icerigi degil (S5.6).
            gunluk.g().info("etkinlestirme ulasilamadi http=%s",
                            getattr(cevap, "http_kodu", 0) if cevap else 0)
            self._lisans_sayfasini_tazele(D("lisans.ulasilamadi"))
            return
        if cevap.sebep == "koltuk_dolu":
            self._lisans_sayfasini_tazele(
                D("lisans.koltuk_dolu", toplam=cevap.koltuk or ozellikler.CIHAZ_SAYISI))
            return

        dosya = ozellikler.lisans_dosyasi()
        dosya.anahtar = anahtar
        dosya.belge = "" if cevap.sebep else cevap.belge
        dosya.red = cevap.sebep or ""
        # [M] etkinlestirme-protokolu.md: "Basarili her etkinlestirme/yenilemede
        # son_zaman = v" -- YENI belgenin verilis zamani, sunucu saati, imzali.
        # Deger ASAGI da inebilir; burada `max(...)` vardi ve protokolun tersiydi.
        # Sonucu: BIOS pili bitip saati bir kez ileri kacan DURUST kullanici,
        # saati duzeltse bile son_zaman ileride kalir, her yeni belgenin b'si
        # sunucu saatine gore oldugu icin "etkin_zaman >= b" hep dogru cikar ve
        # Pro BIR DAHA ACILMAZ. Saati ileri almak saldirgana bir sey kazandirmadigi
        # icin bu yazma korumayi zayiflatmiyor.
        dosya.son_zaman = ozellikler.belge_verilis_zamani(dosya.belge) or dosya.son_zaman
        ozellikler.lisans_kaydet(dosya)
        gunluk.g().info("etkinlestirme sonuc=%s", cevap.sebep or "tamam")

        mesaj = "" if cevap.sebep else D(
            "lisans.etkinlesti", kullanilan=cevap.kullanilan or 1,
            toplam=cevap.koltuk or ozellikler.CIHAZ_SAYISI)
        self._lisans_durumunu_tazele()
        self._lisans_sayfasini_tazele(mesaj)

    def _lisansi_birak(self) -> None:
        dosya = ozellikler.lisans_dosyasi()
        anahtar, makine = dosya.anahtar, ozellikler.makine_ozeti()
        self.lisans_sayfasi.mesgul_ayarla(True)
        self.isci.calistir(
            lambda: etkinlestirme.birak(anahtar, makine) if anahtar else False,
            self._birakma_bitti,
        )

    def _birakma_bitti(self, _sonuc, _hata) -> None:
        """Sunucuya ulasilamasa da YEREL lisans silinir.

        Ortak istemcinin kendi notu: "Best effort: the caller removes the local
        license anyway." Kullanici bu bilgisayarda Pro'yu kapatabilmeli; koltuk
        sunucuda acilmasa bile yerelde takili kalmamali.
        """
        self.lisans_sayfasi.mesgul_ayarla(False)
        ozellikler.lisans_kaydet(lisans_modulu.LisansDosyasi())
        self._lisans_durumunu_tazele()
        self._lisans_sayfasini_tazele(D("lisans.birakildi"))

    def _kurali_duzenle(self) -> None:
        satir = self._secili_satir()
        if satir is None or self.isci.mesgul_mu():
            return
        self._kural_dialogu(satir["anahtar"], satir["ad"], satir["yol"])

    def _uygulama_ekle(self) -> None:
        baslangic = os.environ.get("ProgramFiles", r"C:\Program Files")
        yol, _ = QFileDialog.getOpenFileName(
            self, D("dosya.sec.baslik"), baslangic, D("dosya.sec.filtre")
        )
        if not yol:
            return
        yol = os.path.normpath(yol)
        self._kural_dialogu(yollar.yol_anahtari(yol), os.path.basename(yol), yol)

    def _engeli_degistir(self) -> None:
        satir = self._secili_satir()
        if satir is None or not satir["yol"] or self.isci.mesgul_mu():
            return
        engelle = not satir["engelli"]
        if engelle and not self._sistem_dosyasi_onayi(satir["ad"], satir["yol"]):
            return
        anahtar, yol, ad = satir["anahtar"], satir["yol"], satir["ad"]
        self.isci.calistir(lambda: self.motor.engel_uygula(anahtar, yol, ad, engelle), self._sonuc)

    def _kurali_sifirla(self) -> None:
        satir = self._secili_satir()
        if satir is None or not satir["kurali_var"] or self.isci.mesgul_mu():
            return
        anahtar = satir["anahtar"]
        self.isci.calistir(lambda: self.motor.kurali_sifirla(anahtar), self._sonuc)

    def _konumu_ac(self) -> None:
        satir = self._secili_satir()
        if satir and satir["yol"]:
            subprocess.Popen(["explorer", "/select,", satir["yol"]])

    def _hepsini_temizle(self) -> None:
        cevap = QMessageBox.question(
            self,
            D("temizle.baslik"),
            D("temizle.soru"),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if cevap == QMessageBox.Yes:
            self.isci.calistir(self.motor.tum_kurallari_temizle, self._sonuc)

    def _limitleri_degistir(self, acik: bool) -> None:
        """Ana salter: limitler. Motor icinde, hizli; isciye gerek yok."""
        ayarlar.ayar_yaz("limitler_acik", acik)
        self._sonuc(self.motor.limitleri_duraklat(acik), None)

    def _engelleri_degistir(self, acik: bool) -> None:
        """Ana salter: engeller. netsh calistirir, isciye devredilir."""
        ayarlar.ayar_yaz("engeller_acik", acik)
        self.isci.calistir(lambda: self.motor.engelleri_duraklat(acik), self._sonuc)

    def _baslangici_degistir(self, acik: bool) -> None:
        fn = otomatik_baslat.ac if acik else otomatik_baslat.kapat

        def bitti(sonuc, hata):
            tamam = hata is None and sonuc[0]
            if not tamam:
                # Basarisizsa onay isaretini gercek duruma geri al
                self.eylem_baslangic.blockSignals(True)
                self.eylem_baslangic.setChecked(not acik)
                self.eylem_baslangic.blockSignals(False)
            self._sonuc(sonuc, hata)

        self.isci.calistir(fn, bitti)

    def _baslangic_durumu_geldi(self, acik, hata) -> None:
        self.eylem_baslangic.blockSignals(True)
        self.eylem_baslangic.setChecked(bool(acik) and hata is None)
        self.eylem_baslangic.blockSignals(False)
        self.eylem_baslangic.setEnabled(True)

    def _senkron_bitti(self, uyarilar, hata) -> None:
        if hata is not None:
            self._sonuc(None, hata)
        elif uyarilar:
            self.statusBar().showMessage(
                D("senkron.uyari", ayrinti="; ".join(uyarilar)), 10000
            )

    def _sonuc(self, sonuc, hata) -> None:
        if hata is not None:
            QMessageBox.warning(self, ayarlar.UYGULAMA_ADI, D("hata.beklenmeyen", hata=hata))
            return
        tamam, mesaj = sonuc
        if tamam and not mesaj:
            return  # degisiklik yoktu, durum cubugunu mesgul etme
        if tamam:
            self.statusBar().showMessage(mesaj, 5000)
        else:
            QMessageBox.warning(self, ayarlar.UYGULAMA_ADI, mesaj)
        self.tazele(zorla=True)

    def _mesgul_degisti(self, mesgul: bool) -> None:
        if mesgul:
            QApplication.setOverrideCursor(Qt.BusyCursor)
            self.statusBar().showMessage(D("durum.isleniyor"))
        else:
            QApplication.restoreOverrideCursor()
            # Sonuc mesaji henuz yazilmadiysa "Isleniyor..." takili kalmasin
            if self.statusBar().currentMessage() == D("durum.isleniyor"):
                self.statusBar().clearMessage()
        self._eylemleri_tazele()

    # ------------------------------------------------------------------ menüler

    def _menu_goster(self, konum) -> None:
        if not self.tablo.indexAt(konum).isValid():
            return
        satir = self._secili_satir()
        if satir is None:
            return
        self._eylemleri_tazele()
        menu = QMenu(self)
        duzenle = menu.addAction(D("eylem.kural_duzenle"))
        yazi = duzenle.font()
        yazi.setBold(True)
        duzenle.setFont(yazi)
        duzenle.setEnabled(self.eylem_kural.isEnabled())
        duzenle.triggered.connect(self._kurali_duzenle)
        menu.addAction(self.eylem_engel)
        menu.addSeparator()
        menu.addAction(self.eylem_sifirla)
        menu.addSeparator()
        menu.addAction(self.eylem_konum)

        self._menu_acik = True
        try:
            menu.exec(self.tablo.viewport().mapToGlobal(konum))
        finally:
            self._menu_acik = False

    def _aramaya_odaklan(self) -> None:
        self._pencereyi_goster()
        self.arama.setFocus()
        self.arama.selectAll()

    def _arama_degisti(self, metin: str) -> None:
        self.filtre.arama_ayarla(metin)
        self._bos_durumu_tazele()

    def _yalniz_etkin_degisti(self, acik: bool) -> None:
        self.filtre.yalniz_etkin_ayarla(acik)
        self._bos_durumu_tazele()

    # ----------------------------------------------------------- pencere / tepsi

    def _tepsi_tiklandi(self, sebep) -> None:
        if sebep in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._pencereyi_goster()

    def _pencereyi_goster(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _gercekten_cik(self, sebep: str = "tepsi_menusu") -> None:
        """Programi gercekten kapat. `sebep` gunluge yazilir.

        Kullanici 30 Eylul 2026'da "tepsi menusunu actim, program kapandi" diye
        bildirdi ve gunlukten TEMIZ CIKIS mi cokme mi oldugu anlasilamadi:
        cikis hic yazilmiyordu. Artik her cikis yolu kendi sebebini yaziyor,
        boylece "gunlukte cikis satiri YOK" = cokme demek oluyor.
        Sebep sabit bir etiket; kullanici icerigi tasimiyor (S5.6).
        """
        gunluk.g().info("cikis sebep=%s", sebep)
        self._cikiliyor = True
        self.close()

    def closeEvent(self, olay):  # noqa: N802
        if self._yeniden_kuruluyor:
            # Dil degisimi: yerine yenisi acildi, ne cikis ne tepsi balonu
            olay.accept()
            return
        if self._cikiliyor:
            self.zamanlayici.stop()
            # Suren bir guvenlik duvari islemi yarim kalmasin
            self.isci.bekle()
            self.tepsi.hide()
            olay.accept()
            QApplication.quit()
            return
        # Kapatmak cikis degil: limitler arka planda calismaya devam eder
        olay.ignore()
        self.hide()
        if not self._balon_gosterildi:
            self._balon_gosterildi = True
            self.tepsi.showMessage(
                ayarlar.UYGULAMA_ADI,
                D("tepsi.balon"),
                QSystemTrayIcon.Information,
                5000,
            )
