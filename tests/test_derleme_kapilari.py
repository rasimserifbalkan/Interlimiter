"""Derleme hattinin kapilari: sessizce atlanan kapi kapi degildir.

`araclar/derle.py` yayin paketini uretiyor. Iki kapi burada siniyor:

  1. Butunluk kapisi kosmadiysa cikti sonunda BUYUK HARFLE uyariyor. Onceden
     "ATLANDI" satiri tek basinaydi ve derlemenin sonunda hicbir iz kalmiyordu;
     anahtarsiz bir makinede bir paket, butunlugu hic sinanmadan cikabiliyordu.
  2. Kurcalama testinin bozuk kopyasi paketlenen agacin ICINDE uretilmiyor.
     `gelkansoft.iss` Nuitka dist agacini `recursesubdirs` ile paketliyor;
     kopya oraya acilsaydi ve temizlik calismasaydi kurulum, bilerek bozulmus
     bir Interlimiter.exe kopyasi tasirdi.
"""
import importlib.util
import pathlib
import re

import pytest

KOK = pathlib.Path(__file__).resolve().parent.parent
DERLE = KOK / "araclar" / "derle.py"


@pytest.fixture(scope="module")
def derle():
    ozellik = importlib.util.spec_from_file_location("derle_araci", DERLE)
    modul = importlib.util.module_from_spec(ozellik)
    ozellik.loader.exec_module(modul)
    return modul


def test_butunluk_kosarsa_uyari_yok(derle):
    derle._butunluk_sinanmadi.clear()
    assert derle.butunluk_uyarisi() == []


def test_butunluk_atlanirsa_buyuk_harfli_uyari_var(derle):
    derle._butunluk_sinanmadi.clear()
    derle._butunluk_sinanmadi.append("derleme anahtari yok")
    try:
        satirlar = derle.butunluk_uyarisi()
        metin = "\n".join(satirlar)
        assert satirlar, "kapi atlandi ama cikti sessiz kaldi"
        assert "BUTUNLUK SINANMADI" in metin
        assert "derleme anahtari yok" in metin, "sebep yazilmali"
        assert "ACILMAZ" in metin, "sonucu soylenmeli (Pro acilmaz)"
    finally:
        derle._butunluk_sinanmadi.clear()


def test_kurcalama_kopyasi_paketlenen_agacta_uretilmiyor():
    """Kopya gecici klasore aciliyor, exe'nin yanina degil.

    `exe + ".kurcalanmis"` yaziminin geri gelmesi, paketlenen agaca bozuk bir
    exe birakma riskini geri getirir.
    """
    kaynak = DERLE.read_text(encoding="utf-8")
    govde = kaynak.split("def imzala_ve_sina")[1].split("\ndef ")[0]
    assert "tempfile.mkdtemp" in govde, "kurcalama kopyasi gecici klasorde olmali"
    assert not re.search(r'exe\s*\+\s*["\']\.kurcalanmis', govde), \
        "kopya yine paketlenen agacin icinde uretiliyor"
    assert "shutil.rmtree" in govde, "gecici klasor temizlenmeli"


def test_butunluk_bayragi_gunluge_yazmiyor():
    """`--butunluk` yan etkisiz olmali: gunluk kurulumu veri klasorunu aciyor.

    Destek "sunu calistir" dediginde kurulu olmayan bir makinede
    %ProgramData%\\Interlimiter\\ ve log dosyasi yoktan var oluyordu; kaldirma
    calismadigi icin de orada kaliyordu.
    """
    ana = (KOK / "interlimiter" / "main.py").read_text(encoding="utf-8")
    blok = ana.split('"--butunluk" in argv')[1].split("\n    if ")[0]
    assert "gunluge_yaz=False" in blok, "bayrak gunluge yazan yolu kullaniyor"
    # Yalniz CAGRIYI ariyoruz: aciklama metninde "dogrula()" gecmesi serbest.
    kod = "\n".join(s for s in blok.splitlines() if not s.lstrip().startswith("#"))
    assert "butunluk.dogrula(" not in kod, \
        "butunluk.dogrula() basarisizlikta gunluge yaziyor, bayrak yan etkisiz kalmaz"


def test_gui_duman_kosarsa_uyari_yok(derle):
    derle._duman_sinanmadi.clear()
    assert derle.duman_uyarisi() == []


def test_gui_duman_atlanirsa_uyari_var(derle):
    """Sessizce atlanan kapi, kapisiz paketi 'sinanmis' sanmak demek.

    Talimat S8.2/3: kapanis zorlamasiz olcumlenmeli. Tek ornek kilidi yuzunden
    atlandiysa bunu ciktida SOYLEMEK sart, yoksa kapanista cokup cokmedigini
    bilmeden paket cikar (CloakPaste'te aylarca boyle kacti).
    """
    derle._duman_sinanmadi.clear()
    derle._duman_sinanmadi.append("baska bir ornek calisiyordu")
    try:
        metin = "\n".join(derle.duman_uyarisi())
        assert metin, "kapi atlandi ama cikti sessiz kaldi"
        assert "GUI KAPANISI SINANMADI" in metin
        assert "baska bir ornek calisiyordu" in metin, "sebep yazilmali"
        assert "BILINMIYOR" in metin, "sonucu soylenmeli"
    finally:
        derle._duman_sinanmadi.clear()


def test_gui_duman_testi_zorlamasiz_kapatiyor(derle):
    """`kill()`/taskkill /F ile kapatan bir duman testi, kapanista coken

    programi TEMIZ gosterir. Kaynak denetimi: zorlamasiz yol kullanilmali.
    """
    import ast
    import inspect

    kaynak = inspect.getsource(derle._gui_duman_testi)
    agac = ast.parse(kaynak.lstrip())
    metinler = [d.value for d in ast.walk(agac) if isinstance(d, ast.Constant)
                and isinstance(d.value, str)]
    komut = [m for m in metinler if m == "/F"]
    assert not komut, "duman testi /F ile zorla kapatiyor"
    assert any(m == "taskkill" for m in metinler), "zorlamasiz kapatma cagrisi yok"
    # cokme.log karsilastirmasi yapiliyor mu
    assert "_cokme_eki" in kaynak, "cokme izi kontrol edilmiyor"


def test_olumcul_kod_ayirt_ediliyor(derle):
    """`cokme.log`un BUYUMESI tek basina cokus degildir.

    CPython faulthandler 0x80000000 biti olan her SEH istisnasini yazar ve
    EXCEPTION_CONTINUE_SEARCH doner (Modules/faulthandler.c,
    faulthandler_ignore_exception: yalniz hata biti olmayanlar ile 0xE06D7363
    ve 0xE0434352 atlanir). Yani COM'un yakalayip kod dondurdugu bir birinci
    sans istisnasi da dosyaya duser, surec YASAR.

    Olculdu (30 Eylul 2026, kurulu 1.0.4): 0x8001010D dustu, program yarim saat
    daha calisti. "Buyudu -> DURDU" diyen bir kapi yayini bosuna keserdi.
    """
    olumcul = ("Windows fatal exception: code 0xc0000005",
               "Windows fatal exception: code 0xC0000409",
               "Windows fatal exception: code 0xc00000fd")
    olumcul_degil = ("Windows fatal exception: code 0x8001010d",
                     "Windows fatal exception: code 0x80004005",
                     "")
    for metin in olumcul:
        assert derle.OLUMCUL_KOD.findall(metin), f"olumcul kod kacti: {metin}"
    for metin in olumcul_degil:
        assert not derle.OLUMCUL_KOD.findall(metin), (
            f"olumcul olmayan kod DURDURUR sanildi: {metin}")


def test_olumcul_olmayan_istisna_not_olarak_cikiyor(derle):
    """Yayini durdurmaz ama sessizce de yutulmaz."""
    derle._duman_notlari.clear()
    assert derle.duman_notlari() == []
    derle._duman_notlari.append("0x8001010D dustu")
    try:
        metin = "\n".join(derle.duman_notlari())
        assert "0x8001010D" in metin
        assert "durdurmaz" in metin.lower()
    finally:
        derle._duman_notlari.clear()


# ---------------------------------------------------------- marka kontrolu [M]

def test_marka_kontrolu_yapilmamissa_buyuk_uyari(derle):
    """U-LIS-12 [M]: kimlikler marka kontrolu olmadan kaydedilmis durumda.

    Kullanici karari: derleme DURMAZ ama sessiz de kalmaz. Bu test bugunku
    gercek `proje.md` ile kosuyor; kontrol yapilinca yesile donmesi gereken
    satir asagidaki `test_marka_kontrolu_yapilinca_uyari_yok`.
    """
    satirlar = derle.marka_uyarisi()
    metin = "\n".join(satirlar)
    assert satirlar, "marka kontrolu yapilmamis ama cikti sessiz"
    assert "MARKA KONTROLU YAPILMADI" in metin
    assert "U-LIS-12" in metin, "hangi uyum maddesi oldugu yazilmali"
    assert "sebep:" in metin, "sebep yazilmali"
    assert "marka_tarama.py" in metin, "ne yapilacagi soylenmeli"


def test_marka_kontrolu_yapilinca_uyari_yok(derle, monkeypatch, tmp_path):
    """Kontrol doldurulunca uyari susmali, yoksa uyari gurultuye doner."""
    sahte = tmp_path / "proje.md"
    sahte.write_text(
        "## Ad\n\n**Marka kontrolü durumu:** TÜRKPATENT, EUIPO ve USPTO (sınıf 9)\n"
        "arandı, çakışma bulunmadı. Tarih: 2026-10-15.\n", encoding="utf-8")
    monkeypatch.setattr(derle, "KOK", str(tmp_path))
    # marka_tarama.py'yi gercek yerinden yukleyebilmesi icin kopyala
    import shutil, pathlib
    (tmp_path / "araclar").mkdir()
    shutil.copy(pathlib.Path(derle.__file__).parent / "marka_tarama.py",
                tmp_path / "araclar" / "marka_tarama.py")
    assert derle.marka_uyarisi() == []


def test_marka_kontrolu_okunamazsa_sessiz_kalmiyor(derle, monkeypatch, tmp_path):
    """proje.md yoksa/okunamazsa 'yapilmis' SAYILMAMALI."""
    monkeypatch.setattr(derle, "KOK", str(tmp_path))
    metin = "\n".join(derle.marka_uyarisi())
    assert "MARKA KONTROLU YAPILMADI" in metin
