"""Sayi bicimleme. Tek yerde dursun ki tabloda, grafikte ve durum cubugunda ayni gorunsun.

Ondalik ayraci dile gore degisir (Turkce "1,5", Ingilizce "1.5"): ayraci elle
degil QLocale'den aliyoruz, QLocale.setDefault main.py'de secilen dile gore
kuruluyor. Birim adlari ve "/sn" soneki de ceviriden gelir.

Birim ya otomatik secilir (deger buyudukce B -> KB -> MB) ya da kullanici tek
birime sabitler (NetLimiter'daki "Units" secimi). Sabit birimde kiyaslama
kolaylasir: butun satirlar ayni olcekte okunur.

Sifir degerler bos doner -- her hucrede "-" gurultusu tabloyu okunmaz yapiyordu.
"""
from PySide6.QtCore import QLocale

from ..ceviri import D

# Kucukten buyuge: dongu 1024'e bolerek ilerliyor
BIRIM_ANAHTARLARI = ("birim.b", "birim.kb", "birim.mb", "birim.gb", "birim.tb")

OTOMATIK = "oto"
# Sabit birim secenekleri: kod -> (ceviri anahtari, bayt bolen)
SABIT_BIRIMLER = {
    "kb": ("birim.kb", 1024),
    "mb": ("birim.mb", 1024 * 1024),
    "mbit": ("birim.mbit", 1_000_000 / 8),  # hat hizi Mbit/sn ile bilinir
}

_secili = OTOMATIK


def birim_ayarla(kod: str) -> str:
    """Gosterim birimini sabitle ya da otomatige al. Gecerli kodu dondurur."""
    global _secili
    _secili = kod if kod in SABIT_BIRIMLER else OTOMATIK
    return _secili


def secili_birim() -> str:
    return _secili


def _sayi(deger: float, basamak: int) -> str:
    return QLocale().toString(float(deger), "f", basamak)


def boyut(bayt: float) -> str:
    deger = float(bayt)
    if _secili in SABIT_BIRIMLER:
        anahtar, bolen = SABIT_BIRIMLER[_secili]
        olcek = deger / bolen
        # Sabit birimde kucuk degerler 0 gorunmesin diye bir basamak daha
        basamak = 0 if olcek >= 100 else (1 if olcek >= 1 else 2)
        return f"{_sayi(olcek, basamak)} {D(anahtar)}"
    for anahtar in BIRIM_ANAHTARLARI:
        if deger < 1024 or anahtar == BIRIM_ANAHTARLARI[-1]:
            basamak = 0 if anahtar == "birim.b" or deger >= 100 else 1
            return f"{_sayi(deger, basamak)} {D(anahtar)}"
        deger /= 1024
    return f"{_sayi(deger, 1)} {D('birim.tb')}"


def hiz(bayt_sn: float) -> str:
    """Anlik hiz. 1 B/sn altindakiler gurultu, bos gosterilir."""
    if bayt_sn < 1:
        return ""
    return f"{boyut(bayt_sn)}{D('birim.sn')}"


def hiz_sifirli(bayt_sn: float) -> str:
    """Durum cubugu gibi bos kalmamasi gereken yerler icin."""
    return f"{boyut(max(bayt_sn, 0))}{D('birim.sn')}"


def limit(bayt_sn: int) -> str:
    return f"{boyut(bayt_sn)}{D('birim.sn')}" if bayt_sn else ""


def toplam(bayt: int) -> str:
    """Toplam indirilen/yuklenen: her zaman otomatik olcek, sabit birim
    secimi hizlar icindir (5 GB'lik toplami 5.242.880 KB diye gostermek
    okunmaz)."""
    global _secili
    onceki, _secili = _secili, OTOMATIK
    try:
        return boyut(bayt) if bayt else ""
    finally:
        _secili = onceki
