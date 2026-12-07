"""Veri klasoru ve dosya yollari -- TEK yer (talimat S3.1, S5.4).

Yol bilgisi tek dosyada durur ki klasor adi ya da konumu degisirse tek yerden
degissin. Yonetici yetkisi gerektiren bir urun oldugumuz icin veri
`%ProgramData%` altinda (S5.4 tablosu).
"""
import os

from . import UYGULAMA_ADI

# %ProgramData%\Interlimiter -- yazmak icin yonetici yetkisi gerekir, zaten sart
VERI_DIZINI = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), UYGULAMA_ADI)

KURALLAR_DOSYASI = os.path.join(VERI_DIZINI, "kurallar.json")
# Kullanici tercihleri (dil, birim, salterler). Kurallardan AYRI dosya:
# kurallar bozulursa tercihler, tercihler bozulursa kurallar kaybolmasin.
AYARLAR_DOSYASI = os.path.join(VERI_DIZINI, "ayarlar.json")
GUNLUK_DOSYASI = os.path.join(VERI_DIZINI, "interlimiter.log")
#: Python'un yakalayamadigi cokusler (access violation, fatal error) buraya
#: yazilir -- normal gunluge yazilamayacak kadar erken/sert olan durumlar (S5.6).
COKME_DOSYASI = os.path.join(VERI_DIZINI, "cokme.log")
# Ortak lisans istemcisi buraya yaziyor (lisans_istemcisi/urun_ayari.py okur)
LISANS_DOSYASI = os.path.join(VERI_DIZINI, "lisans.json")
# Kota sayaclari (Pro). Kurallardan AYRI dosya: saniyeler icinde degisen bir veri,
# nadiren degisen kural dosyasiyla ayni dosyada tutulursa her yazimda kurallar da
# yeniden yazilir ve bozulma riski oraya da bulasir.
KULLANIM_DOSYASI = os.path.join(VERI_DIZINI, "kullanim.json")
# Adlandirilmis kural kumeleri (Pro: profiller). Aktif kurallardan AYRI dosya:
# boylece kurallar.json semasi hic degismiyor ve goc gerekmiyor.
PROFILLER_DOSYASI = os.path.join(VERI_DIZINI, "profiller.json")


def veri_dizinini_hazirla() -> None:
    os.makedirs(VERI_DIZINI, exist_ok=True)


def diske_yaz(dosya) -> None:
    """Acik dosyayi GERCEKTEN diske indir (`os.replace`den once cagrilir).

    `os.replace` yalnizca yeniden adlandirmayi atomik yapar; yeni dosyanin
    ICERIGI hala isletim sistemi onbelleginde olabilir. Temiz olmayan bir
    kapanista (elektrik, zorla yeniden baslatma, mavi ekran) dizin girdisi yeni
    dosyayi gosterirken icerik bos kalabiliyor -- sonuc SIFIR BAYTLIK dosya.
    Okuyan taraf `JSONDecodeError` goruyor ve veri gitmis oluyor.

    Bu, `kurallar.json` icin kullanicinin BUTUN kurallarini kaybetmesi demek.
    29 Eylul 2026'da gunlukte tekrar eden "profil dosyasi okunamadi
    istisna=JSONDecodeError" satirlarinin en olasi sebebi buydu.
    """
    dosya.flush()
    os.fsync(dosya.fileno())


def yol_anahtari(exe_yolu: str) -> str:
    """Kural anahtari: buyuk/kucuk harf ve kisa yol farklarini eler.

    DEGISTIRILEMEZ: bu deger `kurallar.json` icinde anahtar olarak saklaniyor.
    Hesap degisirse kullanicinin kayitli kurallari bulunamaz hale gelir.
    """
    return os.path.normcase(os.path.normpath(exe_yolu))
