"""Gunluk sizinti testi (S5.6, S11.1) ve bozuk dosya dayanikliligi (S5.7).

Bunlar daha once tek seferlik betiklerle dogrulanmisti; kalici teste cevrildi ki
duzeltme geri alinirsa test kalsin (S13.7).
"""
import importlib
import json
import logging

import pytest


@pytest.fixture
def gecici_veri(tmp_path, monkeypatch):
    """Veri klasorunu gecici dizine al: gercek %ProgramData% kirletilmesin."""
    from interlimiter import yollar

    monkeypatch.setattr(yollar, "VERI_DIZINI", str(tmp_path))
    monkeypatch.setattr(yollar, "GUNLUK_DOSYASI", str(tmp_path / "test.log"))
    monkeypatch.setattr(yollar, "KURALLAR_DOSYASI", str(tmp_path / "kurallar.json"))
    return tmp_path


# ------------------------------------------------------------ gunluk sizintisi

GIZLI_YOL = r"C:\Program Files\GizliOyun\cok-gizli-oyun.exe"


def _kaydediciyi_kur(gecici_veri):
    from interlimiter import gunluk

    kaydedici = logging.getLogger("test-interlimiter")
    for t in list(kaydedici.handlers):
        t.close()
        kaydedici.removeHandler(t)
    tutucu = logging.handlers.RotatingFileHandler(
        gunluk.yollar.GUNLUK_DOSYASI, maxBytes=gunluk.DOSYA_BOYUTU,
        backupCount=gunluk.DOSYA_SAYISI - 1, encoding="utf-8")
    tutucu.setFormatter(logging.Formatter("%(message)s"))
    kaydedici.addHandler(tutucu)
    kaydedici.setLevel(logging.INFO)
    return kaydedici, tutucu


def test_guvenlik_duvari_gunluge_yol_yazmiyor(gecici_veri, monkeypatch):
    """S5.6: gunluge program yolu/adi yazilmaz, yalniz durum kodu."""
    import logging.handlers  # noqa: F401  RotatingFileHandler icin

    from interlimiter import gunluk
    from interlimiter.sistem import guvenlik_duvari

    kaydedici, tutucu = _kaydediciyi_kur(gecici_veri)
    monkeypatch.setattr(gunluk, "g", lambda: kaydedici)

    # Var olmayan kurali silmek: netsh sifirdan farkli kod doner -> log yazar
    guvenlik_duvari._netsh("delete", "rule", f"name=Interlimiter - {GIZLI_YOL}")
    tutucu.flush()

    icerik = open(gunluk.yollar.GUNLUK_DOSYASI, encoding="utf-8").read()
    assert icerik.strip(), "hic log yazilmadi, test anlamsiz"
    for gizli in (GIZLI_YOL, "cok-gizli-oyun.exe", "GizliOyun"):
        assert gizli.lower() not in icerik.lower(), f"gunluge sizdi: {gizli}"
    assert "kod=" in icerik, "durum kodu yazilmali"


def test_gunluk_doner(gecici_veri):
    """S5.6: dosya sinira ulasinca doner, disk dolmaz."""
    import logging.handlers  # noqa: F401

    from interlimiter import gunluk

    kaydedici, tutucu = _kaydediciyi_kur(gecici_veri)
    for i in range(20000):
        kaydedici.info("dolgu %s %s", i, "x" * 60)
    tutucu.flush()

    dosyalar = sorted(gecici_veri.glob("test.log*"))
    assert len(dosyalar) > 1, "donme olmadi"
    assert len(dosyalar) <= gunluk.DOSYA_SAYISI
    for d in dosyalar:
        assert d.stat().st_size <= gunluk.DOSYA_BOYUTU * 1.05, d.name
    tutucu.close()


# ------------------------------------------------------ bozuk dosya dayanikligi

def test_bozuk_kurallar_dosyasi_cokertmiyor(gecici_veri):
    """S5.7: bozuk dosya programi cokertmez; guvenli varsayilana doner."""
    from interlimiter import kurallar, yollar

    with open(yollar.KURALLAR_DOSYASI, "w", encoding="utf-8") as d:
        d.write("{ bu gecerli json degil ]]")

    importlib.reload(kurallar)
    try:
        depo = kurallar.KuralDeposu()
    except RuntimeError:
        # Bozuk dosya yedeklenip RuntimeError ile bildiriliyor; ikinci deneme
        # bos depoyla acilmali (main.py bu akisi uyguluyor)
        depo = kurallar.KuralDeposu()
    assert depo.hepsi() == {}


def test_kurallar_atomik_yaziliyor(gecici_veri):
    """Yarim yazilmis kural dosyasi acilista kilitler; yazma atomik olmali."""
    from interlimiter import kurallar, yollar

    depo = kurallar.KuralDeposu()
    depo.yaz(kurallar.Kural(r"c:\a\b.exe", yol=r"C:\A\b.exe", engelli=True))
    depo.kaydet()

    with open(yollar.KURALLAR_DOSYASI, encoding="utf-8") as d:
        veri = json.load(d)  # gecerli JSON olmali
    assert veri


def test_ayar_yazilip_geri_okunabiliyor(tmp_path, monkeypatch):
    """Olculdu (28 Eylul 2026): `ayar_yaz` her cagrida NameError firlatiyordu.

    `yollar.py` ayrilirken `veri_dizinini_hazirla` oraya tasindi ama `ayarlar.py`
    icindeki cagri guncellenmedi. Sonuc: dil, birim, panel ve iki salter -- BES
    kullanici tercihinin hicbiri kaydedilemiyordu. Arayuzde gorunur bir hata
    vermedigi (Qt yuvasi icinde patladigi) icin fark edilmemisti.
    """
    from interlimiter import ayarlar, yollar

    hedef = tmp_path / "veri" / "ayarlar.json"
    monkeypatch.setattr(yollar, "VERI_DIZINI", str(hedef.parent))
    monkeypatch.setattr(yollar, "AYARLAR_DOSYASI", str(hedef))
    monkeypatch.setattr(ayarlar, "AYARLAR_DOSYASI", str(hedef))

    ayarlar.ayar_yaz("panel_acik", False)          # klasor HENUZ YOK: yaratilmali
    assert hedef.is_file(), "ayar dosyasi yazilmadi"
    assert ayarlar.ayarlari_oku()["panel_acik"] is False

    ayarlar.ayar_yaz("dil", "tr")
    veri = ayarlar.ayarlari_oku()
    assert veri["dil"] == "tr"
    assert veri["panel_acik"] is False, "ikinci yazim oncekini sildi"
    assert not (hedef.parent / "ayarlar.json.yeni").exists(), "gecici dosya kaldi"
