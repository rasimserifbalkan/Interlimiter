"""Kota denetleyicisi (Pro): kullanimi olcer, ne yapilmasi gerektigine karar verir.

Burasi **karar** verir, **uygulamaz**: `netsh` cagirmaz, Qt bilmez, motora dokunmaz.
Uygulamayi cagiran taraf (arayuzun zamanlayicisi) yapar ve yavas olani (`engel_uygula`,
olculen sure 383 ms) `isci.py` uzerinden arka plana atar.

Iki tasarim karari:

1. **Kullanicinin kurali DEGISTIRILMEZ.** Kota dolunca `kural.engelli = True` yazmak
   kullaniciya "ben engellemedim ki" dedirtirdi ve donem donunce hangi engelin ona ait
   oldugu bilinemezdi. Onun yerine kotanin **etkisi** ayri tutuluyor; motora uygulanan
   sey "kullanicinin kurali + kotanin etkisi". Donem donunce etki kalkar, kullanicinin
   kendi engeli/limiti oldugu gibi kalir.
2. **Eylem yalniz DURUM DEGISINCE alinir.** Her zamanlayici turunda `netsh` cagirmak
   arayuzu kilitler (`satis/surumler.md` S6 tuzak 3). `degerlendir()` bu yuzden "su an
   ne olmali" degil, "neyi degistirmem gerek" dondurur.
"""
import time
from dataclasses import dataclass

from . import ozellikler
from .cekirdek import kullanim
from .lisans_istemcisi import lisans, urun_ayari


@dataclass(frozen=True)
class Etki:
    """Kotanin bir uygulama uzerindeki etkisi. Kullanicinin kuralindan AYRI."""

    engelle: bool = False
    indirme: int = 0      # bayt/sn, 0 = kotadan kaynaklanan limit yok
    yukleme: int = 0

    @property
    def bos_mu(self) -> bool:
        return not self.engelle and not self.indirme and not self.yukleme


ETKISIZ = Etki()


@dataclass(frozen=True)
class Degisim:
    """Motora yansitilmasi gereken tek bir degisiklik."""

    anahtar: str
    yol: str | None
    ad: str
    onceki: Etki
    yeni: Etki

    @property
    def engel_degisti(self) -> bool:
        """True ise yavas yol (`netsh`) gerekiyor -- isci uzerinden calistirilmali."""
        return self.onceki.engelle != self.yeni.engelle

    @property
    def limit_degisti(self) -> bool:
        return (self.onceki.indirme, self.onceki.yukleme) != (self.yeni.indirme, self.yeni.yukleme)


def _etki_hesapla(kural, karar: kullanim.Karar) -> Etki:
    """Kota dolmussa kuralin eylemine gore etki. Dolmamissa etki yok."""
    if not karar.asildi:
        return ETKISIZ
    if kural.kota_eylem == kullanim.KES:
        return Etki(engelle=True)
    # Yavaslatma: kullanicinin kendi limiti daha dusukse ona dokunma (daha kisitlayici
    # olan kazanir; kota bir programi HIZLANDIRMAZ).
    yavas = max(1, kural.kota_yavas)
    indirme = min(kural.indirme, yavas) if kural.indirme else yavas
    yukleme = min(kural.yukleme, yavas) if kural.yukleme else yavas
    return Etki(indirme=indirme, yukleme=yukleme)


class Denetleyici:
    """Kullanim sayaclarini besler, kota kararlarini ve degisimleri uretir."""

    def __init__(self, depo):
        """depo: `kullanim_deposu.KullanimDeposu` (kalici sayaclar)."""
        self.depo = depo
        self._etkiler: dict[str, Etki] = {}
        self._kararlar: dict[str, kullanim.Karar] = {}
        self._uyarilan: set[tuple[str, str]] = set()   # (anahtar, donem) -- donem basina bir kez

    def etki(self, anahtar: str) -> Etki:
        """Motora uygulanmis olan kota etkisi (arayuz gostermek icin sorar)."""
        return self._etkiler.get(anahtar, ETKISIZ)

    def karar(self, anahtar: str) -> kullanim.Karar | None:
        """Son hesaplanan kota durumu (kullanilan/kalan/yuzde)."""
        return self._kararlar.get(anahtar)

    def unut(self, anahtar: str) -> None:
        """Kural silindi: etkiyi ve karari birak (sayac dosyada kalir)."""
        self._etkiler.pop(anahtar, None)
        self._kararlar.pop(anahtar, None)

    def sayaclari_guncelle(self, kurallar: dict, sayaclar: dict[str, int],
                           simdi: float | None = None) -> None:
        """Pro KAPALIYKEN cagrilir: sayaclar ve gosterim guncel kalir, eylem alinmaz.

        Neden eylemden ayri: Pro kapaliyken `degerlendir()` hic cagrilmasaydi
        sayaclar donar ve Pro acildiginda kullaniciya yanlis "kalan" gosterirdik.
        Etkiye dokunulmadigi icin Pro acilinca ilk tur dogru degisimi uretir.
        """
        self._olc(kurallar, sayaclar, simdi)

    def _olc(self, kurallar: dict, sayaclar: dict[str, int],
             simdi: float | None) -> tuple[float, str]:
        """Sayaclari besler ve kararlari gunceller; ETKI uretmez."""
        simdi = time.time() if simdi is None else simdi
        kullanma = self.depo.kullanim
        for anahtar, kural in kurallar.items():
            if not kural.kotali_mi:
                self._kararlar.pop(anahtar, None)
                continue
            kumulatif = sayaclar.get(anahtar)
            if kumulatif is not None:
                kullanma.guncelle(anahtar, kumulatif, simdi)
            self._kararlar[anahtar] = kullanim.kota_karari(
                kural.kota_bayt, kural.kota_uyari, kullanma.toplam(anahtar, simdi))
        return simdi, kullanim.donem_anahtari(kullanma.tip, simdi)

    def degerlendir(self, kurallar: dict, sayaclar: dict[str, int],
                    simdi: float | None = None,
                    etkin_kurallar: set | None = None
                    ) -> tuple[list[Degisim], list[tuple[str, kullanim.Karar]]]:
        """Bir zamanlayici turu (Pro ACIKKEN).

        kurallar: anahtar -> Kural (yalniz kotali olanlar dikkate alinir)
        sayaclar: anahtar -> kumulatif bayt (motorun sayacindan)
        etkin_kurallar: zamanlama araliginin ICINDE olanlar. Verilirse, disarida
            kalan kuralin kotasi UYGULANMAZ ve varsa etkisi geri alinir -- aralik
            disinda kural butunuyle kapali sayilir, kotasi da onun parcasi.

        Doner: (uygulanacak degisimler, yeni uyarilar). Ikisi de bos ise yapilacak
        is yok -- zamanlayicinin cogu turu boyle gecer ve hicbir sey cagrilmaz.
        """
        # --- Katman 3: arayuz kapisina GUVENME (tasks/katman3-tasarim.md) ---
        # Arayuz zaten `kullanilabilir("kota")` soruyor; ama o TEK satiri
        # `return True` yapmak uc Pro ozelligini birden aciyordu. Burada IKI
        # BAGIMSIZ kanit araniyor, ikisi exe'de AYRI kod yollari:
        #   1) karar      -> `ozellikler.kullanilabilir` (tek kaynak, S6.6)
        #   2) ikinci kanit -> belgenin imzasini ORTAK ISTEMCIYLE yeniden dogrula
        #                      ve belgenin BU makineye yazildigini kontrol et
        # [M] Ucretsiz surum kilitlenmez: Pro reddedilince bos sonuc doner,
        # program calismaya devam eder, kullanicinin kurallari oldugu gibi kalir.
        # Olculdu (2 Ekim 2026): Pro kullanicida ~1,6 ms (dosya 0,055 + kayit
        # defteri 0,037 + Ed25519 ~1,5); ucretsizde ilk satirda cikiliyor.
        if not ozellikler.kullanilabilir("kota"):
            return [], []
        try:
            belge = ozellikler.lisans_dosyasi().belge
            bilgi = lisans.belge_coz(belge, urun_ayari.ETKINLESTIRME) if belge else None
            if not bilgi or bilgi.get("m") != ozellikler.makine_ozeti():
                return [], []
        except Exception:  # noqa: BLE001 -- bozuk belge Pro'yu kapatir, program calisir
            return [], []

        simdi, donem = self._olc(kurallar, sayaclar, simdi)
        degisimler: list[Degisim] = []
        uyarilar: list[tuple[str, kullanim.Karar]] = []

        for anahtar, kural in kurallar.items():
            zamanli_etkin = etkin_kurallar is None or anahtar in etkin_kurallar
            if not kural.kotali_mi or not zamanli_etkin:
                # Kota kaldirilmis ya da kural su an aralik disinda: etkiyi geri al
                onceki = self._etkiler.get(anahtar)
                if onceki and not onceki.bos_mu:
                    degisimler.append(Degisim(anahtar, kural.yol, kural.ad, onceki, ETKISIZ))
                    self._etkiler[anahtar] = ETKISIZ
                continue

            karar = self._kararlar[anahtar]
            if karar.uyari and (anahtar, donem) not in self._uyarilan:
                self._uyarilan.add((anahtar, donem))
                uyarilar.append((anahtar, karar))

            yeni = _etki_hesapla(kural, karar)
            onceki = self._etkiler.get(anahtar, ETKISIZ)
            if yeni != onceki:
                degisimler.append(Degisim(anahtar, kural.yol, kural.ad, onceki, yeni))
                self._etkiler[anahtar] = yeni

        return degisimler, uyarilar
