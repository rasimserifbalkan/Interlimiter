"""Atomik yazim GERCEKTEN dayanikli mi: `os.replace` yetmiyor, `fsync` sart.

Olculmus belirti (29 Eylul 2026): gunlukte tekrar tekrar
"profil dosyasi okunamadi istisna=JSONDecodeError" gorundu, ama diskte bozuk
dosya yoktu. Yazicilarin hepsi `.tmp` + `os.replace` kullaniyordu ve bu
"yarim dosya kalmaz" diye belgelenmisti.

Eksik olan: `os.replace` yalnizca YENIDEN ADLANDIRMAYI atomik yapar. Yeni
dosyanin icerigi hala isletim sistemi onbelleginde olabilir; temiz olmayan bir
kapanista dizin girdisi yeni dosyayi gosterirken icerik BOS kalabiliyor.
Sonuc sifir baytlik dosya -> JSONDecodeError -> veri gitti.

`kurallar.json` icin bu, kullanicinin BUTUN kurallarini kaybetmesi demek.
"""
import pathlib
import re

KOK = pathlib.Path(__file__).resolve().parent.parent
PAKET = KOK / "interlimiter"

#: (dosya, yazan fonksiyon icindeki aranacak cagri) -- hepsi kalici kullanici verisi
YAZICILAR = (
    ("kurallar.py", "kullanicinin kurallari"),
    ("profiller.py", "kayitli profiller"),
    ("kullanim_deposu.py", "kota sayaclari"),
    ("ozellikler.py", "lisans dosyasi"),
)


def test_os_replace_kullanan_her_yazici_fsync_yapiyor():
    eksik = []
    for ad, ne in YAZICILAR:
        kaynak = (PAKET / ad).read_text(encoding="utf-8")
        for eslesme in re.finditer(r"os\.replace\(", kaynak):
            # Yalnizca gecici dosyadan asil dosyaya tasima ilgilendiriyor;
            # kurallar.py'deki ".bozuk" yedegi veri yazmiyor, tasiyor.
            satir_basi = kaynak.rfind("\n", 0, eslesme.start())
            satir = kaynak[satir_basi + 1:kaynak.find("\n", eslesme.start())]
            if ".bozuk" in satir:
                continue
            onceki = kaynak[max(0, eslesme.start() - 400):eslesme.start()]
            if "diske_yaz" not in onceki:
                eksik.append(f"{ad} ({ne})")
    assert not eksik, (
        "os.replace oncesi fsync yok -- temiz olmayan kapanista sifir baytlik "
        "dosya kalabilir: " + ", ".join(eksik))


def test_diske_yaz_gercekten_fsync_cagiriyor(tmp_path):
    from interlimiter import yollar

    cagrilar = []
    yol = tmp_path / "x.json"
    with open(yol, "w", encoding="utf-8") as d:
        d.write("{}")
        asil_fsync = __import__("os").fsync

        def sahte(fd):
            cagrilar.append(fd)
            return asil_fsync(fd)

        import os as os_modulu
        os_modulu.fsync = sahte
        try:
            yollar.diske_yaz(d)
        finally:
            os_modulu.fsync = asil_fsync
    assert cagrilar, "diske_yaz() fsync cagirmiyor"


def test_profil_tanisi_icerik_yazmiyor():
    """[M]: gunluge kullanici icerigi yazilmaz -- profil adlari da icerik.

    Tani icin boyut ve sinif yeter; dosyanin ilk baytlarini yazmak profil
    adlarini gunluge dokmek olurdu.
    """
    kaynak = (PAKET / "profiller.py").read_text(encoding="utf-8")
    govde = kaynak.split("def yukle")[1].split("\n    def ")[0]
    assert "bayt=%d" in govde, "tani icin boyut yazilmali"
    for yasak in ("read(200", "ham[:", "veri[:", "d.read()"):
        assert yasak not in govde.replace("json.load(d)", ""), (
            f"profil dosyasinin icerigi gunluge sizabilir: {yasak}")
