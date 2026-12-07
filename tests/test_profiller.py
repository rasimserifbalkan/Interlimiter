"""Profil deposu (Pro). Bozuk dosya programi durdurmamali."""
import json

from interlimiter import profiller
from interlimiter.kurallar import Kural

A = r"C:\Bir\a.exe"
B = r"C:\Iki\b.exe"


def _kurallar():
    return {
        A: Kural(A, yol=A, ad="a.exe", indirme=50_000),
        B: Kural(B, yol=B, ad="b.exe", engelli=True),
    }


def _depo(tmp_path):
    return profiller.ProfilDeposu(str(tmp_path / "profiller.json"))


def test_bos_baslar(tmp_path):
    assert _depo(tmp_path).adlar() == []


def test_yaz_al_gidis_donus(tmp_path, pro_acik):
    yol = str(tmp_path / "profiller.json")
    d = profiller.ProfilDeposu(yol)
    assert d.yaz("Oyun modu", _kurallar()) is True
    assert d.adlar() == ["Oyun modu"]

    geri = profiller.ProfilDeposu(yol)
    veri = geri.al("Oyun modu")
    assert set(veri) == {A, B}
    assert veri[A]["indirme"] == 50_000
    assert veri[B]["engelli"] is True


def test_ayni_ad_uzerine_yazar(tmp_path, pro_acik):
    d = _depo(tmp_path)
    d.yaz("Mod", _kurallar())
    d.yaz("Mod", {A: Kural(A, yol=A, ad="a.exe", indirme=1)})
    assert d.adlar() == ["Mod"]
    assert set(d.al("Mod")) == {A}


def test_sil(tmp_path):
    d = _depo(tmp_path)
    d.yaz("Mod", _kurallar())
    assert d.sil("Mod") is True
    assert d.adlar() == []
    assert d.sil("Mod") is False, "olmayan profil silinemez"


def test_gecersiz_ad_reddedilir(tmp_path):
    d = _depo(tmp_path)
    for ad in ("", "   ", " bosluklu", "sonda bosluk ", "a" * 41, "satir\nsonu"):
        assert d.yaz(ad, _kurallar()) is False, repr(ad)
    assert d.adlar() == []


def test_ust_sinir(tmp_path):
    d = _depo(tmp_path)
    for i in range(profiller.EN_COK_PROFIL):
        assert d.yaz("p%02d" % i, _kurallar()) is True
    assert d.yaz("bir fazla", _kurallar()) is False
    # Var olani guncellemek sinira takilmaz
    assert d.yaz("p00", _kurallar()) is True


def test_bozuk_dosya_programi_durdurmaz(tmp_path):
    yol = tmp_path / "profiller.json"
    yol.write_text("{bu json degil", encoding="utf-8")
    d = profiller.ProfilDeposu(str(yol))        # istisna FIRLATMAMALI
    assert d.adlar() == []
    assert d.yaz("Yeni", _kurallar()) is True   # calismaya devam


def test_bozuk_kayitlar_atlanir(tmp_path):
    yol = tmp_path / "profiller.json"
    yol.write_text(json.dumps({"profiller": {
        "Saglam": {A: {"yol": A, "ad": "a.exe", "indirme": 5}},
        "": {A: {}},
        " bosluklu": {A: {}},
        "duz metin": "sozluk degil",
    }}), encoding="utf-8")
    d = profiller.ProfilDeposu(str(yol))
    assert d.adlar() == ["Saglam"]


def test_sirali_ve_buyuk_kucuk_harf_duyarsiz(tmp_path):
    d = _depo(tmp_path)
    for ad in ("zebra", "Ada", "bal"):
        d.yaz(ad, _kurallar())
    assert d.adlar() == ["Ada", "bal", "zebra"]


def test_gecici_dosya_birakmaz(tmp_path):
    d = _depo(tmp_path)
    d.yaz("Mod", _kurallar())
    assert not (tmp_path / "profiller.json.tmp").exists()
