"""Her kapanis ve her cokme gunlukte iz birakiyor mu? (talimat S5.6 [M])

Olculmus olay (30 Eylul 2026): kullanici "actim, tepsiye indi, sag tikladim,
program kapandi" dedi. Gunlukte acilis satiri vardi, sonrasi bostu; temiz cikis
mi cokme mi oldugu AYIRT EDILEMEDI, cunku ne cikis ne de cokme yaziliyordu.

Standart uc sey istiyor:
  1. `sys.excepthook` ve `threading.excepthook` -> istisna turu + yigin izi,
  2. `faulthandler` -> Python'un yakalayamadigi cokusler ayri dosyaya,
  3. HER cikis yolu tek satir: `cikis sebep=...`.

Testler kancalari GERCEKTEN kurup istisna atiyor; kaynak metnine bakmakla
yetinmiyor (kopyayi sinayan test, sinamayan testtir).
"""
import ast
import logging
import pathlib
import sys
import threading

from interlimiter import main as main_modulu

KOK = pathlib.Path(__file__).resolve().parent.parent
PAKET = KOK / "interlimiter"

#: (dosya, fonksiyon, beklenen sebep etiketi)
CIKIS_YOLLARI = (
    ("main.py", "_kurulum_komutu", "kurulum"),
    ("main.py", "main", "tek_ornek"),
    ("arayuz/ana_pencere.py", "_cikis", "pencere_menusu"),
    ("arayuz/ana_pencere.py", "_gercekten_cik", "sebep"),
)


class _Toplayici(logging.Handler):
    def __init__(self):
        super().__init__()
        self.kayitlar = []

    def emit(self, kayit):
        self.kayitlar.append(kayit.getMessage())


def _kancalari_kur_ve_topla(monkeypatch):
    toplayici = _Toplayici()
    kaydedici = logging.getLogger("test-cokme")
    kaydedici.addHandler(toplayici)
    kaydedici.setLevel(logging.DEBUG)
    monkeypatch.setattr(main_modulu.gunluk, "g", lambda: kaydedici)
    # faulthandler dosyasi acmasin: testte veri klasorune dokunmuyoruz
    monkeypatch.setattr(main_modulu.yollar, "veri_dizinini_hazirla",
                        lambda: (_ for _ in ()).throw(OSError(13, "test")))
    onceki_ana, onceki_thread = sys.excepthook, threading.excepthook
    try:
        main_modulu._cokme_izini_kur()
        yield_degeri = toplayici
    finally:
        pass
    return yield_degeri, onceki_ana, onceki_thread


def test_yakalanmamis_istisna_gunluge_dusuyor(monkeypatch):
    toplayici, onceki_ana, onceki_thread = _kancalari_kur_ve_topla(monkeypatch)
    try:
        try:
            raise ValueError("bilerek atildi")
        except ValueError:
            sys.excepthook(*sys.exc_info())
        metin = "\n".join(toplayici.kayitlar)
        assert "yakalanmamis istisna" in metin, "istisna gunluge dusmedi"
        assert "ValueError" in metin, "istisna turu yazilmadi"
        assert "test_cokme_izi.py" in metin, "yigin izi yazilmadi"
    finally:
        sys.excepthook, threading.excepthook = onceki_ana, onceki_thread


def test_thread_istisnasi_da_gunluge_dusuyor(monkeypatch):
    """Isci thread'inde patlayan istisna varsayilan olarak stderr'e gidiyor;
    konsolsuz exe'de stderr hicbir yere gitmiyor ve iz tamamen kayboluyordu."""
    toplayici, onceki_ana, onceki_thread = _kancalari_kur_ve_topla(monkeypatch)
    try:
        def patla():
            raise RuntimeError("thread icinde")

        t = threading.Thread(target=patla)
        t.start()
        t.join(5)
        metin = "\n".join(toplayici.kayitlar)
        assert "nereden=thread" in metin, "thread istisnasi gunluge dusmedi"
        assert "RuntimeError" in metin
    finally:
        sys.excepthook, threading.excepthook = onceki_ana, onceki_thread


def test_kanca_kurulumu_veri_klasoru_acilamasa_da_patlamiyor(monkeypatch):
    """Cokme dosyasi acilamazsa program DURMAZ: kanca kurulumu acilisi bozmamali."""
    toplayici, onceki_ana, onceki_thread = _kancalari_kur_ve_topla(monkeypatch)
    try:
        assert any("cokme dosyasi acilamadi" in k for k in toplayici.kayitlar)
    finally:
        sys.excepthook, threading.excepthook = onceki_ana, onceki_thread


def test_her_cikis_yolu_sebep_yaziyor():
    """Kaynak denetimi: cikis fonksiyonlarinda `cikis sebep=` satiri var mi."""
    eksik = []
    for goreli, fn_adi, etiket in CIKIS_YOLLARI:
        kaynak = (PAKET / goreli).read_text(encoding="utf-8")
        agac = ast.parse(kaynak)
        govde = None
        for dugum in ast.walk(agac):
            if isinstance(dugum, ast.FunctionDef) and dugum.name == fn_adi:
                govde = ast.get_source_segment(kaynak, dugum) or ""
                break
        if govde is None:
            eksik.append(f"{goreli}:{fn_adi} (fonksiyon yok)")
            continue
        if "cikis sebep=" not in govde:
            eksik.append(f"{goreli}:{fn_adi}")
    assert not eksik, "cikis sebebi yazmayan yol: " + ", ".join(eksik)


def test_cokme_dosyasi_yolu_veri_klasorunde():
    from interlimiter import yollar

    assert yollar.COKME_DOSYASI.endswith("cokme.log")
    assert yollar.VERI_DIZINI in yollar.COKME_DOSYASI
