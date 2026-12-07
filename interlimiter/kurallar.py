"""Kural kaliciligi: uygulama basina engel ve hiz limitleri JSON'da.

Anahtar, normalize edilmis exe yolu. Yolu alinamayan sistem surecleri icin
"<ad>" bicimli anahtar kullanilir; onlara guvenlik duvari kurali yazilamaz.
"""
import json
import os
import threading

from . import gunluk, yollar
from .cekirdek import zamanlama as zamanlama_modulu


class Kural:
    __slots__ = ("anahtar", "yol", "ad", "engelli", "indirme", "yukleme",
                 "kota_bayt", "kota_donem", "kota_eylem", "kota_yavas", "kota_uyari",
                 "zamanlama")

    def __init__(self, anahtar, yol=None, ad="", engelli=False, indirme=0, yukleme=0,
                 kota_bayt=0, kota_donem="gunluk", kota_eylem="kes",
                 kota_yavas=0, kota_uyari=0, zamanlama=None):
        self.anahtar = anahtar
        self.yol = yol
        self.ad = ad or (os.path.basename(yol) if yol else anahtar)
        self.engelli = bool(engelli)
        self.indirme = int(indirme or 0)  # bayt/sn, 0 = limitsiz
        self.yukleme = int(yukleme or 0)
        # Kota (Pro). Eski kurallar.json'da bu alanlar yok; varsayilanlar "kota yok"
        # demek, yani eski dosya oldugu gibi okunur.
        self.kota_bayt = int(kota_bayt or 0)        # donem basina bayt, 0 = kota yok
        self.kota_donem = kota_donem if kota_donem in ("gunluk", "aylik") else "gunluk"
        self.kota_eylem = kota_eylem if kota_eylem in ("kes", "yavaslat") else "kes"
        self.kota_yavas = int(kota_yavas or 0)      # yavaslatma hizi (bayt/sn)
        self.kota_uyari = int(kota_uyari or 0)      # uyari esigi (%), 0 = uyarma
        # Zamanlama (Pro): kuralin gecerli oldugu saat araliklari. BOS = her zaman
        # gecerli, yani eski kurallar oldugu gibi okunur. Bozuk kayit atlanir.
        self.zamanlama = zamanlama_modulu.sozlukten(zamanlama)

    @property
    def kotali_mi(self) -> bool:
        return self.kota_bayt > 0

    @property
    def zamanli_mi(self) -> bool:
        return bool(self.zamanlama)

    @property
    def bos_mu(self) -> bool:
        """Hicbir sey yapmayan kural -- kaydetmeye degmez.

        Kotasi olan kural BOS DEGILDIR: engeli ve limiti olmasa da donem sonunda
        is yapacak. Bunu atlamak kullanicinin kotasini sessizce silerdi.
        """
        return not self.engelli and not self.indirme and not self.yukleme and not self.kotali_mi

    def sozluk(self) -> dict:
        veri = {
            "yol": self.yol,
            "ad": self.ad,
            "engelli": self.engelli,
            "indirme": self.indirme,
            "yukleme": self.yukleme,
        }
        # Kota alanlari yalniz kullaniliyorsa yazilir: kotasiz kurallarda dosya
        # gereksiz buyumesin ve eski surumle okunabilir kalsin.
        if self.zamanli_mi:
            veri["zamanlama"] = zamanlama_modulu.listeye(self.zamanlama)
        if self.kotali_mi:
            veri.update({
                "kota_bayt": self.kota_bayt,
                "kota_donem": self.kota_donem,
                "kota_eylem": self.kota_eylem,
                "kota_yavas": self.kota_yavas,
                "kota_uyari": self.kota_uyari,
            })
        return veri


def sayimlar(kurallar) -> dict:
    """Kural sayimi -- arayuzun ozet kutusu ve durum cubugu bunu kullanir.

    Burada, arayuzde degil: sayim ifadeleri arayuzun icinde dururken test ancak
    bir KOPYASINI sinayabiliyordu ve kopya ile asil kod ayrisabiliyordu.

    Doner:
      `kutu`    depodaki kural sayisi. Depo bos kurali budiyor (`Kural.bos_mu`),
                yani her kayit bir is yapiyor -- kullaniciya kac kural kurdugunu
                soyleyen sayi budur.
      `limit` / `engel` / `kota`  ETKIYE gore kirilim. Bir kural birden fazla
                kovaya girebilir (limit + kota), bu yuzden kirilimin toplami
                `kutu` ile esit olmak zorunda DEGILDIR.

    Engelli kuralda limit ve kota **uygulanmiyor** (trafik zaten yok), o yuzden
    kirilimda sayilmiyorlar; degerler saklanmaya devam ediyor (urun-standardi
    B.1-8), yalnizca gosterilmiyor.

    Olculmus hata (29 Eylul 2026): kutu `limit + engel` idi, kotasi olup limiti
    ve engeli olmayan kural hicbir kovaya girmiyordu -- uc kurallu ekranda kutu
    "2" yaziyordu.
    """
    kurallar = list(kurallar)
    engelli = [k for k in kurallar if k.engelli]
    return {
        "kutu": len(kurallar),
        "engel": len(engelli),
        "limit": sum(1 for k in kurallar if (k.indirme or k.yukleme) and not k.engelli),
        "kota": sum(1 for k in kurallar if k.kotali_mi and not k.engelli),
    }


class KuralDeposu:
    def __init__(self, dosya: str | None = None):
        self.dosya = dosya or yollar.KURALLAR_DOSYASI
        self._kilit = threading.Lock()
        self._kurallar: dict[str, Kural] = {}
        self.yukle()

    def yukle(self) -> None:
        if not os.path.isfile(self.dosya):
            return
        try:
            with open(self.dosya, encoding="utf-8") as f:
                ham = json.load(f)
        except (OSError, ValueError) as e:
            # Bozuk dosyayi sessizce yutup kurallari kaybetmek yerine yedekle
            try:
                os.replace(self.dosya, self.dosya + ".bozuk")
            except OSError as yedek_hatasi:
                # Yedekleyemedik: kullanici bos depoyla devam edecek, bu yuzden
                # sessiz kalmak yanlis -- durum gunluge gecer (S5.7)
                gunluk.g().error("kurallar yedeklenemedi istisna=%s",
                                 type(yedek_hatasi).__name__)
            raise RuntimeError(f"Kural dosyasi okunamadi, {self.dosya}.bozuk olarak saklandi: {e}")

        with self._kilit:
            self._kurallar = {
                anahtar: Kural(anahtar, **veri) for anahtar, veri in ham.items()
            }

    def kaydet(self) -> None:
        yollar.veri_dizinini_hazirla()
        with self._kilit:
            veri = {a: k.sozluk() for a, k in self._kurallar.items()}
        gecici = self.dosya + ".tmp"
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=2)
            yollar.diske_yaz(f)
        os.replace(gecici, self.dosya)  # atomik: yarim yazilmis dosya kalmasin

    def al(self, anahtar: str) -> Kural | None:
        with self._kilit:
            return self._kurallar.get(anahtar)

    def hepsi(self) -> dict[str, Kural]:
        with self._kilit:
            return dict(self._kurallar)

    def yaz(self, kural: Kural) -> None:
        with self._kilit:
            if kural.bos_mu:
                self._kurallar.pop(kural.anahtar, None)
            else:
                self._kurallar[kural.anahtar] = kural
        self.kaydet()

    def sil(self, anahtar: str) -> None:
        with self._kilit:
            self._kurallar.pop(anahtar, None)
        self.kaydet()
