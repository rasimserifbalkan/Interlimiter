"""Bagdan gelen anahtar alanda BASTAN gorunur (S5.16.5).

Olculmus hata (30 Eylul 2026, kurulu 1.0.4, ekran goruntusuyle): tek tik
etkinlestirme bagi anahtari dolduruyor ama `setText` imleci sona koydugu icin
alan 126 karakterlik anahtarin SONUNU gosteriyordu. Ekranda gorunen sey
"...HWJPUYWNHDGSUWJKYHOD7ABY" gibi bir kuyruktu.

Neden onemli: kullanici anahtarini onundeki ureticiye ozgu on ekten (INTL-1-)
tanir. Kuyrugunu gorunce "bu benim anahtarim mi, dogru bag mi" diye emin olamaz
ve tanimadigi bir degeri etkinlestirmeye ikna olmasi gerekir -- oysa S5.16.5 bu
akisin kararini bilincli olarak kullaniciya birakiyor.
"""
import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication              # noqa: E402

from interlimiter.arayuz.lisans_sayfasi import LisansSayfasi  # noqa: E402

UZUN_ANAHTAR = "INTL-1-" + "A" * 119          # gercek anahtar uzunlugu: 126


@pytest.fixture(scope="module")
def app():
    mevcut = QApplication.instance()
    if mevcut is not None:
        yield mevcut
        return
    try:
        uygulama = QApplication([])
    except Exception as hata:                 # ekran yok
        pytest.skip(f"QApplication acilamadi: {hata}")
    yield uygulama


def test_imlec_basta_kaliyor(app):
    sayfa = LisansSayfasi()
    sayfa.anahtari_doldur(UZUN_ANAHTAR)
    assert sayfa.anahtar.text() == UZUN_ANAHTAR
    assert sayfa.anahtar.cursorPosition() == 0, (
        "imlec sonda: alan anahtarin kuyrugunu gosterir, kullanici on eki goremez")


def test_alan_anahtarin_basini_gosteriyor(app):
    """Gercek olcum: gorunen ilk karakter anahtarin ilk karakteri olmali."""
    sayfa = LisansSayfasi()
    sayfa.anahtar.setFixedWidth(200)          # anahtardan cok dar: kaydirma sart
    sayfa.show()
    sayfa.move(-4000, -4000)                  # kullanicinin ekranini kirletme (CLAUDE.md)
    app.processEvents()
    sayfa.anahtari_doldur(UZUN_ANAHTAR)
    app.processEvents()
    sayfa.anahtar.grab()          # cizdirmeden yatay kaydirma hesaplanmiyor
    # QLineEdit'in ilk gorunen karakterinin indeksi
    ilk_gorunen = sayfa.anahtar.cursorPositionAt(sayfa.anahtar.rect().topLeft())
    sayfa.close()
    assert ilk_gorunen == 0, f"alan {ilk_gorunen}. karakterden baslayarak gosteriyor"


def test_odak_alanda(app):
    """Kullanici Enter'a basip etkinlestirebilsin diye odak anahtar alaninda."""
    sayfa = LisansSayfasi()
    sayfa.show()
    sayfa.move(-4000, -4000)
    app.processEvents()
    sayfa.anahtari_doldur(UZUN_ANAHTAR)
    odakli = sayfa.anahtar.hasFocus()
    sayfa.close()
    assert odakli
