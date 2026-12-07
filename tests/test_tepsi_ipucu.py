"""Tepsi ipucu SEYREK yaziliyor (1.0.5 adayi, mudur karari 30 Eylul 2026).

Neden: `QSystemTrayIcon.setToolTip` -> `Shell_NotifyIcon`, yani kabuk/COM
cagrisi. Tazeleme zamanlayicisi saniyede bir cagiriyordu ve ipucu canli hiz
tasidigi icin metin her tikte degisiyordu: gunde ~86.400 kabuk cagrisi.
Bir tik, pencereye gelen GIRDI-ESZAMANLI bir mesajin islenmesine denk gelince
disari cagri `RPC_E_CANTCALLOUT_ININPUTSYNCCALL` (0x8001010D) ile reddediliyor
ve CPython faulthandler `cokme.log`a 2 KB'lik "Windows fatal exception" yaziyor.
Program COKMUYOR -- ama destek `cokme.log`a bakinca cokme saniyor.
Olculdu: 30 Eylul 2026, kurulu 1.0.4, gunde 2 kayit.

Iki kural sinaniyor:
  1. Ayni metinle ikinci cagri OLMAZ.
  2. Aralik dolmadan gelen degisiklik ERTELENIR ve sure dolunca SON deger yazilir
     (ara degerler atlanir, son deger kaybolmaz).
"""
import time

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QWidget     # noqa: E402

from interlimiter import ayarlar                        # noqa: E402
from interlimiter.arayuz.ana_pencere import AnaPencere  # noqa: E402

ARALIK_MS = 200          # testte kisa tutuluyor; urunde ayarlar.TEPSI_IPUCU_MS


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
    yield uygulama


class _SahteTepsi:
    def __init__(self):
        self.yazilanlar = []

    def setToolTip(self, metin):
        self.yazilanlar.append(metin)


class _SahtePencere(QWidget):
    """Sadece ipucu mantigi: butun ana pencereyi kurmaya gerek yok."""
    _tepsi_ipucunu_yaz = AnaPencere._tepsi_ipucunu_yaz
    _tepsi_ipucunu_bosalt = AnaPencere._tepsi_ipucunu_bosalt

    def __init__(self):
        super().__init__()
        self.tepsi = _SahteTepsi()
        self._tepsi_ipucu = None
        self._tepsi_ipucu_an = 0.0
        self._tepsi_ipucu_bekleyen = None
        self._tepsi_ipucu_zamanlayici = None


@pytest.fixture
def pencere(app, monkeypatch):
    monkeypatch.setattr(ayarlar, "TEPSI_IPUCU_MS", ARALIK_MS)
    p = _SahtePencere()
    yield p
    p.deleteLater()


def _bekle(app, saniye):
    son = time.monotonic() + saniye
    while time.monotonic() < son:
        app.processEvents()
        time.sleep(0.01)


def test_ayni_metin_ikinci_kez_yazilmiyor(pencere):
    pencere._tepsi_ipucunu_yaz("Interlimiter\n0 B/sn")
    pencere._tepsi_ipucunu_yaz("Interlimiter\n0 B/sn")
    pencere._tepsi_ipucunu_yaz("Interlimiter\n0 B/sn")
    assert pencere.tepsi.yazilanlar == ["Interlimiter\n0 B/sn"], (
        "degismeyen ipucu icin kabuk cagrisi tekrarlaniyor")


def test_aralik_icindeki_degisiklik_erteleniyor_ve_son_deger_yaziliyor(app, pencere):
    """ASIL KURAL: ara degerler atlanir, SON deger kaybolmaz."""
    pencere._tepsi_ipucunu_yaz("A")            # ilk yazma: hemen
    assert pencere.tepsi.yazilanlar == ["A"]

    pencere._tepsi_ipucunu_yaz("B")            # aralik dolmadi -> ertelendi
    pencere._tepsi_ipucunu_yaz("C")
    pencere._tepsi_ipucunu_yaz("D")
    assert pencere.tepsi.yazilanlar == ["A"], "aralik dolmadan yazildi"

    _bekle(app, ARALIK_MS / 1000 + 0.25)
    assert pencere.tepsi.yazilanlar == ["A", "D"], (
        f"son deger yazilmadi ya da ara degerler de yazildi: {pencere.tepsi.yazilanlar}")


def test_aralik_dolduktan_sonra_hemen_yaziliyor(app, pencere):
    pencere._tepsi_ipucunu_yaz("A")
    _bekle(app, ARALIK_MS / 1000 + 0.05)
    pencere._tepsi_ipucunu_yaz("B")
    assert pencere.tepsi.yazilanlar == ["A", "B"], "aralik dolmusken beklemeye alindi"


def test_saniyede_bir_tazelemede_cagri_sayisi_dususu(app, pencere):
    """Gercek senaryo: her tikte DEGISEN metin, 1 sn'lik tazeleme."""
    baslangic = time.monotonic()
    tik = 0
    while time.monotonic() - baslangic < 0.6:
        tik += 1
        pencere._tepsi_ipucunu_yaz(f"Interlimiter\n{tik} KB/sn")
        _bekle(app, 0.05)
    _bekle(app, ARALIK_MS / 1000 + 0.1)
    assert tik > len(pencere.tepsi.yazilanlar), (
        f"{tik} tikte {len(pencere.tepsi.yazilanlar)} kabuk cagrisi -- seyrelme yok")


def test_urun_araligi_uc_saniye():
    """Mudur karari: en sik 3 saniyede bir."""
    assert ayarlar.TEPSI_IPUCU_MS == 3000
