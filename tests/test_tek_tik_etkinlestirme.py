"""Tek tik etkinlestirme bagi (talimat S5.16.5 [M]).

Anahtar e-postasindaki bag `gelkansoft-interlimiter://etkinlestir?anahtar=...`
semasiyla programi aciyor. Kurallar:

  - Lisans penceresi anahtar **dolu** acilir, pencere one gelir.
  - Program **ASLA kendiliginden etkinlestirmez**: kullanici "Etkinlestir"e basar.
    Sebep: bu semayi baska bir site de tetikleyebilir, yani gelen anahtar
    kullanicinin istedigi anlamina gelmiyor.
  - Bozuk bag sessizce yok sayilir, hata penceresi ACILMAZ.
  - Gunluge ANAHTAR yazilmaz, yalniz "etkinlestirme_bagi alindi".
  - Tek ornek calisiyorsa bag ona iletilir, yeni surec kalmaz.

Cozumlemeyi ORTAK istemci yapiyor; burada urunun onu dogru kullandigi sinaniyor.
"""
import logging

import pytest

from interlimiter import main as main_modulu
from interlimiter.lisans_istemcisi import lisans as lisans_modulu
from interlimiter.lisans_istemcisi import urun_ayari

SEMA = "gelkansoft-interlimiter"


class _Toplayici(logging.Handler):
    def __init__(self):
        super().__init__()
        self.kayitlar = []

    def emit(self, kayit):
        self.kayitlar.append(kayit.getMessage())


@pytest.fixture
def gunluk_toplayici(monkeypatch):
    toplayici = _Toplayici()
    kaydedici = logging.getLogger("test-bag")
    kaydedici.handlers = [toplayici]
    kaydedici.setLevel(logging.DEBUG)
    monkeypatch.setattr(main_modulu.gunluk, "g", lambda: kaydedici)
    return toplayici


def test_bozuk_bag_sessizce_yok_sayiliyor(gunluk_toplayici, monkeypatch):
    """Hata penceresi acilmamali, program normal acilmali."""
    for arguman in (
        f"{SEMA}://etkinlestir?anahtar=BOZUK",
        f"{SEMA}://baska-eylem?anahtar=INTL-1-AAAA",
        "gelkansoft-baskaurun://etkinlestir?anahtar=INTL-1-AAAA",
        "https://gelkansoft.com/activate/#interlimiter.INTL-1-AAAA",
        "--surum",
        "x" * 5000,
    ):
        monkeypatch.setattr(main_modulu.sys, "argv", ["exe", arguman])
        assert main_modulu._baglanti_anahtari() is None, arguman
    assert not any("etkinlestirme_bagi" in k for k in gunluk_toplayici.kayitlar)


def test_anahtar_gunluge_yazilmiyor(gunluk_toplayici, monkeypatch):
    """Gunluge yalniz 'alindi' satiri duser; anahtarin kendisi ASLA."""
    sahte = "INTL-1-GIZLIANAHTARDEGERI"
    monkeypatch.setattr(lisans_modulu, "baglanti_anahtari",
                        lambda argumanlar, acik: sahte)
    monkeypatch.setattr(main_modulu.sys, "argv",
                        ["exe", f"{SEMA}://etkinlestir?anahtar={sahte}"])
    assert main_modulu._baglanti_anahtari() == sahte
    metin = "\n".join(gunluk_toplayici.kayitlar)
    assert "etkinlestirme_bagi alindi" in metin
    assert sahte not in metin, "ANAHTAR GUNLUGE YAZILDI"
    assert "GIZLIANAHTAR" not in metin


def test_cozumleme_ortak_istemciye_birakiliyor(monkeypatch):
    """Urun kendi sema/eylem ayristirmasini yazmamali.

    Ortak fonksiyon None donerse urun de None donmeli -- urunun 'yine de bir
    sey cikarayim' demesi, baska bir sitenin gonderdigi bagi kabul etmek olurdu.
    """
    cagrildi = {}

    def sahte(argumanlar, acik_anahtar):
        cagrildi["argv"] = list(argumanlar)
        cagrildi["acik"] = acik_anahtar
        return None

    monkeypatch.setattr(lisans_modulu, "baglanti_anahtari", sahte)
    monkeypatch.setattr(main_modulu.sys, "argv",
                        ["exe", f"{SEMA}://etkinlestir?anahtar=INTL-1-X"])
    assert main_modulu._baglanti_anahtari() is None
    assert cagrildi["acik"] == urun_ayari.URUN, "urunun acik anahtari verilmedi"
    assert cagrildi["argv"][1].startswith(SEMA)


def test_ortak_fonksiyon_patlarsa_program_acilir(monkeypatch, gunluk_toplayici):
    """Bozuk bag programi actirmamazlik edemez."""
    def patla(argumanlar, acik_anahtar):
        raise ValueError("bozuk")

    monkeypatch.setattr(lisans_modulu, "baglanti_anahtari", patla)
    monkeypatch.setattr(main_modulu.sys, "argv", ["exe", f"{SEMA}://etkinlestir"])
    assert main_modulu._baglanti_anahtari() is None


def test_pencere_dolduruyor_ama_etkinlestirmiyor():
    """ASIL KURAL: bag pencereyi DOLDURUR, etkinlestirmeyi kullanici baslatir."""
    import ast
    import pathlib

    kaynak = (pathlib.Path(__file__).resolve().parent.parent / "interlimiter"
              / "arayuz" / "ana_pencere.py").read_text(encoding="utf-8")
    agac = ast.parse(kaynak)
    govde = None
    for dugum in ast.walk(agac):
        if (isinstance(dugum, ast.FunctionDef)
                and dugum.name == "etkinlestirme_bagini_isle"):
            govde = ast.get_source_segment(kaynak, dugum)
            break
    assert govde, "etkinlestirme_bagini_isle yok"
    assert "anahtari_doldur" in govde, "Lisans sayfasi doldurulmuyor"
    assert "_lisansi_ac" in govde, "Lisans sayfasi acilmiyor"
    for yasak in ("_lisansi_etkinlestir", "etkinlestirme.etkinlestir"):
        assert yasak not in govde, (
            f"bag KENDILIGINDEN etkinlestiriyor ({yasak}) -- S5.16.5 yasakliyor")


def test_ikinci_ornek_bagi_iletip_cikiyor():
    """Tek ornek calisiyorsa yeni surec KALMAZ: bag iletilir, cikilir."""
    import ast
    import pathlib

    kaynak = (pathlib.Path(__file__).resolve().parent.parent / "interlimiter"
              / "main.py").read_text(encoding="utf-8")
    agac = ast.parse(kaynak)
    govde = None
    for dugum in ast.walk(agac):
        if isinstance(dugum, ast.FunctionDef) and dugum.name == "main":
            govde = ast.get_source_segment(kaynak, dugum)
            break
    assert govde
    assert "_calisan_ornege_ilet" in govde, "bag calisan ornege iletilmiyor"
    # Iletim BASARILIYSA hata penceresi gosterilmemeli
    bolum = govde.split("_tek_ornek_kilidi() is None")[1].split("gunluk.g().info")[0]
    assert "_calisan_ornege_ilet" in bolum, (
        "iletim tek ornek dalindan once denenmiyor")


def test_bozuk_bag_hata_penceresi_acmiyor():
    """S5.16.5: "Anahtar gecersizse bir sey yapilmaz, hata penceresi ACILMAZ."

    Olculmus hata (30 Eylul 2026, kurulu surumde): bozuk bagla ikinci surec
    aciliyor, tek ornek kilidine takiliyor ve "Interlimiter zaten calisiyor"
    penceresini gosteriyordu. Pencere kapatilana kadar surec de AYAKTA kaliyordu
    -- standardin "yeni surec kalmaz" kurali da bozuluyordu.

    "Zaten calisiyor" penceresi exe'ye CIFT TIKLAYAN kullanici icindir.
    """
    import ast
    import pathlib

    kaynak = (pathlib.Path(__file__).resolve().parent.parent / "interlimiter"
              / "main.py").read_text(encoding="utf-8")
    agac = ast.parse(kaynak)
    govde = None
    for dugum in ast.walk(agac):
        if isinstance(dugum, ast.FunctionDef) and dugum.name == "main":
            govde = ast.get_source_segment(kaynak, dugum)
            break
    assert govde
    dal = govde.split("_tek_ornek_kilidi() is None")[1].split("gunluk.kur()")[0]
    assert "_bag_cagrisi_mi()" in dal, (
        "bag cagrisi ayirt edilmiyor: bozuk bag 'zaten calisiyor' penceresi acar")
    # Sessiz cikis, _hata_goster'den ONCE olmali
    assert dal.index("_bag_cagrisi_mi()") < dal.index("_hata_goster"), (
        "hata penceresi bag cagrisindan once gosteriliyor")


def test_bag_cagrisi_anahtardan_bagimsiz_taniniyor(monkeypatch):
    """Sema eslesiyorsa anahtar bozuk olsa da 'bag cagrisi'dir."""
    monkeypatch.setattr(main_modulu.sys, "argv",
                        ["exe", f"{SEMA}://etkinlestir?anahtar=BOZUK"])
    assert main_modulu._bag_cagrisi_mi() is True
    monkeypatch.setattr(main_modulu.sys, "argv", ["exe"])
    assert main_modulu._bag_cagrisi_mi() is False
    monkeypatch.setattr(main_modulu.sys, "argv", ["exe", "gelkansoft-baskaurun://etkinlestir"])
    assert main_modulu._bag_cagrisi_mi() is False


def test_bag_yuvasi_sinyalle_okuyor():
    """`waitForReadyRead` KULLANILMAMALI.

    Olculdu (30 Eylul 2026): ic ice event loop acildiginda veri gelmeden False
    donuyor ve bag SESSIZCE dusuyordu. Sinyalle (readyRead) okumak gerekiyor.
    """
    import ast
    import pathlib

    kaynak = (pathlib.Path(__file__).resolve().parent.parent / "interlimiter"
              / "arayuz" / "ana_pencere.py").read_text(encoding="utf-8")
    agac = ast.parse(kaynak)
    govdeler = []
    for dugum in ast.walk(agac):
        if (isinstance(dugum, ast.FunctionDef)
                and dugum.name in ("_bag_geldi", "_bag_okundu")):
            govdeler.append(ast.get_source_segment(kaynak, dugum) or "")
    assert len(govdeler) == 2, "_bag_geldi / _bag_okundu eksik"
    # KODA bakiliyor, metne degil: bu fonksiyonlarin docstring'i zaten
    # `waitForReadyRead`in neden kullanilmadigini anlatiyor.
    cagrilar = set()
    for govde in govdeler:
        import textwrap

        for dugum in ast.walk(ast.parse(textwrap.dedent(govde))):
            if isinstance(dugum, ast.Attribute):
                cagrilar.add(dugum.attr)
    assert "readyRead" in cagrilar, "sinyalle okunmuyor"
    assert "waitForReadyRead" not in cagrilar, (
        "waitForReadyRead ic ice event loop'ta bagi sessizce dusuruyor")
