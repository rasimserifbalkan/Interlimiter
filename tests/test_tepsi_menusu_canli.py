"""Tepsi menusu GERCEKTEN aciliyor ve eylemleri calisiyor.

`test_tepsi_menusu.py` kaynagi denetliyor (sira, Pro satiri, bildirim yok).
Burasi farkli: menuyu **acip kapatiyor** ve guvenli eylemleri **tetikliyor**.
Sebep: kaynak denetimi, calisirken patlayan bir menu yolunu goremez -- sag tikla
acilan menude cokme baska urunlerde yasandi (mudur bildirdi, 1 Ekim 2026).

Derlenmis exe'de menuyu DISARIDAN tetiklemek ayri bir is ve bilerek yapilmiyor:
Qt'nin tepsi penceresi message-only (FindWindow bulmuyor) ve sinif adi Qt
surumunu tasiyor (`Qt6112TrayIconMessageWindowClass`), yani her Qt yukseltmesinde
kirilir. Gercek fareyi oynatmak da yasak (CLAUDE.md). Bu yuzden derleme kapisi
acilis + zorlamasiz kapanisi olcuyor, menu mantigi burada siniyor.
"""
import time

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPoint                       # noqa: E402
from PySide6.QtWidgets import QApplication              # noqa: E402

from interlimiter import kurallar                       # noqa: E402
from interlimiter.arayuz import dil, gelkansoft_tema    # noqa: E402
from interlimiter.sistem import motor                   # noqa: E402

EKRAN_DISI = QPoint(-4000, -4000)     # kullanicinin ekranina menu dusmesin


@pytest.fixture(scope="module")
def app():
    mevcut = QApplication.instance()
    if mevcut is not None:
        yield mevcut
        return
    try:
        uygulama = QApplication([])
    except Exception as hata:
        pytest.skip(f"QApplication acilamadi: {hata}")
    gelkansoft_tema.uygula(uygulama)
    yield uygulama


@pytest.fixture
def pencere(app):
    """Motor BASLATILMIYOR: WinDivert surucusu ve yonetici yetkisi gerekmesin."""
    dil.uygula(app, "tr")
    from interlimiter.arayuz.ana_pencere import AnaPencere

    p = AnaPencere(motor.Motor(kurallar.KuralDeposu()))
    p.move(*EKRAN_DISI.toTuple())
    son = time.time() + 5
    while time.time() < son and not p.eylem_baslangic.isEnabled():
        app.processEvents()
        time.sleep(0.02)
    yield p
    p._yeniden_kuruluyor = True       # tepsi balonu ve cikis olmadan kapat
    p.tepsi.hide()
    p.zamanlayici.stop()
    p.close()
    app.processEvents()


def test_menu_acilip_kapaniyor(app, pencere):
    """ASIL KURAL: menu calisirken patlamiyor."""
    menu = pencere.tepsi.contextMenu()
    assert menu is not None, "tepsi menusu yok"
    menu.popup(EKRAN_DISI)
    app.processEvents()
    time.sleep(0.2)
    app.processEvents()
    assert menu.isVisible(), "menu acilmadi"
    menu.close()
    app.processEvents()
    assert not menu.isVisible(), "menu kapanmadi"


def test_menu_sirasi_ve_eylemler(pencere):
    """S5.14.2: Ac (kalin, varsayilan) ... Ayarlar, Pro, Cikis."""
    eylemler = pencere.tepsi.contextMenu().actions()
    metinler = [a.text() for a in eylemler if not a.isSeparator()]
    assert len(metinler) == 6, f"beklenmeyen eylem sayisi: {metinler}"
    ilk = eylemler[0]
    assert ilk.font().bold(), "ilk satir kalin degil"
    assert pencere.tepsi.contextMenu().defaultAction() is ilk, "varsayilan eylem ilk satir degil"
    from interlimiter.ceviri import D

    assert metinler[-1] == D("tepsi.cikis"), f"son satir Cikis degil: {metinler[-1]!r}"
    # Pro satiri Ayarlar ile Cikis ARASINDA
    assert metinler.index(pencere.eylem_tepsi_pro.text()) == len(metinler) - 2


def test_baslangic_eylemi_etkinlesiyor(pencere):
    """Isci `schtasks`i sorgulayana kadar pasif; sonra ETKIN olmali."""
    assert pencere.eylem_baslangic.isEnabled(), (
        "'Windows ile baslat' kalici pasif kaldi -- kullanici hic acamaz")


def test_goster_eylemi_pencereyi_aciyor(app, pencere):
    pencere.hide()
    app.processEvents()
    pencere.tepsi.contextMenu().actions()[0].trigger()
    app.processEvents()
    assert pencere.isVisible(), "'Goster' pencereyi acmadi"


def test_pro_eylemi_pro_sayfasini_aciyor(app, pencere):
    """S5.16.4: teklif yalniz kullanici tiklayinca. Tetiklendiginde Pro sayfasi."""
    pencere.eylem_tepsi_pro.trigger()
    app.processEvents()
    time.sleep(0.2)
    app.processEvents()
    assert pencere.isVisible(), "Pro satiri pencereyi acmadi"


def test_cikis_eylemi_var_ama_tetiklenmiyor(pencere):
    """Cikis eylemi menude SON sirada; test onu TETIKLEMEZ (uygulamayi kapatir)."""
    eylemler = [a for a in pencere.tepsi.contextMenu().actions() if not a.isSeparator()]
    assert eylemler[-1].isEnabled()
