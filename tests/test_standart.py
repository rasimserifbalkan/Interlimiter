"""Gelkansoft standardinin bu uruntte dogrulanabilir kurallari.

Her test bir talimat maddesine karsilik gelir; kirilirsa standarttan sapilmistir.
"""
import ast
import json
import pathlib
import re

KOK = pathlib.Path(__file__).resolve().parent.parent
PAKET = KOK / "interlimiter"
# gelkansoft.com'dan DEGISTIRILMEDEN kopyalanan ortak paketler (S5.15.5, S6.4):
# urun kurallariyla (surum tek kaynak, sabit renk yasagi) olculmezler; her birinin
# asil kopyayla birebir ayni oldugunu sinayan kendi testi var.
ORTAK_TEMA = PAKET / "arayuz" / "gelkansoft_tema"
ORTAK_TEMA_KAYNAK = pathlib.Path(r"D:\Projects\gelkansoft.com\koruma\tema\gelkansoft_tema")
ORTAK_ISTEMCI = PAKET / "lisans_istemcisi"
ORTAK_ISTEMCI_KAYNAK = pathlib.Path(r"D:\Projects\gelkansoft.com\koruma\istemci\lisans_istemcisi")
# Ortak istemcinin urune ozgu TEK dosyasi; bu bize ait, ortak kopyaya dahil degil.
URUN_AYARI = "urun_ayari.py"


def urun_dosyalari():
    """Bu urunun yazdigi .py dosyalari: onbellek ve ortak kopyalar haric."""
    for yol in PAKET.rglob("*.py"):
        if "__pycache__" in yol.parts:
            continue
        if ORTAK_TEMA in yol.parents:
            continue
        if ORTAK_ISTEMCI in yol.parents and yol.name != URUN_AYARI:
            continue
        yield yol


# ------------------------------------------------- S3.1 katman kurali

def _modul_importlari(yol: pathlib.Path) -> set[str]:
    agac = ast.parse(yol.read_text(encoding="utf-8"))
    adlar = set()
    for dugum in ast.walk(agac):
        if isinstance(dugum, ast.Import):
            adlar.update(a.name.split(".")[0] for a in dugum.names)
        elif isinstance(dugum, ast.ImportFrom) and dugum.module:
            adlar.add(dugum.module.split(".")[0])
            if dugum.level:  # goreli import: from ..sistem import x
                adlar.update(a.name for a in dugum.names)
    return adlar


def test_cekirdek_saf_python():
    """S3.1: cekirdek/ Qt, ag, kayit defteri ICERMEZ; testsiz calisabilmeli."""
    yasak = {"PySide6", "pydivert", "psutil", "subprocess", "winreg", "ctypes"}
    for yol in (PAKET / "cekirdek").glob("*.py"):
        ortak = _modul_importlari(yol) & yasak
        assert not ortak, f"{yol.name} yasak modul ice aktariyor: {ortak}"


def test_cekirdek_sistemi_ice_aktarmiyor():
    """S3.1: asagidaki katman yukaridakini ice aktarmaz."""
    for yol in (PAKET / "cekirdek").glob("*.py"):
        metin = yol.read_text(encoding="utf-8")
        assert "sistem" not in _modul_importlari(yol), yol.name
        assert "from ..arayuz" not in metin and "from .arayuz" not in metin, yol.name


def test_sistem_arayuzu_ice_aktarmiyor():
    for yol in (PAKET / "sistem").glob("*.py"):
        metin = yol.read_text(encoding="utf-8")
        assert "arayuz" not in _modul_importlari(yol), yol.name
        assert "PySide6" not in metin, yol.name


# ------------------------------------------------- S5.9 surum tek kaynak

def test_surum_tek_kaynak():
    """S5.9: surum yalniz interlimiter/__init__.py icinde tanimlanir."""
    from interlimiter import SURUM

    assert re.fullmatch(r"\d+\.\d+\.\d+", SURUM), SURUM
    tanim = 0
    for yol in urun_dosyalari():
        tanim += len(re.findall(r"^SURUM = ", yol.read_text(encoding="utf-8"), re.M))
    assert tanim == 1, f"SURUM {tanim} yerde tanimli, 1 olmali"


def _dil_dosyalari():
    return sorted((PAKET / "diller").glob("*.json"))


def test_dil_anahtar_kumeleri():
    """S5.11 (28 Eylul 2026'da guncellendi): TR + EN zorunlu ve TAM; diger diller
    istege bagli, eksik anahtar Ingilizceye duser, FAZLA anahtar yasak.

    Bu once bir [S] sapmasiydi ve gelkansoft.com'a bildirilmisti; standart ayni gun
    bu yonde guncellendi, yani artik kuralin kendisi bu.

    Iki sey korunuyor: TR ile EN birbirinin AYNISI olmali (biri eksik kalirsa geri
    dusulecek dil de eksik olur), ve fazla anahtar olmamali -- fazla anahtar silinmis
    bir metnin unutulmus cevirisi demektir.
    """
    kumeler = {y.stem: set(json.loads(y.read_text(encoding="utf-8")))
               for y in _dil_dosyalari()}
    assert len(kumeler) == 10, sorted(kumeler)
    assert kumeler["tr"] == kumeler["en"], (
        f"tr/en farkli: yalniz tr'de={kumeler['tr'] - kumeler['en']} "
        f"yalniz en'de={kumeler['en'] - kumeler['tr']}")
    for kod, k in kumeler.items():
        fazla = k - kumeler["tr"]
        assert not fazla, f"{kod}: TR'de olmayan anahtar (silinmis metnin artigi?) {fazla}"


def test_dil_yer_tutuculari_ayni():
    """Ayni anahtarin yer tutuculari her dilde ayni olmali, yoksa bicimleme patlar."""
    veri = {y.stem: json.loads(y.read_text(encoding="utf-8")) for y in _dil_dosyalari()}
    desen = re.compile(r"\{(\w+)\}")
    for anahtar, tr_deger in veri["tr"].items():
        beklenen = set(desen.findall(str(tr_deger)))
        for kod, sozluk in veri.items():
            if anahtar not in sozluk:
                continue   # o dilde yok: Ingilizceye dusecek (bkz. test_dil_anahtar_kumeleri)
            assert set(desen.findall(str(sozluk[anahtar]))) == beklenen, (kod, anahtar)


def test_kullanilan_anahtarlar_dil_dosyasinda_var():
    """Kodda `D("...")` ile cagrilan her sabit anahtar tr.json'da olmali.

    Sebep olculmus bir hata: Ayarlar penceresinin ucuncu bolumu ekranda
    "ayarlar.baslangic" diye HAM ANAHTAR gorunuyordu. Mevcut testler bunu
    yakalayamiyordu, cunku hepsi tr/en esitligine bakiyor -- anahtar iki dosyada
    da yoktu. Ekran goruntusu alinca cikti.

    Dinamik anahtarlar (`D("durum." + kod)`) elenir: onek ile biten eslesmeler.
    """
    tr = json.loads((PAKET / "diller" / "tr.json").read_text(encoding="utf-8"))
    desen = re.compile(r'D\(\s*"([a-z0-9_.]+)"')
    eksik = {}
    for yol in urun_dosyalari():
        for m in desen.finditer(yol.read_text(encoding="utf-8")):
            anahtar = m.group(1)
            if anahtar.endswith(".") or "." not in anahtar:
                continue          # dinamik onek ya da ornek/belge metni
            if anahtar not in tr:
                eksik.setdefault(anahtar, []).append(yol.name)
    assert not eksik, f"dil dosyasinda olmayan anahtarlar: {eksik}"


def test_dil_degerleri_bos_degil():
    for y in _dil_dosyalari():
        for anahtar, deger in json.loads(y.read_text(encoding="utf-8")).items():
            assert str(deger).strip(), f"{y.name}: {anahtar} bos"


# ------------------------------------------------- S5.12 telemetri yok

def test_telemetri_yok():
    """S1-5 / S5.12: urunun kendi isi disinda ag yok; analitik/rapor SDK'si yok."""
    # Kapsam urun dosyalari: S5.12 "urunun kendi isi disindaki TEK ag trafigi
    # lisanstir" diyor, yani ortak lisans istemcisindeki urlopen mesru. Testin
    # anlami da bu: ag cagrisi ortak istemcinin DISINDA gecerse ihlal.
    yasak = ("google-analytics", "sentry_sdk", "mixpanel", "requests.post(",
             "urllib.request.urlopen", "http.client", "socket.create_connection")
    for yol in urun_dosyalari():
        metin = yol.read_text(encoding="utf-8")
        for kelime in yasak:
            assert kelime not in metin, f"{yol.name}: {kelime}"


# ------------------------------------------------- yol anahtari kararliligi

def test_yol_anahtari_bicimi_degismedi():
    """kurallar.json anahtari bu hesaba bagli; degisirse kullanicinin kurallari
    bulunamaz hale gelir."""
    from interlimiter.yollar import yol_anahtari

    assert yol_anahtari(r"C:\Program Files\X\a.EXE") == r"c:\program files\x\a.exe"
    assert yol_anahtari(r"C:\A\..\B\c.exe") == r"c:\b\c.exe"


# ------------------------------------------------- S5.7 hata yutulmaz

def test_bos_except_yok():
    """S5.7: 'Bos except yazilmaz; hata yutulmaz.'

    `except ...: pass` hatayi gorunmez kilar. Kabul edilen iki yol var:
    gunluge yazmak ya da (sicak yolda) sayip saglik() ile disari vermek.
    """
    import re

    desen = re.compile(r"except[^\n]*:\s*\n\s*pass")
    bulunan = []
    for yol in PAKET.rglob("*.py"):
        if "__pycache__" in str(yol):
            continue
        metin = yol.read_text(encoding="utf-8")
        for eslesme in desen.finditer(metin):
            satir = metin[:eslesme.start()].count("\n") + 1
            bulunan.append(f"{yol.name}:{satir}")
    assert not bulunan, "bos except: " + ", ".join(bulunan)


def test_sicak_yolda_log_yok():
    """Paket basina calisan kodda log/string bicimleme olmaz (~99 us butce)."""
    sicak = (PAKET / "cekirdek" / "sayac.py").read_text(encoding="utf-8")
    assert "gunluk" not in sicak
    motor = (PAKET / "sistem" / "motor.py").read_text(encoding="utf-8")
    dongu = motor[motor.index("def _paketleri_isle"):]
    dongu = dongu[:dongu.index("\n    def ", 10)] if "\n    def " in dongu[10:] else dongu
    assert "gunluk" not in dongu, "sicak dongude gunluk cagrisi var"


# ------------------------------------------------- S5.15 gorsel tasarim standardi

def test_yerel_tema_modulu_yok():
    """S5.15.5: "Urun kendi tema.py'sini yazmaz" -- gorsel dil ortak paketten gelir."""
    assert not (PAKET / "arayuz" / "tema.py").exists(), (
        "arayuz/tema.py geri gelmis: gorsel belirtecler ortak gelkansoft_tema "
        "paketinden okunur, urun kendi tema modulunu yazmaz (S5.15.5)"
    )
    assert (ORTAK_TEMA / "belirtecler.py").exists(), "ortak tema kopyasi eksik"


def test_ortak_tema_kopyasi_degistirilmemis():
    """S5.15.5: ortak paket DEGISTIRILMEDEN kopyalanir, yerel yama yasak."""
    if not ORTAK_TEMA_KAYNAK.is_dir():
        import pytest

        pytest.skip("asil kopya bu makinede yok (gelkansoft.com deposu)")
    fark = []
    for kaynak in ORTAK_TEMA_KAYNAK.rglob("*"):
        if not kaynak.is_file() or "__pycache__" in kaynak.parts:
            continue
        bizdeki = ORTAK_TEMA / kaynak.relative_to(ORTAK_TEMA_KAYNAK)
        if not bizdeki.exists():
            fark.append(f"eksik: {bizdeki.name}")
        elif bizdeki.read_bytes() != kaynak.read_bytes():
            fark.append(f"degismis: {bizdeki.name}")
    assert not fark, "ortak tema kopyasi asil kopyadan sapmis: " + ", ".join(fark)


def test_sabit_renk_yok():
    """S5.15.6: "Renkler yalniz tema.py'den; kodda sabit renk yok"."""
    desen = re.compile(r"[\"']#[0-9A-Fa-f]{3,8}[\"']")
    bulunan = []
    for yol in urun_dosyalari():
        metin = yol.read_text(encoding="utf-8")
        for eslesme in desen.finditer(metin):
            satir = metin[:eslesme.start()].count("\n") + 1
            bulunan.append(f"{yol.name}:{satir} {eslesme.group()}")
    assert not bulunan, (
        "sabit renk: " + ", ".join(bulunan)
        + " -- renk etkin_belirtecler() ya da QPalette rolunden gelir"
    )


def test_bosluklar_dordun_kati():
    """S5.15.2: bosluk 4'un katlari (4 - 8 - 12 - 16 - 24 - 32)."""
    desen = re.compile(
        r"(setSpacing|setContentsMargins|setFixedWidth|setFixedHeight|setFixedSize"
        r"|setMinimumWidth|setMinimumHeight|addSpacing|setVerticalSpacing"
        r"|setHorizontalSpacing)\(([^)]*)\)")
    bulunan = []
    for yol in urun_dosyalari():
        metin = yol.read_text(encoding="utf-8")
        for eslesme in desen.finditer(metin):
            sapan = [int(s) for s in re.findall(r"\b\d+\b", eslesme.group(2)) if int(s) % 4]
            if sapan:
                satir = metin[:eslesme.start()].count("\n") + 1
                bulunan.append(f"{yol.name}:{satir} {eslesme.group(1)}{sapan}")
    assert not bulunan, "4'un kati olmayan bosluk: " + ", ".join(bulunan)


def test_uygulama_ikonu_boyutlari():
    """S5.14.3 / S5.15.4: .ico 16/20/24/32/48/256 boyutlarini icerir."""
    import struct

    ico = KOK / "paket" / "interlimiter.ico"
    if not ico.exists():
        pytest.skip("paket/interlimiter.ico acik kaynak deposunda yer almaz")
    ham = ico.read_bytes()
    _, _, sayi = struct.unpack("<HHH", ham[:6])
    boyutlar = {ham[6 + i * 16] or 256 for i in range(sayi)}
    eksik = {16, 20, 24, 32, 48, 256} - boyutlar
    assert not eksik, f"ico'da eksik boyut: {sorted(eksik)} (var olanlar: {sorted(boyutlar)})"


def test_pyinstaller_kalintisi_yok():
    """[M] CLAUDE.md: PyInstaller ve ona bagli kod (sys.frozen, _MEIPASS) yok.

    Denetim bunu KACIRDI: `standart_denetimi.py` yalnizca spec dosyasina bakiyor,
    paketin icine hic bakmiyordu. Kullanici 30 Eylul 2026'da bildirdi:
    `otomatik_baslat._baslatma_komutu` donmusluk kontrolunu PyInstaller'in
    ozniteligiyle yapiyordu. Nuitka'da o oznitelik HEP yok sayiliyor, bu yuzden
    kurulu programda "Windows ile baslat" gorevi GELISTIRME makinesinin kaynak
    yoluna isaret eden bir komutla kuruluyordu; kullanicinin makinesinde o yol
    olmadigi icin ozellik sessizce calismiyordu.

    Kod okunuyor, metin degil (`ast`): aciklamada ya da docstring'de adi gecmesi
    serbest -- bu testin kendisi de geciyor.
    """
    hedef_oznitelik = "".join(("fro", "zen"))
    hedef_yol = "".join(("_MEI", "PASS"))
    bulunanlar = []
    for yol in urun_dosyalari():
        agac = ast.parse(yol.read_text(encoding="utf-8"), str(yol))
        for dugum in ast.walk(agac):
            satir = getattr(dugum, "lineno", "?")
            # sys.frozen
            if (isinstance(dugum, ast.Attribute) and dugum.attr == hedef_oznitelik
                    and isinstance(dugum.value, ast.Name) and dugum.value.id == "sys"):
                bulunanlar.append(f"{yol.name}:{satir} sys.{hedef_oznitelik}")
            # getattr(sys, "frozen", ...)
            if (isinstance(dugum, ast.Call) and isinstance(dugum.func, ast.Name)
                    and dugum.func.id == "getattr" and len(dugum.args) >= 2
                    and isinstance(dugum.args[0], ast.Name) and dugum.args[0].id == "sys"
                    and isinstance(dugum.args[1], ast.Constant)
                    and dugum.args[1].value == hedef_oznitelik):
                bulunanlar.append(f"{yol.name}:{satir} getattr(sys, {hedef_oznitelik})")
            # _MEIPASS (ad ya da dize olarak)
            if isinstance(dugum, ast.Name) and dugum.id == hedef_yol:
                bulunanlar.append(f"{yol.name}:{satir} {hedef_yol}")
            if (isinstance(dugum, ast.Constant) and isinstance(dugum.value, str)
                    and dugum.value == hedef_yol):
                bulunanlar.append(f"{yol.name}:{satir} {hedef_yol}")
    assert not bulunanlar, (
        "PyInstaller'a bagli kod ([M] yasak): " + ", ".join(bulunanlar)
        + " -- derlenmislik butunluk.derlenmis_mi() ile sorulur")
