"""Exe butunluk imzasinin URUN TARAFINDAKI dogrulamasi (koruma/butunluk-imzasi.md).

Derleme betigi ana exe'yi ortak derleme anahtarimizla (Ed25519) imzalar; program
acilista kendi dosyasini dogrular. Dosya degistirilmisse **yalniz Pro kapanir**:
program cokmez, ucretsiz ozellikler calisir ([M] "ucretsiz surum kilitlenmez").

Ozet (S2): PE dosyasinin SHA-256'si, su alanlar HARIC --
  1. Optional header'daki CheckSum (4 bayt)
  2. Data directory'deki Security girdisi (8 bayt)
  3. Bizim imza blogumuz ve ondan sonrasi (hizalama sifirlari + Authenticode
     sertifika tablosu). Ikisi de imzadan SONRA eklendigi icin disarida kalmali;
     boylece ileride Authenticode imzasi eklense de bizim imza gecerli kalir.

Imza blogu (S3): dosyanin sonunda 76 bayt --
    imza (64) | k (1) | 0x00 0x00 0x00 | "GKIMZA01" (8)

Hicbir fonksiyon istisna sizdirmaz: butunluk kontrolu programin ACILISINI
engellemez, yalnizca Pro kararina katilir.
"""
import hashlib
import struct
import sys

from . import gunluk
from .lisans_istemcisi import ed25519, urun_ayari

ETIKET = b"GKIMZA01"
BLOK_BOYU = 76
MESAJ_ONEKI = b"GKIMZA1\n"
# Authenticode sertifika tablosunu 8'e hizaliyor: blokla tablo arasinda en cok
# 7 sifir bayt olabilir.
HIZALAMA_PAYI = 7


def derlenmis_mi() -> bool:
    """Nuitka ile derlenmis mi (talimat S7.2)."""
    return "__compiled__" in globals()


def exe_yolu() -> str:
    """Dogrulanacak dosyanin yolu: CALISAN surecin kendi dosyasi.

    **`sys.executable` KULLANILMAZ.** Nuitka `--standalone` onu dist klasorunun
    icindeki *kurgusal* bir `python.exe`'ye ayarliyor; o dosya diskte YOK, acilinca
    FileNotFoundError geliyor ve butunluk her zaman "bozuk" sayiliyordu -- yani
    gecerli lisansla bile Pro acilmiyordu (29 Eylul 2026'da derlenmis exe'de
    olculdu, Nuitka 4.2.2).

    `GetModuleFileNameW(NULL, ...)` calisan surecin gercek yolunu isletim
    sisteminden alir: `sys.argv[0]`nin aksine goreli olamaz ve cagiran tarafindan
    degistirilemez. Onefile'a (butunluk-imzasi.md S4 secenek B) gecilirse burasi
    yine gozden gecirilmeli: orada calisan dosya gecici klasordeki kopyadir.

    Cagrilamazsa `sys.executable`a duser: kaynaktan calistirmada zaten dogru deger
    odur ve orada butunluk kontrolu yapilmiyor.
    """
    try:
        import ctypes
        from ctypes import wintypes

        cekirdek = ctypes.WinDLL("kernel32", use_last_error=True)
        tampon = ctypes.create_unicode_buffer(32768)
        n = cekirdek.GetModuleFileNameW(wintypes.HMODULE(0), tampon, len(tampon))
        if n:
            return tampon.value
        # n == 0 = basarisiz. SESSIZCE dusmuyoruz: dusulen deger tam da bu
        # fonksiyonun kacindigi bozuk deger, ve tek belirtisi "imza
        # dogrulanamadi" satiri olurdu -- hata ayiklayan kisi yolun mu yoksa
        # imzanin mi bozuk oldugunu ayirt edemezdi.
        gunluk.g().warning("calisan dosyanin yolu alinamadi kod=%s, sys.executable denenecek",
                           ctypes.get_last_error())
    except Exception:  # noqa: BLE001 -- butunluk kontrolu acilisi engellemez
        gunluk.g().warning("calisan dosyanin yolu sorgulanamadi, sys.executable denenecek")
    return sys.executable


def _pe_alanlari(veri: bytes) -> tuple[int, int, int, int] | None:
    """(checksum_ofseti, security_girdi_ofseti, sertifika_basi, sertifika_boyu)."""
    if len(veri) < 0x40 or veri[:2] != b"MZ":
        return None
    pe = struct.unpack_from("<I", veri, 0x3C)[0]
    if pe + 24 > len(veri) or veri[pe:pe + 4] != b"PE\0\0":
        return None
    opsiyonel = pe + 24
    if opsiyonel + 2 > len(veri):
        return None
    sihir = struct.unpack_from("<H", veri, opsiyonel)[0]
    if sihir == 0x10B:          # PE32
        dizin_basi = opsiyonel + 96
    elif sihir == 0x20B:        # PE32+
        dizin_basi = opsiyonel + 112
    else:
        return None
    checksum = opsiyonel + 64
    guvenlik = dizin_basi + 4 * 8      # 5. dizin girdisi (0'dan sayarak 4)
    if guvenlik + 8 > len(veri):
        return None
    # DIKKAT: Security girdisinde "VirtualAddress" aslinda DOSYA OFSETIDIR.
    sertifika_basi, sertifika_boyu = struct.unpack_from("<II", veri, guvenlik)
    return checksum, guvenlik, sertifika_basi, sertifika_boyu


def blok_bul(veri: bytes) -> int | None:
    """Imza blogunun basladigi ofset; blok yoksa None."""
    alanlar = _pe_alanlari(veri)
    if alanlar is None:
        return None
    _, _, sertifika_basi, sertifika_boyu = alanlar
    son = sertifika_basi if sertifika_boyu and sertifika_basi <= len(veri) else len(veri)
    atlanan = 0
    while son > 0 and veri[son - 1] == 0 and atlanan < HIZALAMA_PAYI:
        son -= 1
        atlanan += 1
    if son < BLOK_BOYU or veri[son - 8:son] != ETIKET:
        return None
    return son - BLOK_BOYU


def ozet(veri: bytes, blok_basi: int) -> bytes | None:
    """Imzalanan mesajin SHA-256'si. blok_basi: blok eklenmeden onceki dosya sonu."""
    alanlar = _pe_alanlari(veri)
    if alanlar is None:
        return None
    checksum, guvenlik, _, _ = alanlar
    if not (checksum + 4 <= guvenlik and guvenlik + 8 <= blok_basi <= len(veri)):
        return None
    # memoryview: dilimler KOPYALANMIYOR. `veri[:checksum]` biciminde yazilinca
    # 16 MB'lik exe'de iki kez ~16 MB kopya cikiyordu; olculdu, dogrulamanin
    # suresi bunun yarisiydi.
    g = memoryview(veri)
    h = hashlib.sha256()
    h.update(g[:checksum])
    h.update(g[checksum + 4:guvenlik])
    h.update(g[guvenlik + 8:blok_basi])
    return h.digest()


def mesaj(veri: bytes, blok_basi: int) -> bytes | None:
    """Imzalanan mesaj: onek + site kodu + ozet (butunluk-imzasi.md S2)."""
    o = ozet(veri, blok_basi)
    if o is None:
        return None
    return MESAJ_ONEKI + urun_ayari.SITE_KODU.encode() + b"\n" + o


def dosya_durumu(yol: str, gunluge_yaz: bool = True) -> bool | None:
    """Uc durumlu sonuc. Hicbir kosulda istisna firlatmaz.

    - `True`  imza gecerli
    - `False` imza YOK ya da BOZUK -- kesin karar
    - `None`  **karar verilemedi**: dosya okunamadi

    `None` ile `False` ayri, cunku ikisinin sonucu ayri olmali: bozuk imza kalici
    bir gercek, okunamayan dosya cogu zaman GECICI (antivirus taze exe'yi ilk
    saniyelerde paylasimsiz aciyor, ag surucusu bir an dusuyor). Ikisi ayni
    sayilirsa gecici bir okuma hatasi "imza bozuk" diye onbellege yazilir ve
    parasini odemis kullanici oturum boyunca Pro'yu kaybeder.

    `gunluge_yaz=False` YALNIZ `--butunluk` tanilama bayragi icin: gunlugu kurmak
    `%ProgramData%\\Interlimiter\\` klasorunu aciyor, yani kurulu olmayan bir
    makinede "sunu calistir" denince klasor ve log dosyasi yoktan var oluyordu.
    O bayrak gercekten yan etkisiz olmali.
    """
    def uyar(mesaj_metni, *arglar):
        if gunluge_yaz:
            gunluk.g().warning(mesaj_metni, *arglar)

    try:
        with open(yol, "rb") as d:
            veri = d.read()
    except OSError as e:
        uyar("butunluk icin dosya okunamadi kod=%s", getattr(e, "errno", "?"))
        return None

    blok = blok_bul(veri)
    if blok is None:
        return False
    imza = veri[blok:blok + 64]
    k = veri[blok + 64]
    acik = urun_ayari.DERLEME.get(k)
    if not acik or len(acik) != 32:
        return False
    m = mesaj(veri, blok)
    if m is None:
        return False
    try:
        return bool(ed25519.dogrula(acik, m, imza))
    except Exception:  # noqa: BLE001 -- dogrulayici ne atarsa atsin Pro kapanir, program acilir
        uyar("butunluk dogrulamasi beklenmedik bicimde bitti")
        return False


def dosyayi_dogrula(yol: str) -> bool:
    """`dosya_durumu` ile ayni, ama okunamayan dosya da False sayilir.

    Kesin bir cevap isteyen cagiranlar icin (derleme betigi, testler). Pro karari
    bunu DEGIL `durum()`u kullanir: orada "okunamadi" ile "bozuk" ayri tutulmali.
    """
    return dosya_durumu(yol) is True


def durum() -> bool | None:
    """Bu programin butunlugu tamam mi -- uc durumlu.

    Kaynaktan calisirken imzalanacak bir exe yok: True (butunluk-imzasi.md S4
    "kaynaktan calisirken atlanir"). Derlenmis halde `None` = dosya okunamadi,
    karar verilemedi (cagiran yeniden denemeli, KALICI saymamali).
    """
    if not derlenmis_mi():
        return True
    sonuc = dosya_durumu(exe_yolu())
    if sonuc is False:
        gunluk.g().warning("butunluk imzasi dogrulanamadi")
    return sonuc


def dogrula() -> bool:
    """Bu programin butunlugu tamam mi.

    Kaynaktan calisirken imzalanacak bir exe yok: True (butunluk-imzasi.md S4
    "kaynaktan calisirken atlanir"). Derlenmis halde imza YOKSA ya da bozuksa
    False -- Pro kapanir, program calismaya devam eder.
    """
    return durum() is True
