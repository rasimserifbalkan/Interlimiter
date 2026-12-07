"""Kota denetleyicisi: eylem yalniz DURUM DEGISINCE, kullanicinin kurali degismeden.

`satis/surumler.md` S6 tuzak 3: her zamanlayici turunda `netsh` cagirmak arayuzu
kilitliyor (olculen sureler engelle 383 ms, kaldir 257 ms). Bu testler denetleyicinin
"yapilacak is yok" turlarinda gercekten sessiz kaldigini kanitliyor.
"""
import time

from interlimiter import kota, kullanim_deposu
from interlimiter.cekirdek import kullanim
from interlimiter.kurallar import Kural

import pytest


@pytest.fixture(autouse=True)
def _katman3_kapilarini_ac(pro_acik):
    """Bu dosya Pro MANTIGINI siniyor, Pro KAPISINI degil.

    1.0.6'dan beri denetleyici eylem aninda kendi kontrolunu yapiyor
    (tasks/katman3-tasarim.md); gercek lisans belgesi olmadan her tur bos
    donerdi. Kapinin KENDISI "tests/test_katman3.py" dosyasinda siniliyor.
    """


MB = 1024 * 1024
UYG = r"C:\Ornek\ornek.exe"


def _depo(tmp_path, tip=kullanim.GUNLUK):
    d = kullanim_deposu.KullanimDeposu(str(tmp_path / "kullanim.json"))
    d.kullanim.tip = tip
    return d


def _kural(**ek):
    varsayilan = dict(anahtar=UYG, yol=UYG, ad="ornek.exe")
    varsayilan.update(ek)
    return {UYG: Kural(**varsayilan)}


def _an(yil, ay, gun, saat=12):
    return time.mktime((yil, ay, gun, saat, 0, 0, 0, 0, -1))


# ---------------------------------------------------------------- kota yokken

def test_kotasiz_kural_hicbir_sey_yapmaz(tmp_path):
    d = kota.Denetleyici(_depo(tmp_path))
    deg, uya = d.degerlendir(_kural(indirme=1000), {UYG: 500 * MB}, _an(2026, 9, 28))
    assert deg == [] and uya == []
    assert d.etki(UYG).bos_mu


# ---------------------------------------------------------------- kesme eylemi

def test_kota_dolunca_bir_kez_engellenir(tmp_path):
    """Dolduktan sonraki turlarda TEKRAR eylem uretilmemeli (netsh bir kez)."""
    d = kota.Denetleyici(_depo(tmp_path))
    k = _kural(kota_bayt=100 * MB, kota_eylem=kullanim.KES)
    t = _an(2026, 9, 28)

    d.degerlendir(k, {UYG: 0}, t)                       # taban kurulur
    deg, _ = d.degerlendir(k, {UYG: 50 * MB}, t + 1)    # yarisi
    assert deg == [], "kota dolmadan eylem uretildi"

    deg, _ = d.degerlendir(k, {UYG: 100 * MB}, t + 2)   # doldu
    assert len(deg) == 1
    assert deg[0].yeni.engelle is True and deg[0].engel_degisti

    # Sonraki uc tur sessiz olmali
    for i in range(3):
        deg, _ = d.degerlendir(k, {UYG: (110 + i) * MB}, t + 3 + i)
        assert deg == [], "her turda netsh cagrilacak sekilde eylem uretiliyor"


def test_donem_donunce_etki_kalkar(tmp_path):
    d = kota.Denetleyici(_depo(tmp_path))
    k = _kural(kota_bayt=100 * MB, kota_eylem=kullanim.KES)
    dun, bugun = _an(2026, 9, 27), _an(2026, 9, 28)

    d.degerlendir(k, {UYG: 0}, dun)
    deg, _ = d.degerlendir(k, {UYG: 150 * MB}, dun + 1)
    assert deg[0].yeni.engelle is True

    deg, _ = d.degerlendir(k, {UYG: 150 * MB}, bugun)
    assert len(deg) == 1 and deg[0].yeni.bos_mu, "yeni donemde engel kalkmali"
    assert d.etki(UYG).bos_mu


def test_kullanicinin_kurali_degistirilmez(tmp_path):
    """Kota dolunca kural nesnesine DOKUNULMAZ; etki ayri tutulur."""
    d = kota.Denetleyici(_depo(tmp_path))
    k = _kural(kota_bayt=10 * MB, kota_eylem=kullanim.KES, indirme=5000)
    t = _an(2026, 9, 28)
    d.degerlendir(k, {UYG: 0}, t)
    d.degerlendir(k, {UYG: 20 * MB}, t + 1)

    kural = k[UYG]
    assert kural.engelli is False, "kullanicinin kurali kota yuzunden degistirilmis"
    assert kural.indirme == 5000
    assert d.etki(UYG).engelle is True


# ------------------------------------------------------------ yavaslatma eylemi

def test_yavaslatma_etkisi(tmp_path):
    d = kota.Denetleyici(_depo(tmp_path))
    k = _kural(kota_bayt=10 * MB, kota_eylem=kullanim.YAVASLAT, kota_yavas=50_000)
    t = _an(2026, 9, 28)
    d.degerlendir(k, {UYG: 0}, t)
    deg, _ = d.degerlendir(k, {UYG: 10 * MB}, t + 1)
    assert len(deg) == 1
    assert deg[0].yeni.engelle is False
    assert deg[0].yeni.indirme == 50_000 and deg[0].yeni.yukleme == 50_000
    assert deg[0].limit_degisti and not deg[0].engel_degisti


def test_kota_programi_hizlandirmaz(tmp_path):
    """Kullanicinin kendi limiti daha dusukse kota onu yukseltmemeli."""
    d = kota.Denetleyici(_depo(tmp_path))
    k = _kural(kota_bayt=10 * MB, kota_eylem=kullanim.YAVASLAT,
               kota_yavas=50_000, indirme=10_000, yukleme=0)
    t = _an(2026, 9, 28)
    d.degerlendir(k, {UYG: 0}, t)
    deg, _ = d.degerlendir(k, {UYG: 20 * MB}, t + 1)
    assert deg[0].yeni.indirme == 10_000, "kota kullanicinin limitini gevsetti"
    assert deg[0].yeni.yukleme == 50_000, "limitsiz yone kota hizi uygulanmali"


# ---------------------------------------------------------------- uyarilar

def test_uyari_donem_basina_bir_kez(tmp_path):
    d = kota.Denetleyici(_depo(tmp_path))
    k = _kural(kota_bayt=100 * MB, kota_uyari=80)
    t = _an(2026, 9, 28)
    d.degerlendir(k, {UYG: 0}, t)

    _, uya = d.degerlendir(k, {UYG: 70 * MB}, t + 1)
    assert uya == []
    _, uya = d.degerlendir(k, {UYG: 80 * MB}, t + 2)
    assert len(uya) == 1 and uya[0][0] == UYG and uya[0][1].yuzde == 80
    _, uya = d.degerlendir(k, {UYG: 85 * MB}, t + 3)
    assert uya == [], "ayni donemde ikinci kez uyarildi (israrli hatirlatma)"


def test_yeni_donemde_yeniden_uyarilir(tmp_path):
    d = kota.Denetleyici(_depo(tmp_path))
    k = _kural(kota_bayt=100 * MB, kota_uyari=80)
    dun, bugun = _an(2026, 9, 27), _an(2026, 9, 28)
    d.degerlendir(k, {UYG: 0}, dun)
    _, uya = d.degerlendir(k, {UYG: 80 * MB}, dun + 1)
    assert len(uya) == 1
    d.degerlendir(k, {UYG: 80 * MB}, bugun)          # yeni donem, sayac sifir
    _, uya = d.degerlendir(k, {UYG: 160 * MB}, bugun + 1)
    assert len(uya) == 1, "yeni donemde uyari yeniden verilmeli"


# ---------------------------------------------------------------- kota kaldirilinca

def test_kota_kaldirilinca_etki_geri_alinir(tmp_path):
    d = kota.Denetleyici(_depo(tmp_path))
    kotali = _kural(kota_bayt=10 * MB, kota_eylem=kullanim.KES)
    t = _an(2026, 9, 28)
    d.degerlendir(kotali, {UYG: 0}, t)
    d.degerlendir(kotali, {UYG: 20 * MB}, t + 1)
    assert d.etki(UYG).engelle is True

    kotasiz = _kural()                                # kullanici kotayi sildi
    deg, _ = d.degerlendir(kotasiz, {UYG: 20 * MB}, t + 2)
    assert len(deg) == 1 and deg[0].yeni.bos_mu
    assert d.etki(UYG).bos_mu
    assert d.karar(UYG) is None


def test_sayac_yokken_patlamaz(tmp_path):
    """Uygulama o an trafik uretmiyorsa sayacta anahtari olmayabilir."""
    d = kota.Denetleyici(_depo(tmp_path))
    k = _kural(kota_bayt=10 * MB)
    deg, uya = d.degerlendir(k, {}, _an(2026, 9, 28))
    assert deg == [] and uya == []
    assert d.karar(UYG).kullanilan == 0


# ------------------------------------------- kota engeli kullanicininkinden ayri

def test_kota_durumu_kullanici_engelinden_ayri():
    """Urun sahibi istegi (28 Eylul): kota yuzunden kesilen uygulama, kullanicinin
    KENDI engellediginden ayirt edilebilmeli -- yoksa "ben engellemedim ki" denir."""
    from interlimiter.arayuz import tablo_modeli

    temel = {"anahtar": UYG, "engelli": False, "indirme_limiti": 0,
             "yukleme_limiti": 0, "sessiz_sn": 999.0}

    kullanici = dict(temel, engelli=True)
    assert tablo_modeli._durum(kullanici) == "engelli"

    kotadan = dict(temel, kota_engelli=True)
    assert tablo_modeli._durum(kotadan) == "kota", "kota engeli 'engelli' ile karisti"

    yavaslatilmis = dict(temel, kota_yavas=True)
    assert tablo_modeli._durum(yavaslatilmis) == "kota"

    # Kotasi olan ama dolmamis uygulama normal gorunur
    normal = dict(temel, kota_engelli=False, kota_yavas=False)
    assert tablo_modeli._durum(normal) == ""


def test_kota_durumunun_rengi_var():
    """Durum noktasinin rengi kod uzerinden geliyor; "kota" da renklenmeli."""
    from interlimiter.arayuz import gorsel

    renkler = gorsel.durum_renkleri()
    assert "kota" in renkler
    assert renkler["kota"] != renkler["engelli"], "kota rengi engelli ile ayni"
