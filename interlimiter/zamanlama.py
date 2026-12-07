"""Zamanlama denetleyicisi (Pro): kural su an gecerli mi, degisti mi.

`kota.py` ile ayni desen: burasi **karar** verir, **uygulamaz**. `netsh` cagirmaz,
Qt bilmez, motora dokunmaz. Uygulamayi cagiran taraf yapar ve yavas olani
(`gecici_engel`) `isci.py` uzerinden arka plana atar.

Iki sey burada kodlanmistir:

1. **Eylem yalniz DURUM DEGISINCE alinir.** `satis/surumler.md` S6 tuzak 4: aralik
   sinirini gecmek `limit_gerekli_mi()` sonucunu degistirebiliyor ve mod degisimi
   NETWORK handle'ini kapatip aciyor. Her zamanlayici turunda "su an gecerli mi"
   diye motora soylemek handle'i surekli acip kapardi. `degerlendir()` bu yuzden
   "su an ne olmali" degil "neyi degistirmem gerek" dondurur: bir sinir gecisi =
   bir degisim = bir mod degisimi.
2. **Kullanicinin kurali DEGISTIRILMEZ.** Aralik disinda kural "kapali" sayilir ama
   `kural.engelli` / `kural.indirme` alanlarina dokunulmaz; aralik gelince kullanici
   ne ayarladiysa o geri doner.
"""
from dataclasses import dataclass

from . import ozellikler
from .cekirdek import zamanlama as cekirdek
from .lisans_istemcisi import lisans, urun_ayari


@dataclass(frozen=True)
class Degisim:
    """Bir kuralin gecerlilik durumu degisti."""

    anahtar: str
    yol: str | None
    ad: str
    etkin: bool          # True: aralik basladi, kural uygulanmali


class Denetleyici:
    """Kurallarin zaman araliklarini izler, sinir gecislerini bildirir."""

    def __init__(self):
        # anahtar -> en son UYGULANMIS gecerlilik. Icinde olmayan kural "gecerli"
        # sayilir: zamanlamasi olmayan kural her zaman gecerlidir.
        self._durum: dict[str, bool] = {}

    def etkin_mi(self, anahtar: str) -> bool:
        """Kural su an gecerli mi (arayuz ve kota bunu sorar)."""
        return self._durum.get(anahtar, True)

    def unut(self, anahtar: str) -> None:
        self._durum.pop(anahtar, None)

    def degerlendir(self, kurallar: dict, simdi: float | None = None) -> list[Degisim]:
        """Bir zamanlayici turu. Doner: uygulanacak degisimler (cogu tur BOS)."""
        # --- Katman 3: arayuz kapisina GUVENME (tasks/katman3-tasarim.md) ---
        # Gerekcenin tamami `kota.py`de; ozeti: iki BAGIMSIZ kanit araniyor ve
        # kontrol her Pro yolunda AYRI yaziliyor -- ortak bir sarmalayici
        # olsaydi onu `return True` yapmak hepsini birden acardi.
        # [M] Ucretsiz surum kilitlenmez: reddedilince bos liste doner, `_durum`
        # degismez ve `etkin_mi()` varsayilan "gecerli" cevabini vermeye devam
        # eder -- yani kullanicinin kurallari calismaya devam eder.
        if not ozellikler.kullanilabilir("zamanlama"):
            return []
        try:
            belge = ozellikler.lisans_dosyasi().belge
            bilgi = lisans.belge_coz(belge, urun_ayari.ETKINLESTIRME) if belge else None
            if not bilgi or bilgi.get("m") != ozellikler.makine_ozeti():
                return []
        except Exception:  # noqa: BLE001 -- bozuk belge Pro'yu kapatir, program calisir
            return []

        degisimler: list[Degisim] = []
        for anahtar, kural in kurallar.items():
            yeni = cekirdek.etkin_mi(kural.zamanlama, simdi) if kural.zamanli_mi else True
            if yeni != self._durum.get(anahtar, True):
                degisimler.append(Degisim(anahtar, kural.yol, kural.ad, yeni))
            self._durum[anahtar] = yeni

        # Silinmis kurallari birak; biri geri gelirse "gecerli" varsayilaniyla baslar
        for anahtar in [a for a in self._durum if a not in kurallar]:
            del self._durum[anahtar]
        return degisimler
