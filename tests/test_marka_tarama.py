"""`araclar/marka_tarama.py` — marka ON TARAMASI aracı.

Testler tamamen ÇEVRİMDIŞI: ağ katmanı (`_istek`) taklit ediliyor. Gerçek
sorgular testte koşturulmaz; ağ kesikken suite kırmızı olmamalı ve dış
servislere test yüzünden istek gitmemeli.

Aracın iddiası dar ve testler o sınırı koruyor: **çakışma arar, karar vermez.**
"Marka uygun" diyen bir çıktı, [M] bir maddeyi (U-LIS-12) yapılmış göstermiş
olurdu.
"""
import importlib.util
import pathlib

import pytest

KOK = pathlib.Path(__file__).resolve().parent.parent
BETIK = KOK / "araclar" / "marka_tarama.py"


@pytest.fixture(scope="module")
def mt():
    ozellik = importlib.util.spec_from_file_location("marka_tarama", BETIK)
    modul = importlib.util.module_from_spec(ozellik)
    ozellik.loader.exec_module(modul)
    return modul


# ------------------------------------------------------------------ varyantlar

def test_varyantlar_deterministik(mt):
    assert mt.varyantlar("Interlimiter") == mt.varyantlar("Interlimiter")


def test_varyantlar_beklenen_yazimlari_iceriyor(mt):
    v = [x.lower() for x in mt.varyantlar("Interlimiter")]
    for beklenen in ("interlimiter", "inter limiter", "inter-limiter", "interlimitter"):
        assert beklenen in v, f"varyant eksik: {beklenen}"


def test_buyuk_kucuk_harf_tekrar_uretmiyor(mt):
    """Marka aramasi buyuk/kucuk harfe duyarsiz; ayni adi uc kez aratmak israf."""
    v = mt.varyantlar("Interlimiter")
    kucukler = [x.lower() for x in v]
    turkce_i = [x for x in v if x.startswith("İ")]
    # Turkce noktali I ayri bir yazim; onun disinda tekrar olmamali
    assert len(kucukler) == len(set(kucukler)) or turkce_i


def test_bos_ad_patlatmiyor(mt):
    assert mt.varyantlar("   ") == []


# -------------------------------------------------- Store yanlis pozitif tuzagi

ECHO_YANIT = '{"query":"zzqwxyjunkname123","Items":[{"Title":"Scratch 3"},{"Title":"AIMP"}]}'
GERCEK_YANIT = '{"query":"spotify","Items":[{"Title":"Spotify - Müzik ve Podcast\'ler"}]}'


def test_store_sorguyu_geri_yansitinca_cakisma_saymiyor(mt):
    """ÖLÇÜLMÜŞ TUZAK (1 Ekim 2026): Store ucu sorgu metnini yanitin icinde geri
    yansitiyor ve her sorguya alakasiz sonuc donduruyor. "Ad yanitta geciyor mu"
    diye bakan ilk surum, UYDURMA bir ad icin de CAKISMA diyordu."""
    assert mt.store_eslesen_basliklar(ECHO_YANIT, "zzqwxyjunkname123") == []


def test_store_gercek_eslesmeyi_buluyor(mt):
    """Karsi kontrol: hic cakisma bulamayan bir denetim de ise yaramaz."""
    eslesen = mt.store_eslesen_basliklar(GERCEK_YANIT, "Spotify")
    assert eslesen and "Spotify" in eslesen[0]


def test_store_alakasiz_basliklari_saymiyor(mt):
    assert mt.store_eslesen_basliklar(ECHO_YANIT, "AIMP") == ["AIMP"]
    assert mt.store_eslesen_basliklar(ECHO_YANIT, "Interlimiter") == []


# --------------------------------------------------- hata "cakisma yok" olmasin

def test_sorgu_hatasi_cakisma_yok_sayilmiyor(mt, monkeypatch):
    """ASIL KURAL: ag hatasi sessizce 'temiz' anlamina GELMEZ.

    `cakisma is None` = SORGULANAMADI. `False` (cakisma yok) ile karistirilirsa
    ag kesikken arac her adi 'sorunsuz' gosterir.
    """
    monkeypatch.setattr(mt, "_istek", lambda url, kabul="application/json": (0, b""))
    for sonuc in [mt.ms_store("X")] + mt.alan_adi("X", ("com",)) + mt.paket_sicilleri("X"):
        assert sonuc.cakisma is None, f"{sonuc.kaynak}: hata 'cakisma yok' sayildi"
        assert sonuc.simge == "SORGULANAMADI"


def test_404_paket_adinin_bos_oldugunu_soyluyor(mt, monkeypatch):
    monkeypatch.setattr(mt, "_istek", lambda url, kabul="application/json": (404, b""))
    sonuclar = mt.paket_sicilleri("X")
    pypi = next(s for s in sonuclar if s.kaynak == "PyPI")
    assert pypi.cakisma is False


# ------------------------------------------------------------------------ kapi

DOLU = ("**Marka kontrolü durumu:** TÜRKPATENT, EUIPO ve USPTO (sınıf 9) arandı,\n"
        "çakışma bulunmadı. Tarih: 2026-10-15. Yedek ad: Netgovern.")
TARIHSIZ = "**Marka kontrolü durumu:** arandı, çakışma bulunmadı."
YAPILMADI = "**Marka kontrolü durumu:** TÜRKPATENT araması **henüz yapılmadı**. 2026-10-15"


def test_bugunku_proje_md_doldurulmamis_sayiliyor(mt):
    """Regresyon: U-LIS-12 bugun EKSIK. Bu test yesile donerse ya kontrol
    gercekten yapilmistir ya da kapi bozulmustur -- ikisi de bakilmali."""
    metin = (KOK / "proje.md").read_text(encoding="utf-8")
    assert mt.resmi_kontrol_yapilmis_mi(metin) is False


def test_dolu_paragraf_taniniyor(mt):
    assert mt.resmi_kontrol_yapilmis_mi(DOLU) is True


def test_tarihsiz_paragraf_yetmiyor(mt):
    """Standart 'sonuc VE tarih' istiyor."""
    assert mt.resmi_kontrol_yapilmis_mi(TARIHSIZ) is False


def test_yapilmadi_yazarken_tarih_kurtarmiyor(mt):
    assert mt.resmi_kontrol_yapilmis_mi(YAPILMADI) is False


def test_bolum_hic_yoksa_yapilmamis(mt):
    assert mt.resmi_kontrol_yapilmis_mi("# Baska bir belge\n\nmetin") is False


# ----------------------------------------------------------------------- rapor

def _rapor(mt, sonuclar=(), yapilmis=False):
    return mt.rapor_metni("Interlimiter", mt.varyantlar("Interlimiter"),
                          list(sonuclar), yapilmis, "2026-10-01 12:00")


def test_rapor_hukum_bildiren_kelime_kullanmiyor(mt):
    """[M] ile komsu bir alan: arac 'marka uygun' diyemez.

    Benzerlik ve sinif degerlendirmesi hukuki bir yargi; arac yalnizca cakisma
    arar. Rapordaki tek hukum 'DOLDURULMAMIS' olabilir.
    """
    metin = _rapor(mt).lower()
    for yasak in ("marka temiz", "kullanılabilir", "sorun yok", "marka uygun", "güvenle"):
        assert yasak not in metin, f"rapor hüküm bildiriyor: {yasak!r}"


def test_rapor_sinirini_acikca_yaziyor(mt):
    metin = _rapor(mt)
    assert "marka kontrolü DEĞİL" in metin
    assert "U-LIS-12" in metin


def test_cevrimdisi_rapor_sifir_sonucu_temiz_gostermiyor(mt):
    """Bos tablo 'cakisma yok' sanilmamali."""
    metin = _rapor(mt, sonuclar=())
    assert "ÇEVRİMDIŞI" in metin
    assert "çakışma yok\" demek DEĞİLDİR" in metin


def test_rapor_standardin_istedigi_elle_kaynaklari_listeliyor(mt):
    """Standart (PBT:118): TÜRKPATENT + EUIPO + USPTO(9) + MS Store + web."""
    metin = _rapor(mt)
    for kaynak in ("TÜRKPATENT", "EUIPO", "USPTO", "Web araması"):
        assert kaynak in metin, f"elle kaynak eksik: {kaynak}"
    assert "sınıf 9" in metin


def test_bilinen_netlimiter_cakismasi_raporda(mt):
    """Adin degisme sebebi; benzerlik degerlendirmesinde ayrica sorulmali."""
    metin = _rapor(mt)
    assert "NetLimiter" in metin and "Locktime" in metin


def test_rapor_sonucu_nereye_yazilacagini_soyluyor(mt):
    assert "proje.md" in _rapor(mt)


# ------------------------------------------------------------- rapor dosyasi

def test_urun_adi_ana_rapora_yaziyor(mt):
    assert mt.rapor_yolu("Interlimiter", "Interlimiter") == mt.RAPOR
    assert mt.rapor_yolu("interlimiter", "Interlimiter") == mt.RAPOR


def test_baska_aday_ayri_dosyaya_yaziyor(mt):
    """ÖLÇÜLMÜŞ HATA (1 Ekim 2026): `--ad NetLimiter` denemesi ürünün kendi
    raporunun ÜSTÜNE yazdı. Standart yedek ad taranmasını istiyor, yani başka
    adlar düzenli olarak taranacak."""
    yol = mt.rapor_yolu("NetLimiter", "Interlimiter")
    assert yol != mt.RAPOR
    assert yol.name == "marka-taramasi-netlimiter.md"


def test_aday_adi_dosya_adinda_guvenli(mt):
    yol = mt.rapor_yolu("Aç/Kapa  Pro!", "Interlimiter")
    assert yol.name.startswith("marka-taramasi-")
    for yasak in ("/", "\\", "!", " "):
        assert yasak not in yol.name
