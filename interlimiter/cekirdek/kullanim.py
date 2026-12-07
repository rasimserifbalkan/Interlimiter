"""Uygulama basina DONEMSEL kullanim takibi (Pro: kota). Saf Python, Qt/ag yok.

Neden ayri bir modul: kota "ne kadar veri gitti" sorusunu **donem** kavramiyla
cevaplamak zorunda; `sayac` ise surec omru boyunca biriken ham bir toplam tutuyor.
Ikisini karistirmak asagidaki uc tuzaga dusuyor (olculdu, `satis/surumler.md` S6):

1. **Sayac geri gidebilir.** `sayac._toplam` program kapaninca sifirlaniyor. Fark
   hesabi bunu gormezse negatif fark yazar. Burada: kumulatif deger tabandan KUCUKSE
   "yeni surec" kabul edilir, taban yenilenir ve o turda fark 0 sayilir.
2. **Donum duvar saatiyle yapilmaz.** Makine gece yarisi uykudaysa dakika bazli bir
   zamanlayici donumu kacirir; yaz saati ve elle saat degisimi de var. Burada donem
   bir **anahtarla** (gun icin "2026-09-28", ay icin "2026-09") temsil ediliyor:
   anahtar degisince donem dondu demektir. Uykudan uyanan makine ilk guncellemede
   dogru donemi bulur.
3. **Paket basina CAGRILMAZ.** `motor._paketleri_isle` paket basina ~99 us butceye
   sahip. Bu modul zamanlayiciyla (saniyede bir tazeleme dongusu) cagrilir; buradaki
   sozluk islemleri o butcenin disindadir.

Bilinen sinir: kullanici saati geri alirsa donem anahtari degisir ve kota sifirlanir.
Kota bir lisans kisiti degil kullaniciya yardim eden bir sayac oldugu icin bu kabul
edilebilir; lisans tarafinda saat geri alma ortak istemcide `son_zaman` ile engelleniyor.
"""
import time
from dataclasses import dataclass, field

GUNLUK = "gunluk"
AYLIK = "aylik"
DONEM_TIPLERI = (GUNLUK, AYLIK)

KES = "kes"
YAVASLAT = "yavaslat"


@dataclass(frozen=True)
class Karar:
    """Bir kuralin su anki kota durumu. Saf veri: eylemi cagiran taraf uygular."""

    kullanilan: int
    sinir: int              # 0 = kota yok
    asildi: bool
    uyari: bool             # esik gecildi ama henuz dolmadi

    @property
    def kalan(self) -> int:
        return max(0, self.sinir - self.kullanilan) if self.sinir else 0

    @property
    def yuzde(self) -> int:
        return min(100, int(self.kullanilan * 100 / self.sinir)) if self.sinir else 0


def kota_karari(sinir: int, uyari_yuzde: int, kullanilan: int) -> Karar:
    """Kota durumunu hesaplar. Yan etkisi yok, `netsh` cagirmaz.

    Eylemi (kes/yavaslat) cagiran taraf uygular ve S6 tuzak 3 geregi yalniz DURUM
    DEGISINCE bir kez uygular: her zamanlayici turunda `netsh` cagirmak arayuzu
    kilitler (olculen sureler: engelle 383 ms, kaldir 257 ms).
    """
    if sinir <= 0:
        return Karar(kullanilan=kullanilan, sinir=0, asildi=False, uyari=False)
    asildi = kullanilan >= sinir
    uyari = False
    if not asildi and 0 < uyari_yuzde < 100:
        uyari = kullanilan * 100 >= sinir * uyari_yuzde
    return Karar(kullanilan=kullanilan, sinir=sinir, asildi=asildi, uyari=uyari)


def donem_anahtari(tip: str, zaman: float) -> str:
    """Yerel saate gore donem anahtari. Ayni donemdeki her an ayni anahtari verir.

    Yerel saat bilerek: kullanici "gunluk kota" derken kendi gununu kastediyor.
    """
    if tip not in DONEM_TIPLERI:
        raise ValueError(f"bilinmeyen donem tipi: {tip}")
    y = time.localtime(zaman)
    if tip == GUNLUK:
        return f"{y.tm_year:04d}-{y.tm_mon:02d}-{y.tm_mday:02d}"
    return f"{y.tm_year:04d}-{y.tm_mon:02d}"


@dataclass
class _Kayit:
    """Tek bir uygulamanin tek bir donemdeki durumu."""

    donem: str
    bayt: int = 0
    taban: int = 0          # en son gorulen kumulatif sayac degeri
    taban_var: bool = False  # ilk gorusmede fark yazilmaz


@dataclass
class Kullanim:
    """Anahtar (uygulama yolu) basina donemsel toplam.

    `tip` donem tipi (GUNLUK/AYLIK). Tip degisirse butun donemler yeniden baslar --
    bu bilincli: "gunluk 1 GB" ile "aylik 1 GB" ayni sayacla olculemez.
    """

    tip: str = GUNLUK
    _kayitlar: dict[str, _Kayit] = field(default_factory=dict)

    def guncelle(self, uygulama: str, kumulatif: int, simdi: float | None = None) -> int:
        """Kumulatif sayac degerinden fark alip doneme ekler; donem toplamini doner.

        kumulatif: `sayac`in o uygulama icin verdigi, surec omru boyunca biriken bayt.
        Ilk cagride fark yazilmaz (taban kurulur), boylece program acilmadan once
        birikmis trafik doneme eklenmis gibi gorunmez.
        """
        simdi = time.time() if simdi is None else simdi
        donem = donem_anahtari(self.tip, simdi)
        kayit = self._kayitlar.get(uygulama)

        if kayit is None:
            self._kayitlar[uygulama] = _Kayit(donem=donem, taban=kumulatif, taban_var=True)
            return 0

        if kayit.donem != donem:      # donem dondu: toplam sifirlanir, taban KORUNUR
            kayit.donem = donem
            kayit.bayt = 0

        if not kayit.taban_var or kumulatif < kayit.taban:
            # Yeni surec (sayac sifirlandi) ya da ilk gorus: fark yazma, tabani yenile
            kayit.taban = kumulatif
            kayit.taban_var = True
            return kayit.bayt

        kayit.bayt += kumulatif - kayit.taban
        kayit.taban = kumulatif
        return kayit.bayt

    def toplam(self, uygulama: str, simdi: float | None = None) -> int:
        """Uygulamanin SU ANKI donemdeki toplami. Donem dondiyse 0 doner."""
        kayit = self._kayitlar.get(uygulama)
        if kayit is None:
            return 0
        simdi = time.time() if simdi is None else simdi
        if kayit.donem != donem_anahtari(self.tip, simdi):
            return 0
        return kayit.bayt

    def sifirla(self, uygulama: str | None = None) -> None:
        """Kullanicinin "kotayi simdi sifirla" istegi. uygulama None ise hepsi."""
        if uygulama is None:
            self._kayitlar.clear()
        else:
            self._kayitlar.pop(uygulama, None)

    # --- kalici saklama (kurallar.json yaninda) ---

    def sozluk(self) -> dict:
        """Diske yazilabilir hal. Taban SAKLANMAZ: yeni surecte zaten yenilenecek."""
        return {
            "tip": self.tip,
            "kayitlar": {a: {"donem": k.donem, "bayt": k.bayt}
                         for a, k in self._kayitlar.items()},
        }

    @classmethod
    def sozlukten(cls, veri: dict) -> "Kullanim":
        """Bozuk/eksik veri programi durdurmaz: anlasilmayan kayit atlanir."""
        tip = veri.get("tip") if veri.get("tip") in DONEM_TIPLERI else GUNLUK
        nesne = cls(tip=tip)
        for anahtar, ham in (veri.get("kayitlar") or {}).items():
            if not isinstance(anahtar, str) or not isinstance(ham, dict):
                continue
            donem, bayt = ham.get("donem"), ham.get("bayt")
            if isinstance(donem, str) and isinstance(bayt, int) and bayt >= 0:
                nesne._kayitlar[anahtar] = _Kayit(donem=donem, bayt=bayt)
        return nesne
