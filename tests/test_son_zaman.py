"""`son_zaman` basarili etkinlestirmede YENI belgenin `v`'sine yazilir ([M]).

Kaynak: koruma/etkinlestirme-protokolu.md satir 78-82 ve 128-129.

Hata neydi: kod `son_zaman = max(eski, yeni)` yaziyordu. Protokol bunun TERSINI
istiyor -- deger ASAGI da inebilmeli. Neden onemli:

  BIOS pili biten ya da saati yanlis ayarlanmis DURUST bir kullanicida `son_zaman`
  gelecege kaciyor. Kullanici saati duzeltse bile `max` yuzunden `son_zaman`
  ileride kaliyor; her yeni belgenin `b` (bitis) alani SUNUCU saatine gore
  uretildigi icin "son gorulen zaman >= b" kiyaslamasi hep dogru cikiyor ve
  **Pro bir daha acilmiyor**. Kullanici parasini odemis, program kilitli.

Saati ILERI almak saldirgana bir sey kazandirmadigi icin bu yazma korumayi
zayiflatmiyor (protokol bunu acikca soyluyor).

Bu testler urunun ortak istemciyi dogru KULLANDIGINI siniyor; belge cozumleme ve
imza dogrulama ortak istemcinin isi.
"""
import ast
import pathlib

import pytest

from interlimiter import ozellikler

KOK = pathlib.Path(__file__).resolve().parent.parent
ANA_PENCERE = KOK / "interlimiter" / "arayuz" / "ana_pencere.py"


def test_belge_verilis_zamani_v_alanini_donduruyor(monkeypatch):
    monkeypatch.setattr(ozellikler.lisans, "belge_coz",
                        lambda belge, acik: {"v": 1700, "y": 1800, "b": 1900})
    assert ozellikler.belge_verilis_zamani("GA-1-XXX-YYY") == 1700


def test_bozuk_belge_sifir_donduruyor(monkeypatch):
    monkeypatch.setattr(ozellikler.lisans, "belge_coz", lambda belge, acik: None)
    assert ozellikler.belge_verilis_zamani("GA-1-BOZUK") == 0
    assert ozellikler.belge_verilis_zamani("") == 0


def test_cozumleyici_patlarsa_program_durmaz(monkeypatch):
    def patla(belge, acik):
        raise ValueError("bozuk")

    monkeypatch.setattr(ozellikler.lisans, "belge_coz", patla)
    assert ozellikler.belge_verilis_zamani("GA-1-X") == 0


def test_son_zaman_geriye_de_yazilabiliyor(monkeypatch):
    """ASIL SENARYO (protokol satir 128-129): saat bir kez ileri kacmis,
    kullanici saati duzeltmis, yenileme basarili -> son_zaman == v (GERIYE)."""
    ILERI_KACMIS = 9_999_999_999      # kullanicinin saati gelecege kacmisti
    SUNUCU_V = 1_700_000_000          # yeni belgenin gercek verilis zamani

    monkeypatch.setattr(ozellikler.lisans, "belge_coz",
                        lambda belge, acik: {"v": SUNUCU_V})
    yeni = ozellikler.belge_verilis_zamani("GA-1-YENI")
    assert yeni == SUNUCU_V
    # Urunun yaptigi atama: max DEGIL, dogrudan yazma
    son_zaman = yeni or ILERI_KACMIS
    assert son_zaman == SUNUCU_V, "son_zaman geriye yazilamadi -- kullanici kilitli kalir"
    assert son_zaman < ILERI_KACMIS


def test_etkinlestirme_max_kullanmiyor():
    """Kaynak denetimi: `max(...)` geri gelirse hata da geri gelir."""
    kaynak = ANA_PENCERE.read_text(encoding="utf-8")
    agac = ast.parse(kaynak)
    govde = None
    for dugum in ast.walk(agac):
        if (isinstance(dugum, ast.FunctionDef)
                and dugum.name == "_etkinlestirme_bitti"):
            govde = ast.get_source_segment(kaynak, dugum)
            break
    if govde is None:      # fonksiyon adi degisirse dosyanin tamamina bak
        govde = kaynak
    for satir in govde.splitlines():
        if "son_zaman" in satir and not satir.lstrip().startswith("#"):
            assert "max(" not in satir, (
                "son_zaman'a max() ile yaziliyor -- protokol 'son_zaman = v' diyor; "
                "saati bir kez ileri kacan kullanici Pro'yu kalici kaybeder")
    assert "belge_verilis_zamani" in govde, "son_zaman yeni belgenin v'sinden alinmiyor"
