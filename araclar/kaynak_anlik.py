"""Kaynak anlik goruntusu: yayinlanan surumun kaynagini tek zip'te dondurur.

Bu depo bir git deposu DEGIL, yani "dal" ve "geri al" yok. Bir sonraki surumun
kodu yazilmadan once yayinlanan surumun kaynagi buraya donduruluyor; geri donus
yolu bu zip.

Kullanim:
    python araclar/kaynak_anlik.py 1.0.5

Cikti: build\\surumler\\interlimiter-<surum>-kaynak.zip + SHA256 (ekrana).
SHA256 elle `DEGISIKLIKLER.md`deki o surumun kaydina yazilir.

Elle zip'lemek yerine betik olmasinin sebebi: yanlis DISLAMA. `build/` ya da
`dist/` kazara girerse zip yuzlerce MB olur; `.claude/` ya da `deney/` kazara
CIKARSA geri donus eksik olur. Liste burada, tek yerde.
"""
import argparse
import hashlib
import os
import pathlib
import sys
import zipfile

KOK = pathlib.Path(__file__).resolve().parent.parent
CIKTI_KLASORU = KOK / "build" / "surumler"

#: Kaynaga girmeyen klasorler. Uretilen ya da indirilen her sey disarida.
DISLANAN_KLASOR = {
    "build",            # derleme ciktilari (bu zip de oraya yaziliyor)
    "dist",             # kurulum exe'leri; site/indirmeler'de saklaniyor
    ".venv", "venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "node_modules",
    ".git",
}

#: Kaynaga girmeyen dosya uzantilari.
DISLANAN_UZANTI = {".pyc", ".pyo", ".log", ".zip"}

#: Sir tasiyabilecek dosyalar. Bunlardan biri bulunursa zip YAZILMAZ.
#: Sebep: anlik goruntu bir gun yedek diye baska bir yere kopyalanabilir; oraya
#: sir gitmemeli. Dislayip sessizce devam etmek YANLIS olurdu -- depoda ozel
#: anahtar durdugunu kimse fark etmezdi. Durmak, sorunu gorunur kilar.
SIR_UZANTI = {".pem", ".key", ".pfx", ".p12", ".db"}
SIR_AD_PARCASI = ("ozel_anahtar",)
#: `.env` sir sayilir; ornek dosyalari degil.
ENV_IZINLI = {".env.ornek", ".env.example", ".env.sample"}


def dahil_mi(yol: pathlib.Path) -> bool:
    goreli = yol.relative_to(KOK)
    if any(parca in DISLANAN_KLASOR for parca in goreli.parts):
        return False
    return yol.suffix.lower() not in DISLANAN_UZANTI


def dosyalari_topla() -> list:
    """Dislanan klasorlere GIRMEDEN topla.

    Olculdu (1 Ekim 2026): `rglob("*")` + sonradan eleme 385 dosya icin **5,4 sn**
    suruyordu, cunku `build/` ve `dist/` agaclarinin tamamini geziyordu
    (Nuitka ciktisi binlerce dosya, dist yuz MB'larca exe). `os.walk` ile
    dallari BUDAYINCA is bitiyor; sonuc kumesi ayni.
    """
    toplanan = []
    for kok, klasorler, dosyalar in os.walk(KOK):
        klasorler[:] = [k for k in klasorler if k not in DISLANAN_KLASOR]
        for ad in dosyalar:
            yol = pathlib.Path(kok) / ad
            if dahil_mi(yol):
                toplanan.append(yol)
    return sorted(toplanan)


def sir_mi(yol: pathlib.Path) -> bool:
    """Bu dosya sir tasiyabilir mi? (ADA bakilir, ICERIK OKUNMAZ)"""
    ad = yol.name.lower()
    if ad in ENV_IZINLI:
        return False
    if ad == ".env" or ad.startswith(".env."):
        return True
    if yol.suffix.lower() in SIR_UZANTI:
        return True
    if ".sqlite" in ad:
        return True
    return any(parca in ad for parca in SIR_AD_PARCASI)


def sirlari_bul(dosyalar: list) -> list:
    return [d for d in dosyalar if sir_mi(d)]


def anlik_al(surum: str, hedef: pathlib.Path | None = None) -> tuple[pathlib.Path, str, int]:
    """(zip yolu, SHA256, dosya sayisi). Var olan zip'in USTUNE YAZMAZ."""
    hedef = hedef or (CIKTI_KLASORU / f"interlimiter-{surum}-kaynak.zip")
    if hedef.exists():
        raise SystemExit(
            f"DURDU: {hedef} zaten var. Yayinlanan bir surumun kaynagi bir kez "
            "dondurulur; ustune yazmak geri donus noktasini yok eder.")
    hedef.parent.mkdir(parents=True, exist_ok=True)
    dosyalar = dosyalari_topla()
    if not dosyalar:
        raise SystemExit("DURDU: hic dosya toplanmadi")

    # SIR TARAMASI zip YAZILMADAN once: yarim yazilmis bir zip sir tasiyabilir.
    # Yalniz DOSYA ADI yazilir, icerik okunmaz ve basilmaz.
    sirlar = sirlari_bul(dosyalar)
    if sirlar:
        satirlar = "\n".join(f"    {d.relative_to(KOK).as_posix()}" for d in sirlar[:20])
        raise SystemExit(
            "DURDU: anlik goruntuye girecek dosyalar arasinda SIR tasiyabilecek "
            f"{len(sirlar)} dosya var; zip YAZILMADI.\n{satirlar}\n"
            "    Bu dosyalar depoda durmamali: tasiyin, sonra tekrar calistirin. "
            "(Icerikleri okunmadi.)")

    with zipfile.ZipFile(hedef, "w", zipfile.ZIP_DEFLATED) as z:
        for d in dosyalar:
            z.write(d, d.relative_to(KOK).as_posix())
    ozet = hashlib.sha256(hedef.read_bytes()).hexdigest()
    return hedef, ozet, len(dosyalar)


def main() -> int:
    ayristirici = argparse.ArgumentParser(description=__doc__)
    ayristirici.add_argument("surum", help="ornek: 1.0.5")
    secenekler = ayristirici.parse_args()

    beyan = (KOK / "interlimiter" / "__init__.py").read_text(encoding="utf-8")
    if f'SURUM = "{secenekler.surum}"' not in beyan:
        raise SystemExit(
            f"DURDU: interlimiter/__init__.py SURUM degeri {secenekler.surum} degil. "
            "Anlik goruntu, YAYINLANAN surumun kaynagi olmali.")

    yol, ozet, sayi = anlik_al(secenekler.surum)
    print(f"  {yol.relative_to(KOK).as_posix()}")
    print(f"  {sayi:,} dosya, {yol.stat().st_size:,} B")
    print(f"  SHA256 {ozet}")
    print()
    print("  Bu SHA256'yi DEGISIKLIKLER.md'deki " + secenekler.surum + " kaydina yazin.")
    print("  Bir sonraki surumun kodu ancak bundan sonra baslar.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
