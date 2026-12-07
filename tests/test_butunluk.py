"""Exe butunluk imzasi (koruma/butunluk-imzasi.md).

Iki katman sinaniyor:

1. **Saf mantik** -- sentetik bir PE ustunde: blok bulma, ozetin hangi alanlari
   DISARIDA biraktigi. Bunlar ozel anahtar gerektirmez, her makinede calisir.
2. **Gercek exe** -- derlenmis ve imzalanmis exe varsa uctan uca: imza gecerli,
   tek bayt degisince reddediliyor, blok silinince reddediliyor. Exe yoksa atlanir
   (derleme yapilmamis bir makinede testler kirilmasin).
"""
import pathlib
import struct

import pytest

from interlimiter import butunluk

KOK = pathlib.Path(__file__).resolve().parent.parent
GERCEK_EXE = KOK / "build" / "nuitka" / "baslat.dist" / "Interlimiter.exe"


def _sentetik_pe(boy: int = 512) -> bytearray:
    """Butunluk kodunun okudugu alanlari tasiyan en kucuk PE iskeleti.

    Gercek bir program degil; yalnizca ofset hesabini sinamak icin.
    """
    veri = bytearray(b"\x00" * boy)
    veri[0:2] = b"MZ"
    pe = 0x80
    struct.pack_into("<I", veri, 0x3C, pe)
    veri[pe:pe + 4] = b"PE\0\0"
    opsiyonel = pe + 24
    struct.pack_into("<H", veri, opsiyonel, 0x20B)      # PE32+
    # Govdeye taninabilir bir desen: ozet degisikligi olculebilsin
    for i in range(0x140, boy):
        veri[i] = i & 0xFF
    return veri


def _checksum_ve_guvenlik(veri):
    pe = struct.unpack_from("<I", veri, 0x3C)[0]
    opsiyonel = pe + 24
    return opsiyonel + 64, opsiyonel + 112 + 32


# ---------------------------------------------------------------- saf mantik

def test_imzasiz_dosyada_blok_yok():
    assert butunluk.blok_bul(bytes(_sentetik_pe())) is None


def test_blok_bulunuyor():
    veri = _sentetik_pe()
    basi = len(veri)
    veri += b"\x11" * 64 + bytes([1]) + b"\x00\x00\x00" + butunluk.ETIKET
    assert butunluk.blok_bul(bytes(veri)) == basi


def test_hizalama_sifirlari_atlaniyor():
    """Authenticode sertifika tablosunu 8'e hizaliyor; arada 7'ye kadar sifir olabilir."""
    veri = _sentetik_pe()
    basi = len(veri)
    veri += b"\x11" * 64 + bytes([1]) + b"\x00\x00\x00" + butunluk.ETIKET
    veri += b"\x00" * 7                      # Authenticode hizalamasi
    assert butunluk.blok_bul(bytes(veri)) == basi


def test_ozet_checksum_ve_guvenlik_girdisini_disarida_birakir():
    """Bu iki alan imzadan SONRA degisebiliyor; ozete girerlerse imza kirilirdi."""
    veri = _sentetik_pe()
    checksum, guvenlik = _checksum_ve_guvenlik(veri)
    once = butunluk.ozet(bytes(veri), len(veri))
    assert once is not None

    for yer, kac in ((checksum, 4), (guvenlik, 8)):
        degisik = bytearray(veri)
        for i in range(kac):
            degisik[yer + i] ^= 0xFF
        assert butunluk.ozet(bytes(degisik), len(degisik)) == once, (
            f"ofset {yer} ozete giriyor -- Authenticode sonrasi imza kirilir")


def test_ozet_govde_degisince_degisir():
    veri = _sentetik_pe()
    once = butunluk.ozet(bytes(veri), len(veri))
    veri[0x180] ^= 0xFF   # govde bolgesi (0x140 sonrasi desenli)
    assert butunluk.ozet(bytes(veri), len(veri)) != once


def test_mesaj_site_kodunu_iceriyor():
    """Bir urunun imzasi baska urunde gecerli olmamali (S2: mesaja site kodu girer)."""
    veri = bytes(_sentetik_pe())
    m = butunluk.mesaj(veri, len(veri))
    assert m is not None
    assert m.startswith(butunluk.MESAJ_ONEKI)
    assert b"interlimiter" in m


def test_pe_olmayan_dosya_sessizce_reddedilir(tmp_path):
    sahte = tmp_path / "sahte.exe"
    sahte.write_bytes(b"bu bir PE degil")
    assert butunluk.dosyayi_dogrula(str(sahte)) is False


def test_olmayan_dosya_reddedilir(tmp_path):
    assert butunluk.dosyayi_dogrula(str(tmp_path / "yok.exe")) is False


# ---------------------------------------------------------------- gercek exe

def _gercek_exe_veya_atla() -> bytes:
    if not GERCEK_EXE.is_file():
        pytest.skip("derlenmis exe yok (python araclar/derle.py --deneme)")
    return GERCEK_EXE.read_bytes()


def test_gercek_exe_imzasi_gecerli():
    _gercek_exe_veya_atla()
    assert butunluk.dosyayi_dogrula(str(GERCEK_EXE)) is True, (
        "derlenmis exe imzasiz ya da imzasi bozuk -- derleme hatti imzalamiyor mu?")


def test_gercek_exe_tek_bayt_degisince_reddedilir(tmp_path):
    veri = bytearray(_gercek_exe_veya_atla())
    yer = len(veri) // 2
    veri[yer] ^= 0xFF
    kopya = tmp_path / "kurcalanmis.exe"
    kopya.write_bytes(bytes(veri))
    assert butunluk.dosyayi_dogrula(str(kopya)) is False, (
        "kurcalanmis exe dogrulamayi gecti -- butunluk kontrolu ise yaramiyor")


def test_gercek_exe_blok_silinince_reddedilir(tmp_path):
    veri = _gercek_exe_veya_atla()
    basi = butunluk.blok_bul(veri)
    assert basi is not None
    kopya = tmp_path / "imzasiz.exe"
    kopya.write_bytes(veri[:basi])
    assert butunluk.dosyayi_dogrula(str(kopya)) is False
