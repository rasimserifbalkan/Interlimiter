"""Exe'ye butunluk imzasi ekler ve dogrular (koruma/butunluk-imzasi.md S5).

    python araclar/imzala.py <exe>             # imzalar (blogu ekler)
    python araclar/imzala.py --dogrula <exe>   # URUNUN KENDI kodu ile dogrular

Dogrulamanin urunun kendi koduyla (`interlimiter/butunluk.py`) yapilmasi bilincli:
ayri bir dogrulayici yazilsaydi ikisi sessizce ayrisabilir ve "imzaladim" deyip
programin kabul etmedigi bir exe yayinlanabilirdi.

Bu dosya YALNIZ derleme makinesinde calisir, pakete girmez. Ozel anahtar
`%USERPROFILE%\\.gelkansoft\\derleme_anahtari.pem`'dedir; ne yazdirilir ne kopyalanir.

Ed25519 imzalama burada elle yazildi cunku ortak istemcinin `ed25519.py`'si yalniz
DOGRULAMA yapiyor (urunun imzalamaya ihtiyaci yok). Alan aritmetigi ve SHA-512 ondan
aliniyor; tekrar yazilmiyor.
"""
import argparse
import base64
import os
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KOK)

from interlimiter import butunluk  # noqa: E402
from interlimiter.lisans_istemcisi import ed25519 as ed  # noqa: E402
from interlimiter.lisans_istemcisi import urun_ayari  # noqa: E402

ANAHTAR_YOLU = os.path.join(os.path.expanduser("~"), ".gelkansoft", "derleme_anahtari.pem")
ANAHTAR_NO = 1          # butunluk-imzasi.md S3: "k derleme anahtarinin numarasi (simdilik 1)"
PKCS8_ED25519_BOYU = 48  # SEQUENCE(48) icinde son 32 bayt tohum


def _tohum_oku(yol: str) -> bytes:
    """PKCS#8 PEM'den Ed25519 tohumunu (32 bayt) cikarir.

    Icerik YAZDIRILMAZ. Bicim dogrulanir ki yanlis bir dosya sessizce kullanilmasin.
    """
    with open(yol, "rb") as d:
        ham = d.read()
    govde = b"".join(s.strip() for s in ham.splitlines() if b"-----" not in s)
    der = base64.b64decode(govde)
    if len(der) != PKCS8_ED25519_BOYU:
        raise SystemExit(
            f"Beklenmeyen anahtar bicimi ({len(der)} bayt DER, {PKCS8_ED25519_BOYU} bekleniyordu). "
            "Bu bir Ed25519 PKCS#8 ozel anahtari olmali.")
    return der[-32:]


def _kodla(nokta) -> bytes:
    """Egri noktasini 32 bayta sikistirir (ed25519.py'de yalniz acma vardi)."""
    x, y, z, _ = nokta
    zi = ed._ters(z)
    x, y = x * zi % ed._P, y * zi % ed._P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def imzala_mesaj(tohum: bytes, mesaj: bytes) -> bytes:
    """RFC 8032 Ed25519 imzasi (64 bayt)."""
    h = ed.sha512(tohum)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    acik = _kodla(ed._carp(a, ed._G))
    r = int.from_bytes(ed.sha512(h[32:] + mesaj), "little") % ed._Q
    R = _kodla(ed._carp(r, ed._G))
    k = int.from_bytes(ed.sha512(R + acik + mesaj), "little") % ed._Q
    s = (r + k * a) % ed._Q
    return R + s.to_bytes(32, "little")


def acik_anahtar(tohum: bytes) -> bytes:
    h = ed.sha512(tohum)
    a = int.from_bytes(h[:32], "little")
    a &= (1 << 254) - 8
    a |= 1 << 254
    return _kodla(ed._carp(a, ed._G))


def imzala(exe: str) -> None:
    with open(exe, "rb") as d:
        veri = d.read()

    if butunluk.blok_bul(veri) is not None:
        raise SystemExit("Bu exe zaten imzali. Yeniden derleyip tekrar deneyin.")

    tohum = _tohum_oku(ANAHTAR_YOLU)
    beklenen = urun_ayari.DERLEME.get(ANAHTAR_NO)
    uretilen = acik_anahtar(tohum)
    if beklenen and uretilen != beklenen:
        # Yanlis anahtarla imzalanmis exe'yi program reddederdi; burada yakalanir.
        raise SystemExit(
            "Derleme anahtari urun_ayari.DERLEME[%d] ile uyusmuyor. Yanlis anahtar "
            "dosyasi ya da eksik guncelleme." % ANAHTAR_NO)

    mesaj = butunluk.mesaj(veri, len(veri))
    if mesaj is None:
        raise SystemExit("PE dosyasi okunamadi: imzalanacak ozet hesaplanamadi.")
    imza = imzala_mesaj(tohum, mesaj)
    blok = imza + bytes([ANAHTAR_NO]) + b"\x00\x00\x00" + butunluk.ETIKET
    if len(blok) != butunluk.BLOK_BOYU:
        raise SystemExit("Blok boyu tutmuyor: %d" % len(blok))

    with open(exe, "ab") as d:
        d.write(blok)
    print(f"  imzalandi: +{len(blok)} bayt, anahtar k={ANAHTAR_NO}")


def dogrula(exe: str) -> int:
    """Urunun KENDI dogrulama koduyla kontrol eder."""
    tamam = butunluk.dosyayi_dogrula(exe)
    print("  dogrulama:", "gecti" if tamam else "BASARISIZ")
    return 0 if tamam else 1


def main() -> int:
    ayristirici = argparse.ArgumentParser(description="Butunluk imzasi ekle / dogrula")
    ayristirici.add_argument("exe")
    ayristirici.add_argument("--dogrula", action="store_true",
                             help="imzalamaz, urunun kendi koduyla dogrular")
    secenekler = ayristirici.parse_args()
    if not os.path.isfile(secenekler.exe):
        raise SystemExit("dosya yok: " + secenekler.exe)
    if secenekler.dogrula:
        return dogrula(secenekler.exe)
    imzala(secenekler.exe)
    return dogrula(secenekler.exe)


if __name__ == "__main__":
    raise SystemExit(main())
