"""Katman 3 — dağıtılmış Pro kararı (1.0.6, `tasks/katman3-tasarim.md`).

**Katman 3'ün tek iddiası:** `ozellikler.kullanilabilir` satırını `return True`
yapmak Pro özelliklerini AÇMAYA YETMEZ. Her Pro yolu, eylem anında ikinci ve
bağımsız bir kanıt daha arar: lisans belgesinin imzası ortak istemciyle yeniden
doğrulanır ve belgenin BU makineye yazıldığı kontrol edilir.

Bu dosya o iddiayı **yol başına ayrı** sınar. Tek yolu sınayıp "dağıttım"
demek, dağıtılmamış bir korumayı dağıtılmış sanmak olurdu — tasarımın §4'ü
bunu açıkça yasaklıyor.

Yollar (`tasks/katman3-tasarim.md` §2.1):
    kota.Denetleyici.degerlendir      -> tazeleme tiki
    zamanlama.Denetleyici.degerlendir -> tazeleme tiki
    profiller.ProfilDeposu.al         -> profil UYGULAMA yolu (okuma değil)
"""
import time

import pytest

from interlimiter import kota as kota_modulu
from interlimiter import ozellikler
from interlimiter import profiller as profiller_modulu
from interlimiter import zamanlama as zamanlama_modulu
from interlimiter.cekirdek import zamanlama as cekirdek_zamanlama
from interlimiter import kullanim_deposu
from interlimiter.kurallar import Kural
from interlimiter.lisans_istemcisi import lisans

UYG = r"C:\Ornek\ornek.exe"
GB = 1024 ** 3
MAKINE = "test-makine-ozeti"


#: Pazartesi 08:00 -- asagidaki 09-17 araliginin DISI.
PZT_08 = time.mktime((2026, 9, 28, 8, 0, 0, 0, 0, -1))


def _zamanli_kural():
    """09-17 arasi gecerli bir kural. `PZT_08`de aralik DISINDA oldugu icin
    denetleyici ILK turda bir degisim uretir -- yani "calisti mi" olculebilir.

    OLCULMUS TUZAK (2 Ekim 2026): ilk surumde 00:00-23:59 araligi kullanmistim;
    kural hep etkin oldugu ve `etkin_mi` varsayilani da "etkin" oldugu icin
    denetleyici HIC degisim uretmiyordu. Test o yuzden kapi acikken de kapaliyken
    de geciyordu -- yani hicbir sey sinamiyordu."""
    return {UYG: Kural(anahtar=UYG, yol=UYG, ad="ornek.exe",
                       zamanlama=[{"gunler": cekirdek_zamanlama.HER_GUN,
                                   "baslangic": 9 * 60, "bitis": 17 * 60}])}


def _kotali_kural():
    return {UYG: Kural(anahtar=UYG, yol=UYG, ad="ornek.exe",
                       kota_bayt=1, kota_donem="gunluk", kota_eylem="engelle")}


class _Dosya:
    def __init__(self, belge="GA-1-TESTBELGESI"):
        self.belge = belge


def _kullanilabilir_yamala(monkeypatch):
    """SALDIRGANIN YAPTIGI ŞEY: karar fonksiyonunu `return True` yap."""
    monkeypatch.setattr(ozellikler, "kullanilabilir", lambda kod: True)


def _belge_gecerli(monkeypatch, makine=MAKINE):
    monkeypatch.setattr(ozellikler, "lisans_dosyasi", lambda: _Dosya())
    monkeypatch.setattr(ozellikler, "makine_ozeti", lambda: MAKINE)
    monkeypatch.setattr(lisans, "belge_coz", lambda belge, acik: {"m": makine})


# --------------------------------------------------------------- yol: KOTA

def _kota_calisti_mi(tmp_path, d=None) -> bool:
    """Kota denetleyicisi ETKI uretiyor mu? Once taban cizgisi, sonra asim."""
    if d is None:
        depo = kullanim_deposu.KullanimDeposu(str(tmp_path / "kullanim.json"))
        d = kota_modulu.Denetleyici(depo)
    k = _kotali_kural()
    t = 1_790_000_000.0
    d.degerlendir(k, {UYG: 0}, t)                       # taban
    degisimler, _ = d.degerlendir(k, {UYG: 10 * GB}, t + 1)   # kotayi asti
    return bool(degisimler)


def test_kota_normal_calisiyor(tmp_path, monkeypatch):
    _kullanilabilir_yamala(monkeypatch)
    _belge_gecerli(monkeypatch)
    assert _kota_calisti_mi(tmp_path), "Pro ve belge tamamken kota calismadi"


def test_kota_tek_islev_yamalaninca_ACILMIYOR(tmp_path, monkeypatch):
    """KATMAN 3'ÜN ASIL İDDİASI. Bu test olmadan tasarım kanıtlanmamıştır."""
    _kullanilabilir_yamala(monkeypatch)
    monkeypatch.setattr(ozellikler, "lisans_dosyasi", lambda: _Dosya(belge=""))
    assert not _kota_calisti_mi(tmp_path), (
        "kullanilabilir yamalaninca kota Pro'yu AÇTI -- ikinci kanıt çalışmıyor")


def test_kota_baska_makinenin_belgesi_ACMIYOR(tmp_path, monkeypatch):
    _kullanilabilir_yamala(monkeypatch)
    _belge_gecerli(monkeypatch, makine="baska-makinenin-ozeti")
    assert not _kota_calisti_mi(tmp_path)


def test_kota_bozuk_belge_patlamiyor(tmp_path, monkeypatch):
    """[M] Program çökmez: bozuk belge yalnız Pro'yu kapatır."""
    _kullanilabilir_yamala(monkeypatch)
    monkeypatch.setattr(ozellikler, "lisans_dosyasi", lambda: _Dosya())
    monkeypatch.setattr(ozellikler, "makine_ozeti", lambda: MAKINE)

    def patla(belge, acik):
        raise ValueError("bozuk belge")

    monkeypatch.setattr(lisans, "belge_coz", patla)
    assert not _kota_calisti_mi(tmp_path)


# ---------------------------------------------------------- yol: ZAMANLAMA

def _zamanlama_calisti_mi() -> bool:
    d = zamanlama_modulu.Denetleyici()
    return bool(d.degerlendir(_zamanli_kural(), PZT_08))


def test_zamanlama_normal_calisiyor(monkeypatch):
    _kullanilabilir_yamala(monkeypatch)
    _belge_gecerli(monkeypatch)
    # Ilk tur: kural "gecerli" varsayilanindan farkli bir duruma gecerse degisim
    d = zamanlama_modulu.Denetleyici()
    assert d.degerlendir(_zamanli_kural(), PZT_08), "zamanlama hic degisim uretmedi"
    assert d.etkin_mi(UYG) is False, "08:00'de 09-17 kurali etkin sayildi"


def test_zamanlama_tek_islev_yamalaninca_ACILMIYOR(monkeypatch):
    _kullanilabilir_yamala(monkeypatch)
    monkeypatch.setattr(ozellikler, "lisans_dosyasi", lambda: _Dosya(belge=""))
    assert not _zamanlama_calisti_mi(), (
        "kullanilabilir yamalaninca zamanlama Pro'yu AÇTI")


def test_zamanlama_baska_makinenin_belgesi_ACMIYOR(monkeypatch):
    _kullanilabilir_yamala(monkeypatch)
    _belge_gecerli(monkeypatch, makine="baska-makinenin-ozeti")
    assert not _zamanlama_calisti_mi()


def test_zamanlama_reddedilince_kurallar_ETKIN_kaliyor(monkeypatch):
    """[M] Ücretsiz sürüm kilitlenmez: zamanlama kapanınca kural DURMAZ.

    `etkin_mi()` varsayılanı "geçerli"dir; Pro reddedilince `_durum` hiç
    yazılmaz ve kullanıcının kuralı çalışmaya devam eder.
    """
    _kullanilabilir_yamala(monkeypatch)
    monkeypatch.setattr(ozellikler, "lisans_dosyasi", lambda: _Dosya(belge=""))
    d = zamanlama_modulu.Denetleyici()
    d.degerlendir(_zamanli_kural(), PZT_08)
    assert d.etkin_mi(UYG) is True, "Pro reddedilince kullanicinin kurali durdu"


# ---------------------------------------------------------- yol: PROFILLER

def _profil_depo(tmp_path, monkeypatch):
    _kullanilabilir_yamala(monkeypatch)
    _belge_gecerli(monkeypatch)
    depo = profiller_modulu.ProfilDeposu(str(tmp_path / "p.json"))
    depo.yaz("Mod", _kotali_kural())
    return depo


def test_profil_normal_uygulaniyor(tmp_path, monkeypatch):
    depo = _profil_depo(tmp_path, monkeypatch)
    assert UYG in depo.al("Mod")


def test_profil_tek_islev_yamalaninca_UYGULANMIYOR(tmp_path, monkeypatch):
    depo = _profil_depo(tmp_path, monkeypatch)
    monkeypatch.setattr(ozellikler, "lisans_dosyasi", lambda: _Dosya(belge=""))
    assert depo.al("Mod") == {}, (
        "kullanilabilir yamalaninca profil UYGULANDI")


def test_profil_listesi_HER_ZAMAN_gorunuyor(tmp_path, monkeypatch):
    """S5.16.4: kilitli özellik görünür + pasif. Adlar gizlenmez."""
    depo = _profil_depo(tmp_path, monkeypatch)
    monkeypatch.setattr(ozellikler, "lisans_dosyasi", lambda: _Dosya(belge=""))
    assert depo.adlar() == ["Mod"], "Pro kapaliyken profil adlari da gizlendi"
    assert depo.var_mi("Mod") is True


# ------------------------------------------------------- ortak: kalici karar

def test_gecici_hata_KALICI_karar_yazmiyor(tmp_path, monkeypatch):
    """§5: yalnız KESİN sonuç önbelleğe alınır.

    Geçici bir okuma hatası Pro'yu kalıcı kapatırsa, antivirüs dosyayı bir kez
    kilitlediğinde parasını ödemiş kullanıcı Pro'yu kaybeder.
    """
    _kullanilabilir_yamala(monkeypatch)
    monkeypatch.setattr(ozellikler, "makine_ozeti", lambda: MAKINE)
    monkeypatch.setattr(lisans, "belge_coz", lambda belge, acik: {"m": MAKINE})

    hata = {"var": True}        # once gecici hata, sonra duzelme
    monkeypatch.setattr(ozellikler, "lisans_dosyasi",
                        lambda: _Dosya(belge="" if hata["var"] else "GA-1-TESTBELGESI"))

    assert not _kota_calisti_mi(tmp_path), "ilk turda reddedilmeliydi"
    hata["var"] = False
    assert _kota_calisti_mi(tmp_path), (
        "gecici hata kalici karar yazdi -- sonraki tur de reddedildi")
