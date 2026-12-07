"""FLOW katmani: hangi yerel portun hangi uygulamaya ait oldugunu takip eder.

WinDivert 2.2'nin FLOW katmani baglanti kurulma/kapanma olaylarini ProcessId ile
birlikte veriyor. Boylece paket basina baglanti tablosu taramaya gerek kalmiyor --
olay basina bir kayit, paket basina sozluk aramasi.

Olay kodlari ampirik olarak dogrulandi: 1 = baglanti kuruldu, 2 = kapandi.
"""
import collections
import socket
import threading
import time

import psutil
import pydivert
from pydivert.consts import Flag, Layer

from .. import ayarlar, gunluk, yollar

OLAY_KURULDU = 1
OLAY_KAPANDI = 2

# 0 = Idle, 4 = System. Bu ikisi giden bir uygulama baglantisinin sahibi olamaz.
# WinDivert yeni bir handle acildiginda mevcut baglantilari FLOW katmaninda
# yeniden duyuruyor ve geriye donuk process atamasi yapamadigi icin hepsine
# ProcessId=4 veriyor. Olculdu: divert acildigi anda curl'un 55436 numarali
# portu "System" diye yeniden bildirildi ve dogru sahibi ezdi.
SISTEM_PID_SINIRI = 4

# Baglanti tablosu taramasi pahali; supheli olaylar icin bu araliklarla tazelenir.
TABLO_TAZELEME_SN = 1.0

# PID onbellegi omru. Windows PID'leri geri donusturuyor: surec olup ayni numara
# baska bir surece verilince onbellek trafigi olu uygulamaya yazar ve onun
# limitini uygular. Omur bu yanlis atfin penceresini sinirlar, sinir da
# onbellegin sinirsiz buyumesini onler.
PID_ONBELLEK_OMRU_SN = 30.0
PID_ONBELLEK_SINIRI = 512


class Uygulama:
    """Bir calisabilir dosyanin kimligi. Anahtar olarak `anahtar` kullanilir."""

    __slots__ = ("yol", "ad", "anahtar")

    def __init__(self, yol: str | None, ad: str):
        self.yol = yol
        self.ad = ad
        # Yolu alinamayan sistem sureclerini de ayirt edebilelim
        self.anahtar = yollar.yol_anahtari(yol) if yol else f"<{ad.lower()}>"

    @property
    def engellenebilir(self) -> bool:
        """Guvenlik duvari kurali program yolu ister; yolu yoksa engelleyemeyiz."""
        return self.yol is not None

    def __repr__(self) -> str:
        return f"Uygulama({self.ad!r})"


class AkisIzleyici(threading.Thread):
    def __init__(self):
        super().__init__(name="akis-izleyici", daemon=True)
        self._dur = threading.Event()
        self._kilit = threading.Lock()
        # (protokol, yerel_port) -> Uygulama
        self._port_uygulama: dict[tuple[int, int], Uygulama] = {}
        # Kapanan akislari hemen silmiyoruz: son FIN/ACK paketleri de dogru
        # uygulamaya sayilsin. (silinme_zamani, anahtar)
        self._silme_kuyrugu: collections.deque = collections.deque()
        # pid -> (Uygulama, yazilma_zamani); omurlu, bkz. PID_ONBELLEK_OMRU_SN
        self._pid_onbellek: dict[int, tuple[Uygulama, float]] = {}
        self._tablo: dict[tuple[int, int], int] = {}
        self._tablo_zamani = 0.0
        # Okunamayan surec sayisi. OLAGAN durum, hata degil: yonetici
        # yetkisiyle bile bazi sistem surecleri okunamiyor. Gunluge yazmak
        # gunlugu doldururdu; sayilarak gorunur tutuluyor (S5.7).
        self.erisim_engeli = 0
        self._w: pydivert.WinDivert | None = None
        self.hata: str | None = None

    # --- disariya acik ---

    def uygulama_bul(self, protokol: int, yerel_port: int) -> Uygulama | None:
        with self._kilit:
            return self._port_uygulama.get((protokol, yerel_port))

    def bilinen_uygulamalar(self) -> dict[str, Uygulama]:
        with self._kilit:
            return {u.anahtar: u for u in self._port_uygulama.values()}

    def durdur(self) -> None:
        # recv() bloke bekler; handle'i kapatmak onu hata ile dondurur ve
        # thread temiz cikar. Yalniz bayragi set etmek yetmez.
        self._dur.set()
        w, self._w = self._w, None
        if w is not None:
            try:
                w.close()
            except Exception as kapatma_hatasi:
                # Kapanan handle zaten bozuk olabilir; kapanis yolu oldugu icin
                # seyrek -- gunluge yazmak gunlugu doldurmaz (S5.7)
                gunluk.g().info("akis handle kapatma istisna=%s",
                                type(kapatma_hatasi).__name__)

    # --- ic isleyis ---

    def _pid_uygulama(self, pid: int) -> Uygulama | None:
        if pid <= 0:
            return None
        simdi = time.monotonic()
        onbellekli = self._pid_onbellek.get(pid)
        if onbellekli is not None:
            uygulama, yazilma = onbellekli
            if simdi - yazilma < PID_ONBELLEK_OMRU_SN:
                return uygulama
            del self._pid_onbellek[pid]

        if len(self._pid_onbellek) >= PID_ONBELLEK_SINIRI:
            self._onbellegi_buda(simdi)

        try:
            surec = psutil.Process(pid)
            ad = surec.name()
            try:
                yol = surec.exe()
            except (psutil.AccessDenied, OSError):
                # Sistem surecleri yolunu vermez; adiyla takip ederiz
                yol = None
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            return None

        uygulama = Uygulama(yol, ad)
        self._pid_onbellek[pid] = (uygulama, simdi)
        return uygulama

    def _onbellegi_buda(self, simdi: float) -> None:
        """Omrunu doldurmuslari at; hepsi tazeyse en eskileri at."""
        eskiler = [
            pid for pid, (_, yazilma) in self._pid_onbellek.items()
            if simdi - yazilma >= PID_ONBELLEK_OMRU_SN
        ]
        if not eskiler:
            sirali = sorted(self._pid_onbellek.items(), key=lambda kayit: kayit[1][1])
            eskiler = [pid for pid, _ in sirali[: PID_ONBELLEK_SINIRI // 4]]
        for pid in eskiler:
            self._pid_onbellek.pop(pid, None)

    def _gercek_sahip(self, protokol: int, yerel_port: int) -> int | None:
        """Baglanti tablosundan portun gercek sahibini bul.

        Yalnizca ProcessId'si supheli (System/Idle) olaylar icin cagrilir, paket
        basina degil -- tarama pahali oldugu icin sicak yola sokulamaz.
        """
        simdi = time.monotonic()
        if simdi - self._tablo_zamani > TABLO_TAZELEME_SN:
            tablo = {}
            try:
                for baglanti in psutil.net_connections(kind="inet"):
                    if baglanti.laddr and baglanti.pid:
                        proto = 6 if baglanti.type == socket.SOCK_STREAM else 17
                        tablo[(proto, baglanti.laddr.port)] = baglanti.pid
            except (psutil.AccessDenied, OSError):
                # OLAGAN: yonetici yetkisiyle bile bazi sistem surecleri
                # okunamiyor. Her taramada tekrar ettigi icin GUNLUGE
                # YAZILMAZ (gunlugu doldurur); sayiliyor ki gorunmez olmasin.
                self.erisim_engeli += 1
            self._tablo = tablo
            self._tablo_zamani = simdi
        return self._tablo.get((protokol, yerel_port))

    def _kurulma_olayi(self, anahtar: tuple[int, int], pid: int) -> None:
        if pid <= SISTEM_PID_SINIRI:
            # Mevcut baglantinin yeniden duyurulmasi olabilir: dogru sahibi ezme
            with self._kilit:
                if anahtar in self._port_uygulama:
                    return
            gercek = self._gercek_sahip(*anahtar)
            if gercek:
                pid = gercek

        uygulama = self._pid_uygulama(pid)
        if uygulama is not None:
            with self._kilit:
                self._port_uygulama[anahtar] = uygulama

    def _gecikmis_silme(self, simdi: float) -> None:
        kuyruk = self._silme_kuyrugu
        while kuyruk and kuyruk[0][0] <= simdi:
            _, anahtar = kuyruk.popleft()
            with self._kilit:
                self._port_uygulama.pop(anahtar, None)

    def run(self) -> None:
        try:
            with pydivert.WinDivert(
                "true", layer=Layer.FLOW, flags=Flag.SNIFF | Flag.RECV_ONLY
            ) as w:
                self._w = w
                while not self._dur.is_set():
                    paket = w.recv()
                    akis = paket.wd_addr.Flow
                    anahtar = (akis.Protocol, akis.LocalPort)

                    if paket.event == OLAY_KURULDU:
                        self._kurulma_olayi(anahtar, akis.ProcessId)
                    elif paket.event == OLAY_KAPANDI:
                        self._silme_kuyrugu.append(
                            (time.monotonic() + ayarlar.AKIS_BEKLETME_SN, anahtar)
                        )

                    self._gecikmis_silme(time.monotonic())
        except Exception as e:  # thread sessizce olmesin, sebebi gorunsun
            if not self._dur.is_set():  # durdurma sirasindaki kapanma hatasi normal
                self.hata = str(e)
