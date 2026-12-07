"""Motor: paket dongusu, mod gecisi ve arayuze acilan tek kapi.

Tek bir NETWORK handle kullaniyoruz ve moduna gore davraniyoruz:

  - Limit yokken SNIFF: paketler kopya olarak gelir, trafige dokunmayiz.
    Python yetisemese bile yalnizca istatistik bozulur, internet etkilenmez.
  - En az bir limit varken DIVERT: paketler stack'ten alinir, sayilir,
    gerekiyorsa geciktirilip geri enjekte edilir.

Plandaki iki ayri handle yerine tek handle: limit aktifken sayim ve
sekillendirme ayni dongude yapilinca her paket Python'dan bir kez geciyor,
iki kez degil. Olculen tavan ~10.000 paket/sn (~120 Mbit/sn, 1500B paketle).
"""
import threading
import time

import pydivert
from pydivert.consts import Flag, Layer, Param

from .. import ayarlar, gunluk
from .. import kurallar as kurallar_modulu
from ..ceviri import D
from ..cekirdek import sayac, sekillendirici
from ..cekirdek import zamanlama as zamanlama_cekirdek
from . import akis_izleyici, guvenlik_duvari, surecler

# Kendi trafigimizi ve yerel dongu trafigini disarida birakiyoruz
FILTRE = "not loopback"

TCP = 6
UDP = 17


class Motor:
    def __init__(self, kural_deposu):
        self.kurallar = kural_deposu
        # Ana salterler: kurallar silinmeden gecici olarak durdurulabilir
        self.limitler_acik = True
        self.engeller_acik = True
        self.izleyici = akis_izleyici.AkisIzleyici()
        self.surecler = surecler.SurecIzleyici()
        self.sayac = sayac.Sayac()
        self.sekillendirici = sekillendirici.Sekillendirici(self._gonder)

        self._w: pydivert.WinDivert | None = None
        # Yalnizca divert modundayken dolu; gecikme kuyrugu buraya gonderir
        self._divert_w: pydivert.WinDivert | None = None
        self._dur = threading.Event()
        self._mod_degisti = threading.Event()
        self._thread = threading.Thread(target=self._dongu, name="paket-dongusu", daemon=True)
        self._aktif_divert = False
        self.hata: str | None = None
        self.islenen_paket = 0

    # --- yasam dongusu ---

    def basla(self) -> None:
        self._limitleri_kurallardan_yukle()
        self.izleyici.start()
        self.surecler.start()
        self.sekillendirici.basla()
        self._thread.start()

    def durdur(self) -> None:
        self._dur.set()
        self.izleyici.durdur()
        self.surecler.durdur()
        # SIRA ONEMLI: kuyruk handle KAPANMADAN once bosaltilmali, yoksa
        # bekletilen paketler gonderilemeden kaybolur ve o baglantilar takilir.
        self.sekillendirici.durdur()
        self._handle_kapat()
        # Baslatilmamis thread'e join() RuntimeError firlatiyor; kapanis yolu
        # patlarsa asil hata gorunmez olur (bkz. sekillendirici.durdur notu).
        if self._thread.is_alive():
            self._thread.join(timeout=3)

    def _handle_kapat(self) -> None:
        self._divert_w = None
        w, self._w = self._w, None
        if w is not None:
            try:
                w.close()
            except Exception as kapatma_hatasi:
                # Mod degisiminde ve kapanista cagriliyor; seyrek oldugu icin
                # gunluge yazilabilir (S5.7: hata yutulmaz)
                gunluk.g().info("motor handle kapatma istisna=%s",
                                type(kapatma_hatasi).__name__)

    def _gonder(self, paket) -> None:
        """Gecikme kuyrugunun kullandigi gonderme fonksiyonu.

        Yalnizca divert handle'a gonderilir. Sniff handle'a gondermek hata verir
        (RECV_ONLY) ve paket sessizce kaybolur.
        """
        w = self._divert_w
        if w is not None:
            w.send(paket, recalculate_checksum=False)

    # --- kurallar ---

    def _limitleri_kurallardan_yukle(self) -> None:
        for anahtar, kural in self.kurallar.hepsi().items():
            if kural.indirme or kural.yukleme:
                self.sekillendirici.limit_ayarla(anahtar, kural.indirme, kural.yukleme)

    def limit_gerekli_mi(self) -> bool:
        """Divert moduna gecmeli miyiz: limit var ve ana salter acik."""
        return self.limitler_acik and self.sekillendirici.limit_var_mi()

    def limit_ayarla(self, anahtar: str, indirme: int, yukleme: int) -> None:
        onceki = self.limit_gerekli_mi()
        self.sekillendirici.limit_ayarla(anahtar, indirme, yukleme)
        if self.limit_gerekli_mi() != onceki:
            self._modu_tazele()

    def limitleri_duraklat(self, acik: bool) -> tuple[bool, str]:
        """Ana salter: limitleri silmeden gecici olarak devre disi birak.

        Kapaliyken sniff moduna donuyoruz: paketlere hic dokunulmaz, kurallar
        yerinde kalir.
        """
        if acik == self.limitler_acik:
            return True, ""
        onceki = self.limit_gerekli_mi()
        self.limitler_acik = acik
        if self.limit_gerekli_mi() != onceki:
            self._modu_tazele()
        return True, D("salter.limit_acik" if acik else "salter.limit_kapali")

    def engelleri_duraklat(self, acik: bool) -> tuple[bool, str]:
        """Ana salter: guvenlik duvari kurallarini silmeden ac/kapa."""
        self.engeller_acik = acik
        islenen, hata = guvenlik_duvari.hepsini_etkinlestir(acik)
        if hata:
            return False, hata
        return True, D("salter.engel_acik" if acik else "salter.engel_kapali", sayi=islenen)

    # --- arayuzun kullandigi tek kapi: kural + guvenlik duvari + motor birlikte ---

    def _kural_getir(self, anahtar: str, yol: str | None, ad: str):
        mevcut = self.kurallar.al(anahtar)
        if mevcut is not None:
            if yol and not mevcut.yol:  # yol sonradan ogrenilmis olabilir
                mevcut.yol = yol
            return mevcut
        return kurallar_modulu.Kural(anahtar, yol=yol, ad=ad)

    def limit_uygula(self, anahtar: str, yol: str | None, ad: str,
                     indirme: int, yukleme: int) -> tuple[bool, str]:
        kural = self._kural_getir(anahtar, yol, ad)
        kural.indirme = indirme
        kural.yukleme = yukleme
        self.kurallar.yaz(kural)
        self.limit_ayarla(anahtar, indirme, yukleme)
        if not indirme and not yukleme:
            return True, D("cekirdek.limit_kaldirildi")
        return True, D("cekirdek.limit_uygulandi")

    def kural_uygula(self, anahtar: str, yol: str | None, ad: str,
                     engelli: bool, indirme: int, yukleme: int,
                     kota: dict | None = None,
                     zamanlama: list | None = None) -> tuple[bool, str]:
        """Kural ekraninin tek cagrisi: engel, limitler ve kota birlikte."""
        mevcut = self.kurallar.al(anahtar)
        if engelli != bool(mevcut and mevcut.engelli):
            tamam, mesaj = self.engel_uygula(anahtar, yol, ad, engelli)
            if not tamam:
                return False, mesaj

        # Kural TEK SEFERDE kurulup yazilir. Limit ve kota ayri ayri yazilsaydi,
        # henuz depoda olmayan bir uygulamada `_kural_getir` iki AYRI nesne uretir
        # ve ilkine yazilan kota kaybolurdu.
        kural = self._kural_getir(anahtar, yol, ad)
        kural.indirme = int(indirme or 0)
        kural.yukleme = int(yukleme or 0)
        if kota is not None:
            # Pro kapaliyken de yazilir: kullanicinin girdigi kota SAKLANIR,
            # yalnizca uygulanmaz (urun-standardi B.1-8).
            kural.kota_bayt = int(kota.get("kota_bayt", 0) or 0)
            # Taninmayan deger sessizce yazilmaz: dosyaya yanlis bir sey girerse
            # `Kural.__init__` ancak bir sonraki okumada duzeltirdi.
            if kota.get("kota_donem") in ("gunluk", "aylik"):
                kural.kota_donem = kota["kota_donem"]
            if kota.get("kota_eylem") in ("kes", "yavaslat"):
                kural.kota_eylem = kota["kota_eylem"]
            kural.kota_yavas = int(kota.get("kota_yavas", 0) or 0)
            kural.kota_uyari = int(kota.get("kota_uyari", 0) or 0)
        if zamanlama is not None:
            # Bozuk aralik yazilmasin diye cekirdekten gecirilir; bos liste
            # "her zaman gecerli" demek (eski davranis).
            kural.zamanlama = zamanlama_cekirdek.sozlukten(zamanlama)
        self.kurallar.yaz(kural)
        self.limit_ayarla(anahtar, kural.indirme, kural.yukleme)

        if engelli:
            return True, D("cekirdek.engellendi_ad", ad=ad)
        if indirme or yukleme:
            return True, D("cekirdek.limit_uygulandi_ad", ad=ad)
        return True, D("cekirdek.kural_kaldirildi_ad", ad=ad)

    def engel_uygula(self, anahtar: str, yol: str | None, ad: str,
                     engelle_mi: bool) -> tuple[bool, str]:
        if not yol:
            return False, (
                D("cekirdek.yol_yok", ad=ad)
            )
        if engelle_mi:
            # Ana salter kapaliyken eklenen engel de kapali baslar
            tamam, mesaj = guvenlik_duvari.engelle(yol, etkin=self.engeller_acik)
        else:
            tamam, mesaj = guvenlik_duvari.kaldir(yol)
        if not tamam:
            return False, mesaj

        kural = self._kural_getir(anahtar, yol, ad)
        kural.engelli = engelle_mi
        self.kurallar.yaz(kural)
        return True, mesaj

    def profili_uygula(self, profil: dict) -> tuple[bool, str]:
        """Kural kumesini profildekiyle DEGISTIRIR: fazlalar kaldirilir, eksikler kurulur.

        YAVAS: kural basina `netsh` cagrisi olabilir (olculen sureler engelle 383 ms,
        kaldir 257 ms), yani 10 uygulamali bir profil saniyeler surer. Arayuz
        thread'inde CAGRILMAZ -- `isci.py` uzerinden calistirilir
        (satis/surumler.md S6 tuzak 6).

        Kismi basarisizlikta durulmaz: kalan kurallar yine uygulanir ve sonunda tek
        bir hata mesaji donulur. Yarim uygulanmis bir kume, hic uygulanmamistan da
        beklenmedik bir karisimdan da iyidir -- kullanici ne oldugunu tabloda gorur.
        """
        hedef = {}
        for anahtar, veri in (profil or {}).items():
            try:
                hedef[anahtar] = kurallar_modulu.Kural(anahtar, **veri)
            except TypeError:
                # Ileride alan kaldirilirsa eski profil okunamayabilir: o kural
                # atlanir, profilin tamami kaybolmaz.
                gunluk.g().warning("profildeki kural okunamadi, atlandi")

        hata = ""
        kaldirilan = uygulanan = 0
        for anahtar in list(self.kurallar.hepsi()):
            if anahtar not in hedef:
                tamam, mesaj = self.kurali_sifirla(anahtar)
                kaldirilan += 1
                if not tamam:
                    hata = mesaj

        for anahtar, k in hedef.items():
            kota = {"kota_bayt": k.kota_bayt, "kota_donem": k.kota_donem,
                    "kota_eylem": k.kota_eylem, "kota_yavas": k.kota_yavas,
                    "kota_uyari": k.kota_uyari}
            zamanlama = zamanlama_cekirdek.listeye(k.zamanlama)
            tamam, mesaj = self.kural_uygula(anahtar, k.yol, k.ad, k.engelli,
                                             k.indirme, k.yukleme, kota, zamanlama)
            uygulanan += 1
            if not tamam:
                hata = mesaj

        gunluk.g().info("profil uygulandi kaldirilan=%d uygulanan=%d", kaldirilan, uygulanan)
        if hata:
            return False, hata
        return True, D("profil.uygulandi", sayi=uygulanan)

    def gecici_engel(self, yol: str, engelle_mi: bool) -> tuple[bool, str]:
        """Programin kendi kararindan dogan engel: guvenlik duvarina yazar ama
        KURALA DOKUNMAZ. Kota ve zamanlama ikisi de bunu kullanir.

        `engel_uygula` kullanicinin kuralini da guncelliyor (`kural.engelli`). Kota
        dolunca ya da zamanlama araligi disina cikilinca bunu yapmak iki zarar
        verirdi: kullanici kendi koymadigi bir degisikligi kendi kurali gibi gorur,
        ve durum geri dondugunde hangi engelin ona ait oldugu bilinemez.

        Yavas yol (`netsh`, olculen 383 ms): arayuz thread'inde CAGRILMAZ.
        """
        if not yol:
            return False, D("cekirdek.yol_yok", ad="")
        if engelle_mi:
            # Ana salter kapaliyken eklenen engel de kapali baslar (engel_uygula ile ayni)
            return guvenlik_duvari.engelle(yol, etkin=self.engeller_acik)
        return guvenlik_duvari.kaldir(yol)

    def kurali_sifirla(self, anahtar: str) -> tuple[bool, str]:
        kural = self.kurallar.al(anahtar)
        if kural is None:
            return True, D("cekirdek.kural_yok")
        if kural.engelli and kural.yol:
            tamam, mesaj = guvenlik_duvari.kaldir(kural.yol)
            if not tamam:
                return False, mesaj
        self.limit_ayarla(anahtar, 0, 0)
        self.kurallar.sil(anahtar)
        return True, D("cekirdek.kural_kaldirildi_ad", ad=kural.ad)

    def tum_kurallari_temizle(self) -> tuple[bool, str]:
        silinen = guvenlik_duvari.hepsini_temizle()
        for anahtar in list(self.kurallar.hepsi()):
            self.limit_ayarla(anahtar, 0, 0)
            self.kurallar.sil(anahtar)
        return True, D("cekirdek.hepsi_kaldirildi", sayi=silinen)

    def kurallari_senkronla(self) -> list[str]:
        """Acilista: kayitli engeller guvenlik duvarinda gercekten var mi.

        Kullanici kurali Windows tarafindan elle silmis olabilir; kayit ile
        gercek durumu ayni hizaya getiriyoruz.
        """
        uyarilar = []
        for anahtar, kural in self.kurallar.hepsi().items():
            if not kural.engelli or not kural.yol:
                continue
            if not guvenlik_duvari.engelli_mi(kural.yol):
                tamam, mesaj = guvenlik_duvari.engelle(kural.yol, etkin=self.engeller_acik)
                if not tamam:
                    uyarilar.append(f"{kural.ad}: {mesaj}")
        return uyarilar

    def _modu_tazele(self) -> None:
        """Handle'i kapatarak dongunun dogru modda yeniden acmasini saglar."""
        self._mod_degisti.set()
        # Bekleyen paketleri handle hala acikken gonder, yoksa kaybolurlar
        self.sekillendirici.kuyruk.bosalt()
        self._handle_kapat()

    # --- paket dongusu ---

    def _dongu(self) -> None:
        while not self._dur.is_set():
            # SIRA ONEMLI: once bayragi temizle, sonra modu oku. Tersi olursa
            # ikisi arasinda eklenen bir limit yutulur ve donguyuz SNIFF'te kalir.
            self._mod_degisti.clear()
            divert = self.limit_gerekli_mi()
            bayraklar = Flag.DEFAULT if divert else (Flag.SNIFF | Flag.RECV_ONLY)
            try:
                with pydivert.WinDivert(FILTRE, layer=Layer.NETWORK, flags=bayraklar) as w:
                    # Python bir an takilirsa cekirdek kuyrugu paket dusurmesin
                    w.set_param(Param.QUEUE_LEN, ayarlar.KUYRUK_UZUNLUK)
                    w.set_param(Param.QUEUE_TIME, ayarlar.KUYRUK_SURE_MS)
                    self._w = w
                    self._divert_w = w if divert else None
                    self._aktif_divert = divert
                    self._paketleri_isle(w, divert)
            except Exception as e:
                if self._dur.is_set() or self._mod_degisti.is_set():
                    continue  # kasitli kapatma, hata degil
                if self.hata != str(e):
                    # Yalniz hata DEGISINCE: bu dongu saniyede bir donuyor,
                    # her turda log yazmak dosyayi doldurur
                    gunluk.g().error("motor istisna=%s divert=%s",
                                     type(e).__name__, int(divert))
                self.hata = str(e)
                time.sleep(1)  # surekli hata donguye girmesin

    def _paketleri_isle(self, w, divert: bool) -> None:
        """Sicak dongu. Buradaki her satir paket basina calisiyor, sade tut."""
        izleyici = self.izleyici
        say = self.sayac
        sekil = self.sekillendirici
        gonder = w.send
        recv = w.recv

        while not self._dur.is_set() and not self._mod_degisti.is_set():
            paket = recv()

            if paket.tcp is not None:
                protokol = TCP
            elif paket.udp is not None:
                protokol = UDP
            else:
                # ICMP vb. portsuz trafik: uygulamaya baglanamaz, sadece gecir
                if divert:
                    gonder(paket, recalculate_checksum=False)
                continue

            giden = paket.is_outbound
            yerel_port = paket.src_port if giden else paket.dst_port
            uygulama = izleyici.uygulama_bul(protokol, yerel_port)
            boyut = len(paket.raw)
            indirme_mi = not giden

            if uygulama is not None:
                say.ekle(uygulama, indirme_mi, boyut)

            if divert:
                anahtar = uygulama.anahtar if uygulama is not None else None
                if sekil.isle(anahtar, indirme_mi, boyut, paket):
                    gonder(paket, recalculate_checksum=False)

            self.islenen_paket += 1

    # --- arayuze veri ---

    def _bos_satir(self, anahtar: str, ad: str, yol: str | None, kural) -> dict:
        return {
            "anahtar": anahtar,
            "ad": ad,
            "yol": yol,
            "indirme_hiz": 0.0,
            "yukleme_hiz": 0.0,
            "toplam_indirme": 0,
            "toplam_yukleme": 0,
            "sessiz_sn": float("inf"),
            "kurali_var": kural is not None,
            "engelli": bool(kural and kural.engelli),
            "indirme_limiti": kural.indirme if kural else 0,
            "yukleme_limiti": kural.yukleme if kural else 0,
            "calisiyor": True,
        }

    def anlik_durum(self) -> list[dict]:
        """Tabloya basilacak satirlar.

        Uc kaynak birlesir: trafigi olanlar (sayac), kurali olanlar (depo) ve
        su an calisan programlar (surec izleyici). Sonuncusu sayesinde hic
        internete cikmamis bir program da listede 0 B/sn olarak gorunur.
        """
        olcumler = self.sayac.anlik()
        kurallar = self.kurallar.hepsi()

        satirlar = {}
        for anahtar, olcum in olcumler.items():
            uygulama = olcum["uygulama"]
            kural = kurallar.get(anahtar)
            satirlar[anahtar] = {
                "anahtar": anahtar,
                "ad": uygulama.ad if uygulama else anahtar,
                "yol": uygulama.yol if uygulama else (kural.yol if kural else None),
                "indirme_hiz": olcum["indirme_hiz"],
                "yukleme_hiz": olcum["yukleme_hiz"],
                "toplam_indirme": olcum["toplam_indirme"],
                "toplam_yukleme": olcum["toplam_yukleme"],
                "sessiz_sn": olcum["sessiz_sn"],
                "kurali_var": kural is not None,
                "engelli": bool(kural and kural.engelli),
                "indirme_limiti": kural.indirme if kural else 0,
                "yukleme_limiti": kural.yukleme if kural else 0,
                "calisiyor": True,
            }

        # Kurali olup su an trafigi olmayanlar da gorunsun, yoksa kullanici
        # koydugu limiti tabloda bulamaz
        for anahtar, kural in kurallar.items():
            if anahtar not in satirlar:
                satirlar[anahtar] = self._bos_satir(anahtar, kural.ad, kural.yol, kural)

        # Calisan ama trafigi olmayan programlar
        for anahtar, (ad, yol) in self.surecler.uygulamalar().items():
            if anahtar not in satirlar:
                satirlar[anahtar] = self._bos_satir(anahtar, ad, yol, kurallar.get(anahtar))

        return list(satirlar.values())

    # --- surec izleyicinin ek bilgileri (bilgi paneli icin) ---

    def hizmetler(self, anahtar: str) -> list[str]:
        """Bu programin icinde calisan Windows hizmetleri (svchost gibi)."""
        return self.surecler.hizmetler(anahtar)

    def baglantilar(self, anahtar: str) -> list[tuple]:
        """Acik baglantilar: (protokol, uzak_adres, durum)."""
        return self.surecler.baglantilar(anahtar)

    def baglanti_toplama(self, acik: bool) -> None:
        """Baglanti listesi pahali; yalnizca bilgi paneli acikken toplanir."""
        self.surecler.baglantilari_topla(acik)

    def saglik(self) -> dict:
        return {
            "mod": "divert" if self._aktif_divert else "sniff",
            "islenen_paket": self.islenen_paket,
            "bekleyen_kuyruk": self.sekillendirici.kuyruk.bekleyen(),
            "dusurulen": self.sekillendirici.kuyruk.dusurulen,
            "gonderilemeyen": self.sekillendirici.kuyruk.gonderilemeyen,
            "motor_hatasi": self.hata,
            "izleyici_hatasi": self.izleyici.hata or self.surecler.hata,
        }
