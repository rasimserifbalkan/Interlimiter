import pathlib
import sys

# Depo koku import yoluna: testler paketi kaynaktan calistirir
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))


import pytest


@pytest.fixture
def pro_acik(monkeypatch):
    """Katman 3 kapilarini acar: Pro ozelliklerinin MANTIGINI sinayan testler icin.

    1.0.6'dan beri `kota`, `zamanlama` ve `profiller` arayuz kapisina guvenmiyor;
    her biri eylem aninda IKI bagimsiz kanit ariyor (tasks/katman3-tasarim.md):
      1) `ozellikler.kullanilabilir(kod)`
      2) lisans belgesinin imzasi ortak istemciyle YENIDEN dogrulaniyor ve
         belgenin BU makineye yazildigi kontrol ediliyor
    Kota/zamanlama/profil mantigini sinayan testler gercek bir lisans belgesi
    tasiyamaz; bu fixture ikisini de taklit eder.

    DIKKAT: bu fixture'i Pro KAPALIYKEN ne oldugunu sinayan testlerde KULLANMAYIN
    -- orada kapilarin kapanmasi test edilen seyin kendisi.
    """
    from interlimiter import ozellikler
    from interlimiter.lisans_istemcisi import lisans

    MAKINE = "test-makine-ozeti"

    class _Dosya:
        belge = "GA-1-TESTBELGESI"

    monkeypatch.setattr(ozellikler, "kullanilabilir", lambda kod: True)
    monkeypatch.setattr(ozellikler, "lisans_dosyasi", lambda: _Dosya())
    monkeypatch.setattr(ozellikler, "makine_ozeti", lambda: MAKINE)
    monkeypatch.setattr(lisans, "belge_coz",
                        lambda belge, acik: {"m": MAKINE, "u": "interlimiter"})
    return MAKINE
