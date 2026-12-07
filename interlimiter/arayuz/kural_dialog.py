"""Tek kural ekrani: internet engeli + indirme/yukleme limiti + kota (Pro).

Hem mevcut bir uygulamanin kuralini duzenlemek (cift tik / Enter) hem de henuz
baglanmamis bir uygulamaya kural eklemek (Uygulama ekle...) icin kullanilir.
Onceden engel ve limit iki ayri akisti.
"""
from PySide6.QtCore import QTime, Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
)

from ..ceviri import D
from ..cekirdek import zamanlama as zamanlama_cekirdek
from . import bicim
from .gelkansoft_tema import ProRozeti, simge

# (birim anahtari, bayt/sn carpani). Kullanici hat hizini genelde Mbit/sn ile
# bilir. Birim adi cagri aninda cevrilir.
BIRIMLER = [
    ("birim.kb", 1024),
    ("birim.mb", 1024 * 1024),
    ("birim.mbit", 1_000_000 / 8),
]

# Kota miktari saniyelik degil toplam: KB anlamsiz kucuk, TB anlamsiz buyuk.
KOTA_BIRIMLERI = [
    ("birim.mb", 1024 ** 2),
    ("birim.gb", 1024 ** 3),
]

DONEMLER = [("kota.gunluk", "gunluk"), ("kota.aylik", "aylik")]
EYLEMLER = [("kota.kes", "kes"), ("kota.yavaslat", "yavaslat")]


def _birim_cevir(deger: float, eski_no: int, yeni_no: int, tablo) -> float:
    """Birim degisince gercek deger ayni kalsin, yalnizca gosterim degissin."""
    return deger * tablo[eski_no][1] / tablo[yeni_no][1]


class _LimitSatiri:
    """[ ] Sınırla  [ 512 ] [KB/sn ▾]  -- kutu kapaliyken limit yok."""

    def __init__(self, baslangic_bayt_sn: int):
        self.kutu = QCheckBox(D("kural.sinirla"))
        self.deger = QDoubleSpinBox()
        self.deger.setRange(0.1, 100_000)
        self.deger.setDecimals(1)
        self.deger.setAlignment(Qt.AlignRight)
        self.birim = QComboBox()
        for anahtar, _ in BIRIMLER:
            self.birim.addItem(D(anahtar) + D("birim.sn"))

        if baslangic_bayt_sn:
            # En okunur birimi sec: 1 MB/sn ve ustu MB/sn, altı KB/sn
            birim_no = 1 if baslangic_bayt_sn >= 1024 * 1024 else 0
            self.birim.setCurrentIndex(birim_no)
            self.deger.setValue(baslangic_bayt_sn / BIRIMLER[birim_no][1])
        else:
            self.birim.setCurrentIndex(1)
            self.deger.setValue(1.0)
        self._son_birim = self.birim.currentIndex()

        self.kutu.setChecked(bool(baslangic_bayt_sn))
        self.kutu.toggled.connect(self._etkinlik)
        self.birim.currentIndexChanged.connect(self._birim_degisti)
        self._etkinlik(self.kutu.isChecked())

    def _etkinlik(self, acik: bool) -> None:
        self.deger.setEnabled(acik)
        self.birim.setEnabled(acik)

    def _birim_degisti(self, yeni: int) -> None:
        self.deger.setValue(_birim_cevir(self.deger.value(), self._son_birim, yeni, BIRIMLER))
        self._son_birim = yeni

    def bayt_sn(self) -> int:
        if not self.kutu.isChecked():
            return 0
        return max(int(self.deger.value() * BIRIMLER[self.birim.currentIndex()][1]), 1)

    def grup_etkin(self, acik: bool) -> None:
        self.kutu.setEnabled(acik)
        self._etkinlik(acik and self.kutu.isChecked())


GUN_ANAHTARLARI = ("gun.pzt", "gun.sal", "gun.car", "gun.per",
                   "gun.cum", "gun.cmt", "gun.paz")


class _ZamanlamaGrubu(QGroupBox):
    """Zamanlama (Pro): kuralin gecerli oldugu gunler ve saat araligi.

    Duzenleyici bugun TEK aralik yazdiriyor; veri modeli (cekirdek/zamanlama.py)
    birden fazla araligi zaten destekliyor, yani ileride liste arayuzu eklenirse
    dosya bicimi degismez. Tek aralik yaygin iki durumu karsiliyor: mesai saatleri
    ve gece bandi.

    Pro kapaliyken gorunur ama pasif + rozet (S6.6); girilen degerler SAKLANIR.
    """

    pro_istendi = Signal()

    def __init__(self, kural, pro_acik: bool, ebeveyn=None):
        super().__init__(D("kural.zamanlama"), ebeveyn)
        araliklar = list(kural.zamanlama) if kural else []
        ilk = araliklar[0] if araliklar else None

        self.ac = QCheckBox(D("kural.zamanlama_ac"))
        self.ac.setChecked(bool(araliklar))

        self.gunler = []
        gun_satiri = QHBoxLayout()
        gun_satiri.setSpacing(4)
        for no, anahtar in enumerate(GUN_ANAHTARLARI):
            kutu = QCheckBox(D(anahtar))
            kutu.setChecked(ilk.gun_var_mi(no) if ilk else True)
            self.gunler.append(kutu)
            gun_satiri.addWidget(kutu)
        gun_satiri.addStretch(1)

        self.baslangic = QTimeEdit()
        self.bitis = QTimeEdit()
        for alan, dakika in ((self.baslangic, ilk.baslangic if ilk else 9 * 60),
                             (self.bitis, ilk.bitis if ilk else 17 * 60)):
            alan.setDisplayFormat("HH:mm")
            alan.setTime(QTime(dakika // 60 % 24, dakika % 60))
            alan.setFixedWidth(88)
            alan.timeChanged.connect(self._sure_degisti)

        saat_satiri = QHBoxLayout()
        saat_satiri.setSpacing(8)
        saat_satiri.addWidget(self.baslangic)
        saat_satiri.addWidget(QLabel(D("kural.zamanlama_ayirac")))
        saat_satiri.addWidget(self.bitis)
        saat_satiri.addStretch(1)

        self.uyari = QLabel(D("kural.zamanlama_kisa",
                              dk=zamanlama_cekirdek.EN_KISA_ARALIK_DK))
        self.uyari.setWordWrap(True)
        self.uyari.setVisible(False)

        aciklama = QLabel(D("kural.zamanlama_not"))
        aciklama.setWordWrap(True)
        aciklama.setForegroundRole(QPalette.PlaceholderText)

        rozet_satiri = QHBoxLayout()
        rozet_satiri.setSpacing(8)
        rozet_satiri.addWidget(self.ac)
        rozet_satiri.addStretch(1)
        if not pro_acik:
            rozet_satiri.addWidget(ProRozeti(self))

        izgara = QGridLayout()
        izgara.setHorizontalSpacing(8)
        izgara.setVerticalSpacing(12)
        izgara.setContentsMargins(12, 8, 12, 12)
        izgara.setColumnStretch(1, 1)
        izgara.addLayout(rozet_satiri, 0, 0, 1, 2)
        izgara.addWidget(QLabel(D("kural.zamanlama_gunler")), 1, 0)
        izgara.addLayout(gun_satiri, 1, 1)
        izgara.addWidget(QLabel(D("kural.zamanlama_saat")), 2, 0)
        izgara.addLayout(saat_satiri, 2, 1)
        izgara.addWidget(self.uyari, 3, 0, 1, 2)
        izgara.addWidget(aciklama, 4, 0, 1, 2)

        self._pro_acik = pro_acik
        if not pro_acik:
            kilit = QLabel(D("kural.zamanlama_pro")
                           + ' <a href="pro">' + D("menu.pro_al") + "</a>")
            kilit.setWordWrap(True)
            kilit.linkActivated.connect(lambda _: self.pro_istendi.emit())
            izgara.addWidget(kilit, 5, 0, 1, 2)
            # S5.16.9: ekran okuyucu kilit durumunu duymali
            kilitli = D("erisim.pro_kilitli", ad=D("kural.zamanlama"))
            self.setAccessibleName(kilitli)
            self.ac.setAccessibleName(kilitli)
            self.ac.setToolTip(D("kural.zamanlama_pro"))

        self.setLayout(izgara)
        self.ac.toggled.connect(self._acik_degisti)
        self._acik_degisti(self.ac.isChecked())

    def _dakika(self, alan) -> int:
        t = alan.time()
        return t.hour() * 60 + t.minute()

    def _maske(self) -> int:
        m = 0
        for no, kutu in enumerate(self.gunler):
            if kutu.isChecked():
                m |= 1 << no
        return m

    def _sure_degisti(self) -> None:
        """Cok kisa aralik mod degisimini sik tetikler: kullaniciya soylenir."""
        aralik = zamanlama_cekirdek.Aralik(self._maske() or zamanlama_cekirdek.HER_GUN,
                                           self._dakika(self.baslangic),
                                           self._dakika(self.bitis))
        self.uyari.setVisible(
            self.ac.isChecked() and self._pro_acik
            and zamanlama_cekirdek.kisa_aralik_var_mi([aralik]))

    def _acik_degisti(self, acik: bool) -> None:
        etkin = acik and self._pro_acik
        for w in self.gunler + [self.baslangic, self.bitis]:
            w.setEnabled(etkin)
        self.ac.setEnabled(self._pro_acik)
        self._sure_degisti()

    def grup_etkin(self, acik: bool) -> None:
        self.ac.setEnabled(acik and self._pro_acik)
        self._acik_degisti(acik and self.ac.isChecked())

    def odak_sirasi(self) -> list:
        """Gorsel sira (S5.14.4). Tab zincirini dialog bunlardan kuruyor."""
        return [self.ac, *self.gunler, self.baslangic, self.bitis]

    def degerler(self) -> list[dict]:
        """Araliklar. Kapaliysa ya da hic gun secili degilse BOS (= her zaman)."""
        if not self.ac.isChecked() or not self._maske():
            return []
        return [zamanlama_cekirdek.Aralik(self._maske(),
                                          self._dakika(self.baslangic),
                                          self._dakika(self.bitis)).sozluk()]


class _KotaGrubu(QGroupBox):
    """Kota (Pro): donem basina X bayt dolunca kes ya da yavaslat.

    Pro kapaliyken **gorunur ama pasif**, yaninda "Pro" rozeti ve tek cumlelik
    aciklama + "Pro'yu al" bagi (talimat S6.6: "Gizlemek yok"). Kullanicinin
    girdigi kota degerleri Pro kapansa da SAKLANIR (urun-standardi B.1-8:
    "Pro kapaninca veri silinmez"), yalnizca uygulanmaz.
    """

    pro_istendi = Signal()

    def __init__(self, kural, kullanilan: int, pro_acik: bool, ebeveyn=None):
        super().__init__(D("kural.kota"), ebeveyn)

        self.ac = QCheckBox(D("kural.kota_ac"))
        self.ac.setChecked(bool(kural and kural.kota_bayt))

        self.miktar = QDoubleSpinBox()
        self.miktar.setRange(0.1, 100_000)
        self.miktar.setDecimals(1)
        self.miktar.setAlignment(Qt.AlignRight)
        self.miktar.setFixedWidth(88)
        self.birim = QComboBox()
        for anahtar, _ in KOTA_BIRIMLERI:
            self.birim.addItem(D(anahtar))
        bayt = kural.kota_bayt if kural else 0
        birim_no = 1 if bayt >= KOTA_BIRIMLERI[1][1] else 0
        self.birim.setCurrentIndex(birim_no)
        self.miktar.setValue((bayt / KOTA_BIRIMLERI[birim_no][1]) if bayt else 1.0)
        self._son_birim = birim_no
        self.birim.currentIndexChanged.connect(self._birim_degisti)

        self.donem = QComboBox()
        for anahtar, _ in DONEMLER:
            self.donem.addItem(D(anahtar))
        self.donem.setCurrentIndex(
            next((i for i, (_, k) in enumerate(DONEMLER) if kural and k == kural.kota_donem), 0))

        self.eylem = QComboBox()
        for anahtar, _ in EYLEMLER:
            self.eylem.addItem(D(anahtar))
        self.eylem.setCurrentIndex(
            next((i for i, (_, k) in enumerate(EYLEMLER) if kural and k == kural.kota_eylem), 0))
        self.eylem.currentIndexChanged.connect(self._eylem_degisti)

        self.yavas = _LimitSatiri(kural.kota_yavas if kural else 0)
        self.yavas.kutu.setChecked(True)      # yavaslatma seciliyse hiz zorunlu
        self.yavas.kutu.setVisible(False)     # ayri bir "sinirla" kutusu kafa karistirir
        self.yavas.deger.setFixedWidth(88)

        self.uyari = QSpinBox()
        self.uyari.setRange(0, 99)
        self.uyari.setSuffix(" %")
        self.uyari.setAlignment(Qt.AlignRight)
        self.uyari.setFixedWidth(88)
        self.uyari.setValue(kural.kota_uyari if kural else 0)

        self.kullanilan = QLabel(D("kural.kota_kullanilan", miktar=bicim.boyut(kullanilan)))
        self.kullanilan.setForegroundRole(QPalette.PlaceholderText)

        rozet_satiri = QHBoxLayout()
        rozet_satiri.setSpacing(8)
        rozet_satiri.addWidget(self.ac)
        rozet_satiri.addStretch(1)
        if not pro_acik:
            rozet_satiri.addWidget(ProRozeti(self))

        izgara = QGridLayout()
        izgara.setHorizontalSpacing(8)
        izgara.setVerticalSpacing(12)
        izgara.setContentsMargins(12, 8, 12, 12)
        izgara.setColumnStretch(3, 1)
        izgara.addLayout(rozet_satiri, 0, 0, 1, 4)
        izgara.addWidget(QLabel(D("kural.kota")), 1, 0)
        izgara.addWidget(self.miktar, 1, 1)
        izgara.addWidget(self.birim, 1, 2)
        izgara.addWidget(QLabel(D("kural.kota_donem")), 2, 0)
        izgara.addWidget(self.donem, 2, 1, 1, 2)
        izgara.addWidget(QLabel(D("kural.kota_eylem")), 3, 0)
        izgara.addWidget(self.eylem, 3, 1, 1, 2)
        self.yavas_etiketi = QLabel(D("kural.kota_yavas"))
        izgara.addWidget(self.yavas_etiketi, 4, 0)
        izgara.addWidget(self.yavas.deger, 4, 1)
        izgara.addWidget(self.yavas.birim, 4, 2)
        izgara.addWidget(QLabel(D("kural.kota_uyari")), 5, 0)
        izgara.addWidget(self.uyari, 5, 1)
        izgara.addWidget(self.kullanilan, 6, 0, 1, 4)

        self._pro_satiri = None
        if not pro_acik:
            aciklama = QLabel(
                D("kural.kota_pro") + ' <a href="pro">' + D("menu.pro_al") + "</a>")
            aciklama.setWordWrap(True)
            aciklama.linkActivated.connect(lambda _: self.pro_istendi.emit())
            izgara.addWidget(aciklama, 7, 0, 1, 4)
            self._pro_satiri = aciklama

        self.setLayout(izgara)
        if not pro_acik:
            # S5.16.9: ekran okuyucu "kilitli" oldugunu duymali; gorsel rozet
            # tek basina yetmez.
            kilitli = D("erisim.pro_kilitli", ad=D("kural.kota"))
            self.setAccessibleName(kilitli)
            self.ac.setAccessibleName(kilitli)
            self.ac.setToolTip(D("kural.kota_pro"))
        self.ac.toggled.connect(self._acik_degisti)
        self._pro_acik = pro_acik
        self._eylem_degisti(self.eylem.currentIndex())
        self._acik_degisti(self.ac.isChecked())

    def _birim_degisti(self, yeni: int) -> None:
        self.miktar.setValue(
            _birim_cevir(self.miktar.value(), self._son_birim, yeni, KOTA_BIRIMLERI))
        self._son_birim = yeni

    def _eylem_degisti(self, _no: int) -> None:
        """Yavaslatma hizi yalniz "yavaslat" seciliyken anlamli."""
        yavaslat = EYLEMLER[self.eylem.currentIndex()][1] == "yavaslat"
        for w in (self.yavas_etiketi, self.yavas.deger, self.yavas.birim):
            w.setVisible(yavaslat)

    def _acik_degisti(self, acik: bool) -> None:
        etkin = acik and self._pro_acik
        for w in (self.miktar, self.birim, self.donem, self.eylem,
                  self.yavas.deger, self.yavas.birim, self.uyari):
            w.setEnabled(etkin)
        # Pro kapaliyken "kota koy" kutusu da pasif: acmak bir sey yapmazdi
        self.ac.setEnabled(self._pro_acik)

    def grup_etkin(self, acik: bool) -> None:
        """Engelli uygulamada kota anlamsiz (zaten trafik yok)."""
        self.ac.setEnabled(acik and self._pro_acik)
        self._acik_degisti(acik and self.ac.isChecked())

    def odak_sirasi(self) -> list:
        """Gorsel sira (S5.14.4). `yavas.kutu` gizli, zincire girmez."""
        return [self.ac, self.miktar, self.birim, self.donem, self.eylem,
                self.yavas.deger, self.yavas.birim, self.uyari]

    def degerler(self) -> dict:
        """Kota alanlari. Kapaliysa kota_bayt=0, digerleri yine de korunur."""
        bayt = 0
        if self.ac.isChecked():
            bayt = max(int(self.miktar.value() * KOTA_BIRIMLERI[self.birim.currentIndex()][1]), 1)
        return {
            "kota_bayt": bayt,
            "kota_donem": DONEMLER[self.donem.currentIndex()][1],
            "kota_eylem": EYLEMLER[self.eylem.currentIndex()][1],
            "kota_yavas": self.yavas.bayt_sn(),
            "kota_uyari": self.uyari.value(),
        }


class KuralDialog(QDialog):
    #: Kullanici kilitli kota alanindan "Pro'yu al" dedi (S6.6).
    pro_istendi = Signal()

    def __init__(self, ad: str, yol: str | None, ikon, engelli: bool,
                 indirme: int, yukleme: int, ebeveyn=None,
                 kural=None, kota_kullanilan: int = 0, pro_acik: bool = False):
        super().__init__(ebeveyn)
        self.setWindowTitle(D("kural.baslik", ad=ad))
        self.setMinimumWidth(480)

        # Baslik: ikon + ad + konum
        ikon_etiketi = QLabel()
        ikon_etiketi.setPixmap(ikon.pixmap(32, 32))
        ad_etiketi = QLabel(f"<b>{ad}</b>")
        konum = QLabel(yol or D("tablo.sistem_sureci"))
        konum.setForegroundRole(QPalette.PlaceholderText)
        konum.setTextInteractionFlags(Qt.TextSelectableByMouse)
        konum.setWordWrap(True)
        baslik_metin = QVBoxLayout()
        baslik_metin.setSpacing(4)
        baslik_metin.addWidget(ad_etiketi)
        baslik_metin.addWidget(konum)
        baslik = QHBoxLayout()
        baslik.addWidget(ikon_etiketi, 0, Qt.AlignTop)
        baslik.addLayout(baslik_metin, 1)

        # Engel
        self.engel = QCheckBox(D("kural.engelle"))
        self.engel.setChecked(engelli)
        if not yol:
            self.engel.setEnabled(False)
            self.engel.setToolTip(D("kural.engelle.ipucu"))

        # Limitler
        self.indirme = _LimitSatiri(indirme)
        self.yukleme = _LimitSatiri(yukleme)
        izgara = QGridLayout()
        izgara.setColumnStretch(2, 1)
        izgara.setHorizontalSpacing(8)
        izgara.setVerticalSpacing(12)
        izgara.setContentsMargins(12, 8, 12, 12)
        self.indirme.deger.setFixedWidth(88)
        self.yukleme.deger.setFixedWidth(88)
        for satir_no, (etiket, satir) in enumerate(
            ((D("tablo.indirme"), self.indirme), (D("tablo.yukleme"), self.yukleme))
        ):
            izgara.addWidget(QLabel(etiket), satir_no, 0)
            izgara.addWidget(satir.kutu, satir_no, 1)
            izgara.addWidget(satir.deger, satir_no, 2)
            izgara.addWidget(satir.birim, satir_no, 3)
        self.limit_grubu = QGroupBox(D("kural.hiz_limiti"))
        self.limit_grubu.setLayout(izgara)

        # Ebeveyn BILEREK verilmiyor: `self` verilince gruplar odak zincirine
        # kurulus aninda giriyor, sonradan `duzen.addWidget` ile eklenen Uygula/
        # Iptal dugmeleri onlerine geciyor ve Tab yukleme satirindan dogrudan
        # dugmelere atliyordu (olculdu). Duzen zaten ebeveynliyor.
        self.kota_grubu = _KotaGrubu(kural, kota_kullanilan, pro_acik)
        self.kota_grubu.pro_istendi.connect(self.pro_istendi)
        self.zamanlama_grubu = _ZamanlamaGrubu(kural, pro_acik)
        self.zamanlama_grubu.pro_istendi.connect(self.pro_istendi)

        not_etiketi = QLabel(D("kural.not"))
        not_etiketi.setWordWrap(True)
        not_etiketi.setForegroundRole(QPalette.PlaceholderText)
        not_ikonu = QLabel()
        not_ikonu.setPixmap(
            simge("info", 16).pixmap(16, 16)
        )
        not_satiri = QHBoxLayout()
        not_satiri.setSpacing(8)
        not_satiri.addWidget(not_ikonu, 0, Qt.AlignTop)
        not_satiri.addWidget(not_etiketi, 1)

        dugmeler = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        dugmeler.button(QDialogButtonBox.Ok).setText(D("genel.uygula"))
        dugmeler.button(QDialogButtonBox.Cancel).setText(D("genel.iptal"))
        dugmeler.accepted.connect(self.accept)
        dugmeler.rejected.connect(self.reject)

        duzen = QVBoxLayout(self)
        duzen.setSpacing(16)
        duzen.setContentsMargins(20, 20, 20, 20)
        duzen.addLayout(baslik)
        duzen.addWidget(self.engel)
        duzen.addWidget(self.limit_grubu)
        duzen.addWidget(self.kota_grubu)
        duzen.addWidget(self.zamanlama_grubu)
        duzen.addLayout(not_satiri)
        duzen.addWidget(dugmeler)

        self.engel.toggled.connect(self._engel_degisti)
        self._engel_degisti(self.engel.isChecked())

        # S5.14.4 "tam klavye": Tab sirasi gorsel siraya birebir. Qt'nin varsayilan
        # sirasi ebeveynlenme anina bagli oldugu icin acikca kuruluyor -- ileride
        # bir grup yer degistirse sira burada gorunur.
        self._tab_sirasini_kur([
            self.engel,
            self.indirme.kutu, self.indirme.deger, self.indirme.birim,
            self.yukleme.kutu, self.yukleme.deger, self.yukleme.birim,
            *self.kota_grubu.odak_sirasi(),
            *self.zamanlama_grubu.odak_sirasi(),
            dugmeler.button(QDialogButtonBox.Ok),
            dugmeler.button(QDialogButtonBox.Cancel),
        ])

    def _tab_sirasini_kur(self, widgetlar: list) -> None:
        for onceki, sonraki in zip(widgetlar, widgetlar[1:]):
            self.setTabOrder(onceki, sonraki)

    def _engel_degisti(self, engelli: bool) -> None:
        # Engelli uygulamanin trafigi yok; limit ve kota anlamsiz, kafa karistirmasin
        self.indirme.grup_etkin(not engelli)
        self.yukleme.grup_etkin(not engelli)
        self.limit_grubu.setEnabled(not engelli)
        self.kota_grubu.grup_etkin(not engelli)
        # Zamanlama engelli kuralda da anlamli: engelin NE ZAMAN gecerli oldugunu
        # belirliyor. Bu yuzden engel kutusuyla birlikte kapatilmiyor.
        self.zamanlama_grubu.grup_etkin(True)

    def degerler(self) -> tuple[bool, int, int]:
        """(engelli, indirme_bayt_sn, yukleme_bayt_sn)

        Engelliyken de limitler korunur: kullanici engeli kaldirdiginda
        ayarladigi limitleri kaybetmesin.
        """
        return self.engel.isChecked(), self.indirme.bayt_sn(), self.yukleme.bayt_sn()

    def kota_degerleri(self) -> dict:
        """Kota alanlari ayri: `degerler()`in donus tipini degistirmemek icin."""
        return self.kota_grubu.degerler()

    def zamanlama_degerleri(self) -> list[dict]:
        return self.zamanlama_grubu.degerler()
