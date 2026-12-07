"""Hiz sinirlama: token bucket + gecikme kuyrugu.

Paketi dusurmek yerine geciktiriyoruz. Geciktirince TCP'nin RTT tahmini yukselir,
congestion window kendiliginden daralir ve gonderen yavaslar -- dusurmeye gore
cok daha yumusak bir fren. Kuyruk dolarsa dusurmeye geciyoruz, cunku o noktada
bellegi korumak ve tikanikligi hizli bildirmek daha onemli.

Download limiti dogasi geregi dolayli: karsi sunucuya "yavasla" diyemeyiz, gelen
paketleri geciktirip ACK'leri gec gondererek yavaslatiyoruz. Cekirdek seviyesindeki
limitleyiciler de ayni seyi yapar. Hedefin etrafinda salinim normaldir.
"""
import heapq
import itertools
import threading
import time

from .. import ayarlar

MTU = 1500


class Kova:
    """Sanal saatli token bucket.

    `zamanla` paketin gonderilmesi gereken mutlak zamani dondurur. Zaman gecmisse
    paket hemen gidebilir. Ardisik cagrilar artan zaman dondurdugu icin ayni
    uygulamanin paket sirasi bozulmaz.
    """

    __slots__ = ("hiz", "burst_sn", "_sonraki")

    def __init__(self, hiz_bayt_sn: float):
        self.hiz = float(hiz_bayt_sn)
        self.burst_sn = ayarlar.KOVA_BURST_SN
        self._sonraki = time.monotonic()

    def zamanla(self, boyut: int) -> float:
        simdi = time.monotonic()
        # Uzun suredir bos kalmissa sinirsiz birikim olmasin: en fazla
        # burst_sn kadar geriden baslat.
        en_erken = simdi - self.burst_sn
        if self._sonraki < en_erken:
            self._sonraki = en_erken
        gonderim = self._sonraki
        self._sonraki += boyut / self.hiz
        return gonderim

    def geri_al(self, boyut: int) -> None:
        """Gonderilmeyen paketin ayirdigi butceyi iade et.

        Dusurulen paket hatta cikmadigi icin limiti yememeli; yoksa kova
        gercekte gonderilenden fazlasini saymis olur ve hiz hedefin altinda kalir.
        """
        self._sonraki -= boyut / self.hiz


class GecikmeKuyrugu:
    """Zamani gelen paketleri gonderen tek thread.

    Paketler gonderim zamanina gore siralanir. Ayni uygulamanin paketleri zaten
    artan zaman aldigi icin sira korunur.
    """

    def __init__(self, gonder):
        self._gonder = gonder
        self._yigin: list = []
        self._sira = itertools.count()  # esit zamanli paketlerde karsilastirma icin
        self._kosul = threading.Condition()
        self._dur = False
        self._thread = threading.Thread(target=self._dongu, name="gecikme-kuyrugu", daemon=True)
        self.dusurulen = 0
        # Yeniden enjekte edilemeyen paket sayisi. Hata YUTULMUYOR, sayiliyor:
        # bu dongu paket basina calistigi icin buraya log konamaz (sicak yol),
        # deger saglik() ile disari veriliyor (motor.saglik -> gonderilemeyen).
        self.gonderilemeyen = 0

    def basla(self) -> None:
        self._thread.start()

    def ekle(self, gonderim_zamani: float, paket) -> bool:
        """Paketi kuyruga koyar. Kuyruk doluysa False doner (paket dusurulmeli)."""
        with self._kosul:
            if len(self._yigin) >= ayarlar.MAKS_KUYRUK_PAKET:
                self.dusurulen += 1
                return False
            heapq.heappush(self._yigin, (gonderim_zamani, next(self._sira), paket))
            self._kosul.notify()
        return True

    def bekleyen(self) -> int:
        with self._kosul:
            return len(self._yigin)

    def bosalt(self) -> int:
        """Bekleyen paketleri zamanini beklemeden hemen gonder.

        Handle kapanmadan once cagrilir: kapandiktan sonra gonderilemezler ve
        o baglantilar paket kaybina ugrar. Thread'i durdurmaz.
        """
        with self._kosul:
            kalan = [kayit[2] for kayit in self._yigin]
            self._yigin.clear()
        for paket in kalan:
            try:
                self._gonder(paket)
            except Exception:
                # Handle kapanirken gonderilemeyen paket beklenen durum; sayiliyor
                self.gonderilemeyen += 1
        return len(kalan)

    def durdur(self) -> None:
        """Kalan paketleri hemen gonderip cikar -- yoksa o baglantilar takilir."""
        with self._kosul:
            self._dur = True
            kalan = [kayit[2] for kayit in self._yigin]
            self._yigin.clear()
            self._kosul.notify_all()
        for paket in kalan:
            try:
                self._gonder(paket)
            except Exception:
                self.gonderilemeyen += 1
        # is_alive() kontrolu: hic baslatilmamis bir thread'e join() RuntimeError
        # firlatiyor. Kapanis yolunun patlamasi ASIL hatayi maskeler -- ornegin
        # basla() yarida kalirsa kullanici gercek sebebi degil bu izi gorur.
        if self._thread.is_alive():
            self._thread.join(timeout=2)

    def _dongu(self) -> None:
        while True:
            with self._kosul:
                while not self._dur and not self._yigin:
                    self._kosul.wait(0.5)
                if self._dur:
                    return
                gonderim_zamani = self._yigin[0][0]
                kalan_sure = gonderim_zamani - time.monotonic()
                if kalan_sure > 0:
                    self._kosul.wait(min(kalan_sure, 0.5))
                    continue
                _, _, paket = heapq.heappop(self._yigin)
            try:
                self._gonder(paket)
            except Exception:
                # SICAK YOL: paket basina calisiyor, log/string bicimleme YOK.
                # Hata yutulmuyor, sayiliyor ve saglik() ile gorunur oluyor.
                self.gonderilemeyen += 1


class Sekillendirici:
    """Uygulama basina indirme/yukleme kovalarini tutar."""

    def __init__(self, gonder):
        self._kilit = threading.Lock()
        self._limitler: dict[str, tuple[int, int]] = {}  # anahtar -> (indirme, yukleme) bayt/sn
        self._kovalar: dict[tuple[str, bool], Kova] = {}  # (anahtar, indirme_mi) -> Kova
        self.kuyruk = GecikmeKuyrugu(gonder)

    def basla(self) -> None:
        self.kuyruk.basla()

    def durdur(self) -> None:
        self.kuyruk.durdur()

    def limit_ayarla(self, anahtar: str, indirme: int, yukleme: int) -> None:
        """Bayt/saniye. 0 = limitsiz."""
        with self._kilit:
            if not indirme and not yukleme:
                self._limitler.pop(anahtar, None)
                self._kovalar.pop((anahtar, True), None)
                self._kovalar.pop((anahtar, False), None)
            else:
                self._limitler[anahtar] = (indirme, yukleme)
                for indirme_mi, hiz in ((True, indirme), (False, yukleme)):
                    if not hiz:
                        self._kovalar.pop((anahtar, indirme_mi), None)
                        continue
                    mevcut = self._kovalar.get((anahtar, indirme_mi))
                    # Yalnizca hiz gercekten degistiyse yeni kova. Her cagrida
                    # tazelemek kovayi sifirlar ve limitin ustunde bir burst acar
                    # (ornegin ayni limit ikinci kez uygulandiginda).
                    if mevcut is None or mevcut.hiz != float(hiz):
                        self._kovalar[(anahtar, indirme_mi)] = Kova(hiz)

    def limitler(self) -> dict[str, tuple[int, int]]:
        with self._kilit:
            return dict(self._limitler)

    def limit_var_mi(self) -> bool:
        with self._kilit:
            return bool(self._limitler)

    def isle(self, anahtar: str | None, indirme_mi: bool, boyut: int, paket) -> bool:
        """Paket hemen gonderilecekse True, kuyruga alindiysa/dusuruldugunde False.

        True donerse cagiran paketi kendisi gonderir -- boylece limitsiz trafik
        hic kuyruga ugramadan, tek fonksiyon cagrisi maliyetiyle gecer.
        """
        if anahtar is None:
            return True
        with self._kilit:
            kova = self._kovalar.get((anahtar, indirme_mi))
            if kova is None:
                return True
            gonderim_zamani = kova.zamanla(boyut)
            gecikme = gonderim_zamani - time.monotonic()

            if gecikme <= 0:
                return True

            # Cok uzun bekleyecekse kuyruga alma: TCP'nin RTO'su dolar, paket
            # yeniden gonderilir ve butceyi ikinci kez yer.
            if gecikme > ayarlar.MAKS_GECIKME_SN:
                kova.geri_al(boyut)
                self.kuyruk.dusurulen += 1
                return False

        if not self.kuyruk.ekle(gonderim_zamani, paket):
            with self._kilit:
                kova.geri_al(boyut)
        return False
