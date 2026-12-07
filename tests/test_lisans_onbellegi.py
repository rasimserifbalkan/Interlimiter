"""Lisans durumu onbellegi: hizlandirdi mi, ve DEGISINCE gercekten tazeleniyor mu?

Olculmus hata (29 Eylul 2026): `lisans_sonucu()` her arayuz turunda cagriliyordu
-- olculen **2,0 cagri/sn**. Her cagri kayit defterini aciyor, `lisans.json`'u
okuyor ve lisansli kullanicida iki Ed25519 dogrulamasi kosuyor (bu makinede
5,0 ms/dogrulama), yani arayuz thread'inde saniyede ~20 ms. Fonksiyonun kendi
docstring'i "saniyede bir cagrilmaz" diyordu; yanlisti.

Bu dosyadaki ASIL test gecersizlestirme: onbellek sessizce eskirse kullanici
anahtarini girer ve "Pro acilmadi" gorur. Hiz kazanci ikinci planda.
"""
import pytest

from interlimiter import ozellikler
from interlimiter.lisans_istemcisi import lisans


@pytest.fixture(autouse=True)
def temiz_onbellek():
    ozellikler.lisans_onbellegini_bosalt()
    yield
    ozellikler.lisans_onbellegini_bosalt()


def _sayacli_hesap(monkeypatch):
    sayac = {"n": 0}
    asil = ozellikler._lisans_sonucunu_hesapla

    def sayan():
        sayac["n"] += 1
        return asil()

    monkeypatch.setattr(ozellikler, "_lisans_sonucunu_hesapla", sayan)
    return sayac


def test_ardisik_cagrilar_bir_kez_hesaplaniyor(monkeypatch):
    sayac = _sayacli_hesap(monkeypatch)
    for _ in range(40):
        ozellikler.lisans_sonucu()
    assert sayac["n"] == 1, f"{sayac['n']} kez hesaplandi, 1 olmaliydi"


def test_taze_istenirse_yeniden_hesaplaniyor(monkeypatch):
    sayac = _sayacli_hesap(monkeypatch)
    ozellikler.lisans_sonucu()
    ozellikler.lisans_sonucu(taze=True)
    assert sayac["n"] == 2


def test_lisans_kaydedilince_onbellek_bosaliyor(monkeypatch, tmp_path):
    """ASIL TEST: anahtar girildiginde arayuz yeni durumu gormeli.

    Bu kacarsa kullanici odeme yapar, anahtari girer ve Pro acilmaz gorunur.
    """
    sayac = _sayacli_hesap(monkeypatch)
    monkeypatch.setattr(ozellikler.yollar, "LISANS_DOSYASI",
                        str(tmp_path / "lisans.json"))
    monkeypatch.setattr(ozellikler.yollar, "veri_dizinini_hazirla", lambda: None)

    ozellikler.lisans_sonucu()
    assert sayac["n"] == 1
    ozellikler.lisans_sonucu()
    assert sayac["n"] == 1, "onbellek calismiyor"

    assert ozellikler.lisans_kaydet(lisans.LisansDosyasi()) is True
    ozellikler.lisans_sonucu()
    assert sayac["n"] == 2, "lisans yazildi ama onbellek bosalmadi"


def test_bosaltma_dogrudan_calisiyor(monkeypatch):
    sayac = _sayacli_hesap(monkeypatch)
    ozellikler.lisans_sonucu()
    ozellikler.lisans_onbellegini_bosalt()
    ozellikler.lisans_sonucu()
    assert sayac["n"] == 2


def test_onbellek_suresi_dolunca_tazeleniyor(monkeypatch):
    """Belge suresi dolunca ya da koltuk uzaktan birakilinca arayuz bunu
    en gec `LISANS_TAZELEME_SN` icinde gormeli; onbellek kalici degildir."""
    sayac = _sayacli_hesap(monkeypatch)
    monkeypatch.setattr(ozellikler, "LISANS_TAZELEME_SN", 0.0)
    ozellikler.lisans_sonucu()
    ozellikler.lisans_sonucu()
    assert sayac["n"] == 2


def test_makine_uyarisi_bir_kez_yaziliyor(monkeypatch):
    """Kayit defteri kilitliyse gunluk dolmasin (1 MB x 3 ile donuyor)."""
    uyarilar = []

    class SahteGunluk:
        def warning(self, *a, **k):
            uyarilar.append(a)

    monkeypatch.setattr(ozellikler.gunluk, "g", lambda: SahteGunluk())
    monkeypatch.setattr(ozellikler, "_makine_uyarisi_verildi", False)

    import builtins
    asil_import = builtins.__import__

    def patlayan(ad, *a, **k):
        modul = asil_import(ad, *a, **k)
        if ad == "winreg":
            class Kirik:
                @staticmethod
                def OpenKey(*_a, **_k):
                    raise OSError(5, "erisim yok")
                HKEY_LOCAL_MACHINE = 0
                KEY_READ = 0
                KEY_WOW64_64KEY = 0
            return Kirik
        return modul

    monkeypatch.setattr(builtins, "__import__", patlayan)
    for _ in range(30):
        assert ozellikler._makine_ozeti() == ""
    assert len(uyarilar) == 1, f"{len(uyarilar)} uyari yazildi, 1 olmaliydi"
