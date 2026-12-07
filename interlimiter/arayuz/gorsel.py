"""Urune ozgu gorsel is: ortak temanin kapsamadigi iki sey.

Gorsel dilin tamami ortak `gelkansoft_tema` paketinden gelir (talimat S5.15.5:
"Urun kendi tema.py'sini yazmaz"). Burada yalnizca ortak modulde karsiligi
OLMAYAN, urune ozgu iki is var:

1. Uygulama/tepsi simgesi -- urunun kendi logosu. Fluent arayuz simgelerinden
   farkli bir sey: S5.15.4 uygulama simgesini ayri ele alir (urun ailesi uslubu,
   .ico 16/20/24/32/48/256).
2. Alan durumu -> belirtec eslemesi. "engelli / limitli / etkin" bu urunun
   kavramlari; renkleri ortak olumsuz/uyari/olumlu belirteclerinden gelir.

Arayuz simgeleri icin BURAYA bir sey eklenmez: `gelkansoft_tema.simge(ad)`
kullanilir. Eksik simge yerel cizilmez, gelkansoft.com'dan istenir.
"""
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer

from .gelkansoft_tema import ACIK, etkin_belirtecler, tema_degisti_sinyali

# S5.14.3 / S5.15.4: uygulama simgesi bu boyutlarda uretilir.
IKON_BOYUTLARI = (16, 20, 24, 32, 48, 64, 128, 256)

# Gelkansoft urun ailesi uslubu (site/gorsel_uret.py SIMGE_SVG ile ayni dil):
# yuvarlak kare (yaricap 14/64), kosegen mavi gradyan, beyaz yuvarlak uclu cizgi.
# Simge temayla DEGISMEZ -- gorev cubugunda sabit marka; acik tema belirtecleri
# marka degerleridir, o yuzden renkler ACIK'tan okunur, elle yazilmaz (S5.15.6).
# Cizim: solda asagi ok (indirme), sagda yukari ok (yukleme) -- programin isi.
# Not: sitedeki logonun gradyan ustu #4a88ff, belirtec tablosunda olmayan bir ton;
# burada tablodaki `vurgu` kullanildi (gozle ayirt edilmiyor, standarda uyuyor).
_SIMGE_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <defs>
    <linearGradient id="z" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{ACIK.vurgu}"/>
      <stop offset="1" stop-color="{ACIK.vurgu_dolgu}"/>
    </linearGradient>
  </defs>
  <rect width="64" height="64" rx="14" fill="url(#z)"/>
  <g fill="none" stroke="{ACIK.vurgu_dolgu_metin}" stroke-width="6"
     stroke-linecap="round" stroke-linejoin="round">
    <path d="M22 18 V46 M16 40 L22 46 L28 40"/>
    <path d="M42 46 V18 M36 24 L42 18 L48 24"/>
  </g>
</svg>
"""

_durum_onbellek: dict[str, dict[str, QColor]] = {}


def durum_renkleri() -> dict[str, QColor]:
    """Tablodaki durum renkleri, ortak belirteclerden.

    Onbellekli: tablo modeli bunu HUCRE BASINA cagiriyor, her cagride sozluk ve
    uc QColor kurmak bosa is. Tema degisince onbellek temizlenir (asagida).
    """
    b = etkin_belirtecler()
    renkler = _durum_onbellek.get(b.zemin)
    if renkler is None:
        renkler = {
            "engelli": QColor(b.olumsuz),
            "limitli": QColor(b.uyari),
            # Kota doldugunda: kullanicinin kendi engeli degil, kendi kurdugu
            # sinirin devreye girmesi -- uyari tonu, olumsuz degil.
            "kota": QColor(b.uyari),
            # Zaman disi: kisitlayici bir durum degil, "su an pasif" demek
            "zamanlama": QColor(b.metin_soluk),
            "etkin": QColor(b.olumlu),
        }
        _durum_onbellek[b.zemin] = renkler
    return renkler


def logo_pixmap(u: int) -> QPixmap:
    """Logoyu u x u piksele cizer. SVG vektor oldugu icin her boyutta net.

    Disaridan da cagriliyor (magaza simgesi 512 px): `QIcon.pixmap(512)` en buyuk
    MEVCUT boyutu dondurup buyutmedigi icin simge 256 px kaliyordu.
    """
    olusturucu = QSvgRenderer(QByteArray(_SIMGE_SVG.encode("utf-8")))
    if not olusturucu.isValid():
        raise ValueError("uygulama simgesi SVG'si Qt tarafindan gecersiz sayildi")
    pixmap = QPixmap(u, u)
    pixmap.fill(Qt.transparent)
    ressam = QPainter(pixmap)
    try:
        ressam.setRenderHint(QPainter.Antialiasing)
        olusturucu.render(ressam, QRectF(0, 0, u, u))
    finally:
        ressam.end()
    return pixmap


def uygulama_ikonu(rozet: QColor | None = None) -> QIcon:
    """Uygulama/tepsi simgesi.

    rozet verilirse sag alt koseye durum noktasi cizilir (S5.14.2 "durum icin tek
    kucuk bindirme, sag alt") -- kullanici tepsiden durumu gorebilsin diye.
    """
    simge = QIcon()
    for u in IKON_BOYUTLARI:
        pixmap = logo_pixmap(u)
        if rozet is not None:
            ressam = QPainter(pixmap)
            try:
                ressam.setRenderHint(QPainter.Antialiasing)
                pay = u * 0.06
                cap = u * 0.42
                ressam.setPen(QPen(QColor(ACIK.vurgu_dolgu_metin), max(u * 0.05, 1.0)))
                ressam.setBrush(rozet)
                ressam.drawEllipse(QRectF(u - cap - pay, u - cap - pay, cap, cap))
            finally:
                ressam.end()
        simge.addPixmap(pixmap)
    return simge


tema_degisti_sinyali().connect(_durum_onbellek.clear)
