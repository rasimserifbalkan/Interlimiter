"""Tepsi menusu §5.14.2: sira dogru mu, pasif satir kaliyor mu?

Standart: "Sag tik: menu, bu sirayla: <Urunu> ac (kalin) · ayirici · Duraklat/
Surdur · ayirici · Ayarlar · Pro'yu al (Pro'da 'Lisans: Pro') · Cikis.
**Uygulanmayan satir kaldirilir, pasif gosterilmez.**"

Olculmus sapma (30 Eylul 2026): ekran goruntusunde "Windows ile baslat" GRI
cikti. Kod incelendi -- urun hatasi degildi: satir yalnizca isci `schtasks
/query`'yi bitirene kadar pasif duruyor, sonra etkinlesiyor. Goruntu erken
cekilmisti. Ama "sonra etkinlesiyor" bir REFAKTORLE kolayca bozulabilir
(ornegin `setEnabled(True)` hata dalinin disina alinirsa satir kalici pasif
kalir ve standardi ihlal eder), o yuzden burada kilitleniyor.

Qt kurulmuyor: iki degismez `ast` ile saglaniyor, hizli ve ekransiz.
"""
import ast
import pathlib

KOK = pathlib.Path(__file__).resolve().parent.parent
ANA_PENCERE = KOK / "interlimiter" / "arayuz" / "ana_pencere.py"
ISCI = KOK / "interlimiter" / "arayuz" / "isci.py"


def _fonksiyon(yol: pathlib.Path, ad: str) -> ast.FunctionDef:
    agac = ast.parse(yol.read_text(encoding="utf-8"))
    for dugum in ast.walk(agac):
        if isinstance(dugum, ast.FunctionDef) and dugum.name == ad:
            return dugum
    raise AssertionError(f"{yol.name}: {ad} bulunamadi")


def test_baslangic_satiri_her_durumda_etkinlesiyor():
    """`setEnabled(True)` KOSULSUZ olmali: hata gelse de satir pasif kalmamali."""
    fn = _fonksiyon(ANA_PENCERE, "_baslangic_durumu_geldi")
    ust_duzey = [d for d in fn.body if isinstance(d, ast.Expr)]
    bulundu = False
    for d in ust_duzey:
        c = d.value
        if (isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                and c.func.attr == "setEnabled"
                and c.args and isinstance(c.args[0], ast.Constant)
                and c.args[0].value is True):
            bulundu = True
    assert bulundu, (
        "_baslangic_durumu_geldi icinde kosulsuz setEnabled(True) yok: "
        "hata dalinda satir kalici PASIF kalir (S5.14.2 'pasif gosterilmez')")


def test_isci_istisnada_da_geri_cagriyi_tetikliyor():
    """Geri cagri tetiklenmezse satir sonsuza kadar pasif kalirdi."""
    fn = _fonksiyon(ISCI, "run")
    deneme = [d for d in fn.body if isinstance(d, ast.Try)]
    assert deneme, "isci._Is.run try/except kullanmiyor"
    assert deneme[0].handlers, "istisna yakalanmiyor"
    # `_bildir` cagrisi try blogunun DISINDA olmali: ikisinde de calissin.
    sonrasi = fn.body[fn.body.index(deneme[0]) + 1:]
    metin = ast.dump(ast.Module(body=sonrasi, type_ignores=[]))
    assert "_bildir" in metin, (
        "geri cagri try blogunun icinde: istisnada tetiklenmeyebilir")


def test_tepsi_menusunde_pro_satiri_ayarlar_ile_cikis_arasinda():
    """S5.14.2 sirasi: ... Ayarlar · Pro satiri · ayirici · Cikis."""
    kaynak = ANA_PENCERE.read_text(encoding="utf-8")
    govde = kaynak.split("def _tepsiyi_kur")[1].split("\n    def ")[0]
    for parca in ("eylem_baslangic", "eylem_tepsi_pro", "tepsi.cikis"):
        assert parca in govde, f"tepsi menusunde {parca} yok"
    assert (govde.index("eylem_baslangic") < govde.index("eylem_tepsi_pro")
            < govde.index("tepsi.cikis")), "Pro satiri Ayarlar ile Cikis arasinda degil"


def test_pro_satiri_bildirim_tetiklemiyor():
    """S5.16.4: bildirimle teklif ASLA. Pro satiri yalnizca sayfa acar."""
    kaynak = ANA_PENCERE.read_text(encoding="utf-8")
    govde = kaynak.split("def _tepsiden_pro")[1].split("\n    def ")[0]
    for yasak in ("showMessage", "tepsi.show", "QMessageBox"):
        assert yasak not in govde, f"Pro satiri {yasak} cagiriyor"
