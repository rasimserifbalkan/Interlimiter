"""Pro karari TEK yerden verilir ([M], CLAUDE.md): burasi.

Ozellik kodunun icine dagilmis `if lisans...` yazilmaz; her yer `kullanilabilir(KOD)`
sorar. Boylece "hangi ozellik Pro" sorusunun tek dogru cevabi olur ve
`satis/surumler.md` tablosuyla test edilerek karsilastirilabilir.

Uc [M] kurali bu dosyada kodlanmistir:

1. **Ucretsiz ozellik lisans durumuna BAGLANMAZ.** `kullanilabilir()` ucretsiz bir
   ozellik icin lisansa hic bakmadan True doner -- lisans dosyasi bozuk olsa,
   sunucu kapali olsa, butunluk imzasi patlasa bile ucretsiz surum calisir.
2. **Kodda calismayan ozellik Pro diye gosterilmez.** `yazildi=False` olan bir Pro
   ozelligi `calisan_pro_ozellikleri()` disinda kalir; yukselt penceresi ve site
   metni yalniz o listeyi kullanir.
3. **Butunluk dogrulanamiyorsa Pro kapanir, program kapanmaz** (guvenli yon).

Kaynaktan calisirken ortak istemci `Durum.GELISTIRICI` dondurur ve Pro aciktir
(protokol geregi; derlenmis exe'de asla olmaz). Yani gelistirmede Pro yollarini
denemek icin ayrica bir sey yapmak gerekmiyor.
"""
import os
from dataclasses import dataclass

from . import butunluk, gunluk, yollar
from .lisans_istemcisi import lisans, urun_ayari


@dataclass(frozen=True)
class Ozellik:
    """kod: programin kullandigi sabit ad. pro: Pro gerekir mi. yazildi: kodda var mi."""

    kod: str
    pro: bool
    yazildi: bool


# satis/surumler.md (27 Eylul 2026 onayli tablo) ile birebir. Tablo degisirse once
# orasi degisir, sonra burasi; tests/test_ozellikler.py ikisini karsilastirir.
OZELLIKLER = (
    # Ucretsiz: cekirdek is tumuyle ucretsiz, sayisal sinir yok (urun-standardi B.1-7)
    Ozellik("engelleme", pro=False, yazildi=True),
    Ozellik("limit", pro=False, yazildi=True),
    Ozellik("canli_grafik", pro=False, yazildi=True),
    Ozellik("baglanti_paneli", pro=False, yazildi=True),
    Ozellik("kurallar_sekmesi", pro=False, yazildi=True),
    Ozellik("tepsi_ve_baslangic", pro=False, yazildi=True),
    Ozellik("dil_ve_tema", pro=False, yazildi=True),
    Ozellik("kurallari_kaldir", pro=False, yazildi=True),
    # Pro: otomasyon katmani.
    # Kota 28 Eylul 2026'da yazildi: cekirdek sayac + kalicilik + zamanlayici
    # uygulamasi + asim uyarisi + kural penceresindeki duzenleyici + tablo sutunu.
    # Bu satir ancak hepsi calisinca True yapildi ([M]: kodda calismayan ozellik
    # Pro diye gosterilmez, satilmaz, siteye yazilmaz).
    Ozellik("kota", pro=True, yazildi=True),
    # Kalan ucu HENUZ YAZILMADI -- yazildi=True olmadan arayuzde rozetlenmez.
    # Zamanlama 28 Eylul 2026'da yazildi: cekirdek araliklar + denetleyici
    # (bir sinir gecisi = bir mod degisimi) + kural penceresinde duzenleyici +
    # kalicilik + tabloda "Zaman disi" gosterimi.
    Ozellik("zamanlama", pro=True, yazildi=True),
    # Profiller 28 Eylul 2026'da yazildi: ayri dosyada adlandirilmis anlik
    # goruntuler (kurallar.json semasi DEGISMEDI, goc gerekmedi) + kurallar
    # sayfasinda secici/kaydet/sil + toplu uygulama iscide.
    Ozellik("profiller", pro=True, yazildi=True),
    # Asim uyarisi kotayla ayni turda yazildi (surumler.md S6 onerisi): tepsi
    # bildirimi, donem basina BIR kez.
    Ozellik("asim_uyarilari", pro=True, yazildi=True),
)

_KOD_HARITASI = {o.kod: o for o in OZELLIKLER}

# Fiyatin TEK KAYNAGI `satis/surumler.md`'deki onayli karardir (27 Eylul 2026).
# Burada tekrar edilmesinin sebebi arayuzun markdown ayristirmamasi; ikisinin ayni
# kaldigini `tests/test_ozellikler.py` sinar, boylece biri degisip digeri unutulamaz.
# Kanonik yazim NOKTALI: gosterimde ondalik ayraci QLocale ile diline gore
# yazilir (CLAUDE.md "sayi/tarih QLocale ile"). Ingilizcede "14,99" yanlisti.
FIYAT_USD = "14.99"
LANSMAN_FIYAT_USD = "9.99"
CIHAZ_SAYISI = 3        # lisans-standardi S2: butun urunlerde 3
IADE_GUN = 14


def ad_anahtari(ozellik: Ozellik) -> str:
    """Ozelligin gorunen adi icin ceviri anahtari."""
    return f"ozellik.{ozellik.kod}.ad"


def fayda_anahtari(ozellik: Ozellik) -> str:
    """Pro ozelliginin tek cumlelik faydasi (S5.16.4a) icin ceviri anahtari."""
    return f"ozellik.{ozellik.kod}.fayda"


def _derlenmis_sayilsin() -> bool:
    """Ortak istemciye "derlenmis" diye HER ZAMAN True veriyoruz -- bilerek.

    Ortak istemci derlenmemis calismada `Durum.GELISTIRICI` dondurup Pro'yu aciyor
    (etkinlestirme-protokolu S5, gelistirme kolayligi). Bu uründe o kolaylik
    ISTENMIYOR (urun sahibi karari, 27 Eylul 2026): **Pro yalnizca gecerli bir lisans
    anahtariyla acilir; kaynaktan calistirmak Pro acmaz.** Boylece gelistirmede
    gorulen sey musterinin gordugu seyle ayni olur ve yanlislikla "Pro" gosteren bir
    ekran goruntusu siteye gidemez.

    Ortak dosyaya DOKUNULMADI ([M] yerel yama yasak): yalniz ona verdigimiz argumani
    seciyoruz. Anahtar degerlendirmesi, koltuk, sure -- hepsi yine ortak istemcinin isi.

    Butunluk sorusu bundan bagimsiz: `_butunluk_tamam()` gercek duruma bakar.
    """
    return True


#: Butunluk sonucu surec basina BIR KEZ hesaplanir; `None` = henuz KESIN karar yok.
_butunluk_onbellek: bool | None = None
#: En son deneme (monotonic). Karar verilemediyse bu kadar sik yeniden denenir.
_butunluk_son_deneme: float = 0.0
BUTUNLUK_YENIDEN_DENEME_SN = 5.0


def _butunluk_tamam() -> bool:
    """Exe butunluk imzasi dogrulandi mi (koruma/butunluk-imzasi.md).

    Kaynaktan calisirken imza kavrami yok -> True. Derlenmis halde dosyanin kendi
    imzasi dogrulanir; blok yoksa ya da bozuksa **Pro kapanir, program calisir**.

    **Yalniz KESIN karar onbellege girer** (gecerli ya da bozuk); sonuc surec
    omrunde degisemez, cunku calisan exe'nin bellege yuklenmis goruntusu
    degistirilemez. Onbellek olmadan `kullanilabilir()` her arayuz turunda
    cagrildigi icin 15 MB'lik exe saniyede iki kez okunup Ed25519 ile
    dogrulaniyordu (29 Eylul 2026'da kurulu surumde olculdu).

    **"Dosya okunamadi" onbellege GIRMEZ** (`durum()` orada `None` doner): bu
    cogu zaman gecici bir durumdur -- antivirus taze exe'yi ilk saniyelerde
    paylasimsiz acar, ag surucusu bir an duser. Kalici sayilsaydi bir anlik
    okuma hatasi parasini odemis kullanicinin Pro'sunu oturum boyunca kapatirdi
    ve tek izi bir satir gunluk olurdu. Karar verilemeyen surede False donuyoruz
    (temkinli taraf) ama `BUTUNLUK_YENIDEN_DENEME_SN`de bir yeniden deniyoruz,
    yani durum duzelince Pro kendiliginden geri geliyor.
    """
    global _butunluk_onbellek, _butunluk_son_deneme
    if _butunluk_onbellek is not None:
        return _butunluk_onbellek
    import time

    simdi = time.monotonic()
    if _butunluk_son_deneme and simdi - _butunluk_son_deneme < BUTUNLUK_YENIDEN_DENEME_SN:
        return False
    _butunluk_son_deneme = simdi
    sonuc = butunluk.durum()
    if sonuc is None:
        return False
    _butunluk_onbellek = sonuc
    return sonuc


#: Makine kimligi okunamadi uyarisi verildi mi (surec basina bir kez).
_makine_uyarisi_verildi: bool = False


def butunluk_onbellegini_isit() -> bool:
    """Butunluk sonucunu ISCIDE hesaplat: arayuz thread'i beklemesin.

    Acilista `tazele()` -> `kullanilabilir()` zincirinde ilk soran, 16 MB'lik
    exe'nin okunmasini + SHA-256 + Ed25519'u odiyor (~85 ms). Bu fonksiyon o
    ilk soran olmayi ustleniyor; arayuz sordugunda onbellek dolu.
    """
    return _butunluk_tamam()


def _makine_ozeti() -> str:
    """MachineGuid'den makine ozeti. Okunamazsa bos string (istemci bunu bekliyor)."""
    try:
        import winreg

        anahtar = winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE,
            r"SOFTWARE\Microsoft\Cryptography",
            0,
            winreg.KEY_READ | winreg.KEY_WOW64_64KEY,
        )
        try:
            guid, _ = winreg.QueryValueEx(anahtar, "MachineGuid")
        finally:
            winreg.CloseKey(anahtar)
        return lisans.makine_ozeti(guid)
    except OSError as e:
        # Makine kimligi okunamazsa etkinlestirme yapilamaz; ucretsiz surum etkilenmez.
        # Uyari surec basina BIR KEZ: kayit defteri ilkesiyle kilitli bir makinede
        # her cagri bir satir yaziyordu. Gunluk 1 MB x 3 ile donuyor, yani destegin
        # ihtiyac duydugu butun taniyi birkac saatte siliyordu.
        global _makine_uyarisi_verildi
        if not _makine_uyarisi_verildi:
            _makine_uyarisi_verildi = True
            gunluk.g().warning("makine kimligi okunamadi kod=%s",
                               getattr(e, "winerror", "?"))
        return ""


def _lisans_dosyasi() -> lisans.LisansDosyasi:
    """Lisans dosyasini oku. Yoksa ya da bozuksa bos dosya -- program asla durmaz."""
    try:
        with open(yollar.LISANS_DOSYASI, encoding="utf-8") as d:
            return lisans.LisansDosyasi.coz(d.read())
    except FileNotFoundError:
        return lisans.LisansDosyasi()
    except OSError as e:
        gunluk.g().warning("lisans dosyasi okunamadi kod=%s", getattr(e, "errno", "?"))
        return lisans.LisansDosyasi()


#: Lisans sonucu onbellegi ve hesaplandigi an (monotonic).
_lisans_onbellek: lisans.Sonuc | None = None
_lisans_onbellek_zaman: float = 0.0
#: Onbellek bu surede bir kendiliginden tazelenir. Belge suresi dolunca ya da
#: koltuk uzaktan birakilinca arayuz bir dakika icinde dogruyu gosterir.
LISANS_TAZELEME_SN = 60.0


def lisans_onbellegini_bosalt() -> None:
    """Lisans durumu DEGISTIGINDE cagrilir: etkinlestirme, birakma, dosya yazimi.

    Onbellek tek basina sessizce eskiyebilseydi kullanici anahtarini girer ve
    "Pro acilmadi" gorurdu -- [M] "ucretsiz surum kilitlenmez"in tersi kadar kotu
    bir izlenim. Bu yuzden gecersizlestirme **acikca** yapiliyor ve testle kilitli.
    """
    global _lisans_onbellek, _lisans_onbellek_zaman
    _lisans_onbellek = None
    _lisans_onbellek_zaman = 0.0


def lisans_sonucu(taze: bool = False) -> lisans.Sonuc:
    """Ortak istemcinin hesapladigi ham sonuc (durum, yenileme, bitis, koltuk).

    **Onbellekli.** Eski docstring "saniyede bir cagrilmaz, arayuz yalniz durum
    degisiminde sorar" diyordu; OLCULDU ve yanlisti: `kullanilabilir()` her arayuz
    turunda cagriliyor, yani **saniyede 2 kez** tam hesap yapiliyordu. Her hesap
    kayit defterini aciyor, `lisans.json`'u okuyor ve lisansli kullanicida iki
    Ed25519 dogrulamasi kosuyor (bu makinede 5,0 ms/dogrulama) -- arayuz
    thread'inde saniyede ~20 ms. Sonuc saniyede degismiyor; girdileri degisince
    degisiyor.

    Ayni yanlis inanc (bu fonksiyon sik cagrilmaz) 29 Eylul'deki butunluk
    hatasinin da koku oldu: pahali bir girdi eklemek bedava sanilmisti.

    `taze=True` onbellegi atlar. Hicbir kosulda istisna sizdirmaz.
    """
    global _lisans_onbellek, _lisans_onbellek_zaman
    import time

    simdi = time.monotonic()
    if (not taze and _lisans_onbellek is not None
            and simdi - _lisans_onbellek_zaman < LISANS_TAZELEME_SN):
        return _lisans_onbellek
    _lisans_onbellek = _lisans_sonucunu_hesapla()
    _lisans_onbellek_zaman = simdi
    return _lisans_onbellek


def _lisans_sonucunu_hesapla() -> lisans.Sonuc:
    import time

    return lisans.durum_hesapla(
        _lisans_dosyasi(),
        _makine_ozeti(),
        int(time.time()),
        lisans.Anahtarlar(urun=urun_ayari.URUN, etkinlestirme=urun_ayari.ETKINLESTIRME),
        _derlenmis_sayilsin(),
        _butunluk_tamam(),
    )


def lisans_kaydet(dosya: lisans.LisansDosyasi) -> bool:
    """Lisans dosyasini atomik yazar. Yazamazsa program DURMAZ, False doner.

    `son_zaman` burada saklanir: ortak istemci saati geri almanin belgeyi
    uzatmamasi icin gordugu en buyuk saati bu dosyada tutuyor.

    Lisans durumunun degistigi TEK yol bu fonksiyon (etkinlestirme ve birakma da
    buradan geciyor), o yuzden onbellek burada bosaltiliyor -- cagiranlarin
    hatirlamasi gerekmiyor.
    """
    try:
        yollar.veri_dizinini_hazirla()
        gecici = yollar.LISANS_DOSYASI + ".tmp"
        with open(gecici, "w", encoding="utf-8") as d:
            d.write(dosya.metin())
            yollar.diske_yaz(d)
        os.replace(gecici, yollar.LISANS_DOSYASI)
        lisans_onbellegini_bosalt()
        return True
    except OSError as e:
        gunluk.g().warning("lisans dosyasi yazilamadi kod=%s", getattr(e, "errno", "?"))
        return False


def belge_verilis_zamani(belge: str) -> int:
    """Belgenin `v` alani: sunucunun imzaladigi verilis zamani. Yoksa 0.

    Cozumlemeyi ORTAK istemci yapiyor (`lisans.belge_coz` imzayi dogruluyor);
    urun kendi ayristirmasini yazmiyor. Basarili etkinlestirme/yenilemede
    `son_zaman` bu degere YAZILIR (etkinlestirme-protokolu.md [M]) -- deger
    asagi da inebilir, cunku saati bir kez ileri kacan kullanicinin kalici
    kilitlenmesini onleyen sey tam olarak budur.
    """
    if not belge:
        return 0
    try:
        bilgi = lisans.belge_coz(belge, urun_ayari.ETKINLESTIRME)
    except Exception:  # noqa: BLE001 -- bozuk belge Pro'yu kapatir, program calisir
        return 0
    return int(bilgi.get("v", 0)) if bilgi else 0


def lisans_dosyasi() -> lisans.LisansDosyasi:
    """Diskteki lisans dosyasi (lisans sayfasi anahtari okumak icin sorar)."""
    return _lisans_dosyasi()


def makine_ozeti() -> str:
    """Etkinlestirme cagrisinin ihtiyac duydugu makine ozeti."""
    return _makine_ozeti()


def lisans_durumu() -> lisans.Durum:
    """Ham lisans durumu (arayuzun dogru etiketi secebilmesi icin).

    `pro_mu()` yalniz "acik mi" diye sorar; arayuz bazen NEDEN acik oldugunu da
    bilmek zorunda -- ornegin kaynaktan calisirken durum GELISTIRICI'dir ve duz
    "Pro" yazmak yaniltici olur.
    """
    return lisans_sonucu().durum


def pro_mu() -> bool:
    """Pro acik mi. Karar yalniz burada verilir.

    Acik kaynak (MIT) surumde tum calisan ozellikler lisans anahtari
    olmadan ucretsiz ve aciktir.
    """
    return True


def kullanilabilir(kod: str) -> bool:
    """Bu ozellik su an kullanilabilir mi.

    Ucretsiz ozellik icin lisansa BAKILMAZ ([M] ucretsiz surum kilitlenmez).
    Bilinmeyen kod cagiran tarafin hatasidir; sessizce True donmek yanlis ozellik
    acmak demek olurdu, o yuzden istisna firlatilir.
    """
    ozellik = _KOD_HARITASI.get(kod)
    if ozellik is None:
        raise KeyError(f"tanimsiz ozellik kodu: {kod}")
    if not ozellik.pro:
        return True
    return ozellik.yazildi and pro_mu()


def calisan_pro_ozellikleri() -> tuple[Ozellik, ...]:
    """Yukselt penceresinin ve site metninin kullanabilecegi TEK liste.

    Yalniz kodda gercekten calisan Pro ozellikleri ([M]: "kodda calismayan ozellik
    Pro diye satilmaz ve siteye yazilmaz").

    Adi bilerek "satilabilir" DEGIL: bu liste "ne calisiyor" sorusunu cevaplar.
    "Bugun satabilir miyiz" ayri bir soru ve baska seylere bagli (acik anahtarlar,
    site, odeme). Ikisini ayni ada baglamak testte de kafa karistirmisti.
    """
    return tuple(o for o in OZELLIKLER if o.pro and o.yazildi)
