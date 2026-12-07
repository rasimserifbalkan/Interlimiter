"""Gelkansoft ortak ucuncu taraf lisans dosyasi ureticisi v1.1.1 -- DEGISTIRME (koruma/kurulum/lisans/).

Kurulumla giden THIRD-PARTY-LICENSES.md (proje-baslama-talimatlari.md 8.3.2): urunun bilesen tablosu + TAM lisans
metinleri. Metinler elle yazilmaz: her dagitimin kendi paket bilgisinden (dist-info) alinir; LGPL-3.0, GPL-3.0'in eki
oldugu icin ikisinin resmi metni (gnu.org) bu klasorde durur. Metni bulunamayan dagitim varsa uretim DURUR (yarim
lisans dosyasiyla yayin yok). Kaynak: PasteGuard'in araclar/ucuncu_taraf.py'sinden genellestirildi, 2026-09-29.

Urun kullanimi (derle.py icinden, kurulum adimindan once):
    from lisans.ucuncu_taraf import uret        # klasor urunun araclar/ altina kopyalanir
    uret(urun="BlockFocus", surum=SURUM, tablo=Path(".../third-party-en.md"),
         dagitimlar=["PySide6", "shiboken6", "psutil", "Nuitka"], ek_metinler={"Fluent UI System Icons (MIT)": fluent},
         lgpl=True, cikti=Path("build/THIRD-PARTY-LICENSES.md"))
LGPL-2.1 bilesen (or. FFmpeg DLL'leri) varsa: ek_metinler={"GNU LGPL v2.1 (FFmpeg)": LGPL_2_1}.
Sonra ISCC'ye /DLisanslar=build/THIRD-PARTY-LICENSES.md verilir (ortak kurulum sablonu v1.0.1'de zorunlu).
"""
import importlib.metadata as md
import sys
from pathlib import Path

SURUM = "1.1.1"
BURASI = Path(__file__).resolve().parent
# LGPL-2.1 resmi metni (gnu.org old-licenses); LGPL-3.0/GPL-3.0 gibi otomatik eklenmez, gereken urun ek_metinler ile verir
LGPL_2_1 = BURASI / "LGPL-2.1.txt"
# Qt for Python wheel'lari dist-info'da YALNIZ ticari Qt lisans metnini bildiriyor. Biz Qt'yi LGPL-3.0 ile kullaniyoruz;
# ticari metin dosyaya girerse okuyan ticari Qt lisansimiz var sanar (CloakPaste buldu, 2026-09-30). Bu dosya dislanir,
# yerine LGPL notu yazilir (LGPL-3.0/GPL-3.0 tam metni lgpl=True ile zaten dosyada).
_DISLANAN_ONEKLER = ("LicenseRef-Qt-Commercial",)
_QT_DAGITIMLARI = {"pyside6", "pyside6_essentials", "pyside6_addons", "shiboken6"}


class LisansEksik(SystemExit):
    """Bir dagitimin lisans metni bulunamadi: yayin derlemesi durmali."""


def _lisans_dosyalari(dagitim: str):
    """Dagitimin bildirdigi lisans dosyalari (dist-info/licenses ya da License-File)."""
    d = md.distribution(dagitim)
    adlar = set(d.metadata.get_all("License-File") or [])
    dosyalar = []
    for f in d.files or []:
        yol = str(f).replace("\\", "/")
        if ".dist-info/licenses/" in yol or (".dist-info/" in yol and Path(yol).name in adlar):
            dosyalar.append(f)
    return d, dosyalar


def _blok(baslik: str, metin: str) -> list[str]:
    return ["", f"## {baslik}", "", "```", metin.rstrip(), "```"]


def uret(urun: str, surum: str, tablo: Path, dagitimlar: list[str], cikti: Path,
         ek_metinler: dict[str, Path] | None = None, lgpl: bool = True, python: bool = True) -> Path:
    """tablo: bilesen tablosunu iceren Markdown ("| Component |" satirindan itibaren alinir)."""
    metin = tablo.read_text(encoding="utf-8")
    if "| Component |" not in metin:
        raise LisansEksik(f"{tablo}: '| Component |' ile baslayan bilesen tablosu yok")
    parcalar = [f"# Third-party licenses — {urun} {surum}", "",
                f"{urun} uses the open-source components below. The full license texts follow the table.", "",
                metin[metin.index("| Component |"):].rstrip(), "", "# License texts"]
    if lgpl:
        parcalar += _blok("GNU Lesser General Public License v3", (BURASI / "LGPL-3.0.txt").read_text(encoding="utf-8"))
        parcalar += _blok("GNU General Public License v3 (incorporated by the LGPL v3)",
                          (BURASI / "GPL-3.0.txt").read_text(encoding="utf-8"))
    if python:
        parcalar += _blok("Python (PSF License)",
                          (Path(sys.base_prefix) / "LICENSE.txt").read_text(encoding="utf-8", errors="replace"))
    for baslik, yol in (ek_metinler or {}).items():
        parcalar += _blok(baslik, Path(yol).read_text(encoding="utf-8"))
    eksik = []
    for ad in dagitimlar:
        try:
            d, dosyalar = _lisans_dosyalari(ad)
        except md.PackageNotFoundError:
            eksik.append(f"{ad} (kurulu degil)")
            continue
        dosyalar = [f for f in dosyalar if not Path(str(f)).name.startswith(_DISLANAN_ONEKLER)]
        ad_norm = d.metadata["Name"].lower().replace("-", "_")
        if not dosyalar and ad_norm in _QT_DAGITIMLARI and lgpl:
            parcalar += ["", f"## {d.metadata['Name']} {d.version}", "",
                         "Used under the GNU Lesser General Public License v3 (full text above). "
                         "No commercial Qt license applies to this product."]
            continue
        if not dosyalar:
            eksik.append(f"{ad} (lisans dosyasi bildirmiyor)")
            continue
        for f in dosyalar:
            parcalar += _blok(f"{d.metadata['Name']} {d.version} — {Path(str(f)).name}",
                              Path(f.locate()).read_text(encoding="utf-8", errors="replace"))
    if eksik:
        raise LisansEksik("lisans metni bulunamadi: " + ", ".join(eksik) + " -- yayindan once ekleyin")
    cikti.parent.mkdir(parents=True, exist_ok=True)
    cikti.write_text("\n".join(parcalar) + "\n", encoding="utf-8")
    return cikti
