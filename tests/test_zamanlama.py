"""Zamanlama cekirdegi (Pro). Gece yarisini asan aralik ve gun maskesi asil tuzaklar."""
import time

from interlimiter.cekirdek import zamanlama as z

PZT, SAL, CUM, CMT, PAZ = 0, 1, 4, 5, 6


def _an(yil, ay, gun, saat, dakika=0):
    """Yerel saatte belirli bir an (etkin_mi yerel saate gore hesapliyor)."""
    return time.mktime((yil, ay, gun, saat, dakika, 0, 0, 0, -1))


def _gun(*gunler):
    m = 0
    for g in gunler:
        m |= 1 << g
    return m


# 2026-09-28 Pazartesi, 2026-10-02 Cuma, 2026-10-03 Cumartesi
PZT_GUN = (2026, 9, 28)
CUM_GUN = (2026, 10, 2)
CMT_GUN = (2026, 10, 3)


def test_aralik_yoksa_her_zaman_etkin():
    """Eski kurallarda zamanlama alani yok; davranis degismemeli."""
    assert z.etkin_mi([], _an(*PZT_GUN, 3)) is True
    assert z.etkin_mi(None, _an(*PZT_GUN, 3)) is True


def test_basit_aralik():
    a = [z.Aralik(z.HER_GUN, 9 * 60, 17 * 60)]      # 09:00-17:00
    assert z.etkin_mi(a, _an(*PZT_GUN, 8, 59)) is False
    assert z.etkin_mi(a, _an(*PZT_GUN, 9, 0)) is True
    assert z.etkin_mi(a, _an(*PZT_GUN, 16, 59)) is True
    assert z.etkin_mi(a, _an(*PZT_GUN, 17, 0)) is False, "bitis dakikasi HARIC olmali"


def test_gun_maskesi():
    a = [z.Aralik(_gun(PZT, SAL), 9 * 60, 17 * 60)]
    assert z.etkin_mi(a, _an(*PZT_GUN, 10)) is True
    assert z.etkin_mi(a, _an(2026, 9, 30, 10)) is False   # Carsamba


def test_gece_yarisini_asan_aralik():
    """23:00-07:00: ayni gun gece ve ERTESI gun sabah gecerli."""
    a = [z.Aralik(z.HER_GUN, 23 * 60, 7 * 60)]
    assert z.etkin_mi(a, _an(*PZT_GUN, 22, 59)) is False
    assert z.etkin_mi(a, _an(*PZT_GUN, 23, 0)) is True
    assert z.etkin_mi(a, _an(*PZT_GUN, 23, 59)) is True
    assert z.etkin_mi(a, _an(2026, 9, 29, 6, 59)) is True, "ertesi sabah devam etmeli"
    assert z.etkin_mi(a, _an(2026, 9, 29, 7, 0)) is False


def test_sarmali_aralik_baslangic_gunune_sayilir():
    """Yalniz CUMA secili "23:00-07:00" cumartesi sabahi da kapsar, cuma sabahi degil."""
    a = [z.Aralik(_gun(CUM), 23 * 60, 7 * 60)]
    assert z.etkin_mi(a, _an(*CUM_GUN, 6)) is False, "cuma sabahi kapsanmamali"
    assert z.etkin_mi(a, _an(*CUM_GUN, 23, 30)) is True
    assert z.etkin_mi(a, _an(*CMT_GUN, 6)) is True, "cumartesi sabahi kapsanmali"
    assert z.etkin_mi(a, _an(*CMT_GUN, 8)) is False


def test_birden_fazla_aralik():
    a = [z.Aralik(z.HER_GUN, 9 * 60, 12 * 60), z.Aralik(z.HER_GUN, 14 * 60, 18 * 60)]
    assert z.etkin_mi(a, _an(*PZT_GUN, 10)) is True
    assert z.etkin_mi(a, _an(*PZT_GUN, 13)) is False, "aralarda etkin olmamali"
    assert z.etkin_mi(a, _an(*PZT_GUN, 15)) is True


def test_uzunluk_ve_sarmal():
    assert z.Aralik(z.HER_GUN, 9 * 60, 17 * 60).uzunluk_dk == 8 * 60
    assert z.Aralik(z.HER_GUN, 9 * 60, 17 * 60).sarmali_mi is False
    sarmal = z.Aralik(z.HER_GUN, 23 * 60, 7 * 60)
    assert sarmal.sarmali_mi is True
    assert sarmal.uzunluk_dk == 8 * 60


def test_kisa_aralik_uyarisi():
    """Cok kisa aralik mod degisimini sik tetikler (S6 tuzak 4)."""
    assert z.kisa_aralik_var_mi([z.Aralik(z.HER_GUN, 600, 602)]) is True
    assert z.kisa_aralik_var_mi([z.Aralik(z.HER_GUN, 600, 660)]) is False


# ---------------------------------------------------------------- kalicilik

def test_sozluk_gidis_donus():
    araliklar = [z.Aralik(_gun(PZT, CUM), 9 * 60, 17 * 60),
                 z.Aralik(z.HER_GUN, 23 * 60, 7 * 60)]
    geri = z.sozlukten(z.listeye(araliklar))
    assert geri == araliklar


def test_bozuk_aralik_atlanir():
    """Bozuk bir aralik yuzunden kuralin tamami kaybolmamali."""
    ham = [
        {"gunler": z.HER_GUN, "baslangic": 540, "bitis": 1020},   # saglam
        "duz metin",
        {"gunler": 0, "baslangic": 0, "bitis": 60},               # hicbir gun
        {"gunler": z.HER_GUN, "baslangic": -5, "bitis": 60},      # negatif
        {"gunler": z.HER_GUN, "baslangic": 0, "bitis": 5000},     # gun disi
        {"gunler": "hepsi", "baslangic": 0, "bitis": 60},         # tip yanlis
    ]
    araliklar = z.sozlukten(ham)
    assert len(araliklar) == 1
    assert araliklar[0].baslangic == 540


def test_bos_liste_ve_none():
    assert z.sozlukten([]) == []
    assert z.sozlukten(None) == []


def test_dakika_metni():
    assert z.dakika_metni(0) == "00:00"
    assert z.dakika_metni(9 * 60 + 5) == "09:05"
    assert z.dakika_metni(23 * 60 + 59) == "23:59"


def test_cekirdek_saf_kalmis():
    import pathlib
    metin = pathlib.Path(z.__file__).read_text(encoding="utf-8")
    for yasak in ("PySide6", "pydivert", "psutil", "subprocess", "winreg", "ctypes"):
        assert yasak not in metin, yasak


# ------------------------------------------- denetleyici: bir sinir = BIR degisim

from interlimiter import kota as kota_modulu           # noqa: E402
from interlimiter import zamanlama as denetleyici_modulu  # noqa: E402
from interlimiter.kurallar import Kural                # noqa: E402

import pytest


@pytest.fixture(autouse=True)
def _katman3_kapilarini_ac(pro_acik):
    """Bu dosya Pro MANTIGINI siniyor, Pro KAPISINI degil.

    1.0.6'dan beri denetleyici eylem aninda kendi kontrolunu yapiyor
    (tasks/katman3-tasarim.md); gercek lisans belgesi olmadan her tur bos
    donerdi. Kapinin KENDISI "tests/test_katman3.py" dosyasinda siniliyor.
    """


UYG = r"C:\Ornek\ornek.exe"


def _kural(**ek):
    varsayilan = dict(anahtar=UYG, yol=UYG, ad="ornek.exe")
    varsayilan.update(ek)
    return {UYG: Kural(**varsayilan)}


def test_zamanlamasiz_kural_hic_degisim_uretmez():
    d = denetleyici_modulu.Denetleyici()
    k = _kural(indirme=1000)
    for saat in (0, 6, 12, 18, 23):
        assert d.degerlendir(k, _an(*PZT_GUN, saat)) == []
    assert d.etkin_mi(UYG) is True


def test_bir_sinir_gecisi_bir_degisim():
    """satis/surumler.md S6 tuzak 4'un olcumu.

    Her zamanlayici turunda motora "su an gecerli" demek NETWORK handle'ini surekli
    acip kapardi (her mod degisimi bir paket kaybi penceresi). Bir sinir gecisi
    TAM BIR degisim uretmeli, oncesinde ve sonrasinda SIFIR.
    """
    d = denetleyici_modulu.Denetleyici()
    k = _kural(indirme=1000, zamanlama=[{"gunler": z.HER_GUN,
                                         "baslangic": 9 * 60, "bitis": 17 * 60}])

    # Aralik disinda: ilk tur kurali "kapali" olarak isaretler (bir degisim)
    ilk = d.degerlendir(k, _an(*PZT_GUN, 8, 0))
    assert len(ilk) == 1 and ilk[0].etkin is False

    # Aralik disinda kalmaya devam: SIFIR degisim
    for dakika in (1, 5, 30, 59):
        assert d.degerlendir(k, _an(*PZT_GUN, 8, dakika)) == [], "her turda eylem uretiliyor"

    # Sinir gecildi: TAM BIR degisim
    gecis = d.degerlendir(k, _an(*PZT_GUN, 9, 0))
    assert len(gecis) == 1 and gecis[0].etkin is True

    # Aralik icinde kalmaya devam: SIFIR
    for saat in (10, 12, 16):
        assert d.degerlendir(k, _an(*PZT_GUN, saat)) == []

    # Cikis siniri: yine TAM BIR degisim
    cikis = d.degerlendir(k, _an(*PZT_GUN, 17, 0))
    assert len(cikis) == 1 and cikis[0].etkin is False


def test_gun_boyunca_toplam_degisim_sayisi():
    """9-17 araligi bir gunde en fazla iki kez sinir gecmeli (giris + cikis)."""
    d = denetleyici_modulu.Denetleyici()
    k = _kural(zamanlama=[{"gunler": z.HER_GUN, "baslangic": 9 * 60, "bitis": 17 * 60}])
    toplam = 0
    for dakika in range(0, 24 * 60, 1):          # gun boyu dakika dakika
        toplam += len(d.degerlendir(k, _an(*PZT_GUN, dakika // 60, dakika % 60)))
    assert toplam == 3, f"beklenen 3 (ilk isaretleme + giris + cikis), olculen {toplam}"


def test_silinen_kural_unutuluyor():
    d = denetleyici_modulu.Denetleyici()
    k = _kural(zamanlama=[{"gunler": z.HER_GUN, "baslangic": 9 * 60, "bitis": 17 * 60}])
    d.degerlendir(k, _an(*PZT_GUN, 8))
    assert d.etkin_mi(UYG) is False
    d.degerlendir({}, _an(*PZT_GUN, 8))          # kural silindi
    assert d.etkin_mi(UYG) is True, "silinen kural 'gecerli' varsayilanina donmeli"


def test_aralik_disinda_kota_da_uygulanmaz(tmp_path):
    """Aralik disinda kural BUTUNUYLE kapali: kotasi da onun parcasi."""
    from interlimiter import kullanim_deposu
    from interlimiter.cekirdek import kullanim

    depo = kullanim_deposu.KullanimDeposu(str(tmp_path / "kullanim.json"))
    kd = kota_modulu.Denetleyici(depo)
    MB = 1024 * 1024
    k = _kural(kota_bayt=10 * MB, kota_eylem=kullanim.KES,
               zamanlama=[{"gunler": z.HER_GUN, "baslangic": 9 * 60, "bitis": 17 * 60}])
    t = _an(*PZT_GUN, 10)

    kd.degerlendir(k, {UYG: 0}, t, etkin_kurallar={UYG})
    deg, _ = kd.degerlendir(k, {UYG: 20 * MB}, t + 1, etkin_kurallar={UYG})
    assert deg and deg[0].yeni.engelle is True

    # Aralik disina cikildi: kota etkisi GERI ALINMALI
    deg, _ = kd.degerlendir(k, {UYG: 20 * MB}, t + 2, etkin_kurallar=set())
    assert len(deg) == 1 and deg[0].yeni.bos_mu
    assert kd.etki(UYG).bos_mu
