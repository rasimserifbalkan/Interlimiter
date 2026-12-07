"""Yerel gunluk: destek icin durum, kullanici icerigi ICIN DEGIL.

Kural (urun-standardi.md A.1): gunluk yerelde kalir, doner, ve kullanicinin
icerigini tasimaz. Cokme raporu ve kullanim takibi DISARI GONDERILMEZ.

YAZILMAYACAKLAR -- bu liste kuraldir, yorum degil:
    program yollari, exe adlari, kural listesi, IP, port, alan adi,
    kullanici adi, pencere basliklari.
Bunlar yerine sayi ve durum kodu yazilir. Ornek:
    dogru : fw.engelle kod=1 kural=3
    yanlis: fw.engelle basarisiz C:\\Program Files\\Oyun\\oyun.exe

SICAK YOL: motor._paketleri_isle ve sayac.ekle icine log satiri GIRMEZ
(paket basina ~99 us butce). Bu modulun cagrildigi yerler saniyede birden
sik calismaz.
"""
import logging
import logging.handlers
import os
import subprocess

from . import ayarlar, yollar

# 1 MB x 3 dosya: destek icin son birkac acilisi gormek yeterli, disk dolmaz
DOSYA_BOYUTU = 1024 * 1024
DOSYA_SAYISI = 3

_kuruldu = False


def kur() -> logging.Logger:
    """Gunlugu bir kez kurar; ikinci cagri ayni kaydediciyi dondurur."""
    global _kuruldu
    kaydedici = logging.getLogger(ayarlar.UYGULAMA_ADI)
    if _kuruldu:
        return kaydedici

    kaydedici.setLevel(logging.INFO)
    kaydedici.propagate = False  # kok kaydediciye sizip konsola dusmesin
    try:
        yollar.veri_dizinini_hazirla()
        tutucu = logging.handlers.RotatingFileHandler(
            yollar.GUNLUK_DOSYASI, maxBytes=DOSYA_BOYUTU,
            backupCount=DOSYA_SAYISI - 1, encoding="utf-8")
        tutucu.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname).1s %(message)s", datefmt="%Y-%m-%d %H:%M:%S"))
        kaydedici.addHandler(tutucu)
    except OSError:
        # Gunluk yazilamiyorsa program calismaya devam eder: gunluk destek
        # kolayligi, islevsel bir gereklilik degil. Sessiz yutma degil --
        # NullHandler ile kaydedici calisir durumda kalir ve cagiranlar patlamaz.
        kaydedici.addHandler(logging.NullHandler())

    _kuruldu = True
    return kaydedici


def g() -> logging.Logger:
    """Kisa yol: kurulmadiysa kurar."""
    return kur()


def klasoru_ac() -> bool:
    """Gunluk klasorunu dosya yoneticisinde acar (Hakkinda penceresi kullanir)."""
    try:
        os.makedirs(yollar.VERI_DIZINI, exist_ok=True)
        # explorer basarili durumda da 1 donebiliyor; cikis kodu guvenilir degil,
        # bu yuzden yalnizca cagrinin yapilabildigini bildiriyoruz
        subprocess.Popen(["explorer", yollar.VERI_DIZINI])
        return True
    except OSError:
        return False
