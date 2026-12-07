"""Uygulama basina gonderilen/alinan bayt sayaci ve anlik hiz hesabi.

Sayaclar kumulatif tutulur; hizi arayuz iki olcum arasindaki farktan hesaplar.
Boylece sayim tarafinda zamanlayiciya ihtiyac kalmaz.
"""
import collections
import threading
import time

from .. import ayarlar

# Bundan kisa araliklarla yapilan olcumler guvenilir degil; son hiz korunur.
MIN_PENCERE_SN = 0.2


class Sayac:
    def __init__(self):
        self._kilit = threading.Lock()
        # anahtar -> [indirilen_bayt, yuklenen_bayt]
        self._toplam: dict[str, list[int]] = collections.defaultdict(lambda: [0, 0])
        # anahtar -> Uygulama (goruntuleme adi icin)
        self._uygulamalar: dict[str, object] = {}
        # anahtar -> son olcum (zaman, indirilen, yuklenen)
        self._son_olcum: dict[str, tuple[float, int, int]] = {}
        # Son hesaplanan hizlar. anlik() farki tuketir; cok kisa araliklarla
        # ust uste cagrilirsa sifir dondurmesin diye son degeri saklıyoruz.
        self._son_hiz: dict[str, tuple[float, float]] = {}
        # anahtar -> en son trafik gorulen an. Paket basina degil saniyelik
        # olcumde guncellenir: sicak yola maliyet eklemesin.
        self._son_etkinlik: dict[str, float] = {}
        # anahtar -> son GRAFIK_ORNEK saniyenin (indirme_hiz, yukleme_hiz) degerleri
        self.gecmis: dict[str, collections.deque] = {}

    def ekle(self, uygulama, indirme_mi: bool, boyut: int) -> None:
        anahtar = uygulama.anahtar
        with self._kilit:
            self._toplam[anahtar][0 if indirme_mi else 1] += boyut
            if anahtar not in self._uygulamalar:
                self._uygulamalar[anahtar] = uygulama

    def anlik(self) -> dict[str, dict]:
        """Her uygulama icin {uygulama, indirme_hiz, yukleme_hiz, toplam_*} dondurur.

        Hiz, bu fonksiyonun son cagrisindan bu yana gecen sureye gore bayt/sn.
        Arayuz bunu saniyede bir cagirir.
        """
        simdi = time.monotonic()
        sonuc = {}
        with self._kilit:
            for anahtar, (indirilen, yuklenen) in self._toplam.items():
                onceki = self._son_olcum.get(anahtar)
                if onceki is None:
                    indirme_hiz = yukleme_hiz = 0.0
                    self._son_olcum[anahtar] = (simdi, indirilen, yuklenen)
                    self._son_etkinlik[anahtar] = simdi  # yeni goruldu = az once trafik vardi
                else:
                    onceki_zaman, onceki_ind, onceki_yuk = onceki
                    gecen = simdi - onceki_zaman
                    if gecen < MIN_PENCERE_SN:
                        # Cok kisa aralik: fark anlamli degil, son hizi koru
                        indirme_hiz, yukleme_hiz = self._son_hiz.get(anahtar, (0.0, 0.0))
                    else:
                        indirme_hiz = (indirilen - onceki_ind) / gecen
                        yukleme_hiz = (yuklenen - onceki_yuk) / gecen
                        self._son_olcum[anahtar] = (simdi, indirilen, yuklenen)
                self._son_hiz[anahtar] = (indirme_hiz, yukleme_hiz)
                if indirme_hiz > 0 or yukleme_hiz > 0:
                    self._son_etkinlik[anahtar] = simdi

                gecmis = self.gecmis.get(anahtar)
                if gecmis is None:
                    gecmis = collections.deque(maxlen=ayarlar.GRAFIK_ORNEK)
                    self.gecmis[anahtar] = gecmis
                gecmis.append((indirme_hiz, yukleme_hiz))

                sonuc[anahtar] = {
                    "uygulama": self._uygulamalar.get(anahtar),
                    "indirme_hiz": indirme_hiz,
                    "yukleme_hiz": yukleme_hiz,
                    "toplam_indirme": indirilen,
                    "toplam_yukleme": yuklenen,
                    "sessiz_sn": simdi - self._son_etkinlik.get(anahtar, simdi),
                }
        return sonuc

    def gecmis_al(self, anahtar: str) -> list[tuple[float, float]]:
        with self._kilit:
            gecmis = self.gecmis.get(anahtar)
            return list(gecmis) if gecmis else []

    def sifirla(self) -> None:
        with self._kilit:
            self._toplam.clear()
            self._son_olcum.clear()
            self._son_hiz.clear()
            self._son_etkinlik.clear()
            self.gecmis.clear()
