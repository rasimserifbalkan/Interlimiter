"""Kota sayaclarinin kaliciligi (Pro). `cekirdek/kullanim.py` saf mantik, burasi disk.

Kural dosyasindan AYRI tutuluyor: kota sayaci saniyeler icinde degisiyor, kural
dosyasi nadiren. Ayni dosyada olsalardi her sayac yaziminda kurallar da yeniden
yazilir ve bozulma riski oraya da bulasirdi.

Bozuk dosya davranisi bilerek `KuralDeposu`'ndan FARKLI: kural dosyasi bozulunca
kullaniciya soyleniyor (kaybedilen sey onun emegi), kota sayaci bozulunca ise
sessizce sifirdan baslaniyor ve yalniz gunluge yaziliyor. Sebep [M]: "ucretsiz surum
hicbir kosulda kilitlenmez" -- kota Pro tarafinin sayaci, onun bozulmasi programin
acilisini engellememeli.
"""
import json
import os
import threading
import time

from . import gunluk, yollar
from .cekirdek import kullanim

# Sayaclar her turda degil, en fazla bu sikilikta diske yazilir. Saniyede bir yazmak
# yillar boyunca calisan bir tepsi programinda gereksiz disk asinmasi demek.
YAZMA_ARALIGI_SN = 60.0


class KullanimDeposu:
    """Kullanim nesnesini yukler, araliklarla ve cikista kaydeder."""

    def __init__(self, dosya: str | None = None):
        self.dosya = dosya or yollar.KULLANIM_DOSYASI
        self._kilit = threading.Lock()
        self._son_yazma = 0.0
        self._son_veri: dict | None = None   # degismeden yeniden yazmamak icin
        self.kullanim = self._yukle()

    def _yukle(self) -> kullanim.Kullanim:
        if not os.path.isfile(self.dosya):
            return kullanim.Kullanim()
        try:
            with open(self.dosya, encoding="utf-8") as d:
                ham = json.load(d)
        except (OSError, ValueError) as e:
            # Sessiz yutma degil: durum gunluge gecer (S5.7). Kullaniciya pencere
            # acilmaz cunku kaybedilen sey yalniz kota sayaci.
            gunluk.g().warning("kullanim dosyasi okunamadi istisna=%s", type(e).__name__)
            return kullanim.Kullanim()
        if not isinstance(ham, dict):
            gunluk.g().warning("kullanim dosyasi beklenmeyen bicimde")
            return kullanim.Kullanim()
        return kullanim.Kullanim.sozlukten(ham)

    def donem_tipi_ayarla(self, tip: str) -> None:
        """Butun kurallarin donem tipi ayni olmali: tip degisirse sayaclar sifirlanir.

        "Gunluk 1 GB" ile "aylik 1 GB" ayni sayacla olculemez; karistirmak kullaniciya
        yanlis "kalan" gosterirdi.
        """
        if tip == self.kullanim.tip:
            return
        with self._kilit:
            self.kullanim = kullanim.Kullanim(tip=tip)
        self.kaydet(zorla=True)

    def kaydet(self, zorla: bool = False, simdi: float | None = None) -> bool:
        """Araliktan once cagrilirsa yazmaz (zorla=True cikista kullanilir).

        Yazilip yazilmadigini doner. Diske yazamamak programi DURDURMAZ: kota
        sayaci kaybolur, ucretsiz surum etkilenmez.
        """
        simdi = time.time() if simdi is None else simdi
        if not zorla and simdi - self._son_yazma < YAZMA_ARALIGI_SN:
            return False
        with self._kilit:
            veri = self.kullanim.sozluk()
        if veri == self._son_veri:
            # Degismemis veriyi yeniden yazmak bosuna disk islemi. Olculdu: kotali
            # kural yokken zamanlayici her turda kaydet() cagiriyordu ve bu, degisen
            # bir sey olmadan 60 saniyede bir ayni dosyayi yazmak demekti.
            self._son_yazma = simdi
            return False
        try:
            yollar.veri_dizinini_hazirla()
            gecici = self.dosya + ".tmp"
            with open(gecici, "w", encoding="utf-8") as d:
                json.dump(veri, d, ensure_ascii=False, indent=2)
                yollar.diske_yaz(d)
            os.replace(gecici, self.dosya)  # atomik: yarim yazilmis dosya kalmasin
        except OSError as e:
            gunluk.g().warning("kullanim dosyasi yazilamadi kod=%s", getattr(e, "errno", "?"))
            return False
        self._son_yazma = simdi
        self._son_veri = veri
        return True
