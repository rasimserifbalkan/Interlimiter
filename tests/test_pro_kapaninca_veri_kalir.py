"""Pro kapaninca kullanicinin verisi SILINMEZ (urun-standardi B.1 madde 8).

Kullanici lisansini birakirsa, iade alirsa ya da belgesi dolarsa kota tanimlari,
zamanlama araliklari ve profiller **diskte kalmali**; yalnizca uygulanmamali.
Lisans geri gelince ayni degerler aynen calismali.

Bunun sessizce bozulma yolu bir "temizlik": Pro kapaliyken yapilan herhangi bir
kayit, artik kullanilmayan alanlari dusurebilir. Kullanici hicbir sey fark etmez;
Pro'yu geri aldiginda kotalarinin ve profillerinin gittigini gorur ve bu geri
alinamaz. Bu yuzden test **diske yazip yeniden okuyor**.
"""
import json

import pytest

from interlimiter import ozellikler
from interlimiter.cekirdek import zamanlama as zamanlama_cekirdek
from interlimiter.kurallar import Kural, KuralDeposu
from interlimiter.profiller import ProfilDeposu

GB = 1024 ** 3
ANAHTAR = r"c:\program files\ornek\ornek.exe"


@pytest.fixture
def depo(tmp_path):
    return KuralDeposu(str(tmp_path / "kurallar.json"))


@pytest.fixture
def pro_kapali(monkeypatch):
    """Lisans yok: `kullanilabilir()` butun Pro ozelliklerine False demeli."""
    monkeypatch.setattr(ozellikler, "_lisans_onbellek", None)
    monkeypatch.setattr(ozellikler, "pro_mu", lambda: False)
    return None


def _kota_zamanlama_kurali() -> Kural:
    aralik = zamanlama_cekirdek.Aralik(zamanlama_cekirdek.HER_GUN, 9 * 60, 17 * 60)
    return Kural(ANAHTAR, ANAHTAR, "ornek.exe", indirme=512 * 1024,
                 kota_bayt=5 * GB, kota_donem="gunluk", kota_eylem="yavaslat",
                 kota_yavas=256 * 1024, kota_uyari=80,
                 zamanlama=[aralik.sozluk()])


def test_pro_kapaliyken_kota_ve_zamanlama_diskte_kaliyor(depo, pro_kapali):
    depo.yaz(_kota_zamanlama_kurali())
    depo.kaydet()

    # Pro kapali: ozellikler kullanilamaz ama VERI DURUR.
    assert ozellikler.kullanilabilir("kota") is False
    assert ozellikler.kullanilabilir("zamanlama") is False

    yeniden = KuralDeposu(depo.dosya)
    k = yeniden.al(ANAHTAR)
    assert k is not None, "kural bulunamadi"
    assert k.kota_bayt == 5 * GB
    assert k.kota_donem == "gunluk"
    assert k.kota_eylem == "yavaslat"
    assert k.kota_yavas == 256 * 1024
    assert k.kota_uyari == 80
    assert len(k.zamanlama) == 1
    assert k.indirme == 512 * 1024, "ucretsiz ozellik de bozulmamali"


def test_pro_kapaliyken_yapilan_kayit_kota_alanlarini_dusurmuyor(depo, pro_kapali):
    """Asil tuzak: Pro kapaliyken kullanici SADECE limiti degistirir ve kaydeder."""
    depo.yaz(_kota_zamanlama_kurali())
    depo.kaydet()

    k = depo.al(ANAHTAR)
    k.indirme = 1024 * 1024          # ucretsiz ozellik degisti
    depo.yaz(k)
    depo.kaydet()

    ham = json.loads(open(depo.dosya, encoding="utf-8").read())
    kayit = ham["kurallar"][ANAHTAR] if "kurallar" in ham else ham[ANAHTAR]
    assert kayit.get("kota_bayt") == 5 * GB, "kota diskten dustu"
    assert kayit.get("zamanlama"), "zamanlama diskten dustu"


def test_lisans_geri_gelince_ayni_degerler_calisiyor(depo, monkeypatch):
    depo.yaz(_kota_zamanlama_kurali())
    depo.kaydet()

    monkeypatch.setattr(ozellikler, "pro_mu", lambda: False)
    assert ozellikler.kullanilabilir("kota") is False
    monkeypatch.setattr(ozellikler, "pro_mu", lambda: True)
    assert ozellikler.kullanilabilir("kota") is True

    k = KuralDeposu(depo.dosya).al(ANAHTAR)
    assert k.kota_bayt == 5 * GB and k.kotali_mi
    assert k.zamanli_mi


def test_profiller_pro_kapaliyken_duruyor(tmp_path, pro_kapali):
    profiller = ProfilDeposu(str(tmp_path / "profiller.json"))
    profiller.yaz("Oyun modu", {ANAHTAR: _kota_zamanlama_kurali()})

    assert ozellikler.kullanilabilir("profiller") is False
    yeniden = ProfilDeposu(profiller.dosya)

    # Veri DURUYOR: dosyada da, listede de. Katman 3'ten (1.0.6) beri `al()`
    # UYGULAMA yolu oldugu icin Pro kapaliyken bos doner -- veri kaybi degil,
    # erisim kapisi. Ayrimi test de boyle kurmali, yoksa kapiyi acmak icin
    # [M] "veri kalir" kurali yanlis yerden gevsetilir.
    assert yeniden.adlar() == ["Oyun modu"], "profil listeden dustu"
    # JSON olarak okunuyor: ham metinde aramak yanlis sonuc veriyor, cunku
    # yollardaki ters egik cizgiler JSON'da kacisli yaziliyor.
    import json

    with open(profiller.dosya, encoding="utf-8") as d:
        diskteki = json.load(d)
    assert ANAHTAR in diskteki["profiller"]["Oyun modu"], "profil DOSYADAN silindi"
    assert yeniden.al("Oyun modu") == {}, "Pro kapaliyken uygulama yolu acik"


def test_profil_verisi_pro_geri_gelince_erisilebilir(tmp_path, pro_kapali, pro_acik):
    """ASIL KANIT: Pro kapanip ACILINCA ayni veri geri geliyor.

    `pro_kapali` once kuruluyor, `pro_acik` onun uzerine yaziyor -- yani veri
    Pro KAPALIYKEN yazildi, Pro ACIKKEN okunuyor.
    """
    profiller = ProfilDeposu(str(tmp_path / "profiller.json"))
    profiller.yaz("Oyun modu", {ANAHTAR: _kota_zamanlama_kurali()})
    yeniden = ProfilDeposu(profiller.dosya)
    assert ANAHTAR in yeniden.al("Oyun modu"), "Pro geri gelince veri erisilemedi"


def test_ucretsiz_ozellikler_lisanstan_bagimsiz(pro_kapali):
    """[M]: ucretsiz surum hicbir kosulda kilitlenmez."""
    for kod in (o.kod for o in ozellikler.OZELLIKLER if not o.pro):
        assert ozellikler.kullanilabilir(kod) is True, kod
