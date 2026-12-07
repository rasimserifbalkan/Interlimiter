"""Coklu dil destegi: anahtar -> metin sozlugu.

Kullanici arayuzune giden HICBIR metin koda gomulmez; `D("anahtar")` ile
alinir. Metinler `diller/<kod>.json` dosyalarindadir.

Neden Qt'nin .ts/.qm sistemi degil: .qm her surumde lupdate/lrelease ile
derlenmeli ve pakete eklenmeli. JSON'da derleme adimi yok, cevirmen dosyayi
dogrudan duzenler, eksik anahtar kirilmaya degil Ingilizceye duser.

Yer tutucular isimlidir ("{ad}"): dillerde kelime sirasi degisir, sirali
yer tutucu ({}) cevirmeni baglar.
"""
import json
import os
import sys

# (kod, dosyadaki dilde kendi adi, Qt yerel ayari)
DILLER = [
    ("tr", "Türkçe", "tr_TR"),
    ("en", "English", "en_US"),
    ("zh", "中文（简体）", "zh_CN"),
    ("es", "Español", "es_ES"),
    ("ar", "العربية", "ar_SA"),
    ("pt", "Português (Brasil)", "pt_BR"),
    ("fr", "Français", "fr_FR"),
    ("ru", "Русский", "ru_RU"),
    ("de", "Deutsch", "de_DE"),
    ("hi", "हिन्दी", "hi_IN"),
]

KODLAR = [kod for kod, _, _ in DILLER]

# Sagdan sola yazilan diller: yerlesim aynalanir
SAGDAN_SOLA = {"ar"}

# Eksik anahtarlarda buraya dusulur
YEDEK = "en"

_DIZIN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "diller")

_onbellek: dict[str, dict] = {}
_aktif = YEDEK
_sozluk: dict[str, str] = {}
_yedek_sozluk: dict[str, str] = {}


def _oku(kod: str) -> dict:
    hazir = _onbellek.get(kod)
    if hazir is not None:
        return hazir
    yol = os.path.join(_DIZIN, f"{kod}.json")
    try:
        with open(yol, encoding="utf-8") as f:
            sozluk = json.load(f)
    except (OSError, ValueError) as e:
        # Dil dosyasi okunamazsa uygulama calismaya devam etmeli; metinler
        # Ingilizce gorunur. Sessizce yutmuyoruz, stderr'e yaziyoruz.
        print(f"Dil dosyasi okunamadi ({kod}): {e}", file=sys.stderr)
        sozluk = {}
    _onbellek[kod] = sozluk
    return sozluk


def dili_ayarla(kod: str) -> str:
    """Aktif dili degistirir, gecerli kodu dondurur."""
    global _aktif, _sozluk, _yedek_sozluk
    if kod not in KODLAR:
        kod = YEDEK
    _aktif = kod
    _sozluk = _oku(kod)
    _yedek_sozluk = _oku(YEDEK)
    return kod


def aktif_dil() -> str:
    return _aktif


def yerel_ayar(kod: str | None = None) -> str:
    """Qt yerel ayar adi ('tr_TR'): sayi bicimi ve Qt'nin kendi metinleri icin."""
    aranan = kod or _aktif
    for k, _, yerel in DILLER:
        if k == aranan:
            return yerel
    return "en_US"


def sagdan_sola(kod: str | None = None) -> bool:
    return (kod or _aktif) in SAGDAN_SOLA


def sistem_dili() -> str:
    """Windows'un dili desteklediklerimizden biriyse onu, degilse Ingilizce."""
    try:
        from PySide6.QtCore import QLocale

        ad = QLocale.system().name()  # "tr_TR", "zh_CN", "pt_BR" ...
    except Exception:
        return YEDEK
    on_ek = ad.split("_")[0]
    if on_ek in KODLAR:
        return on_ek
    return YEDEK


def D(anahtar: str, **degerler) -> str:  # noqa: N802 (kisa olmasi bilincli)
    """Anahtarin aktif dildeki karsiligi. Yoksa Ingilizce, o da yoksa anahtar."""
    metin = _sozluk.get(anahtar)
    if metin is None:
        metin = _yedek_sozluk.get(anahtar, anahtar)
    if not degerler:
        return metin
    try:
        return metin.format(**degerler)
    except (KeyError, IndexError, ValueError):
        # Cevirmen yer tutucuyu bozmus olabilir: metni ham gosterip devam et
        return metin


def dil_adi(kod: str) -> str:
    for k, ad, _ in DILLER:
        if k == kod:
            return ad
    return kod


dili_ayarla(YEDEK)
