"""Uzun islemleri arayuz thread'inden uzak tutan tek thread'li isci.

netsh ve schtasks senkron cagrildiginda arayuz donuyordu (olculdu: tum
kurallari temizle 1002 ms, engelle 383 ms). Is burada calisir, sonuc sinyalle
arayuz thread'ine doner.

Havuz bilincli olarak TEK thread: kullanici ust uste tiklarsa islemler siraya
girer. Iki netsh cagrisinin ayni kural uzerinde yarismasi boylece imkansiz.
"""
import itertools

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Is(QRunnable):
    def __init__(self, fn, bildir):
        super().__init__()
        self._fn = fn
        self._bildir = bildir

    def run(self):
        try:
            sonuc, hata = self._fn(), None
        except Exception as e:  # yutulmuyor: geri cagriya iletilip gosteriliyor
            sonuc, hata = None, e
        self._bildir(sonuc, hata)


class Isci(QObject):
    # Isci thread'inden yayilir; alici (bu nesne) arayuz thread'inde oldugu
    # icin Qt cagriyi otomatik olarak arayuz thread'ine kuyruklar.
    _bitti = Signal(int, object, object)
    mesgul_degisti = Signal(bool)

    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        self._havuz = QThreadPool(self)
        self._havuz.setMaxThreadCount(1)
        self._bekleyenler: dict[int, object] = {}
        self._sayac = itertools.count()
        self._bitti.connect(self._teslim)

    def mesgul_mu(self) -> bool:
        """Kullanicinin baslattigi bir islem suruyor mu (arka plan sorgulari sayilmaz)."""
        return any(not arka_plan for _, arka_plan in self._bekleyenler.values())

    def calistir(self, fn, geri_cagri, arka_plan: bool = False) -> None:
        """fn'i arka planda calistir; bitince geri_cagri(sonuc, hata) arayuz thread'inde.

        arka_plan=True: acilis sorgulari gibi kullanicinin baslatmadigi isler.
        Arayuzu "mesgul" gostermez ve butonlari kilitlemez -- olculdu: aksi
        halde acilista tum butonlar gri ve "Isleniyor..." takili kaliyordu.
        Yine ayni tek thread'de siraya girer, yarismaz.
        """
        no = next(self._sayac)
        onceki = self.mesgul_mu()
        self._bekleyenler[no] = (geri_cagri, arka_plan)
        if not onceki and self.mesgul_mu():
            self.mesgul_degisti.emit(True)
        self._havuz.start(_Is(fn, lambda sonuc, hata: self._bitti.emit(no, sonuc, hata)))

    def _teslim(self, no: int, sonuc, hata) -> None:
        onceki = self.mesgul_mu()
        kayit = self._bekleyenler.pop(no, None)
        if kayit is not None:
            kayit[0](sonuc, hata)
        if onceki and not self.mesgul_mu():
            self.mesgul_degisti.emit(False)

    def bekle(self, ms: int = 5000) -> bool:
        """Kapanista: suren islemler bitsin (yarim kalmis guvenlik duvari kurali olmasin)."""
        return self._havuz.waitForDone(ms)
