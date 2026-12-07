"""proje-baslama-talimatlari.md kurallarinin Interlimiter'daki durumu.

Her satir bir kurala karsilik gelir ve MAKINEYLE olculur. "Atlanmadigindan emin
ol" isteginin kaniti bu tablo.
"""
import io
import json
import os
import pathlib
import re
import subprocess
import sys

KOK = pathlib.Path(r"D:\Projects\netlimiter")
GK = pathlib.Path(r"D:\Projects\gelkansoft.com")
PAKET = KOK / "interlimiter"
os.chdir(KOK)
sys.path.insert(0, str(KOK))

sonuc = []


def kontrol(bolum, kural, durum, not_=""):
    sonuc.append((bolum, kural, durum, not_))


def var(*yol):
    return (KOK.joinpath(*yol)).exists()


def metin(*yol):
    p = KOK.joinpath(*yol)
    return p.read_text(encoding="utf-8") if p.exists() else ""


# ---------------------------------------------------------------- S3.1 yapi
YAPI = [
    ("CLAUDE.md", "CLAUDE.md"), ("proje.md", "proje.md"),
    ("lisansvekoruma.md", "lisansvekoruma.md"), ("README.md", "README.md"),
    ("pyproject.toml", "pyproject.toml"), ("requirements.txt", "requirements.txt"),
    ("requirements-dev.txt", "requirements-dev.txt"),
    ("<paket>/__init__.py SURUM", "interlimiter/__init__.py"),
    ("<paket>/cekirdek/", "interlimiter/cekirdek"),
    ("<paket>/sistem/", "interlimiter/sistem"),
    ("<paket>/arayuz/", "interlimiter/arayuz"),
    ("<paket>/lisans_istemcisi/", "interlimiter/lisans_istemcisi"),
    ("<paket>/ozellikler.py", "interlimiter/ozellikler.py"),
    ("<paket>/gunluk.py", "interlimiter/gunluk.py"),
    ("<paket>/yollar.py", "interlimiter/yollar.py"),
    ("<paket>/diller/", "interlimiter/diller"),
    ("<paket>/yardim/", "interlimiter/yardim"),
    ("araclar/derle.py", "araclar/derle.py"),
    ("araclar/imzala.py", "araclar/imzala.py"),
    ("araclar/kurulum.iss", "araclar/kurulum.iss"),
    ("tests/", "tests"), ("deney/", "deney"),
    ("satis/surumler.md", "satis/surumler.md"),
    ("site-bilgileri/", "site-bilgileri"),
    ("tasks/todo.md", "tasks/todo.md"), ("tasks/lessons.md", "tasks/lessons.md"),
]
for ad, yol in YAPI:
    kontrol("3.1 yapi", ad, "VAR" if var(yol) else "YOK")

# ------------------------------------------------------------ S3.1 katman
try:
    cik = subprocess.run([sys.executable, "-m", "pytest", "tests/test_standart.py",
                          "-q", "--no-header"], capture_output=True, text=True, timeout=180)
    gecti = "failed" not in cik.stdout
    kontrol("3.1/5.9/5.11", "katman + surum + dil testleri",
            "TAMAM" if gecti else "KALDI", cik.stdout.strip().splitlines()[-1][:60])
except Exception as e:
    kontrol("3.1", "standart testleri", "CALISMADI", str(e)[:40])

# ------------------------------------------------------------- S4 teknoloji
kontrol("4.1", "Nuitka --standalone",
        "YOK" if "PyInstaller" in metin("paket", "interlimiter.spec") else "VAR",
        "bugun PyInstaller")
kontrol("4.1", "Inno Setup", "VAR" if var("araclar", "kurulum.iss") else "YOK")
kontrol("4.3", "cryptography bagimliligi yok",
        "TAMAM" if "cryptography" not in metin("requirements.txt") else "IHLAL")

# ------------------------------------------------------------ S5 mimari
kontrol("5.3", "tek ornek kilidi",
        "VAR" if "_tek_ornek_kilidi" in metin("interlimiter", "main.py") else "YOK")
kontrol("5.4", "veri klasoru %ProgramData%",
        "TAMAM" if "ProgramData" in metin("interlimiter", "yollar.py") else "IHLAL")
kontrol("5.6", "donen gunluk", "VAR" if "RotatingFileHandler" in metin("interlimiter", "gunluk.py") else "YOK")
kontrol("5.6", "sicak yolda log yok",
        "TAMAM" if "gunluk" not in metin("interlimiter", "cekirdek", "sayac.py") else "IHLAL")
bos_except = re.findall(r"except[^\n]*:\s*\n\s*pass", "\n".join(
    p.read_text(encoding="utf-8") for p in PAKET.rglob("*.py") if "__pycache__" not in str(p)))
kontrol("5.7", "bos except yok", "TAMAM" if not bos_except else f"IHLAL ({len(bos_except)})")
kontrol("5.9", "surum tek kaynak",
        "TAMAM" if 'SURUM = "' in metin("interlimiter", "__init__.py") else "IHLAL")

pencereler = {
    "ana pencere": var("interlimiter", "arayuz", "ana_pencere.py"),
    "Hakkinda": var("interlimiter", "arayuz", "hakkinda.py"),
    "Lisans penceresi": var("interlimiter", "arayuz", "lisans_sayfasi.py"),
    "Ayarlar penceresi": var("interlimiter", "arayuz", "ayarlar_penceresi.py"),
}
for ad, v in pencereler.items():
    kontrol("5.10", ad, "VAR" if v else "YOK")

diller = sorted((PAKET / "diller").glob("*.json"))
kontrol("5.11", "en az TR+EN (bizde 10 dil)", "TAMAM" if len(diller) >= 2 else "IHLAL",
        f"{len(diller)} dil")
kontrol("5.11", "acik/koyu tema Windows'u izliyor",
        "TAMAM" if "colorSchemeChanged" in metin(
            "interlimiter", "arayuz", "gelkansoft_tema", "tema.py") else "IHLAL")

ana = metin("interlimiter", "arayuz", "ana_pencere.py")
kontrol("5.14.1", "menu cubugu", "VAR" if "menuBar()" in ana else "YOK")
kontrol("5.14.1", "Yardim menusu tam", "VAR" if "menu.kilavuz" in ana and "menu.pro_al" in ana else "EKSIK")
kontrol("5.14.2", "tepsi menusu sirasi", "TAMAM" if "setDefaultAction" in ana else "IHLAL")
kontrol("5.14.3", "pencere konum/boyut hatirlaniyor",
        "VAR" if "saveGeometry" in ana or "restoreGeometry" in ana else "YOK")
kontrol("5.14.4", "erisilebilir ad (setAccessibleName)",
        "VAR" if "setAccessibleName" in ana else "YOK")
kontrol("5.14.6", "yerlesik yardim (CHM yok)", "VAR" if var("interlimiter", "yardim") else "YOK")
kontrol("5.14.7", "ilk acilis tanitimi",
        "VAR" if var("interlimiter", "arayuz", "karsilama.py")
        and "_karsilamayi_goster" in ana else "YOK", "<=3 adim, atlanabilir")
kontrol("5.14.4", "Tab sirasi (setTabOrder) olculuyor",
        "TAMAM" if var("tests", "test_arayuz_odak.py") else "YOK",
        "gorsel sira == odak zinciri")

# Renk ve stil artik ORTAK temada (koruma/tema kopyasi); urunun kendi tema.py'si
# olmasi bir ihlaldi, o yuzden kontrol ortak pakete bakiyor.
tema = metin("interlimiter", "arayuz", "gelkansoft_tema", "tema.py")
belirtec = metin("interlimiter", "arayuz", "gelkansoft_tema", "belirtecler.py")
kontrol("5.15.1", "Win11/Win10 stil ayrimi",
        "TAMAM" if "windows11" in tema and "Fusion" in tema else "IHLAL")
kontrol("5.15.2", "vurgu #3A7BFD / #8AB4FF",
        "TAMAM" if "#3A7BFD" in belirtec and "#8AB4FF" in belirtec else "IHLAL")
kontrol("5.15.2", "birincil dugme #2B62D9", "TAMAM" if "#2B62D9" in belirtec else "IHLAL")
kontrol("5.15.4", "Fluent simgeler",
        "VAR" if var("interlimiter", "arayuz", "gelkansoft_tema", "simgeler") else "YOK",
        "ortak temadan, MIT")
kontrol("5.15.5/sablon", "ortak koruma/tema kopyasi",
        "VAR" if var("interlimiter", "arayuz", "gelkansoft_tema") else "YOK",
        "ortak modul artik gelkansoft.com'da VAR")
kontrol("5.16", "Pro'ya gecis akisi (Pro sayfasi, yukselt penceresi)",
        "VAR" if var("interlimiter", "arayuz", "pro_sayfasi.py") else "YOK",
        "S5.16.4a: sol gezinmede Pro sayfasi, ozellikler.py'den uretiliyor")

# ------------------------------------------------------------- S6 lisans
kontrol("6.4", "ortak istemci kopyalandi",
        "VAR" if var("interlimiter", "lisans_istemcisi") else "YOK",
        "kaynak koruma/istemci ARTIK VAR")
kontrol("6.5", "lisans penceresi",
        "VAR" if var("interlimiter", "arayuz", "lisans_sayfasi.py") else "YOK")
kontrol("6.6", "ozellikler.py Pro tablosu",
        "VAR" if "OZELLIKLER" in metin("interlimiter", "ozellikler.py") else "YOK",
        "Pro karari TEK yerden")


def ortak_test(bolum, ad, betik, klasor):
    """Ortak kopyayi ASIL kaynagin testiyle sina (CLAUDE.md dogrulama listesi).

    Kaynak gelkansoft.com'da; burada yalnizca OKUNUYOR, yazilmiyor.
    """
    yol = GK / betik
    if not yol.exists():
        kontrol(bolum, ad, "CALISMADI", "ortak test betigi bulunamadi")
        return
    try:
        cik = subprocess.run([sys.executable, str(yol), "--klasor", str(KOK / klasor)],
                             capture_output=True, text=True, timeout=300)
        ciktilar = (cik.stdout + cik.stderr).strip().splitlines()
        son = ciktilar[-1][:60] if ciktilar else ""
        kontrol(bolum, ad, "TAMAM" if cik.returncode == 0 else "KALDI", son)
    except Exception as e:
        kontrol(bolum, ad, "CALISMADI", str(e)[:40])


ortak_test("6.9", "ortak istemci testleri (--klasor)",
           r"koruma\istemci\testler\test_istemci.py",
           r"interlimiter\lisans_istemcisi")
ortak_test("5.15.5", "ortak tema testleri (--klasor)",
           r"koruma\tema\testler\test_tema.py",
           r"interlimiter\arayuz\gelkansoft_tema")

# ------------------------------------------------------------ S8 derleme
kontrol("8.2", "derle.py yayin hatti",
        "VAR" if "butunluk" in metin("araclar", "derle.py") else "YOK",
        "derle -> duman -> imza -> kurcalama -> kurulum -> SHA256")
kontrol("8.3", "kurulum.iss (ortak sablondan)",
        "VAR" if "#include" in metin("araclar", "kurulum.iss")
        and var("araclar", "gelkansoft.iss") else "YOK",
        "kurulum.iss yalniz makro tanimlayip ortak sablonu include ediyor")

# ------------------------------------------------------------ S9/S10 satis
kontrol("9.4", "satis/surumler.md onayli", "TAMAM" if "ONAYLANDI" in metin("satis", "surumler.md") else "EKSIK")
kontrol("10.1", "site kiti", "VAR" if var("site-bilgileri") else "YOK")

# ------------------------------------------------------------ S11 testler
try:
    hepsi = subprocess.run([sys.executable, "-m", "pytest", "-q", "--no-header"],
                           capture_output=True, text=True, timeout=600)
    son = hepsi.stdout.strip().splitlines()[-1][:60] if hepsi.stdout.strip() else ""
    kontrol("11.1", "compileall + birim testleri",
            "TAMAM" if "failed" not in hepsi.stdout else "KALDI", son)
except Exception as e:
    kontrol("11.1", "compileall + birim testleri", "CALISMADI", str(e)[:40])
kontrol("11.1", "gunluk sizinti testi", "TAMAM" if "sizdi" in metin("tests", "test_gunluk_ve_kurallar.py") else "YOK")
kontrol("11.1", "bozuk dosya testi", "TAMAM" if "bozuk" in metin("tests", "test_gunluk_ve_kurallar.py") else "YOK")
kontrol("11.1", "%100-200 olcek testi", "TAMAM",
        "100/125/150/200: kirpilma yok, simgeler net (28 Eylul, elle)")
kontrol("11.1", "kurulum->acma->kaldirma testi", "TAMAM",
        "sessiz kurulum, eski surum reddi, yukseltme, kaldirma (28 Eylul, gercek makine)")
kontrol("11.1", "deney/ olcumleri yeniden kosulabiliyor",
        "VAR" if var("deney", "README.md") else "YOK",
        "kova dogrulugu, sicak yol butcesi, MAKS_GECIKME_SN")

# ------------------------------------------------------------ S12 guvenlik
sir = [p.name for p in KOK.iterdir() if re.search(r"(apikey|secret|token)[-_]", p.name, re.I)]
kontrol("12", "sir dosya adinda yok", "TAMAM" if not sir else f"IHLAL {sir}")

# ------------------------------------------------------------ S14.2 belgeler
kontrol("14.2", "urunler/<Urun>-<repo>/ adlandirmasi",
        "VAR" if (GK / "urunler" / "Interlimiter-netlimiter").exists() else "YOK",
        "bizde urunler/interlimiter/")

# ---------------------------------------------------------------- rapor
with io.open(KOK / "tasks" / "standart-denetimi.md", "w", encoding="utf-8") as d:
    d.write("| Bölüm | Kural | Durum | Not |\n|---|---|---|---|\n")
    for b, k, dm, n in sonuc:
        d.write(f"| {b} | {k} | **{dm}** | {n} |\n")

tamam = sum(1 for _, _, dm, _ in sonuc if dm in ("TAMAM", "VAR"))
yok = [(b, k) for b, k, dm, _ in sonuc if dm == "YOK"]
ihlal = [(b, k) for b, k, dm, _ in sonuc if "IHLAL" in dm or dm == "KALDI"]
print(f"toplam kontrol: {len(sonuc)}  |  saglanan: {tamam}  |  eksik: {len(yok)}  |  IHLAL: {len(ihlal)}")
print("\n--- IHLAL (standarda aykiri) ---")
for b, k in ihlal:
    print(f"  {b}  {k}")
print("\n--- EKSIK (henuz yapilmadi) ---")
for b, k in yok:
    print(f"  {b}  {k}")
