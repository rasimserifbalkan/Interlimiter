"""Adlandirilmis kural kumeleri (Pro: profiller). "Oyun modu", "Toplanti modu".

**Tasarim karari (28 Eylul 2026):** `satis/surumler.md` S6 bu ozelligin
`kurallar.json` semasini degistirecegini ve goc gerektirecegini ongormustu (tuzak 5).
Onun yerine profiller AYRI dosyada tutuluyor: `kurallar.json` her zaman **o an etkin
olan** kural kumesidir, profil ise onun adlandirilmis bir anlik goruntusudur.

Kazanc: aktif kural dosyasinin semasi hic degismiyor, dolayisiyla goc de yok --
ne bugun iki satirlik, ne ilk satistan sonra musteri verisi gocu. Kullanici degeri
ayni: kume kaydet, tek tiklamayla geri yukle.

Bedeli: profil "canli" degil. Profili uygulayip sonra bir kurali degistirirsen profil
degismez; degisikligi saklamak icin profili yeniden kaydetmek gerekir. Bu, "anlik
goruntu" kelimesiyle kullaniciya soyleniyor.
"""
import json
import os
import threading

from . import gunluk, ozellikler, yollar
from .lisans_istemcisi import lisans, urun_ayari

EN_UZUN_AD = 40
EN_COK_PROFIL = 20      # makul bir ust sinir: dosya buyumesin, liste okunur kalsin


def ad_gecerli_mi(ad: str) -> bool:
    """Bos olmayan, makul uzunlukta, satir sonu icermeyen ad."""
    return bool(ad) and ad == ad.strip() and 0 < len(ad) <= EN_UZUN_AD and "\n" not in ad


class ProfilDeposu:
    """Profilleri okur/yazar. Bozuk dosya programi DURDURMAZ."""

    def __init__(self, dosya: str | None = None):
        self.dosya = dosya or yollar.PROFILLER_DOSYASI
        self._kilit = threading.Lock()
        self._profiller: dict[str, dict] = {}
        self.yukle()

    def yukle(self) -> None:
        if not os.path.isfile(self.dosya):
            return
        try:
            with open(self.dosya, encoding="utf-8") as d:
                ham = json.load(d)
        except (OSError, ValueError) as e:
            # Kural dosyasindan farkli: burada kullaniciya pencere acilmaz, cunku
            # kaybedilen sey aktif kurallar degil kayitli kumeler. Sessiz de kalmiyoruz.
            #
            # Tani icin BOYUT ve SINIF yaziliyor, ICERIK DEGIL: dosyanin icinde
            # kullanicinin profil adlari var ve [M] "gunluge kullanici icerigi
            # yazilmaz". Sifir bayt gorulmesi fsync'siz yazimin izidir
            # (bkz. yollar.diske_yaz).
            try:
                boyut = os.path.getsize(self.dosya)
            except OSError:
                boyut = -1
            gunluk.g().warning("profil dosyasi okunamadi istisna=%s bayt=%d sinif=%s",
                               type(e).__name__, boyut,
                               "bos" if boyut == 0 else "bicim")
            return
        if not isinstance(ham, dict):
            gunluk.g().warning("profil dosyasi beklenmeyen bicimde")
            return
        with self._kilit:
            self._profiller = {
                ad: veri for ad, veri in (ham.get("profiller") or {}).items()
                if ad_gecerli_mi(ad) and isinstance(veri, dict)
            }

    def kaydet_dosya(self) -> bool:
        try:
            yollar.veri_dizinini_hazirla()
            gecici = self.dosya + ".tmp"
            with self._kilit:
                veri = {"profiller": dict(self._profiller)}
            with open(gecici, "w", encoding="utf-8") as d:
                json.dump(veri, d, ensure_ascii=False, indent=2)
                yollar.diske_yaz(d)
            os.replace(gecici, self.dosya)   # atomik
            return True
        except OSError as e:
            gunluk.g().warning("profil dosyasi yazilamadi kod=%s", getattr(e, "errno", "?"))
            return False

    # --- kullanim yuzeyi ---

    def adlar(self) -> list[str]:
        with self._kilit:
            return sorted(self._profiller, key=str.casefold)

    def var_mi(self, ad: str) -> bool:
        with self._kilit:
            return ad in self._profiller

    def al(self, ad: str) -> dict:
        """Profilin kural sozlukleri (anahtar -> kural verisi). Yoksa bos.

        Bu UYGULAMA yolu: profil burada okunup kurallara basiliyor. Kapi BURAYA
        kondu, `adlar()`a DEGIL -- profil adlari ucretsiz surumde de listelenip
        "Pro" rozetiyle pasif gosteriliyor (S5.16.4).
        """
        # --- Katman 3: arayuz kapisina GUVENME (tasks/katman3-tasarim.md) ---
        # Gerekcenin tamami `kota.py`de. Kontrol her Pro yolunda AYRI yaziliyor;
        # ortak bir sarmalayici olsaydi onu `return True` yapmak hepsini acardi.
        # [M] Ucretsiz surum kilitlenmez: reddedilince bos sozluk doner, profil
        # DOSYASI silinmez, kullanicinin mevcut kurallari oldugu gibi kalir.
        if not ozellikler.kullanilabilir("profiller"):
            return {}
        try:
            belge = ozellikler.lisans_dosyasi().belge
            bilgi = lisans.belge_coz(belge, urun_ayari.ETKINLESTIRME) if belge else None
            if not bilgi or bilgi.get("m") != ozellikler.makine_ozeti():
                return {}
        except Exception:  # noqa: BLE001 -- bozuk belge Pro'yu kapatir, program calisir
            return {}

        with self._kilit:
            return dict(self._profiller.get(ad) or {})

    def yaz(self, ad: str, kurallar: dict) -> bool:
        """Verilen kural kumesini bu adla saklar (var olani degistirir).

        kurallar: anahtar -> Kural. Yalniz `sozluk()` ciktisi saklanir; Kural
        nesnesi tutulmaz ki ileride alan eklenince eski profiller de okunabilsin.
        """
        if not ad_gecerli_mi(ad):
            return False
        with self._kilit:
            if ad not in self._profiller and len(self._profiller) >= EN_COK_PROFIL:
                return False
            self._profiller[ad] = {a: k.sozluk() for a, k in kurallar.items()}
        return self.kaydet_dosya()

    def sil(self, ad: str) -> bool:
        with self._kilit:
            if ad not in self._profiller:
                return False
            del self._profiller[ad]
        return self.kaydet_dosya()
