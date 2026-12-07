"""Ortak lisans istemcisinin urune ozgu TEK dosyasi (koruma/lisans-standardi.md 4).

Yeni istemci surumu gelince yalniz dort ortak dosya (`__init__.py`, `ed25519.py`,
`lisans.py`, `etkinlestirme.py`) degistirilir; bu dosyanin uzerine YAZILMAZ.

Yalniz acik anahtarlar. Ozel yarilar buraya asla girmez: urun lisans ve
etkinlestirme anahtarlari sunucuda, derleme anahtari yalniz derleme makinesinde.

URUN ve ETKINLESTIRME **bos** -- "henuz kurulmadi" demek, beklenen hal: anahtarlari
gelkansoft.com oturumu verir. O zamana kadar derlenmis exe'de Pro KAPALI kalir
(Durum.YAPILANDIRILMAMIS) ve yayin derlemesi reddedilir. Ucretsiz surum bundan
etkilenmez: CLAUDE.md [M] "ucretsiz surum hicbir kosulda kilitlenmez".
"""
from pathlib import Path

from ..yollar import LISANS_DOSYASI as _LISANS_YOLU

# Kimlikler hic degismez (CLAUDE.md "Kimlikler", lisans-standardi.md 3)
SITE_KODU = "interlimiter"
URUN_KODU = 1
ON_EK = "INTL"
KABUL_EDILEN_HAT = 1

# Urun lisans acik anahtari (28 Eylul 2026, gelkansoft.com sunucusunda uretildi, kalici).
# ACIK yari; ozel yari yalniz sunucuda. Degistirilirse satilmis butun anahtarlar gecersizlesir.
URUN = bytes.fromhex("3d7ea4d18caa78e6dbef5fa70fe7554acef5bff7c9b67c3de2c4177358b69929")
# GA-1 etkinlestirme acik anahtarlari {k: 32 bayt} -- butun urunlerde ortak.
ETKINLESTIRME = {1: bytes.fromhex("afdc44fa132f97c760d08251d082a5d4a6a10b623108806cd5a3eb8af9437ecf")}
# Ortak derleme anahtari 1 (ozel yarisi yalniz %USERPROFILE%\.gelkansoft\derleme_anahtari.pem):
DERLEME = {1: bytes.fromhex("a0ee8cbfdfa3cec579c4efd57648fcdab58af1a25e182578a5bbbed37cdca0d4")}

# Veri klasoru urunun tek yol modulunden gelir (yollar.py), burada ikinci kez hesaplanmaz.
LISANS_DOSYASI = Path(_LISANS_YOLU)
