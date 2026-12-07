"""Kural sayimi: kutu ile durum cubugu birbiriyle ve depoyla tutarli mi?

Olculmus hata (29 Eylul 2026, vitrin goruntusunde yakalandi): uc kural varken
(limit + engel + kota) ozet kutusu **"2"** diyordu ve durum cubugu
"1 limit · 1 engel" yaziyordu. Sebep: sayim `limit + engel` idi, kotasi olup
limiti ve engeli olmayan kural HICBIR kovaya girmiyordu.

SAYIM KURALI:
  kutu    = depodaki kural sayisi (depo bos kurali zaten budiyor, her kayit
            bir is yapiyor -- `Kural.bos_mu`)
  kirilim = etkiye gore; bir kural birden fazla kovaya girebilir, o yuzden
            kirilimin toplami kutuya esit olmak zorunda DEGIL
  engelli kuralda limit ve kota uygulanmadigi icin kirilimda sayilmaz

Sayim arayuzde DEGIL `interlimiter.kurallar.sayimlar()` icinde; bu test dogrudan
o fonksiyonu cagiriyor. Once sayim `_ozeti_tazele` icindeydi ve test ancak bir
KOPYASINI sinayabiliyordu: duzeltme geri alinip denendi, alti testin besi yesil
kaldi. Kopyayi sinayan test, sinamayan testtir.
"""
import pathlib
import re

from interlimiter.kurallar import Kural, sayimlar

KOK = pathlib.Path(__file__).resolve().parent.parent
ANA_PENCERE = KOK / "interlimiter" / "arayuz" / "ana_pencere.py"


def test_kota_yalniz_kural_sayiliyor():
    """Asil hata: vitrin senaryosu -- limit + engel + kota."""
    kurallar = [
        Kural("a", r"c:\a.exe", "msedge.exe", indirme=1024 * 1024),
        Kural("b", r"c:\b.exe", "curl.exe", engelli=True),
        Kural("c", r"c:\c.exe", "chrome.exe", kota_bayt=5 * 1024 ** 3),
    ]
    s = sayimlar(kurallar)
    assert s["kutu"] == 3, f"kutu {s['kutu']} gosteriyor, 3 kural var"
    assert (s["limit"], s["engel"], s["kota"]) == (1, 1, 1), s


def test_depodaki_her_kural_kutuda_sayilir():
    """Kutu = kural sayisi. Depo bos kurali budidigi icin bu her zaman dogru."""
    kurallar = [
        Kural("a", r"c:\a.exe", "a", indirme=1),
        Kural("b", r"c:\b.exe", "b", engelli=True),
        Kural("c", r"c:\c.exe", "c", kota_bayt=1),
        Kural("d", r"c:\d.exe", "d", yukleme=1, kota_bayt=1),
    ]
    assert all(not k.bos_mu for k in kurallar), "bos kural depoda durmaz"
    assert sayimlar(kurallar)["kutu"] == len(kurallar)


def test_engelli_kuralda_limit_ve_kota_kirilimda_sayilmaz():
    """Engelli uygulamanin trafigi yok: limiti de kotasi da UYGULANMIYOR.

    Kullaniciya "uygulanan sey" gosteriliyor; degerler saklanmaya devam ediyor
    (urun-standardi B.1-8), yalniz sayilmiyorlar.
    """
    k = Kural("a", r"c:\a.exe", "a", engelli=True, indirme=1024, kota_bayt=1024)
    assert sayimlar([k]) == {"kutu": 1, "limit": 0, "engel": 1, "kota": 0}


def test_bir_kural_birden_fazla_kovaya_girebilir():
    """Limit + kota ayni kuralda: kirilimin toplami kutudan buyuk olabilir."""
    k = Kural("a", r"c:\a.exe", "a", indirme=1024, kota_bayt=2048)
    s = sayimlar([k])
    assert s == {"kutu": 1, "limit": 1, "engel": 0, "kota": 1}, s
    assert s["limit"] + s["engel"] + s["kota"] > s["kutu"]


def test_kural_yoksa_hepsi_sifir():
    assert sayimlar([]) == {"kutu": 0, "limit": 0, "engel": 0, "kota": 0}


def test_sozluk_gorunumu_de_calisir():
    """Arayuz `hepsi().values()` veriyor; liste olmayan diziler de gecmeli."""
    depo = {"a": Kural("a", r"c:\a.exe", "a", engelli=True)}
    assert sayimlar(depo.values())["engel"] == 1


def test_arayuz_sayimi_kendi_hesaplamiyor():
    """Arayuz `sayimlar()` cagirmali, ozeti kendi icinde yeniden hesaplamamali.

    Yoksa iki sayim ayrisir: bu dosyadaki testler yesil kalirken ekran yanlis
    sayi gosterir. Hatanin uc gun gozden kacmasinin sebebi tam buydu.
    """
    govde = ANA_PENCERE.read_text(encoding="utf-8")
    govde = govde.split("def _ozeti_tazele")[1].split("\n    def ")[0]
    assert "kurallar_modulu.sayimlar(" in govde, "arayuz sayimlar() cagirmiyor"
    assert not re.search(r"sum\(1 for k in kurallar", govde), \
        "arayuz sayimi kendi icinde yeniden hesapliyor"
    assert re.search(r'ist_kural\.ayarla\(\s*str\(sayi\["kutu"\]\)', govde), \
        "kutu artik sayimlar()['kutu'] degerini gostermiyor"
