"""Fonksiyon icinde tanimsiz ad kullanilmis mi? (NameError avcisi)

Olculmus hata (29 Eylul 2026): `_ozeti_tazele` refaktor edilirken `limit` ve
`engel` yerel degiskenleri kaldirildi ama ALTTAKI kullanimlari birakildi.
`compileall` temizdi, **146 test yesildi** ve uygulama acilista
`NameError: name 'limit' is not defined` ile coktu. Hatayi ekran goruntusu
betigi yakaladi; testlerin yakalamamasinin sebebi arayuz fonksiyonlarinin
canli pencere gerektirmesi.

Yontem: stdlib `symtable`. Bir fonksiyonda kullanilan ad ne yerel, ne parametre,
ne serbest degisken, ne modul duzeyinde global, ne de builtin ise **tanimsizdir**.
Bagimlilik eklenmedi (CLAUDE.md: yeni bagimlilik once sorulur).

Sinir: yalnizca ADIN varligina bakar, tipine ya da yoluna bakmaz. Dallanmali
tanimlar (`if x: y = 1` sonrasi `y`) yakalanmaz -- bu test onlari degil, bu
hatanin sinifini (refaktor artigi) hedefliyor.
"""
import builtins
import pathlib
import symtable

KOK = pathlib.Path(__file__).resolve().parent.parent
PAKET = KOK / "interlimiter"
ORTAK_TEMA = PAKET / "arayuz" / "gelkansoft_tema"
ORTAK_ISTEMCI = PAKET / "lisans_istemcisi"

BUILTINS = set(dir(builtins)) | {"__file__", "__name__", "__doc__", "__package__",
                                 "__compiled__", "__spec__", "__loader__"}


def _urun_dosyalari():
    """Bu urunun yazdigi .py dosyalari; ortak kopyalar haric (onlar bizim degil)."""
    for yol in PAKET.rglob("*.py"):
        if "__pycache__" in yol.parts:
            continue
        if ORTAK_TEMA in yol.parents or ORTAK_ISTEMCI in yol.parents:
            continue
        yield yol


def _tanimsizlar(tablo, modul_adlari, disari):
    """Kapsami gezip tanimsiz adlari toplar."""
    for ad in tablo.get_identifiers():
        kayit = tablo.lookup(ad)
        if kayit.is_local() or kayit.is_parameter() or kayit.is_free():
            continue
        if kayit.is_imported() or kayit.is_declared_global() or kayit.is_global():
            # is_global(): modulde ya da builtin'de aranacak demek
            if ad in modul_adlari or ad in BUILTINS:
                continue
            disari.append((tablo.get_name(), tablo.get_lineno(), ad))
    for alt in tablo.get_children():
        _tanimsizlar(alt, modul_adlari, disari)


def test_urun_kodunda_tanimsiz_ad_yok():
    bulunanlar = []
    for yol in _urun_dosyalari():
        kaynak = yol.read_text(encoding="utf-8")
        ust = symtable.symtable(kaynak, str(yol), "exec")
        modul_adlari = set(ust.get_identifiers())
        kendi = []
        _tanimsizlar(ust, modul_adlari, kendi)
        bulunanlar += [(yol.name, *k) for k in kendi]
    assert not bulunanlar, "tanimsiz ad kullanimi:\n" + "\n".join(
        f"  {d}:{satir} {kapsam}() -> {ad}" for d, kapsam, satir, ad in bulunanlar)
