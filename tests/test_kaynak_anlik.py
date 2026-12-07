"""Kaynak anlik goruntusu dogru sey topluyor mu?

Bu depo git deposu DEGIL; yayinlanan surumun kaynagini donduran tek sey bu zip.
Yanlis toplama iki yonde de agir:
  - `build/` ya da `dist/` girerse zip yuzlerce MB olur,
  - `.claude/` ya da `deney/` cikarsa geri donus EKSIK olur ve bunu ancak geri
    donmek zorunda kalinca fark ederiz.
"""
import importlib.util
import pathlib
import zipfile

import pytest

KOK = pathlib.Path(__file__).resolve().parent.parent
BETIK = KOK / "araclar" / "kaynak_anlik.py"


@pytest.fixture(scope="module")
def anlik():
    ozellik = importlib.util.spec_from_file_location("kaynak_anlik", BETIK)
    modul = importlib.util.module_from_spec(ozellik)
    ozellik.loader.exec_module(modul)
    return modul


def test_uretilen_klasorler_dislaniyor(anlik):
    for klasor in ("build", "dist", "__pycache__", ".pytest_cache", ".venv"):
        yol = KOK / klasor / "x.py"
        assert not anlik.dahil_mi(yol), f"{klasor} zip'e giriyor"


def test_kaynak_ve_belgeler_dahil(anlik):
    ic_belgeler = [
        KOK / "deney" / "02_sicak_yol_butcesi.py",
        KOK / "CLAUDE.md",
        KOK / ".claude" / "rules" / "mimari.md",
    ]
    zorunlu = [
        KOK / "interlimiter" / "main.py",
        KOK / "araclar" / "derle.py",
        KOK / "tests" / "test_standart.py",
        KOK / "DEGISIKLIKLER.md",
        KOK / "interlimiter" / "yardim" / "tr" / "lisans.md",
        KOK / "interlimiter" / "diller" / "tr.json",
    ]
    for yol in zorunlu:
        assert yol.exists(), f"test dosyasi bulunamadi (depo degismis?): {yol}"
        assert anlik.dahil_mi(yol), f"ZIP'E GIRMIYOR: {yol.relative_to(KOK)}"
    for yol in ic_belgeler:
        if yol.exists():
            assert anlik.dahil_mi(yol), f"ZIP'E GIRMIYOR: {yol.relative_to(KOK)}"


def test_gunluk_ve_derlenmis_dosyalar_dislaniyor(anlik):
    for ad in ("x.pyc", "x.pyo", "interlimiter.log", "eski-kaynak.zip"):
        assert not anlik.dahil_mi(KOK / ad), f"{ad} zip'e giriyor"


def test_gercek_toplama_makul(anlik):
    """Dosya listesi gercekten toplaniyor ve uretilen klasor icermiyor."""
    dosyalar = anlik.dosyalari_topla()
    assert len(dosyalar) > 50, f"cok az dosya toplandi: {len(dosyalar)}"
    goreliler = [d.relative_to(KOK).as_posix() for d in dosyalar]
    assert not [g for g in goreliler if g.startswith(("build/", "dist/"))]
    assert any(g == "interlimiter/main.py" for g in goreliler)
    assert any(g.startswith("tests/") for g in goreliler)


def test_var_olan_zipin_ustune_yazmiyor(anlik, tmp_path):
    """Yayinlanan bir surumun kaynagi BIR KEZ dondurulur."""
    hedef = tmp_path / "var.zip"
    with zipfile.ZipFile(hedef, "w") as z:
        z.writestr("a.txt", "x")
    with pytest.raises(SystemExit) as hata:
        anlik.anlik_al("9.9.9", hedef=hedef)
    assert "zaten var" in str(hata.value)


def test_zip_gercekten_yazilip_okunabiliyor(anlik, tmp_path):
    hedef = tmp_path / "yeni.zip"
    yol, ozet, sayi = anlik.anlik_al("9.9.9", hedef=hedef)
    assert yol.exists() and len(ozet) == 64 and sayi > 50
    with zipfile.ZipFile(yol) as z:
        adlar = z.namelist()
        assert "interlimiter/main.py" in adlar
        assert not [a for a in adlar if a.startswith(("build/", "dist/"))]
        assert z.testzip() is None, "zip bozuk"


# --------------------------------------------------------------- sir korumasi

def test_sir_dosyalari_taniniyor(anlik):
    """ADA bakilir, icerik okunmaz."""
    sir = ["ozel_anahtar.pem", "derleme_anahtari.pem", "sunucu.key", "veri.db",
           "kayit.sqlite", "kayit.sqlite3", ".env", ".env.production",
           "cert.pfx", "cert.p12", "bir_ozel_anahtar_yedegi.txt"]
    for ad in sir:
        assert anlik.sir_mi(KOK / ad), f"SIR SAYILMADI: {ad}"


def test_ornek_env_ve_normal_dosyalar_sir_degil(anlik):
    for ad in (".env.ornek", ".env.example", ".env.sample",
               "main.py", "CLAUDE.md", "tr.json", "simge.svg", "kurulum.iss"):
        assert not anlik.sir_mi(KOK / ad), f"yanlislikla sir sayildi: {ad}"


def test_depoda_bugun_sir_yok(anlik):
    """Regresyon: kaynaga sir sizarsa bu test kirmizi olur."""
    bulunan = anlik.sirlari_bul(anlik.dosyalari_topla())
    assert not bulunan, ("depoda sir tasiyabilecek dosya var: "
                         + ", ".join(d.relative_to(KOK).as_posix() for d in bulunan))


def test_sir_varken_zip_YAZILMIYOR(anlik, tmp_path, monkeypatch):
    """ASIL KURAL: sir bulunursa zip hic olusmaz (yarim zip de sir tasir)."""
    sahte = KOK / "ozel_anahtar.pem"
    gercekler = anlik.dosyalari_topla()
    monkeypatch.setattr(anlik, "dosyalari_topla", lambda: gercekler + [sahte])
    hedef = tmp_path / "olmamali.zip"
    with pytest.raises(SystemExit) as hata:
        anlik.anlik_al("9.9.9", hedef=hedef)
    metin = str(hata.value)
    assert "ozel_anahtar.pem" in metin, "hangi dosya oldugu soylenmiyor"
    assert "zip YAZILMADI" in metin
    assert not hedef.exists(), "SIR BULUNDUGU HALDE ZIP YAZILDI"


def test_gercek_pem_dosyasi_uctan_uca_durduruyor(anlik, tmp_path, monkeypatch):
    """Mudurun istedigi senaryo: DISKTE sahte bir ozel_anahtar.pem -> arac DURUR.

    Onceki test dosya listesini taklit ediyor; bu test yuruyusun o dosyayi
    GERCEKTEN bulmasini sinar. Fark onemli: `.pem` yanlislikla DISLANAN_UZANTI'ya
    girseydi tarama onu hic gormezdi ve taklit testi yine gecerdi.

    Gercek depoya dokunulmuyor: sahte bir agac kuruluyor ve KOK oraya baglaniyor.
    """
    (tmp_path / "interlimiter").mkdir()
    (tmp_path / "interlimiter" / "main.py").write_text("# sahte\n", encoding="utf-8")
    (tmp_path / "CLAUDE.md").write_text("# sahte\n", encoding="utf-8")
    gizli = tmp_path / "ozel_anahtar.pem"
    gizli.write_text("BU BIR TEST DOSYASI, GERCEK ANAHTAR DEGIL\n", encoding="utf-8")
    # Adinda "ozel_anahtar" GECMEYEN ikinci bir dosya: UZANTI kuralini da
    # uctan uca sinar (yoksa yalniz ad kurali sinanmis olurdu).
    (tmp_path / "sunucu.key").write_text("TEST\n", encoding="utf-8")

    monkeypatch.setattr(anlik, "KOK", tmp_path)
    toplanan = anlik.dosyalari_topla()
    adlar = {d.name for d in toplanan}
    for ad in ("ozel_anahtar.pem", "sunucu.key"):
        assert ad in adlar, f"yuruyus {ad} dosyasini hic gormedi -- tarama da goremez"
    assert {d.name for d in anlik.sirlari_bul(toplanan)} == {"ozel_anahtar.pem", "sunucu.key"}

    hedef = tmp_path / "olmamali.zip"
    with pytest.raises(SystemExit) as hata:
        anlik.anlik_al("9.9.9", hedef=hedef)
    assert "ozel_anahtar.pem" in str(hata.value)
    assert not hedef.exists(), "SIR DISKTEYKEN ZIP YAZILDI"
    # Icerik basilmamali
    assert "GERCEK ANAHTAR DEGIL" not in str(hata.value), "dosya ICERIGI basildi"
