"""Calisan programlar, icindeki Windows hizmetleri ve acik baglantilar.

Akis izleyici yalnizca internete cikan uygulamalari bildiriyor; hic baglanti
kurmamis bir program tabloda gorunmuyordu. Burasi calisan surecleri tarayip
listeyi tamamlar.

Ayni thread uc isi birden yapar (ayri thread acmak yerine): surec listesi,
hizmet adlari ve -- yalnizca istendiginde -- acik baglantilar. Hepsi pahali
cagrilar; paket dongusune ve arayuz thread'ine hic dokunmazlar.
"""
import os
import threading
import time

import psutil

from .. import ayarlar, yollar

# Surec listesi bu araliklarla tazelenir. Program acilip kapanmasi saniyelik
# hassasiyet gerektirmiyor; tarama maliyeti bu sayede arayuze yansimiyor.
TARAMA_SN = 2.0

# Hizmet adlari nadiren degisir; her taramada sorgulamak gereksiz pahali.
HIZMET_TAZELEME_SN = 30.0


class SurecIzleyici(threading.Thread):
    def __init__(self):
        super().__init__(name="surec-izleyici", daemon=True)
        self._kilit = threading.Lock()
        self._uygulamalar: dict[str, tuple[str, str]] = {}   # anahtar -> (ad, yol)
        self._hizmetler: dict[str, list[str]] = {}           # anahtar -> hizmet adlari
        self._baglantilar: dict[str, list[tuple]] = {}       # anahtar -> baglanti listesi
        self._dur = threading.Event()
        self._baglanti_istendi = False
        self._son_hizmet = 0.0
        self.hata: str | None = None
        self.son_tarama_sn = 0.0

    # --- disaridan kullanim ---

    def baglantilari_topla(self, acik: bool) -> None:
        """Baglanti listesi yalnizca bilgi paneli acikken toplanir: her taramada
        butun soket tablosunu okumak bos yere pahali."""
        self._baglanti_istendi = acik

    def uygulamalar(self) -> dict[str, tuple[str, str]]:
        with self._kilit:
            return dict(self._uygulamalar)

    def hizmetler(self, anahtar: str) -> list[str]:
        """Bu calistirilabilir dosyanin icinde calisan Windows hizmetleri.

        svchost.exe gibi barindirici surecler icin anlamli: kullanici satirda
        "svchost.exe" gorur, panelde "DNS Client, DHCP Client" yazar.
        """
        with self._kilit:
            return list(self._hizmetler.get(anahtar, ()))

    def baglantilar(self, anahtar: str) -> list[tuple]:
        """(protokol, uzak_adres, durum) uclulerinin listesi."""
        with self._kilit:
            return list(self._baglantilar.get(anahtar, ()))

    def durdur(self) -> None:
        self._dur.set()

    # --- thread ---

    def run(self) -> None:
        # Ilk turda hizmetleri sormuyoruz: liste bir an once dolsun. Yogun
        # trafikte paket dongusu GIL'i tuttugu icin bu thread aclik cekebiliyor
        # (olculdu: tarama 70 ms'lik isi 3,5 sn'de bitirdi), ilk turu kisa
        # tutmak acilisstaki bos tablo suresini kisaltiyor.
        self._tara(hizmet_atla=True)
        while not self._dur.wait(TARAMA_SN):
            self._tara()

    def _tara(self, hizmet_atla: bool = False) -> None:
        basla = time.monotonic()
        try:
            uygulamalar, pid_yol = self._surecleri_oku()
            baglantilar = self._baglantilari_oku(pid_yol) if self._baglanti_istendi else {}
            hizmetler = None
            if not hizmet_atla and basla - self._son_hizmet > HIZMET_TAZELEME_SN:
                hizmetler = self._hizmetleri_oku(pid_yol)
                self._son_hizmet = basla
        except Exception as e:  # yutulmuyor: saglik() uzerinden gorunur
            self.hata = f"{type(e).__name__}: {e}"
            return

        self.hata = None
        self.son_tarama_sn = time.monotonic() - basla
        with self._kilit:
            self._uygulamalar = uygulamalar
            self._baglantilar = baglantilar
            if hizmetler is not None:
                self._hizmetler = hizmetler

    def _surecleri_oku(self):
        uygulamalar: dict[str, tuple[str, str]] = {}
        pid_yol: dict[int, str] = {}
        for surec in psutil.process_iter(["pid", "name", "exe"]):
            try:
                yol = surec.info["exe"]
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            if not yol:
                # Cekirdek surecleri (System, Registry) ve yetkimizin yetmedigi
                # surecler: yolu olmayan zaten engellenemez
                continue
            anahtar = yollar.yol_anahtari(yol)
            pid_yol[surec.info["pid"]] = anahtar
            if anahtar not in uygulamalar:
                uygulamalar[anahtar] = (surec.info["name"] or os.path.basename(yol), yol)
        return uygulamalar, pid_yol

    def _baglantilari_oku(self, pid_yol: dict[int, str]) -> dict[str, list[tuple]]:
        bulunan: dict[str, list[tuple]] = {}
        for b in psutil.net_connections(kind="inet"):
            anahtar = pid_yol.get(b.pid) if b.pid else None
            if anahtar is None or not b.raddr:
                continue  # dinleyen soketlerin uzak adresi yok, listeye girmez
            protokol = "TCP" if b.type == 1 else "UDP"  # SOCK_STREAM = 1
            uzak = f"{b.raddr.ip}:{b.raddr.port}"
            bulunan.setdefault(anahtar, []).append((protokol, uzak, b.status))
        return bulunan

    def _hizmetleri_oku(self, pid_yol: dict[int, str]) -> dict[str, list[str]]:
        """psutil'in kendi hizmet API'si: `sc` ciktisi ayristirilmiyor (yerellestirilmis).

        as_dict() KULLANILMIYOR: butun alanlari (binpath, aciklama, kullanici)
        cekiyor ve 327 ms suruyor; yalniz pid + ad okumak 56 ms (olculdu).
        Calismayan hizmetin pid'i None olur, status() sormaya gerek yok.
        """
        bulunan: dict[str, list[str]] = {}
        for hizmet in psutil.win_service_iter():
            try:
                pid = hizmet.pid()
                if not pid:
                    continue
                anahtar = pid_yol.get(pid)
                if anahtar is None:
                    continue
                ad = hizmet.display_name() or hizmet.name()
            except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
                continue
            if ad:
                bulunan.setdefault(anahtar, []).append(ad)
        for adlar in bulunan.values():
            adlar.sort()
        return bulunan
