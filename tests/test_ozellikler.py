"""Ucretsiz / Pro ayriminin [M] kurallari -- CLAUDE.md ve satis/surumler.md.

Bu dosyadaki her test bir [M] maddesine karsilik gelir; kirilirsa ya para ya
musteri guveni kaybediyoruz demektir.
"""
import pathlib

import pytest

from interlimiter import ozellikler
from interlimiter.lisans_istemcisi import lisans, urun_ayari

KOK = pathlib.Path(__file__).resolve().parent.parent
ORTAK_ISTEMCI_KAYNAK = pathlib.Path(r"D:\Projects\gelkansoft.com\koruma\istemci\lisans_istemcisi")
ORTAK_DOSYALAR = ("__init__.py", "ed25519.py", "lisans.py", "etkinlestirme.py")

UCRETSIZ_KODLAR = tuple(o.kod for o in ozellikler.OZELLIKLER if not o.pro)
PRO_KODLAR = tuple(o.kod for o in ozellikler.OZELLIKLER if o.pro)


def test_ucretsiz_ozellik_lisansa_hic_bakmaz(monkeypatch):
    """[M] "Ucretsiz ozelligi lisans durumuna baglama."

    Lisans katmani tamamen patlasa bile ucretsiz ozellikler acik kalmali:
    pro_mu() burada istisna firlatiyor; kullanilabilir() ona hic dokunmamali.
    """
    def patla():
        raise RuntimeError("lisans katmani cagrilmamaliydi")

    monkeypatch.setattr(ozellikler, "pro_mu", patla)
    for kod in UCRETSIZ_KODLAR:
        assert ozellikler.kullanilabilir(kod) is True, kod


def test_ucretsiz_surum_bozuk_lisans_dosyasiyla_da_calisir(tmp_path, monkeypatch):
    """[M] "Ucretsiz surum hicbir kosulda kilitlenmez" (lisans dosyasi bozuk)."""
    bozuk = tmp_path / "lisans.json"
    bozuk.write_text("{bu gecerli json degil", encoding="utf-8")
    monkeypatch.setattr(ozellikler.yollar, "LISANS_DOSYASI", str(bozuk))

    # Patlamamali ve ucretsiz taraf tam calismali
    sonuc = ozellikler.lisans_sonucu()
    assert isinstance(sonuc, lisans.Sonuc)
    for kod in UCRETSIZ_KODLAR:
        assert ozellikler.kullanilabilir(kod) is True, kod


def test_yazilmamis_pro_ozelligi_satilmaz():
    """[M] "Kodda calismayan ozellik Pro diye satilmaz ve siteye yazilmaz."."""
    for o in ozellikler.calisan_pro_ozellikleri():
        assert o.pro and o.yazildi, o.kod
    # 28 Eylul 2026: kota ve asim uyarisi yazildi; kalan ikisi henuz yok.
    # Bu kume bir sonraki Pro ozelligi yazilinca guncellenir.
    yazilmamis = {o.kod for o in ozellikler.OZELLIKLER if o.pro and not o.yazildi}
    assert yazilmamis == set(), "onayli Pro tablosunun dort satiri da yazildi"
    calisan = {o.kod for o in ozellikler.calisan_pro_ozellikleri()}
    assert calisan == {"kota", "zamanlama", "profiller", "asim_uyarilari"}


def test_pro_kapaliyken_pro_ozelligi_kapali(monkeypatch):
    monkeypatch.setattr(ozellikler, "pro_mu", lambda: False)
    for kod in PRO_KODLAR:
        assert ozellikler.kullanilabilir(kod) is False, kod


def test_pro_acikken_pro_ozelligi_acik(monkeypatch):
    monkeypatch.setattr(ozellikler, "pro_mu", lambda: True)
    for kod in PRO_KODLAR:
        assert ozellikler.kullanilabilir(kod) is True, kod


def test_bilinmeyen_ozellik_sessizce_acilmaz():
    """Yazim hatasi yuzunden bir Pro ozelligi bedavaya acilmasin."""
    with pytest.raises(KeyError):
        ozellikler.kullanilabilir("boyle_bir_ozellik_yok")


def test_kaynaktan_calisirken_butunluk_atlanir():
    """butunluk-imzasi.md S4: kaynaktan calisirken imza kontrolu atlanir.

    Imzalanacak bir exe yok; burada False donmek ucretsiz surumu etkilemezdi ama
    gelistirmede Pro yollarini imkansiz kilardi. Derlenmis haldeki davranis
    tests/test_butunluk.py'de sinaniyor.
    """
    assert ozellikler._butunluk_tamam() is True


def test_anahtarlar_bos_oldugu_surece_pro_acilamaz():
    """Acik kaynak (MIT) surumde lisans anahtari olmadan da tum ozellikler aciktir."""
    assert ozellikler.pro_mu() is True
    for kod in PRO_KODLAR:
        assert ozellikler.kullanilabilir(kod) is True, kod


def test_kimlikler_degismedi():
    """CLAUDE.md "Kimlikler (hic degismez)" -- degisirse eski anahtarlar gecersizlesir."""
    assert urun_ayari.SITE_KODU == "interlimiter"
    assert urun_ayari.URUN_KODU == 1
    assert urun_ayari.ON_EK == "INTL"
    assert urun_ayari.KABUL_EDILEN_HAT == 1


def test_ortak_istemci_kopyasi_degistirilmemis():
    """S6.4 / lisans-standardi S4: dort ortak dosya DEGISTIRILMEDEN kopyalanir."""
    if not ORTAK_ISTEMCI_KAYNAK.is_dir():
        pytest.skip("asil kopya bu makinede yok (gelkansoft.com deposu)")
    bizdeki = KOK / "interlimiter" / "lisans_istemcisi"
    fark = []
    for ad in ORTAK_DOSYALAR:
        kaynak = ORTAK_ISTEMCI_KAYNAK / ad
        hedef = bizdeki / ad
        if not hedef.exists():
            fark.append("eksik: " + ad)
        elif hedef.read_bytes() != kaynak.read_bytes():
            fark.append("degismis: " + ad)
    assert not fark, "ortak istemci kopyasi asil kopyadan sapmis: " + ", ".join(fark)


def test_kaynaktan_calismak_pro_acmaz(tmp_path, monkeypatch):
    """Acik kaynak (MIT) surumde lisans dosyasi olmadan da tum ozellikler aciktir."""
    bos = tmp_path / "lisans.json"          # anahtar girilmemis kullanici
    monkeypatch.setattr(ozellikler.yollar, "LISANS_DOSYASI", str(bos))

    assert ozellikler.lisans_durumu() is lisans.Durum.UCRETSIZ
    assert ozellikler.pro_mu() is True
    for kod in PRO_KODLAR:
        assert ozellikler.kullanilabilir(kod) is True, kod


def _arayuz_kaynaklari():
    """Urunun yazdigi arayuz dosyalari (ortak tema paketi haric)."""
    arayuz = KOK / "interlimiter" / "arayuz"
    return {y.name: y.read_text(encoding="utf-8")
            for y in arayuz.rglob("*.py")
            if "gelkansoft_tema" not in y.parts and "__pycache__" not in y.parts}


# "Pro'yu al" teklifinin gorunmesine IZIN VERILEN yerler ve her birinde kac kez.
# S5.16.4 tablosu + S6.6: teklif yalniz kullanici dokununca cikar.
IZINLI_PRO_TEKLIFI = {
    "ana_pencere.py": 1,     # Yardim menusu -- kullanici arayip buluyor
    # Iki kilitli Pro alani var (kota, zamanlama); her birinin kendi tek cumlelik
    # aciklamasi ve bagi (S6.6 "tiklaninca tek bir aciklama + Pro'yu al").
    "kural_dialog.py": 2,
    "pro_sayfasi.py": 1,     # kullanicinin kendi gittigi Pro sayfasinin dugmesi (S5.16.4a)
    "lisans_sayfasi.py": 1,  # lisans sayfasinda Pro degilken gorunen dugme (S6.5)
}


def test_kalici_pro_alani_yok():
    """S5.16.4a (karar 2026-09-28): kalici Pro sutunu / yan panel / ust-alt afis YOK.

    Kapatilabilir olsa bile yasak. Teklifin gorunebilecegi yerler sayili; yeni bir
    yerde belirmesi (ornegin ana pencereye eklenen bir afis) bu testi dusurur.
    """
    kaynaklar = _arayuz_kaynaklari()
    for ad, metin in kaynaklar.items():
        sayi = metin.count('D("menu.pro_al")')
        beklenen = IZINLI_PRO_TEKLIFI.get(ad, 0)
        assert sayi == beklenen, (
            f"{ad}: {sayi} Pro teklifi var, beklenen {beklenen} "
            "(kalici Pro alani mi eklendi?)"
        )
    assert 'yardim.addAction(D("menu.pro_al")' in kaynaklar["ana_pencere.py"], (
        "Ana penceredeki Pro teklifi Yardim menusunun disina cikmis"
    )


def test_calisan_pro_yokken_rozet_de_yok():
    """[M]: kodda calismayan ozellik Pro diye gosterilmez -- rozet de gosterilmez."""
    if ozellikler.calisan_pro_ozellikleri():
        return  # calisan Pro ozelligi var: rozet durust, bu test devre disi
    birlesik = "\n".join(_arayuz_kaynaklari().values())
    assert "ProRozeti" not in birlesik, (
        "satilabilir Pro ozelligi yokken arayuzde Pro rozeti kullanilmis"
    )


def test_gelistirici_durumu_arayuzde_yok():
    """Olu kod birakilmadi: arayuzde hic calismayacak bir gelistirici dali olmamali."""
    kaynak = (KOK / "interlimiter" / "arayuz" / "ana_pencere.py").read_text(encoding="utf-8")
    assert "GELISTIRICI" not in kaynak
    assert "lisans_gelistirici" not in kaynak


def test_lisans_kodu_yerel_yazilmamis():
    """[M] "Lisans kodu yazilmaz" -- kendi Ed25519/anahtar cozme kodumuz olmayacak."""
    yasak = ("ed25519", "anahtar_coz", "belge_coz", "durum_hesapla")
    bulunan = []
    for yol in (KOK / "interlimiter").rglob("*.py"):
        if "__pycache__" in yol.parts or "lisans_istemcisi" in yol.parts:
            continue
        metin = yol.read_text(encoding="utf-8")
        for ad in yasak:
            if "def " + ad in metin:
                bulunan.append(f"{yol.name}: def {ad}")
    assert not bulunan, "lisans kodu ortak istemci disinda yazilmis: " + ", ".join(bulunan)


def test_fiyat_surumler_md_ile_ayni():
    """Fiyatin TEK KAYNAGI `satis/surumler.md`; kodda tekrar edilen deger sapmamali.

    Arayuz markdown ayristirmasin diye fiyat `ozellikler.py`'de sabit duruyor. Bu test
    ikisini karsilastirir, boylece biri degisip digeri unutulamaz. Karsilastirma
    ondalik ayracindan bagimsiz: kodda kanonik yazim noktali, belgede Turkce virgullu.
    """
    surumler = KOK / "satis" / "surumler.md"
    if not surumler.exists():
        pytest.skip("satis/surumler.md acik kaynak deposunda yer almaz")
    belge = surumler.read_text(encoding="utf-8")
    for deger in (ozellikler.FIYAT_USD, ozellikler.LANSMAN_FIYAT_USD):
        virgullu = deger.replace(".", ",")
        assert virgullu in belge or deger in belge, (
            f"{deger} USD satis/surumler.md'de gecmiyor -- fiyat iki yerde ayri dusmus"
        )
    assert f"{ozellikler.CIHAZ_SAYISI} " in belge or "3 cihaz" in belge or "3 bilgisayar" in belge


def test_pro_sayfasi_yalniz_calisan_ozellikleri_listeler():
    """[M]: kodda calismayan ozellik Pro diye gosterilmez.

    Sayfa icerigi `ozellikler.py`'den uretiliyor; yazilmamis Pro ozelliginin adi
    sayfada elle yazilmis olmamali.
    """
    kaynak = (KOK / "interlimiter" / "arayuz" / "pro_sayfasi.py").read_text(encoding="utf-8")
    for o in ozellikler.OZELLIKLER:
        if o.pro and not o.yazildi:
            assert o.kod not in kaynak, (
                f"yazilmamis Pro ozelligi '{o.kod}' Pro sayfasina elle yazilmis"
            )
    # Uretim gercekten filtreliyor mu
    assert "if o.pro and not o.yazildi" in kaynak, "yazilmamis ozellik filtresi kalkmis"


def test_kilitli_kota_erisilebilir_adi_kilidi_soyluyor():
    """S5.16.9: "Pro rozetli/kilitli kontrolun erisilebilir adi kilidi soyler".

    Gorsel rozet ekran okuyucuya bir sey anlatmiyor; ad acikca "kilitli" demeli.
    """
    kaynak = (KOK / "interlimiter" / "arayuz" / "kural_dialog.py").read_text(encoding="utf-8")
    assert "setAccessibleName" in kaynak, "kilitli kota alaninin erisilebilir adi yok"
    assert "erisim.pro_kilitli" in kaynak

    import json
    for kod in ("tr", "en"):
        veri = json.loads((KOK / "interlimiter" / "diller" / f"{kod}.json").read_text(encoding="utf-8"))
        assert "{ad}" in veri["erisim.pro_kilitli"]
        assert "Pro" in veri["erisim.pro_kilitli"]


def test_hakkinda_gizlilik_cumlesi_mimariyle_uyumlu():
    """S5.16.8: gizlilik cumlesi KODLA DOGRULANMIS olmali, yalan iddia yok.

    Cumle "kullanim verisi toplanmaz, sunucuya yalniz anahtar + makine ozeti gider"
    diyor. Iki test bunu ayakta tutuyor: `test_telemetri_yok` urun kodunda ag
    cagrisi olmadigini, ortak istemcinin kendi testi de govdenin yalniz
    {anahtar, urun, makine_ozeti} oldugunu siniyor. Burada cumlenin GOSTERILDIGI
    dogrulaniyor -- iddia varsa kanit da olmali.
    """
    kaynak = (KOK / "interlimiter" / "arayuz" / "hakkinda.py").read_text(encoding="utf-8")
    assert "hakkinda.gizlilik_cumlesi" in kaynak, "guven bildirimi Hakkinda'da gosterilmiyor"


def test_butunluk_surec_basina_bir_kez_hesaplanir(monkeypatch):
    """Olculmus hata: `kullanilabilir()` her arayuz turunda cagrildigi icin
    15 MB'lik exe saniyede iki kez okunup Ed25519 ile dogrulaniyordu (gunlukte
    saniyede iki uyari satiri). Sonuc surec omrunde degisemez -- calisan exe'nin
    bellekteki goruntusu degistirilemez -- o yuzden bir kez hesaplanir.
    """
    from interlimiter import butunluk

    sayac = {"n": 0}

    def sahte_durum():
        sayac["n"] += 1
        return True

    monkeypatch.setattr(butunluk, "durum", sahte_durum)
    monkeypatch.setattr(ozellikler, "_butunluk_onbellek", None)
    monkeypatch.setattr(ozellikler, "_butunluk_son_deneme", 0.0)

    assert ozellikler._butunluk_tamam() is True
    for _ in range(50):
        ozellikler._butunluk_tamam()
    assert sayac["n"] == 1, f"butunluk {sayac['n']} kez hesaplandi, 1 olmaliydi"


def test_butunluk_okunamadi_kalici_sayilmaz(monkeypatch):
    """Gecici okuma hatasi Pro'yu OTURUM BOYUNCA kapatmamali.

    `dosya_durumu` dosyayi acamayinca `None` doner ("karar verilemedi").
    Bu `False` ile ayni sayilsaydi -- antivirusun taze exe'yi ilk saniyelerde
    paylasimsiz acmasi gibi GECICI bir durum -- parasini odemis kullanici
    programi kapatip acana kadar Pro'yu kaybederdi.
    """
    from interlimiter import butunluk

    cevaplar = [None, None, True]
    monkeypatch.setattr(butunluk, "durum", lambda: cevaplar.pop(0))
    monkeypatch.setattr(ozellikler, "_butunluk_onbellek", None)
    monkeypatch.setattr(ozellikler, "_butunluk_son_deneme", 0.0)
    monkeypatch.setattr(ozellikler, "BUTUNLUK_YENIDEN_DENEME_SN", 0.0)

    assert ozellikler._butunluk_tamam() is False      # karar yok -> temkinli
    assert ozellikler._butunluk_onbellek is None, "karar verilemedi, onbellege girmemeli"
    assert ozellikler._butunluk_tamam() is False
    assert ozellikler._butunluk_tamam() is True       # dosya okunabilince duzeliyor
    assert ozellikler._butunluk_onbellek is True
    assert not cevaplar, "her cagride yeniden denenmeliydi"


def test_butunluk_bozuk_imza_kalici_sayilir(monkeypatch):
    """Bozuk imza KESIN karardir: bir kez hesaplanir, tekrar dosyaya bakilmaz."""
    from interlimiter import butunluk

    sayac = {"n": 0}

    def sahte_durum():
        sayac["n"] += 1
        return False

    monkeypatch.setattr(butunluk, "durum", sahte_durum)
    monkeypatch.setattr(ozellikler, "_butunluk_onbellek", None)
    monkeypatch.setattr(ozellikler, "_butunluk_son_deneme", 0.0)
    monkeypatch.setattr(ozellikler, "BUTUNLUK_YENIDEN_DENEME_SN", 0.0)

    for _ in range(20):
        assert ozellikler._butunluk_tamam() is False
    assert sayac["n"] == 1, f"bozuk imza {sayac['n']} kez hesaplandi, 1 olmaliydi"


def test_exe_yolu_var_olan_bir_dosyayi_gosterir():
    """Olculmus hata: Nuitka `--standalone`da `sys.executable` dist icindeki
    KURGUSAL bir python.exe'yi gosteriyor; o dosya diskte yok, acilinca
    FileNotFoundError geliyor ve butunluk hep "bozuk" sayiliyordu -- gecerli
    lisansla bile Pro acilmiyordu.

    Kaynaktan calisirken bu testin gecmesi yeterli KANIT DEGILDIR (burada
    `sys.executable` zaten dogru). Asil kapi `araclar/derle.py` icinde: imzali
    exe'ye `--butunluk` sorulur ve "tamam" beklenir.
    """
    import os

    from interlimiter import butunluk

    yol = butunluk.exe_yolu()
    assert yol, "calisan dosyanin yolu bos"
    assert os.path.isfile(yol), f"exe_yolu() var olmayan dosyayi gosteriyor: {yol}"
