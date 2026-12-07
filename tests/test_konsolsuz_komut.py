"""Konsolsuz surecte dis komut calistirmak: stdin devralinmaz.

Olculmus hata (30 Eylul 2026, kullanici bildirdi): kurulu programda
"Windows ile baslat" calismiyordu. Gunluk:

    gorev alt=/create istisna=OSError win=6 errno=9

win=6 ERROR_INVALID_HANDLE, errno=9 EBADF. Sebep: exe
`--windows-console-mode=attach` ile derleniyor (konsol ACMIYOR) ve kurulum onu
`runhidden` ile calistiriyor. Boyle bir surecte devralinan stdin tutamaci
gecersiz; `subprocess.run(capture_output=True)` stdout/stderr icin boru aciyor
ama STDIN'i devraliyor ve patliyor.

Neden ciddi: ayni desen `guvenlik_duvari._netsh` icinde de vardi. Kaldirma
sirasinda `--kurallari-temizle` yine `runhidden` ile calisiyor; netsh patlasaydi
kullanicinin engelledigi programlar ENGELLI KALIR ve onlari geri acacak arayuz
de silinmis olurdu.

Duzeltme: `stdin=subprocess.DEVNULL`.
"""
import ast
import pathlib

KOK = pathlib.Path(__file__).resolve().parent.parent
SISTEM = KOK / "interlimiter" / "sistem"

#: Konsolsuz surecten cagrilabilen dis komut sarmalayicilari
SARMALAYICILAR = (
    ("otomatik_baslat.py", "_schtasks", "schtasks: kurulumda --baslangici-kur"),
    ("guvenlik_duvari.py", "_netsh", "netsh: kaldirmada --kurallari-temizle"),
)


def _fonksiyon(yol: pathlib.Path, ad: str) -> ast.FunctionDef:
    agac = ast.parse(yol.read_text(encoding="utf-8"))
    for dugum in ast.walk(agac):
        if isinstance(dugum, ast.FunctionDef) and dugum.name == ad:
            return dugum
    raise AssertionError(f"{yol.name}: {ad} yok")


def test_dis_komutlar_stdin_devralmiyor():
    eksik = []
    for dosya, fn_adi, neden in SARMALAYICILAR:
        fn = _fonksiyon(SISTEM / dosya, fn_adi)
        bulundu = False
        for dugum in ast.walk(fn):
            if not isinstance(dugum, ast.Call):
                continue
            for anahtar in dugum.keywords:
                if anahtar.arg != "stdin":
                    continue
                d = anahtar.value
                if (isinstance(d, ast.Attribute) and d.attr == "DEVNULL") or (
                        isinstance(d, ast.Constant) and d.value is None):
                    bulundu = True
        if not bulundu:
            eksik.append(f"{dosya}:{fn_adi} ({neden})")
    assert not eksik, (
        "stdin=subprocess.DEVNULL yok -- konsolsuz surecte OSError "
        "win=6/errno=9 ile patlar: " + ", ".join(eksik))


def test_dis_komut_hatalari_kodu_gunluge_yaziyor():
    """"istisna=OSError" tek basina teshis ettirmiyordu; kod da yazilmali.

    Kullanicinin gunlugunde gunlerce bu satir vardi ve sebebi bilinmiyordu.
    winerror/errno kullanici icerigi degil, teknik kod (S5.6'ya uygun).
    """
    for dosya, fn_adi, _ in SARMALAYICILAR:
        kaynak = (SISTEM / dosya).read_text(encoding="utf-8")
        govde = kaynak.split(f"def {fn_adi}")[1].split("\ndef ")[0]
        assert "winerror" in govde and "errno" in govde, (
            f"{dosya}:{fn_adi} istisna kodunu gunluge yazmiyor")
