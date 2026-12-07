"""Kuralin hangi saatlerde gecerli oldugu (Pro: zamanlama). Saf Python, Qt/ag yok.

Model: bir kuralin sifir ya da daha fazla **araligi** olur.
  - Aralik yoksa kural HER ZAMAN gecerlidir (bugunku davranis; eski kurallar boyle okunur).
  - Aralik varsa kural yalnizca araliklardan birinin icindeyken gecerlidir.

Aralik: gunler (bit maskesi) + baslangic/bitis dakikasi. `bitis <= baslangic` ise
aralik gece yarisini asar ve BASLANGIC gunune sayilir: "Cuma 23:00-07:00" cumartesi
sabah 07:00'a kadar surer.

Neden dakika: saat/dakika ayri tutmak her karsilastirmada iki alan demek; gun ici
dakika tek sayi ve siralanabilir. Yerel saat kullaniliyor -- kullanici "gece 23'ten
sonra" derken kendi saatini kastediyor.

**Sicak yola dokunmaz:** bu modul zamanlayiciyla (saniyede bir tazeleme dongusu)
cagrilir, paket basina degil.
"""
import time
from dataclasses import dataclass

# Gun bitleri: 0 = Pazartesi ... 6 = Pazar (time.localtime().tm_wday ile ayni)
HER_GUN = 0b1111111
GUN_SAYISI = 7
GUNDE_DAKIKA = 24 * 60
# Bir aralik en az bu kadar surmeli. Kisa araliklar mod degisimini (SNIFF<->DIVERT)
# sik tetikler; her mod degisimi NETWORK handle'ini kapatip acar ve bir paket kaybi
# penceresi acar (satis/surumler.md S6 tuzak 4).
EN_KISA_ARALIK_DK = 5


@dataclass(frozen=True)
class Aralik:
    """gunler: bit maskesi (bit 0 = Pazartesi). baslangic/bitis: gun ici dakika."""

    gunler: int = HER_GUN
    baslangic: int = 0
    bitis: int = GUNDE_DAKIKA

    @property
    def sarmali_mi(self) -> bool:
        """Gece yarisini asiyor mu (23:00 - 07:00 gibi)."""
        return self.bitis <= self.baslangic

    @property
    def uzunluk_dk(self) -> int:
        if self.sarmali_mi:
            return GUNDE_DAKIKA - self.baslangic + self.bitis
        return self.bitis - self.baslangic

    def gun_var_mi(self, gun: int) -> bool:
        return bool(self.gunler & (1 << (gun % GUN_SAYISI)))

    def sozluk(self) -> dict:
        return {"gunler": self.gunler, "baslangic": self.baslangic, "bitis": self.bitis}


def _gecerli(gunler, baslangic, bitis) -> bool:
    return (isinstance(gunler, int) and 0 < gunler <= HER_GUN
            and isinstance(baslangic, int) and 0 <= baslangic < GUNDE_DAKIKA
            and isinstance(bitis, int) and 0 < bitis <= GUNDE_DAKIKA)


def sozlukten(ham) -> list[Aralik]:
    """Diskten okunan listeyi araliklara cevirir; anlasilmayan kayit ATLANIR.

    Bozuk bir aralik yuzunden kural tamamen kaybolmamali: kotu satir atlanir,
    kalanlar calisir.
    """
    araliklar = []
    for veri in ham or ():
        if not isinstance(veri, dict):
            continue
        gunler, baslangic, bitis = veri.get("gunler"), veri.get("baslangic"), veri.get("bitis")
        if _gecerli(gunler, baslangic, bitis):
            araliklar.append(Aralik(gunler, baslangic, bitis))
    return araliklar


def listeye(araliklar) -> list[dict]:
    return [a.sozluk() for a in araliklar]


def _icinde(aralik: Aralik, gun: int, dakika: int) -> bool:
    if not aralik.sarmali_mi:
        return aralik.gun_var_mi(gun) and aralik.baslangic <= dakika < aralik.bitis
    # Sarmali aralik iki parcaya bolunur: baslangic gununun sonu, ertesi gunun basi.
    if aralik.gun_var_mi(gun) and dakika >= aralik.baslangic:
        return True
    return aralik.gun_var_mi(gun - 1) and dakika < aralik.bitis


def etkin_mi(araliklar, zaman: float | None = None) -> bool:
    """Kural su an gecerli mi. Aralik YOKSA her zaman gecerli (eski davranis)."""
    if not araliklar:
        return True
    zaman = time.time() if zaman is None else zaman
    y = time.localtime(zaman)
    dakika = y.tm_hour * 60 + y.tm_min
    return any(_icinde(a, y.tm_wday, dakika) for a in araliklar)


def kisa_aralik_var_mi(araliklar) -> bool:
    """Duzenleyici uyarsin diye: cok kisa aralik mod degisimini sik tetikler."""
    return any(a.uzunluk_dk < EN_KISA_ARALIK_DK for a in araliklar)


def dakika_metni(dakika: int) -> str:
    """"HH:MM" -- ceviri gerektirmeyen sayisal gosterim."""
    return f"{dakika // 60:02d}:{dakika % 60:02d}"
