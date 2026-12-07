"""Yerlesik yardim TR ve EN'de ayni yapida (talimat S5.14).

Yardim `QTextBrowser` ile `interlimiter/yardim/<dil>/*.md` dosyalarindan okunuyor.
F1 baglama duyarli oldugu icin bir dilde var olan sayfanin digerinde OLMAMASI
kullaniciyi bos pencereye goturur.

Bu test dosya kumesini ve baslik iskeletini karsilastirir; CEVIRININ kendisini
degil (metin dogal olarak farkli uzunlukta).
"""
import pathlib
import re

import pytest

KOK = pathlib.Path(__file__).resolve().parent.parent / "interlimiter" / "yardim"
DILLER = ("tr", "en")


def _sayfalar(dil: str) -> set:
    return {p.name for p in (KOK / dil).glob("*.md")}


def _basliklar(yol: pathlib.Path) -> list:
    """Baslik SEVIYELERI (# sayisi) -- metin degil, iskelet."""
    return [len(m.group(1)) for m in re.finditer(r"^(#+) ", yol.read_text(encoding="utf-8"), re.M)]


def test_her_dilde_ayni_sayfalar():
    tr, en = _sayfalar("tr"), _sayfalar("en")
    assert tr, "tr yardim sayfasi yok"
    assert tr == en, f"yalniz tr'de: {sorted(tr - en)} | yalniz en'de: {sorted(en - tr)}"


@pytest.mark.parametrize("ad", sorted(_sayfalar("tr")))
def test_baslik_iskeleti_ayni(ad):
    tr = _basliklar(KOK / "tr" / ad)
    en = _basliklar(KOK / "en" / ad)
    assert tr == en, f"{ad}: baslik yapisi farkli (tr={tr} en={en}) -- bir dilde bolum eksik"


@pytest.mark.parametrize("dil", DILLER)
def test_sayfalar_bos_degil(dil):
    for p in (KOK / dil).glob("*.md"):
        metin = p.read_text(encoding="utf-8").strip()
        assert metin.startswith("# "), f"{dil}/{p.name}: birinci seviye baslikla baslamiyor"
        assert len(metin) > 120, f"{dil}/{p.name}: govdesi yok ({len(metin)} karakter)"


def test_tr_dosyalarinda_gercek_turkce_karakter():
    """CLAUDE.md: kullaniciya gorunen metinde dogru dil karakterleri."""
    turkce = set("çğıöşüÇĞİÖŞÜ")
    for p in (KOK / "tr").glob("*.md"):
        assert turkce & set(p.read_text(encoding="utf-8")), (
            f"tr/{p.name}: hic Turkce karakter yok -- ASCII'ye duzlenmis olabilir")
