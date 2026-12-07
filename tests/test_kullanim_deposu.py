"""Kota sayaclarinin kaliciligi: bozuk dosya ucretsiz surumu kilitlemez."""
import json

from interlimiter import kullanim_deposu
from interlimiter.cekirdek import kullanim

MB = 1024 * 1024
UYG = r"C:\Ornek\ornek.exe"


def test_dosya_yokken_bos_baslar(tmp_path):
    d = kullanim_deposu.KullanimDeposu(str(tmp_path / "kullanim.json"))
    assert d.kullanim.toplam(UYG) == 0


def test_kaydet_yukle_gidis_donus(tmp_path):
    yol = str(tmp_path / "kullanim.json")
    d = kullanim_deposu.KullanimDeposu(yol)
    d.kullanim.guncelle(UYG, 0)
    d.kullanim.guncelle(UYG, 20 * MB)
    assert d.kaydet(zorla=True) is True

    geri = kullanim_deposu.KullanimDeposu(yol)
    assert geri.kullanim.toplam(UYG) == 20 * MB


def test_bozuk_dosya_programi_durdurmaz(tmp_path):
    """[M] ucretsiz surum hicbir kosulda kilitlenmez -- kota sayaci bozulsa bile."""
    yol = tmp_path / "kullanim.json"
    yol.write_text("{bu json degil", encoding="utf-8")
    d = kullanim_deposu.KullanimDeposu(str(yol))      # istisna FIRLATMAMALI
    assert d.kullanim.toplam(UYG) == 0
    d.kullanim.guncelle(UYG, 0)
    d.kullanim.guncelle(UYG, 5 * MB)
    assert d.kullanim.toplam(UYG) == 5 * MB           # calismaya devam


def test_json_ama_yanlis_bicim(tmp_path):
    yol = tmp_path / "kullanim.json"
    yol.write_text('["liste", "beklenmiyordu"]', encoding="utf-8")
    d = kullanim_deposu.KullanimDeposu(str(yol))
    assert d.kullanim.toplam(UYG) == 0


def test_aralik_dolmadan_yazmaz(tmp_path):
    """Saniyede bir diske yazmak yillarca calisan tepsi programinda gereksiz asinma.

    Her adimda veri DEGISTIRILIYOR; yoksa "degismemis veri yazilmaz" kurali devreye
    girer ve bu test arali degil onu olcmus olur.
    """
    yol = str(tmp_path / "kullanim.json")
    d = kullanim_deposu.KullanimDeposu(yol)
    t = 1_000_000.0
    aralik = kullanim_deposu.YAZMA_ARALIGI_SN

    d.kullanim.guncelle(UYG, 0, t)
    d.kullanim.guncelle(UYG, MB, t)
    assert d.kaydet(simdi=t) is True                     # ilk yazim

    d.kullanim.guncelle(UYG, 2 * MB, t + 1)
    assert d.kaydet(simdi=t + 1) is False                # veri degisti ama aralik dolmadi

    assert d.kaydet(simdi=t + aralik) is True            # aralik doldu

    d.kullanim.guncelle(UYG, 3 * MB, t + aralik + 1)
    assert d.kaydet(zorla=True, simdi=t + aralik + 1) is True   # cikista aralik beklenmez


def test_degismemis_veri_yeniden_yazilmaz(tmp_path):
    """Olculdu: kotali kural yokken zamanlayici her turda kaydet() cagiriyor ve bu,
    degisen bir sey olmadan 60 saniyede bir ayni dosyayi yazmak demekti."""
    yol = str(tmp_path / "kullanim.json")
    d = kullanim_deposu.KullanimDeposu(yol)
    t = 1_000_000.0
    assert d.kaydet(simdi=t) is True                    # ilk yazim
    ileri = t + 2 * kullanim_deposu.YAZMA_ARALIGI_SN
    assert d.kaydet(simdi=ileri) is False, "ayni veri yeniden yazildi"
    assert d.kaydet(zorla=True, simdi=ileri) is False, "zorla bile olsa ayni veri yazilmaz"

    d.kullanim.guncelle(UYG, 0, ileri)
    d.kullanim.guncelle(UYG, MB, ileri)
    assert d.kaydet(zorla=True, simdi=ileri) is True, "degisen veri yazilmali"


def test_donem_tipi_degisince_sayaclar_sifirlanir(tmp_path):
    yol = str(tmp_path / "kullanim.json")
    d = kullanim_deposu.KullanimDeposu(yol)
    d.kullanim.guncelle(UYG, 0)
    d.kullanim.guncelle(UYG, 30 * MB)
    assert d.kullanim.toplam(UYG) == 30 * MB

    d.donem_tipi_ayarla(kullanim.AYLIK)
    assert d.kullanim.tip == kullanim.AYLIK
    assert d.kullanim.toplam(UYG) == 0, "gunluk sayac aylik doneme devredilemez"

    geri = kullanim_deposu.KullanimDeposu(yol)
    assert geri.kullanim.tip == kullanim.AYLIK


def test_ayni_tip_verilince_sifirlanmaz(tmp_path):
    d = kullanim_deposu.KullanimDeposu(str(tmp_path / "kullanim.json"))
    d.kullanim.guncelle(UYG, 0)
    d.kullanim.guncelle(UYG, 8 * MB)
    d.donem_tipi_ayarla(d.kullanim.tip)
    assert d.kullanim.toplam(UYG) == 8 * MB


def test_yazilan_dosya_gecerli_json(tmp_path):
    yol = tmp_path / "kullanim.json"
    d = kullanim_deposu.KullanimDeposu(str(yol))
    d.kullanim.guncelle(UYG, 0)
    d.kullanim.guncelle(UYG, MB)
    d.kaydet(zorla=True)
    veri = json.loads(yol.read_text(encoding="utf-8"))
    assert veri["tip"] == kullanim.GUNLUK
    assert veri["kayitlar"][UYG]["bayt"] == MB
    assert "taban" not in veri["kayitlar"][UYG], "taban diske yazilmamali"


def test_gecici_dosya_birakmaz(tmp_path):
    d = kullanim_deposu.KullanimDeposu(str(tmp_path / "kullanim.json"))
    d.kaydet(zorla=True)
    assert not (tmp_path / "kullanim.json.tmp").exists()
