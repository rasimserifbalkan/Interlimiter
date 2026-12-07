"""The only product-specific file of the Gelkansoft license client (koruma/lisans-standardi.md 4).

HOW TO USE: copy this file next to the shared files as `urun_ayari.py` and fill every field.
Copying a new client version replaces ed25519.py, lisans.py, etkinlestirme.py and __init__.py
only; it never overwrites urun_ayari.py.

ed25519.py, lisans.py and etkinlestirme.py are the same in every Gelkansoft product; a product
changes only this file. Identities come from lisans-standardi.md 3 and never change.

Public keys only. Private halves never come here: product license and activation keys live on the
server, the build key only on the build machine. Empty means "not set up yet": a compiled build
then keeps Pro off (Durum.YAPILANDIRILMAMIS) and the build script refuses to produce a release.

Fields (every one is required; the shared files read them at call time):

| Field            | Type               | Meaning                                                          | Read by |
|------------------|--------------------|------------------------------------------------------------------|---------|
| SITE_KODU        | str                | Product folder on gelkansoft.com, Paddle custom_data.urun_kodu, | lisans.makine_ozeti, lisans.durum_hesapla (GA-1 "u"), etkinlestirme (request "urun") |
|                  |                    | salt of the machine digest. Never changes.                       | |
| URUN_KODU        | int                | Product number in the key body (lisans-standardi.md 3)           | lisans.anahtar_coz |
| ON_EK            | str                | Key prefix, 2-4 capitals: "<ON_EK>-1-..."                        | lisans.anahtar_coz |
| KABUL_EDILEN_HAT | int                | Key line this program accepts (1 at first sale)                  | lisans.anahtar_coz |
| URUN             | bytes (32) or None | Public half of this product's license key pair (from gelkansoft) | the product (lisans.Anahtarlar) |
| ETKINLESTIRME    | {int: bytes (32)}  | GA-1 activation public keys by number k (shared by all products) | the product (lisans.Anahtarlar) |
| DERLEME          | {int: bytes (32)}  | Exe integrity public keys by number k (shared by all products)   | the product's integrity check |
| LISANS_DOSYASI   | pathlib.Path       | Where the license file lives (product data folder)               | the product's license store |
"""

from pathlib import Path

SITE_KODU = "<site kodu>"        # e.g. "blockfocus"
URUN_KODU = 0                    # e.g. 2 (lisans-standardi.md 3)
ON_EK = "<ONEK>"                 # e.g. "BF"
KABUL_EDILEN_HAT = 1

URUN = None          # product license key, 32 raw bytes: bytes.fromhex("...")  (sent by the gelkansoft.com session)
ETKINLESTIRME = {}   # GA-1 activation keys: {k: 32 raw bytes}                  (sent by the gelkansoft.com session)
# Shared build key 1 (private half only in %USERPROFILE%\.gelkansoft\derleme_anahtari.pem, generated 2026-09-27):
DERLEME = {1: bytes.fromhex("a0ee8cbfdfa3cec579c4efd57648fcdab58af1a25e182578a5bbbed37cdca0d4")}

# Product data folder: %LOCALAPPDATA%\<Product>\ (per-user install) or %ProgramData%\<Product>\ (per-machine install).
# Take it from the product's single path module (e.g. `from ..yollar import veri_dizini`).
LISANS_DOSYASI = Path("<veri klasoru>") / "lisans.json"
