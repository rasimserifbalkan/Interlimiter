"""Uygulama tablosu: model + filtre/siralama proxy'si.

QTableWidget + elle tutulan satir haritasi uc soruna yol aciyordu: satirlar
tiklarken kayiyordu (olculdu: 5 sn'de 2 sira degisimi), kapanan uygulamalar
tabloda sonsuza kadar kaliyordu ve secimi korumak icin kirilgan bir indeks
yeniden kurulumu gerekiyordu. Model/view ile:

  - Veri degisince OTOMATIK yeniden siralama yok (dynamicSortFilter kapali).
    Siralama baslik tiklaninca ya da arayuz uygun gordugunde yapilir.
  - Filtre (yalniz etkin + arama) proxy'de.
  - Qt kalici indeksleri siralamada korudugu icin secim kendiliginden korunur.
"""
from PySide6.QtCore import QAbstractTableModel, QModelIndex, QRectF, QSortFilterProxyModel, Qt
from PySide6.QtGui import QFont, QPainter, QPen
from PySide6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem

from ..ceviri import D
from . import bicim, gorsel
from .gelkansoft_tema import simge

SIRALAMA_ROLU = Qt.UserRole
ANAHTAR_ROLU = Qt.UserRole + 1
# Durum kodu ("engelli"/"limitli"/"etkin"): delege rengi buna bakar, cevrilmis
# metne degil -- yoksa dil degisince renkler kaybolurdu
DURUM_ROLU = Qt.UserRole + 2

# Bu kadar saniyedir trafigi olmayan ve kurali bulunmayan uygulama "etkin degil"
ETKIN_SN = 30.0

# Durum sutununda "Etkin" yazmasi icin trafigin bu kadar taze olmasi gerekir
TAZE_SN = 2.0

# (baslik_anahtari, alan, sayisal_mi) -- baslik metni cagri aninda cevrilir
KOLONLAR = [
    ("tablo.uygulama", "ad", False),
    ("tablo.indirme", "indirme_hiz", True),
    ("tablo.yukleme", "yukleme_hiz", True),
    ("tablo.indirme_limiti", "indirme_limiti", True),
    ("tablo.yukleme_limiti", "yukleme_limiti", True),
    # Kota metnini ana pencere dolduruyor (kota sayaci orada); model yalniz gosterir.
    ("tablo.kota", "kota_metin", False),
    ("tablo.durum", "durum", False),
    ("tablo.toplam_indirilen", "toplam_indirme", True),
    ("tablo.toplam_yuklenen", "toplam_yukleme", True),
    ("tablo.konum", "yol", False),
]
(K_AD, K_IND, K_YUK, K_IND_LIM, K_YUK_LIM, K_KOTA, K_DURUM,
 K_T_IND, K_T_YUK, K_YOL) = range(len(KOLONLAR))

# Degeri her saniye degisen kolonlar: dataChanged yalniz bunlar icin
_CANLI_KOLONLAR = (K_IND, K_YUK, K_KOTA, K_T_IND, K_T_YUK)


# Tablonun en ustundeki toplam satiri: bilgisayarin o anki toplam hizi.
# Siralama ne olursa olsun ustte kalir, filtreye takilmaz.
TOPLAM_ANAHTAR = "__toplam__"


def toplam_satiri_mi(satir: dict) -> bool:
    return satir.get("anahtar") == TOPLAM_ANAHTAR


def _durum(satir: dict) -> str:
    """Ic kod dondurur ("engelli"/"limitli"/"etkin"/""), gorunen metni degil.

    Siralama ve renk bu koda bakar; dil degisince davranis degismesin diye
    ceviri yalnizca gosterim aninda yapilir.
    """
    if toplam_satiri_mi(satir):
        return ""
    if satir["engelli"]:
        return "engelli"
    # Kota yuzunden kesilmis/yavaslatilmis olmak kullanicinin KENDI engelinden
    # ayri gosterilir: "ben engellemedim ki" demesin, kotayi hatirlasin.
    # Zamanlama araligi disindaki kural UYGULANMIYOR; kullanici koydugu engelin
    # neden islemedigini gorebilmeli.
    if satir.get("zamanlama_disi"):
        return "zamanlama"
    if satir.get("kota_engelli"):
        return "kota"
    if satir.get("kota_yavas"):
        return "kota"
    if satir["indirme_limiti"] or satir["yukleme_limiti"]:
        return "limitli"
    if satir["sessiz_sn"] <= TAZE_SN:
        return "etkin"
    return ""


def _durum_rengi(durum: str):
    """Durum noktasinin rengi; bos durumda nokta cizilmez."""
    if not durum:
        return None
    return gorsel.durum_renkleri().get(durum)


class DurumDelegesi(QStyledItemDelegate):
    """Durum sutunu: metnin soluna 8px dolu daire.

    Veri 1000 ms'lik tazelemeden geliyor, paket dongusune bagli degil.
    """

    NOKTA = 8
    BOSLUK = 8

    def paint(self, boyaci: QPainter, secenek, indeks):  # noqa: N802
        renk = _durum_rengi(indeks.data(DURUM_ROLU) or "")
        kendi = QStyleOptionViewItem(secenek)
        if renk is not None:
            kendi.rect = secenek.rect.adjusted(self.NOKTA + self.BOSLUK, 0, 0, 0)
        super().paint(boyaci, kendi, indeks)
        if renk is None:
            return
        y = secenek.rect.center().y() - self.NOKTA / 2 + 1
        boyaci.save()
        boyaci.setRenderHint(QPainter.Antialiasing)
        boyaci.setPen(QPen(Qt.NoPen))
        boyaci.setBrush(renk)
        boyaci.drawEllipse(QRectF(secenek.rect.left() + self.BOSLUK, y, self.NOKTA, self.NOKTA))
        boyaci.restore()


class UygulamaModeli(QAbstractTableModel):
    def __init__(self, ikon_saglayici, ebeveyn=None):
        super().__init__(ebeveyn)
        self._ikon = ikon_saglayici
        self._satirlar: list[dict] = []
        self._konum: dict[str, int] = {}  # anahtar -> satir

    # --- veri akisi ---

    def guncelle(self, yeni: list[dict], yapisal: bool = True) -> None:
        """Satirlari tazele.

        yapisal=False iken satir EKLENMEZ ve CIKARILMAZ, yalnizca mevcutlarin
        degerleri guncellenir. Kullanici tabloyla etkilesimdeyken boyle cagrilir:
        yeniden siralamayi durdurmak yetmiyordu, yeni bir uygulamanin eklenmesi
        de imlecin altindaki satirlari kaydiriyordu (olculdu).
        """
        gelen = {s["anahtar"]: s for s in yeni}

        if yapisal:
            # Kaybolanlar: yalnizca kurali silinip trafigi hic olmamis satirlar.
            # Tersten sil ki indeksler kaymasin.
            for satir_no in range(len(self._satirlar) - 1, -1, -1):
                anahtar = self._satirlar[satir_no]["anahtar"]
                if anahtar not in gelen:
                    self.beginRemoveRows(QModelIndex(), satir_no, satir_no)
                    del self._satirlar[satir_no]
                    self.endRemoveRows()
            self._konum = {s["anahtar"]: i for i, s in enumerate(self._satirlar)}

        son_kolon = len(KOLONLAR) - 1
        for anahtar, veri in gelen.items():
            veri["durum"] = _durum(veri)
            satir_no = self._konum.get(anahtar)
            if satir_no is None:
                if not yapisal:
                    continue  # imlec cekilince eklenecek
                satir_no = len(self._satirlar)
                self.beginInsertRows(QModelIndex(), satir_no, satir_no)
                self._satirlar.append(veri)
                self._konum[anahtar] = satir_no
                self.endInsertRows()
                continue

            eski = self._satirlar[satir_no]
            self._satirlar[satir_no] = veri
            # Kural degistiyse tum satir, degilse yalniz canli kolonlar
            if (eski["durum"], eski["indirme_limiti"], eski["yukleme_limiti"], eski["ad"]) != \
               (veri["durum"], veri["indirme_limiti"], veri["yukleme_limiti"], veri["ad"]):
                self.dataChanged.emit(self.index(satir_no, 0), self.index(satir_no, son_kolon))
            else:
                self.dataChanged.emit(self.index(satir_no, K_IND), self.index(satir_no, K_T_YUK))

    def satir(self, anahtar: str) -> dict | None:
        satir_no = self._konum.get(anahtar)
        return self._satirlar[satir_no] if satir_no is not None else None

    def satir_no(self, satir_no: int) -> dict:
        return self._satirlar[satir_no]

    # --- Qt model arayuzu ---

    def rowCount(self, ebeveyn=QModelIndex()):  # noqa: N802
        return 0 if ebeveyn.isValid() else len(self._satirlar)

    def columnCount(self, ebeveyn=QModelIndex()):  # noqa: N802
        return 0 if ebeveyn.isValid() else len(KOLONLAR)

    def headerData(self, bolum, yon, rol=Qt.DisplayRole):  # noqa: N802
        if yon != Qt.Horizontal:
            return None
        # Basliklar sola hizali: saga hizali sayisal basliklarda siralama oku
        # metnin ustune biniyordu ("Indirme▾")
        if rol == Qt.DisplayRole:
            return D(KOLONLAR[bolum][0])
        return None

    def data(self, indeks, rol=Qt.DisplayRole):
        if not indeks.isValid():
            return None
        s = self._satirlar[indeks.row()]
        kolon = indeks.column()
        alan = KOLONLAR[kolon][1]

        if rol == DURUM_ROLU:
            return s["durum"]

        toplam = toplam_satiri_mi(s)

        if rol == Qt.FontRole and toplam:
            yazi = QFont()
            yazi.setBold(True)
            return yazi

        if rol == Qt.DisplayRole:
            if toplam and kolon in (K_IND_LIM, K_YUK_LIM, K_KOTA, K_YOL):
                return ""
            if kolon == K_KOTA:
                # Ilk tazeleme turundan once alan henuz yok
                return s.get("kota_metin", "")
            if kolon == K_DURUM:
                return D("durum." + s["durum"]) if s["durum"] else ""
            if kolon in (K_IND, K_YUK):
                return bicim.hiz(s[alan])
            if kolon in (K_IND_LIM, K_YUK_LIM):
                return bicim.limit(s[alan])
            if kolon in (K_T_IND, K_T_YUK):
                return bicim.toplam(s[alan])
            if kolon == K_YOL:
                return s["yol"] or D("tablo.sistem_sureci")
            return s[alan]

        if rol == SIRALAMA_ROLU:
            if kolon == K_KOTA:
                # Metne gore degil DOLULUK oranina gore siralanir: "900 MB / 1 GB"
                # metin olarak "1,2 GB / 50 GB"den once gelirdi.
                return s.get("kota_yuzde", -1.0)
            deger = s[alan]
            if KOLONLAR[kolon][2]:
                return float(deger or 0)
            return (deger or "").lower()

        if rol == ANAHTAR_ROLU:
            return s["anahtar"]

        if rol == Qt.DecorationRole and kolon == K_AD:
            return simge("arrow_sync", 16) if toplam else self._ikon(s["yol"])

        # "etkin" durumunda metin normal renkte kalir, yalnizca nokta renklidir
        if rol == Qt.ForegroundRole and kolon == K_DURUM and s["durum"] in ("engelli", "limitli"):
            return gorsel.durum_renkleri()[s["durum"]]

        if rol == Qt.TextAlignmentRole and KOLONLAR[kolon][2]:
            return int(Qt.AlignRight | Qt.AlignVCenter)

        if rol == Qt.ToolTipRole:
            if toplam:
                return D("toplam.ipucu")
            if kolon in (K_AD, K_YOL):
                return s["yol"] or D("ipucu.sistem_sureci")
            if kolon == K_DURUM and s["durum"]:
                return D("ipucu." + s["durum"])
        return None


class FiltreModeli(QSortFilterProxyModel):
    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        # Veri her saniye degisiyor; otomatik yeniden siralama satirlari
        # kullanicinin imlecinin altindan kaydiriyordu
        self.setDynamicSortFilter(False)
        self.setSortRole(SIRALAMA_ROLU)
        self.setSortCaseSensitivity(Qt.CaseInsensitive)
        self.yalniz_etkin = True
        self._arama = ""

    def arama_ayarla(self, metin: str) -> None:
        self._arama = metin.strip().lower()
        self.invalidateRowsFilter()

    def yalniz_etkin_ayarla(self, acik: bool) -> None:
        self.yalniz_etkin = acik
        self.invalidateRowsFilter()

    def uygulama_sayisi(self) -> int:
        """Gorunen uygulama satiri sayisi; toplam satiri sayilmaz."""
        kaynak = self.sourceModel()
        sayi = 0
        for satir in range(self.rowCount()):
            kaynak_satir = self.mapToSource(self.index(satir, 0)).row()
            if not toplam_satiri_mi(kaynak.satir_no(kaynak_satir)):
                sayi += 1
        return sayi

    def yeniden_uygula(self) -> None:
        """Filtre ve siralamayi tazele. Arayuz, imlec tablodayken cagirmaz."""
        self.invalidateRowsFilter()
        if self.sortColumn() >= 0:
            self.sort(self.sortColumn(), self.sortOrder())

    def lessThan(self, sol, sag):  # noqa: N802
        """Toplam satiri her zaman en ustte.

        Siralama yonu degisince kiyas da tersine dondugu icin, yon azalan
        oldugunda sonucu ters ceviriyoruz; yoksa toplam satiri en alta duserdi.
        """
        kaynak = self.sourceModel()
        sol_toplam = toplam_satiri_mi(kaynak.satir_no(sol.row()))
        sag_toplam = toplam_satiri_mi(kaynak.satir_no(sag.row()))
        if sol_toplam != sag_toplam:
            return sol_toplam if self.sortOrder() == Qt.AscendingOrder else sag_toplam
        return super().lessThan(sol, sag)

    def filterAcceptsRow(self, kaynak_satir, kaynak_ebeveyn):  # noqa: N802
        s = self.sourceModel().satir_no(kaynak_satir)
        if toplam_satiri_mi(s):
            # Arama yaparken kullanici bir uygulama ariyor; bilgisayar satiri
            # sonuclarin arasinda durmasin ve "eslesme yok" mesajini engellemesin
            return not self._arama
        if self._arama:
            # Arama "yalniz etkin" filtresini asar: bosta duran bir programi
            # bulup engellemek isteyen kullanici onu aramayla bulabilmeli.
            return self._arama in s["ad"].lower() or self._arama in (s["yol"] or "").lower()
        if self.yalniz_etkin and not s["kurali_var"] and s["sessiz_sn"] > ETKIN_SN:
            return False
        return True
