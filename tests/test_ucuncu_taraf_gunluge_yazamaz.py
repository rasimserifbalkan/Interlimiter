"""Ucuncu taraf kutuphaneler BIZIM gunluk dosyamiza yazamaz (S5.6).

Neden bu test var: CloakPaste'te `comtypes` kendi INFO satirlariyla gunluge
"C:\\Users\\<ad>\\..." yollari yazmis. Oradaki testler yalniz URUNUN kendi
satirlarini siniyordu, yabanci bir kaydedicinin ayni dosyaya dusebilecegini
kimse sinamamisti (30 Eylul 2026, mudur bildirdi).

Interlimiter'da tutucu KOK kaydediciye degil, adli kaydeciye bagli ve
`propagate = False`. Yani pydivert / psutil / PySide6 / urllib kendi
kaydedicilerine yazdiginda bizim dosyamiza ULASAMAZ. Test bu OZELLIGI
davranisla siniyor -- kurulumu degil, sonucu.

Kurulu 1.0.4'un gercek gunlugu de tarandi (732 satir): kullanici yolu, kullanici
adi, e-posta, surucu harfi, exe adi ve ucuncu taraf modul adi -- hepsi 0, ve
BUTUN satirlar bizim bicimimizde.
"""
import logging
import os
import pathlib

import pytest

from interlimiter import gunluk, yollar

YABANCI = ("pydivert", "psutil", "PySide6", "urllib3", "comtypes", "asyncio")
KULLANICI_YOLU = "C:" + chr(92) + "Users" + chr(92) + "Rasim" + chr(92) + "gizli.txt"


@pytest.fixture
def gunluk_dosyasi(tmp_path, monkeypatch):
    """Gunlugu gecici bir dosyaya kur; kullanicinin gercek gunlugune dokunma."""
    hedef = tmp_path / "interlimiter.log"
    monkeypatch.setattr(yollar, "GUNLUK_DOSYASI", str(hedef))
    monkeypatch.setattr(yollar, "veri_dizinini_hazirla", lambda: None)
    kaydedici = logging.getLogger("interlimiter-test-yabanci")
    kaydedici.handlers = []
    kaydedici.propagate = False
    monkeypatch.setattr(gunluk, "_kuruldu", False)

    gercek_kur = gunluk.kur
    monkeypatch.setattr(gunluk, "_kuruldu", False)
    kaydedici = gercek_kur()
    yield hedef, kaydedici
    for t in list(kaydedici.handlers):
        t.close()
        kaydedici.removeHandler(t)


def test_yabanci_kaydedici_dosyamiza_yazamiyor(gunluk_dosyasi):
    """ASIL KURAL: baska bir kutuphanenin satiri bizim dosyamizda GORUNMEZ."""
    hedef, _ = gunluk_dosyasi
    for ad in YABANCI:
        y = logging.getLogger(ad)
        y.setLevel(logging.DEBUG)
        y.info("baglanti acildi dosya=%s", KULLANICI_YOLU)
        y.warning("uyari %s", KULLANICI_YOLU)
    logging.getLogger().info("kok kaydediciden %s", KULLANICI_YOLU)

    icerik = pathlib.Path(hedef).read_text(encoding="utf-8") if hedef.exists() else ""
    assert KULLANICI_YOLU not in icerik, "ucuncu taraf satiri gunlugumuze dustu"
    for ad in YABANCI:
        assert ad not in icerik


def test_kendi_satirimiz_yaziliyor(gunluk_dosyasi):
    """Karsi kontrol: dosya gercekten calisiyor (bos oldugu icin gecmesin)."""
    hedef, kaydedici = gunluk_dosyasi
    kaydedici.info("acilis surum=test")
    for t in kaydedici.handlers:
        t.flush()
    assert "acilis surum=test" in pathlib.Path(hedef).read_text(encoding="utf-8")


def test_kaydedici_koke_sizmiyor():
    """`propagate` acilirsa yabanci tutucularla karsilikli sizinti baslar."""
    kaydedici = gunluk.kur()
    assert kaydedici.propagate is False
    assert kaydedici is not logging.getLogger(), "kok kaydedici kullanilmis"
    assert kaydedici.name, "kaydedicinin adi yok -- kok kaydedici demektir"


def test_kok_kaydedici_bizim_dosyamiza_yazmiyor():
    """basicConfig ya da root.addHandler BIZIM dosyamizi hedeflerse sizinti baslar.

    Kok kaydedicide baska tutucular olabilir (pytest kendi `nul` tutucusunu
    bagliyor) -- sorun tutucunun varligi degil, HEDEFI.
    """
    gunluk.kur()
    bizim = os.path.normcase(os.path.abspath(yollar.GUNLUK_DOSYASI))
    for t in logging.getLogger().handlers:
        hedef = getattr(t, "baseFilename", None)
        if hedef and os.path.normcase(os.path.abspath(hedef)) == bizim:
            pytest.fail("kok kaydedici bizim gunluk dosyamiza yaziyor: "
                        "her kutuphanenin satiri dosyaya duser")
