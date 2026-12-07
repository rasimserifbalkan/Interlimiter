"""Cekirdek katmani testleri: saf Python, Windows ve yonetici yetkisi gerektirmez.

Talimat S3.1: `cekirdek/` Qt, ag ve kayit defteri icermez; tamamen test edilebilir.
Bu dosya o iddianin kaniti.
"""
import time

from interlimiter.cekirdek.sayac import Sayac
from interlimiter.cekirdek.sekillendirici import Kova


class SahteUygulama:
    def __init__(self, anahtar):
        self.anahtar = anahtar


# ------------------------------------------------------------------- Kova

def test_kova_hedef_hizi_tutturuyor():
    """1 MB/sn kovadan 1 MB gecerken toplam gecikme ~1 sn olmali."""
    hiz = 1_000_000
    kova = Kova(hiz)
    basla = kova.zamanla(0)  # ilk gonderim zamani
    paket = 1500
    adet = hiz // paket
    son = basla
    for _ in range(adet):
        son = kova.zamanla(paket)
    gecen = son - basla
    beklenen = (adet * paket) / hiz
    assert abs(gecen - beklenen) < beklenen * 0.02, (gecen, beklenen)


def test_kova_sirayi_bozmuyor():
    """Ardisik cagrilar ARTAN zaman dondurmeli, yoksa paket sirasi bozulur."""
    kova = Kova(100_000)
    zamanlar = [kova.zamanla(1000) for _ in range(50)]
    assert zamanlar == sorted(zamanlar)


def test_kova_burst_siniri():
    """Uzun bos kalis sinirsiz birikime donusmemeli (burst_sn kadar geri)."""
    kova = Kova(1_000_000)
    kova._sonraki = time.monotonic() - 60  # 60 sn bos kalmis gibi
    gonderim = kova.zamanla(1000)
    assert gonderim >= time.monotonic() - kova.burst_sn - 0.05


def test_kova_geri_al_butceyi_iade_ediyor():
    """Dusurulen paket limiti yememeli, yoksa hiz hedefin ALTINDA kalir."""
    kova = Kova(1_000_000)
    kova.zamanla(0)
    once = kova._sonraki
    kova.zamanla(10_000)
    kova.geri_al(10_000)
    assert abs(kova._sonraki - once) < 1e-9


# ------------------------------------------------------------------ Sayac

def test_sayac_baytlari_biriktiriyor():
    sayac = Sayac()
    uygulama = SahteUygulama("a")
    sayac.ekle(uygulama, True, 1000)
    sayac.ekle(uygulama, True, 500)
    sayac.ekle(uygulama, False, 200)
    anlik = sayac.anlik()
    assert anlik["a"]["toplam_indirme"] == 1500
    assert anlik["a"]["toplam_yukleme"] == 200


def test_sayac_uygulamalari_ayiriyor():
    sayac = Sayac()
    sayac.ekle(SahteUygulama("a"), True, 100)
    sayac.ekle(SahteUygulama("b"), True, 300)
    anlik = sayac.anlik()
    assert anlik["a"]["toplam_indirme"] == 100
    assert anlik["b"]["toplam_indirme"] == 300


def test_sayac_sifirla_temizliyor():
    sayac = Sayac()
    sayac.ekle(SahteUygulama("a"), True, 100)
    sayac.sifirla()
    assert sayac.anlik() == {}


def test_durdur_baslamadan_patlamaz():
    """Kapanis yolu, baslatilmamis nesnede de sessizce gecmeli.

    Olculdu (28 Eylul 2026): `durdur()` hic baslatilmamis thread'e join() cagirinca
    RuntimeError firlatiyordu. Kapanis yolunun patlamasi asil hatayi maskeler --
    basla() yarida kalirsa kullanici gercek sebebi degil bu izi gorur.
    """
    from interlimiter.cekirdek import sekillendirici

    kuyruk = sekillendirici.GecikmeKuyrugu(lambda paket: None)
    kuyruk.durdur()          # istisna FIRLATMAMALI
    kuyruk.durdur()          # iki kez cagrilmasi da guvenli olmali
