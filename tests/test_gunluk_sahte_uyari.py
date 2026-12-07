"""Gunluge BEKLENEN durum icin uyari yazilmaz (S5.7 "gunluk teshis icindir").

Olculmus hata (30 Eylul 2026, kullanicinin makinesinde, kurulu 1.0.4):
`interlimiter.log` 719 satirdi ve **131 satiri** tek bir cumleydi:
`W gorev alt=/query kod=1`. Sebep: `acik_mi()` gorevin var olup olmadigini
`schtasks /query` ile soruyor; gorev yoksa schtasks 1 donuyor ve `_schtasks`
sifirdan farkli her kodu uyari yaziyordu. Oysa "gorev yok", otomatik baslatmayi
acmamis HER kullanicinin normal durumu.

Neden onemli: 1.0.4'un konusu "gunluk dogruyu soylesin". Her acilista dusen
sahte bir uyari, gercek uyariyi gorunmez yapar -- destekte ilk bakilan yer burasi.

Istisna yolu susturulmuyor: orada gercekten bozuk bir sey var (30 Eylul'de
konsolsuz surecte stdin tutamaci gecersiz oldugu icin `OSError win=6` geliyordu
ve o uyari sayesinde bulundu).
"""
import logging
import subprocess

import pytest

from interlimiter import gunluk
from interlimiter.sistem import otomatik_baslat


class _Toplayici(logging.Handler):
    def __init__(self):
        super().__init__()
        self.kayitlar = []

    def emit(self, kayit):
        self.kayitlar.append((kayit.levelname, kayit.getMessage()))


@pytest.fixture
def gunluk_toplayici(monkeypatch):
    toplayici = _Toplayici()
    kaydedici = logging.getLogger("test-sahte-uyari")
    kaydedici.handlers = [toplayici]
    kaydedici.setLevel(logging.DEBUG)
    monkeypatch.setattr(gunluk, "g", lambda: kaydedici)
    return toplayici


def _sahte_calistir(kod):
    def calistir(*a, **k):
        return subprocess.CompletedProcess(a[0] if a else [], kod, "", "")
    return calistir


def test_gorev_yokken_uyari_yazilmiyor(gunluk_toplayici, monkeypatch):
    """ASIL KURAL: acik_mi() 'kapali' cevabini uyari saymaz."""
    monkeypatch.setattr(subprocess, "run", _sahte_calistir(1))
    assert otomatik_baslat.acik_mi() is False
    uyarilar = [m for s, m in gunluk_toplayici.kayitlar if s == "WARNING"]
    assert not uyarilar, f"gorev yokken uyari yazildi: {uyarilar}"


def test_gorev_varken_de_sessiz(gunluk_toplayici, monkeypatch):
    monkeypatch.setattr(subprocess, "run", _sahte_calistir(0))
    assert otomatik_baslat.acik_mi() is True
    assert not [m for s, m in gunluk_toplayici.kayitlar if s == "WARNING"]


def test_gercek_hata_hala_uyariyor(gunluk_toplayici, monkeypatch):
    """Susturma YALNIZ /query'ye ait: gorev kurulamazsa uyari sart."""
    monkeypatch.setattr(subprocess, "run", _sahte_calistir(1))
    kod, _ = otomatik_baslat._schtasks("/create", "/tn", "X")
    assert kod == 1
    uyarilar = [m for s, m in gunluk_toplayici.kayitlar if s == "WARNING"]
    assert any("alt=/create" in m for m in uyarilar), "gercek hata sessizlestirildi"


def test_istisna_yolu_susturulmuyor(gunluk_toplayici, monkeypatch):
    """Konsolsuz surecteki OSError bu uyari sayesinde bulunmustu."""
    def patla(*a, **k):
        raise OSError(9, "bad file descriptor")

    monkeypatch.setattr(subprocess, "run", patla)
    kod, _ = otomatik_baslat._schtasks("/query", "/tn", "X", kod_uyarisi=False)
    assert kod == 1
    uyarilar = [m for s, m in gunluk_toplayici.kayitlar if s == "WARNING"]
    assert any("istisna=OSError" in m for m in uyarilar), (
        "kod_uyarisi=False istisna uyarisini de susturmus -- gercek ariza gizlenir")


def test_gunluge_gorev_adi_ve_yol_yazilmiyor(gunluk_toplayici, monkeypatch):
    """Gorev adi ve exe yolu kullanici icerigi sayilir (S5.6)."""
    monkeypatch.setattr(subprocess, "run", _sahte_calistir(1))
    otomatik_baslat._schtasks("/create", "/tn", "GIZLI GOREV ADI",
                              "/tr", r"C:\Gizli\Yol\program.exe")
    metin = "\n".join(m for _, m in gunluk_toplayici.kayitlar)
    assert "GIZLI GOREV ADI" not in metin
    assert "Gizli" not in metin
