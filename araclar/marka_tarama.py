"""Marka on taramasi: cakisma arar, KARAR VERMEZ.

Standart (gelkansoft.com/proje-baslama-talimatlari.md:118-121) ad secilmeden
once TURKPATENT + EUIPO + USPTO (sinif 9) + Microsoft Store + web aramasi
istiyor; sonuc **ve tarih** `proje.md`ye yazilacak. Uyum maddesi U-LIS-12 [M].

NE YAPAR / NE YAPMAZ
--------------------
YAPAR : anahtarsiz sorgulanabilen kaynaklari tarar (Microsoft Store, alan adi
        tescili, paket/kod sicilleri), elle aranacaklar icin hazir baglanti ve
        varyant listesi uretir, sonucu `tasks/marka-taramasi.md`ye yazar.
YAPMAZ: resmi marka sicillerini sorgulamaz ve "marka uygun" demez. Benzerlik ve
        sinif degerlendirmesi hukuki bir yargidir; bu arac yalnizca ON ELEMEdir.

NEDEN RESMI SICILLER OTOMATIK DEGIL (olculdu, 1 Ekim 2026)
    WIPO Global Brand Database : CAPTCHA (api.branddb.wipo.int/captcha)
    EUIPO acik veri            : HTTP 403
    api.uspto.gov              : HTTP 403 (anahtar ister; ucretsiz ama kayit gerekir)
    TURKPATENT                 : belgelenmis API yok, duz web formu

KULLANIM
    python araclar/marka_tarama.py                # tarar ve rapor yazar
    python araclar/marka_tarama.py --cevrimdisi   # ag istegi yapmaz
    python araclar/marka_tarama.py --ad Baskaad   # baska bir aday adi tarar

CIKIS KODU
    0  `proje.md`deki "Marka kontrolu durumu" DOLDURULMUS (tarihli, "yapilmadi"
       demiyor) -- yani resmi sicil kontrolu bir insan tarafindan yapilmis.
    1  doldurulmamis. Tarama basarili olsa bile 1 doner: cakisma bulunmamasi
       marka kontrolunun yapildigi anlamina GELMEZ.
"""
import argparse
import datetime
import json
import os
import pathlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

KOK = pathlib.Path(__file__).resolve().parent.parent
RAPOR = KOK / "tasks" / "marka-taramasi.md"
PROJE = KOK / "proje.md"


def rapor_yolu(ad: str, urun_adi: str) -> pathlib.Path:
    """Urunun kendi adi icin `marka-taramasi.md`, baska aday icin ayri dosya.

    Standart cakisma ihtimalinde **yedek ad** hazir tutulmasini istiyor
    (proje-baslama-talimatlari.md:119-120), yani baska adlar da taranacak.
    Hepsi ayni dosyaya yazilsaydi urunun raporu ezilirdi -- nitekim ilk surumde
    `--ad NetLimiter` denemesi tam bunu yapti (1 Ekim 2026).
    """
    if ad.strip().lower() == urun_adi.strip().lower():
        return RAPOR
    temiz = re.sub(r"[^a-z0-9]+", "-", ad.strip().lower()).strip("-") or "aday"
    return KOK / "tasks" / f"marka-taramasi-{temiz}.md"

#: Kendini tanitan istemci kimligi. Urun istemcisiyle ayni gerekce
#: (interlimiter/lisans_istemcisi/etkinlestirme.py): urllib varsayilani bot
#: kurallarina takiliyor ve kimlik vermek nezaket kurali.
KIMLIK = "Gelkansoft-marka-tarama/1 (+https://gelkansoft.com)"
ZAMAN_ASIMI = 20

#: `proje.md`de aranan baslik ve "henuz yapilmadi" isaretleri.
DURUM_BASLIGI = "Marka kontrolü durumu"
YAPILMADI_ISARETLERI = ("yapılmadı", "yapilmadi", "eksik", "bekleyen karar", "bekliyor")

#: Standardin ACIKCA istedigi, ama otomatik sorgulanamayan kaynaklar.
#: (url, aciklama) -- adresler 1 Ekim 2026'da canli dogrulandi.
ELLE_KAYNAKLAR = (
    ("TÜRKPATENT — marka araştırma", "https://www.turkpatent.gov.tr/arastirma-yap",
     "Formda 'Marka Araştırma', 'içeren' seçeneğiyle her varyantı ayrı aratın."),
    ("EUIPO — eSearch", "https://euipo.europa.eu/eSearch/",
     "Basic search; AB genelinde tescilli ve başvurulmuş markalar."),
    ("USPTO — Trademark Search (sınıf 9)", "https://tmsearch.uspto.gov/",
     "Standart sınıf 9'u istiyor; yazılım için sınıf 42 de pratikte bakılıyor."),
    ("Web araması", "https://duckduckgo.com/?q=%22interlimiter%22",
     "Tırnak içinde birebir arama; ilk 3 sayfa yeter."),
)


# --------------------------------------------------------------------- varyant

def varyantlar(ad: str) -> list:
    """Aranacak yazim varyantlari. Deterministik: ayni ad hep ayni listeyi verir.

    Standart varyant listesi tanimlamiyor; burada uretiliyor. Amac marka
    hukukundaki "karistirilma ihtimali"ni tam karsilamak degil (o bir yargi),
    aramayi SISTEMLI yapmak: elle ararken insan birini atlar.
    """
    t = ad.strip()
    k = t.lower()
    bulunan = [t, k, t.upper()]

    # Bilesik adi ayirma: "interlimiter" -> "inter limiter" / "inter-limiter"
    for ek in ("limiter", "limit"):
        if k.endswith(ek) and len(k) > len(ek):
            bas = k[: -len(ek)]
            bulunan += [f"{bas} {ek}", f"{bas}-{ek}", f"{bas.capitalize()}{ek.capitalize()}"]
            break

    # Yaygin yazim hatalari: cift harf ve sesli degisimi.
    # "-er" ile biten adda sondan ucuncu sessizi ciftlemek en sik hata:
    # interlimiter -> interlimitter. Bastaki harfi ciftlemek (intterlimiter)
    # daha nadir ama ucuz, o da ekleniyor.
    if k.endswith("er") and len(k) > 3 and k[-3] not in "aeiouöü":
        bulunan.append(k[:-2] + k[-3] + "er")
    bulunan += [k.replace("tt", "t"), k.replace("t", "tt", 1)]
    for a, b in (("i", "e"), ("e", "i"), ("er", "or")):
        if a in k:
            bulunan.append(k.replace(a, b, 1))

    # Turkce nokta li I: kullanici arama kutusuna boyle yazabiliyor
    if k.startswith("i"):
        bulunan.append("İ" + t[1:])

    gorulen, sonuc = set(), []
    for v in bulunan:
        v = v.strip()
        if v and v.lower() not in gorulen:
            gorulen.add(v.lower())
            sonuc.append(v)
    return sonuc


# ------------------------------------------------------------------------- ag

def _istek(url: str, kabul: str = "application/json") -> tuple:
    """(HTTP kodu, govde). Kod 0 = baglanti kurulamadi. ISTISNA YUTULMAZ:
    hata sessizce 'cakisma yok'a donusmez, cagiran 'sorgulanamadi' yazar."""
    istek = urllib.request.Request(url, headers={"User-Agent": KIMLIK, "Accept": kabul})
    try:
        with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI) as yanit:
            return yanit.status, yanit.read(300_000)
    except urllib.error.HTTPError as e:
        return e.code, b""
    except Exception:
        return 0, b""


class Sonuc:
    """Tek kaynagin sonucu. `cakisma` None ise SORGULANAMADI (bilinmiyor)."""

    def __init__(self, kaynak: str, cakisma, ayrinti: str, adres: str = ""):
        self.kaynak = kaynak
        self.cakisma = cakisma          # True / False / None
        self.ayrinti = ayrinti
        self.adres = adres

    @property
    def simge(self) -> str:
        return {True: "ÇAKIŞMA", False: "bulunamadı", None: "SORGULANAMADI"}[self.cakisma]


def _sayili_arama(kaynak, url, alan, ad) -> Sonuc:
    kod, govde = _istek(url)
    if kod != 200 or not govde:
        return Sonuc(kaynak, None, f"HTTP {kod}", url)
    try:
        veri = json.loads(govde)
    except ValueError:
        return Sonuc(kaynak, None, "yanıt JSON değil", url)
    sayi = veri
    for parca in alan:
        sayi = sayi.get(parca, {}) if isinstance(sayi, dict) else {}
    if not isinstance(sayi, int):
        return Sonuc(kaynak, None, "sayı alanı okunamadı", url)
    return Sonuc(kaynak, sayi > 0, f"{sayi} sonuç", url)


def _paket_var_mi(kaynak, url, ad) -> Sonuc:
    kod, _ = _istek(url)
    if kod == 404:
        return Sonuc(kaynak, False, "paket adı boş", url)
    if kod == 200:
        return Sonuc(kaynak, True, "paket VAR", url)
    return Sonuc(kaynak, None, f"HTTP {kod}", url)


def ms_store(ad: str) -> Sonuc:
    """Microsoft Store — standardin ACIKCA istedigi kaynaklardan.

    Uc belgelenmemis (Store uygulamasinin kullandigi uc); kirilabilir. Bu yuzden
    hata olumcul degil: `None` doner ve rapor elle bakilmasini soyler.
    """
    url = ("https://storeedgefd.dsx.mp.microsoft.com/v9.0/search"
           f"?query={urllib.parse.quote(ad)}&market=TR&locale=tr-tr"
           "&deviceFamily=Windows.Desktop")
    kod, govde = _istek(url)
    if kod != 200 or not govde:
        return Sonuc("Microsoft Store", None, f"HTTP {kod}", url)
    metin = govde.decode("utf-8", "replace")
    try:
        json.loads(metin)
    except ValueError:
        return Sonuc("Microsoft Store", None, "yanıt JSON değil", url)
    eslesen = store_eslesen_basliklar(metin, ad)
    return Sonuc("Microsoft Store", bool(eslesen),
                 f"eşleşen uygulama: {', '.join(eslesen[:3])}" if eslesen
                 else "adı taşıyan uygulama yok", url)


def store_eslesen_basliklar(metin: str, ad: str) -> list:
    """Yanittaki UYGULAMA BASLIKLARINDAN adi iceren olanlar.

    DIKKAT -- olculmus tuzak (1 Ekim 2026): "ad yanitin icinde geciyor mu" diye
    bakmak YAPISAL YANLIS POZITIF uretiyor. Store ucu sorgu metnini yanitin
    icinde geri yansitiyor ve her sorguya alakasiz sonuclar donduruyor; uydurma
    `zzqwxyjunkname123` sorgusu da "cakisma" veriyordu. Bu yuzden yalnizca
    `Title` alanlarina bakiliyor.
    """
    basliklar = re.findall(r'"Title"\s*:\s*"([^"]{0,120})"', metin)
    k = ad.lower()
    return [b for b in basliklar if k in b.lower()]


def alan_adi(ad: str, uzantilar=("com", "net", "org", "io", "com.tr")) -> list:
    """RDAP ile TESCIL durumu. DNS'e bakmiyoruz: kayitli ama A kaydi olmayan
    alan adi DNS'te cozulmez ve 'bos' sanilir."""
    sonuclar = []
    for uzanti in uzantilar:
        tam = f"{ad.lower()}.{uzanti}"
        url = f"https://rdap.org/domain/{tam}"
        kod, _ = _istek(url)
        if kod == 404:
            sonuclar.append(Sonuc(f"Alan adı {tam}", False, "tescilli değil", url))
        elif kod == 200:
            sonuclar.append(Sonuc(f"Alan adı {tam}", True, "TESCİLLİ", url))
        else:
            sonuclar.append(Sonuc(f"Alan adı {tam}", None, f"HTTP {kod}", url))
    return sonuclar


def paket_sicilleri(ad: str) -> list:
    k = urllib.parse.quote(ad.lower())
    return [
        _paket_var_mi("PyPI", f"https://pypi.org/pypi/{k}/json", ad),
        _paket_var_mi("npm", f"https://registry.npmjs.org/{k}", ad),
        _sayili_arama("GitHub deposu",
                      f"https://api.github.com/search/repositories?q={k}&per_page=1",
                      ("total_count",), ad),
        _sayili_arama("crates.io",
                      f"https://crates.io/api/v1/crates?q={k}&per_page=1",
                      ("meta", "total"), ad),
        _sayili_arama("NuGet",
                      f"https://azuresearch-usnc.nuget.org/query?q={k}&take=1",
                      ("totalHits",), ad),
    ]


def tara(ad: str) -> list:
    """Butun otomatik kaynaklar, SIRAYLA (rate-limit yememek icin)."""
    return [ms_store(ad)] + alan_adi(ad) + paket_sicilleri(ad)


# ----------------------------------------------------------------------- kapi

def durum_paragrafi(metin: str) -> str:
    """`proje.md`deki "Marka kontrolu durumu" paragrafi (yoksa bos string)."""
    for parca in metin.split("\n\n"):
        if DURUM_BASLIGI in parca:
            return parca
    return ""


def resmi_kontrol_yapilmis_mi(metin: str) -> bool:
    """Standart "sonuc VE tarih" istiyor: paragrafta ISO tarih olacak ve
    "yapilmadi/eksik/bekliyor" gibi bir isaret OLMAYACAK."""
    paragraf = durum_paragrafi(metin)
    if not paragraf:
        return False
    kucuk = paragraf.lower()
    if any(isaret in kucuk for isaret in YAPILMADI_ISARETLERI):
        return False
    return bool(re.search(r"\d{4}-\d{2}-\d{2}", paragraf))


# ---------------------------------------------------------------------- rapor

def rapor_metni(ad: str, varyant_listesi: list, sonuclar: list, yapilmis: bool,
                tarih: str) -> str:
    satirlar = [
        f"# Marka ön taraması — {ad}",
        "",
        f"**Üretildi:** {tarih} · `python araclar/marka_tarama.py`",
        "",
        "> **Bu bir marka kontrolü DEĞİL, ön elemedir.** Aşağıdaki otomatik",
        "> kaynaklarda çakışma bulunmaması, adın marka olarak kullanılabileceği",
        "> anlamına gelmez. Karıştırılma ihtimali ve sınıf değerlendirmesi hukuki",
        "> bir yargıdır; resmî sicil araması aşağıda **elle** yapılacaklar",
        "> bölümünde ve sonucu `proje.md` → \"" + DURUM_BASLIGI + "\" bölümüne yazılır.",
        "",
        "## Aranan yazım varyantları",
        "",
    ]
    satirlar += [f"- `{v}`" for v in varyant_listesi]
    satirlar += [
        "",
        "## Bilinen çakışma (bağlam)",
        "",
        "**NetLimiter**, Locktime Software'in tescilli markası. İlk ad",
        "`PyNetLimiter` onu içerdiği için değiştirildi (`proje.md` → \"Ad\").",
        "\"Inter\" ile \"Net\" arasındaki kavramsal yakınlık, benzerlik",
        "değerlendirmesinde **ayrıca** sorulması gereken bir risk — bu aracın",
        "cevaplayabileceği bir soru değil.",
        "",
        "## Otomatik taranan kaynaklar",
        "",
    ]
    if not sonuclar:
        satirlar += [
            "**ÇEVRİMDIŞI koşuldu: hiçbir kaynak sorgulanmadı.** Aşağıdaki boş",
            "sonuç \"çakışma yok\" demek DEĞİLDİR. Ağ erişimiyle yeniden koşun:",
            "`python araclar/marka_tarama.py`",
        ]
    else:
        satirlar += ["| Kaynak | Sonuç | Ayrıntı |", "|---|---|---|"]
        for s in sonuclar:
            satirlar.append(f"| {s.kaynak} | **{s.simge}** | {s.ayrinti} |")

    sorgulanamayan = [s for s in sonuclar if s.cakisma is None]
    cakisanlar = [s for s in sonuclar if s.cakisma is True]
    if sonuclar:
        satirlar += [
            "",
            f"Çakışma bulunan: **{len(cakisanlar)}** · sorgulanamayan: "
            f"**{len(sorgulanamayan)}** · toplam kaynak: {len(sonuclar)}",
        ]
    if sorgulanamayan:
        satirlar += ["", "Sorgulanamayan kaynaklara **elle** bakılmalı:", ""]
        satirlar += [f"- {s.kaynak} — {s.ayrinti} — {s.adres}" for s in sorgulanamayan]

    satirlar += [
        "",
        "## Elle yapılacaklar (otomatikleştirilemiyor)",
        "",
        "Ölçüldü (1 Ekim 2026): WIPO CAPTCHA istiyor, EUIPO açık veri ve",
        "`api.uspto.gov` HTTP 403 dönüyor, TÜRKPATENT'in belgelenmiş API'si yok.",
        "Aşağıdaki adresler tarayıcıda açılıp **her varyant ayrı ayrı** aranmalı.",
        "",
    ]
    for baslik, url, not_ in ELLE_KAYNAKLAR:
        satirlar += [f"- **{baslik}** — {url}", f"  {not_}"]

    satirlar += [
        "",
        "## Sonuç nereye yazılır",
        "",
        f"`proje.md` → **{DURUM_BASLIGI}** bölümüne, **tarihiyle birlikte**",
        "(standart: *\"Sonuç ve tarih `proje.md`'ye\"*). Çakışma ihtimali varsa",
        "**yedek ad** hazırda tutulur.",
        "",
        f"Şu anki durum: **{'DOLDURULMUŞ' if yapilmis else 'DOLDURULMAMIŞ'}**",
    ]
    if not yapilmis:
        satirlar += [
            "",
            "Bu bölüm bir ISO tarih (`YYYY-AA-GG`) içermediği ya da hâlâ",
            "\"yapılmadı/eksik/bekliyor\" dediği için kontrol **tamamlanmamış**",
            "sayılıyor (uyum maddesi **U-LIS-12 [M]**).",
        ]
    return "\n".join(satirlar) + "\n"


# ----------------------------------------------------------------------- main

def main(argv=None) -> int:
    ayristirici = argparse.ArgumentParser(
        description="Marka on taramasi (karar vermez, cakisma arar)")
    ayristirici.add_argument("--ad", default=None,
                             help="taranacak aday ad (varsayilan: urunun adi)")
    ayristirici.add_argument("--cevrimdisi", action="store_true",
                             help="ag istegi yapma, yalniz varyant ve elle liste uret")
    secenekler = ayristirici.parse_args(argv)

    sys.path.insert(0, str(KOK))
    from interlimiter import UYGULAMA_ADI
    ad = secenekler.ad or UYGULAMA_ADI
    rapor = rapor_yolu(ad, UYGULAMA_ADI)

    varyant_listesi = varyantlar(ad)
    print(f"=== Marka on taramasi: {ad} ===")
    print(f"  varyant: {len(varyant_listesi)} ({', '.join(varyant_listesi[:5])}...)")

    if secenekler.cevrimdisi:
        sonuclar = []
        print("  CEVRIMDISI: ag kaynaklari sorgulanmadi")
    else:
        sonuclar = tara(ad)
        for s in sonuclar:
            print(f"  {s.kaynak:28} {s.simge:14} {s.ayrinti}")

    try:
        proje_metni = PROJE.read_text(encoding="utf-8")
    except OSError:
        proje_metni = ""
    yapilmis = resmi_kontrol_yapilmis_mi(proje_metni)

    tarih = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    rapor.parent.mkdir(parents=True, exist_ok=True)
    rapor.write_text(rapor_metni(ad, varyant_listesi, sonuclar, yapilmis, tarih),
                     encoding="utf-8")
    print(f"\n  rapor: {rapor.relative_to(KOK).as_posix()}")

    cakisanlar = [s for s in sonuclar if s.cakisma is True]
    if cakisanlar:
        print(f"  DIKKAT: {len(cakisanlar)} kaynakta cakisma var "
              f"({', '.join(s.kaynak for s in cakisanlar)})")

    if yapilmis:
        print("  proje.md: resmi sicil kontrolu DOLDURULMUS")
        return 0
    print()
    print("  proje.md'deki \"" + DURUM_BASLIGI + "\" DOLDURULMAMIS.")
    print("  Otomatik kaynaklarda cakisma bulunmamasi marka kontrolu yerine GECMEZ:")
    print("  resmi siciller elle aranip sonuc TARIHIYLE proje.md'ye yazilmali (U-LIS-12 [M]).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
