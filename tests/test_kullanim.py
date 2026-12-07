"""Kota cekirdegi: `satis/surumler.md` S6'da yazili uc tuzagin her biri icin bir test.

Tuzaklar gercek olculmus durumlardan geliyor; testler onlarin geri gelmesini engeller.
"""
import time

import pytest

from interlimiter.cekirdek import kullanim

MB = 1024 * 1024
UYG = r"C:\Program Files\Ornek\ornek.exe"


def _an(yil, ay, gun, saat=12):
    """Yerel saatte belirli bir an (donem anahtari yerel saate gore hesaplaniyor)."""
    return time.mktime((yil, ay, gun, saat, 0, 0, 0, 0, -1))


# ---------------------------------------------------------------- temel davranis

def test_ilk_goruste_fark_yazilmaz():
    """Program acilmadan once birikmis trafik doneme eklenmis gibi gorunmemeli."""
    k = kullanim.Kullanim()
    t = _an(2026, 9, 28)
    assert k.guncelle(UYG, 500 * MB, t) == 0
    assert k.toplam(UYG, t) == 0


def test_fark_birikir():
    k = kullanim.Kullanim()
    t = _an(2026, 9, 28)
    k.guncelle(UYG, 0, t)
    assert k.guncelle(UYG, 10 * MB, t + 1) == 10 * MB
    assert k.guncelle(UYG, 25 * MB, t + 2) == 25 * MB
    assert k.toplam(UYG, t + 2) == 25 * MB


def test_uygulamalar_birbirini_etkilemez():
    k = kullanim.Kullanim()
    t = _an(2026, 9, 28)
    digeri = r"C:\Baska\baska.exe"
    k.guncelle(UYG, 0, t)
    k.guncelle(digeri, 0, t)
    k.guncelle(UYG, 7 * MB, t + 1)
    assert k.toplam(UYG, t + 1) == 7 * MB
    assert k.toplam(digeri, t + 1) == 0


# ---------------------------------------------------- TUZAK 1: sayac geri gidebilir

def test_yeni_surecte_negatif_fark_yazilmaz():
    """`sayac._toplam` program kapaninca sifirlaniyor (S6 tuzak 1).

    Kumulatif deger tabandan kucukse yeni surec demektir: fark yazilmaz, taban yenilenir.
    Onceki donem toplami KAYBOLMAZ.
    """
    k = kullanim.Kullanim()
    t = _an(2026, 9, 28)
    k.guncelle(UYG, 0, t)
    k.guncelle(UYG, 40 * MB, t + 1)          # 40 MB birikti
    toplam = k.guncelle(UYG, 3 * MB, t + 2)  # program yeniden basladi, sayac 3 MB
    assert toplam == 40 * MB, "yeni surecte negatif fark yazildi ya da toplam silindi"
    assert k.guncelle(UYG, 5 * MB, t + 3) == 42 * MB  # yeni tabandan devam


# ------------------------------------------------- TUZAK 2: donum duvar saatiyle degil

def test_gun_donunce_toplam_sifirlanir():
    k = kullanim.Kullanim(tip=kullanim.GUNLUK)
    dun, bugun = _an(2026, 9, 27), _an(2026, 9, 28)
    k.guncelle(UYG, 0, dun)
    k.guncelle(UYG, 60 * MB, dun + 1)
    assert k.toplam(UYG, dun + 1) == 60 * MB
    assert k.toplam(UYG, bugun) == 0, "gun dondu, toplam sifirlanmali"


def test_uykuda_kacan_donum_ilk_guncellemede_yakalanir():
    """Makine gece yarisi uykudaysa zamanlayici donumu kacirir (S6 tuzak 2).

    Donem anahtarla temsil edildigi icin uyanista ilk guncelleme dogru donemi bulur.
    """
    k = kullanim.Kullanim(tip=kullanim.GUNLUK)
    dun = _an(2026, 9, 27, saat=23)
    k.guncelle(UYG, 0, dun)
    k.guncelle(UYG, 80 * MB, dun + 60)
    # ... makine uyudu, iki gun sonra uyandi; sayac da artmis
    sonra = _an(2026, 9, 29, saat=9)
    assert k.guncelle(UYG, 90 * MB, sonra) == 10 * MB, "yeni donem eski toplamla basladi"


def test_ay_donumu():
    k = kullanim.Kullanim(tip=kullanim.AYLIK)
    eylul, ekim = _an(2026, 9, 30), _an(2026, 10, 1)
    k.guncelle(UYG, 0, eylul)
    k.guncelle(UYG, 900 * MB, eylul + 1)
    assert k.toplam(UYG, eylul + 1) == 900 * MB
    assert k.toplam(UYG, ekim) == 0


def test_ayni_gunun_farkli_saatleri_ayni_donem():
    k = kullanim.Kullanim(tip=kullanim.GUNLUK)
    sabah, aksam = _an(2026, 9, 28, saat=1), _an(2026, 9, 28, saat=23)
    k.guncelle(UYG, 0, sabah)
    k.guncelle(UYG, 12 * MB, aksam)
    assert k.toplam(UYG, aksam) == 12 * MB


def test_donem_anahtari_bicimi():
    t = _an(2026, 9, 28)
    assert kullanim.donem_anahtari(kullanim.GUNLUK, t) == "2026-09-28"
    assert kullanim.donem_anahtari(kullanim.AYLIK, t) == "2026-09"
    with pytest.raises(ValueError):
        kullanim.donem_anahtari("haftalik", t)


# ---------------------------------------------------------------- kalici saklama

def test_sozluk_gidis_donus():
    k = kullanim.Kullanim(tip=kullanim.AYLIK)
    t = _an(2026, 9, 28)
    k.guncelle(UYG, 0, t)
    k.guncelle(UYG, 33 * MB, t + 1)
    geri = kullanim.Kullanim.sozlukten(k.sozluk())
    assert geri.tip == kullanim.AYLIK
    assert geri.toplam(UYG, t + 1) == 33 * MB


def test_bozuk_kayit_programi_durdurmaz():
    """Bozuk dosya ucretsiz surumu de kilitlememeli: anlasilmayan kayit atlanir."""
    veri = {"tip": "saniyelik", "kayitlar": {
        UYG: {"donem": "2026-09-28", "bayt": 5},
        "kotu1": "duz metin",
        "kotu2": {"donem": 5, "bayt": "cok"},
        "kotu3": {"donem": "2026-09-28", "bayt": -3},
    }}
    k = kullanim.Kullanim.sozlukten(veri)
    assert k.tip == kullanim.GUNLUK          # taninmayan tip guvenli varsayilana duser
    assert k.toplam(UYG, _an(2026, 9, 28)) == 5
    assert k.toplam("kotu1", _an(2026, 9, 28)) == 0


def test_sifirla():
    k = kullanim.Kullanim()
    t = _an(2026, 9, 28)
    k.guncelle(UYG, 0, t)
    k.guncelle(UYG, 9 * MB, t + 1)
    k.sifirla(UYG)
    assert k.toplam(UYG, t + 1) == 0


# ---------------------------------------------------------------- kota karari

def test_kota_yokken_karar_sessiz():
    k = kullanim.kota_karari(0, 80, 999 * MB)
    assert not k.asildi and not k.uyari and k.sinir == 0 and k.kalan == 0


def test_kota_asilinca():
    k = kullanim.kota_karari(100 * MB, 80, 100 * MB)
    assert k.asildi and not k.uyari, "asilmisken ayrica uyari verilmez"
    assert k.kalan == 0 and k.yuzde == 100


def test_kota_esiginde_uyari():
    az = kullanim.kota_karari(100 * MB, 80, 79 * MB)
    tam = kullanim.kota_karari(100 * MB, 80, 80 * MB)
    assert not az.uyari and not az.asildi
    assert tam.uyari and not tam.asildi
    assert tam.kalan == 20 * MB and tam.yuzde == 80


def test_uyari_kapaliyken_uyari_yok():
    k = kullanim.kota_karari(100 * MB, 0, 95 * MB)
    assert not k.uyari and not k.asildi


def test_yuzde_tasmaz():
    k = kullanim.kota_karari(10 * MB, 80, 50 * MB)
    assert k.yuzde == 100 and k.kalan == 0 and k.asildi


# ------------------------------------------------- TUZAK 3: sicak yola dokunulmadi

def test_cekirdek_saf_kalmis():
    """Kota modulu saf Python: Qt/ag/kayit defteri yok (S3.1 katman kurali)."""
    import pathlib

    metin = (pathlib.Path(kullanim.__file__)).read_text(encoding="utf-8")
    for yasak in ("PySide6", "pydivert", "psutil", "subprocess", "winreg", "ctypes"):
        assert yasak not in metin, yasak
