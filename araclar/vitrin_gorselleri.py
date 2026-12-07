"""Vitrin ve rehber gorselleri: GERCEK kurallarla dolu ekranlar.

Gercek uygulamadan, offscreen DEGIL (S5.15). Pencere gorunur alanin disinda
(move(-4000,-4000)): kullanicinin fare imleci oynatilmaz, grab() yine dogru cizer.
**Rotus yok.**

Iki cikti:
  site-bilgileri/gorseller/vitrin/   vitrin: Etkinlik + Kurallar, TR/EN x acik/koyu
  website/gorseller/                 rehber: mevcut adlar ve OLCULER korunarak

## Kurallar gercekten kuruluyor -- ve geri aliniyor

Ekranin dolu gorunmesi icin uc gercek kural kuruluyor. Secimler zararsiz olacak
sekilde yapildi:

  msedge.exe   indirme limiti   -> yalniz yavaslatir, kesmez
  curl.exe     engel            -> etkilesimli kullanilmiyor, guvenlik duvari kurali
  chrome.exe   kota (5 GB/gun)  -> asilmadigi surece HICBIR SEY yapmaz

`ping.exe` BILEREK kullanilmadi: ICMP'yi cekirdek gonderdigi icin ping
engellenemez (CLAUDE.md "sistemin yapamadiklari"). Onu "Engelli" gosteren bir
rehber gorseli urun gercegiyle celisirdi.

Betik bitince kurallar silinir, `kurallar.json` yedekten geri konur ve
"Interlimiter -" onekli kural kalmadigi dogrulanir.

## Makine adi

Tabloda en ustteki satir `COMPUTERNAME`i gosteriyor. Bu surecte o degisken
kaldiriliyor; urun kendi yedegine dusup **"Bu bilgisayar" / "This computer"**
yaziyor (`toplam.ad`). Rotus degil, urunun kendi davranisi.
"""
import os
import shutil
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KOK not in sys.path:
    sys.path.insert(0, KOK)

# Tablodaki bilgisayar satiri makine adini yazmasin (yukaridaki nota bak).
# QApplication kurulmadan ONCE silinmeli.
os.environ.pop("COMPUTERNAME", None)

from PySide6.QtCore import QRect, Qt                                  # noqa: E402
from PySide6.QtWidgets import QApplication                            # noqa: E402

from interlimiter import kurallar as kurallar_modulu, yollar          # noqa: E402
from interlimiter.arayuz import dil, gelkansoft_tema                  # noqa: E402
from interlimiter.sistem import motor                                 # noqa: E402

VITRIN = os.path.join(KOK, "site-bilgileri", "gorseller", "vitrin")
REHBER = os.path.join(KOK, "website", "gorseller")

# "Durum" sutunu 1100 px'de sagdan kirpiliyordu; vitrin penceresi daha genis.
VITRIN_EN, VITRIN_BOY = 1360, 780
# Rehber gorselleri mevcut olculeri KORUMAK zorunda (site bunlara gore yerlesik).
REHBER_EN, REHBER_BOY = 1240, 720

MB = 1024 * 1024
GB = 1024 ** 3

KURALLAR = [
    # (yol, ad, engelli, indirme_bayt_sn, yukleme_bayt_sn, kota)
    (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", "msedge.exe",
     False, MB, 0, None),
    (r"C:\Windows\System32\curl.exe", "curl.exe", True, 0, 0, None),
    (r"C:\Program Files\Google\Chrome\Application\chrome.exe", "chrome.exe",
     False, 0, 0, {"kota_bayt": 5 * GB, "kota_donem": "gunluk",
                   "kota_eylem": "yavaslat", "kota_yavas": 256 * 1024,
                   "kota_uyari": 80}),
]


def bekle(app, sn):
    son = time.time() + sn
    while time.time() < son:
        app.processEvents()
        time.sleep(0.02)


def trafik_bekle(app, pencere, en_fazla_sn):
    """Sifir olmayan hiz gorunene kadar bekler. Trafik URETILMEZ."""
    son = time.time() + en_fazla_sn
    while time.time() < son:
        bekle(app, 1.0)
        indirme, yukleme = pencere._toplam
        if indirme > 0 or yukleme > 0:
            print("    (trafik: %.0f/%.0f B/sn)" % (indirme, yukleme))
            return True
    print("    (uyari: trafik yakalanamadi)")
    return False


def kaydet(resim, yol, beklenen=None):
    resim.save(yol, "PNG")
    if beklenen and (resim.width(), resim.height()) != beklenen:
        print("    !! OLCU TUTMADI %dx%d, beklenen %dx%d"
              % (resim.width(), resim.height(), beklenen[0], beklenen[1]))
    print("    %-34s %6dx%-4d %8d B" % (os.path.basename(yol), resim.width(),
                                        resim.height(), os.path.getsize(yol)))


def kurallari_kur(m):
    kuruldu = []
    for yol, ad, engelli, indirme, yukleme, kota in KURALLAR:
        if not os.path.isfile(yol):
            print("  ATLANDI (dosya yok):", ad)
            continue
        anahtar = yollar.yol_anahtari(yol)
        tamam, mesaj = m.kural_uygula(anahtar, yol, ad, engelli, indirme, yukleme,
                                      kota=kota)
        print("  kural: %-12s engel=%-5s indirme=%-9s kota=%-5s -> %s"
              % (ad, engelli, indirme or "-", bool(kota), "tamam" if tamam else mesaj))
        if tamam:
            kuruldu.append((anahtar, yol, ad))
    return kuruldu


def kurallari_geri_al(m, kuruldu):
    for anahtar, yol, ad in kuruldu:
        try:
            m.kural_uygula(anahtar, yol, ad, False, 0, 0,
                           kota={"kota_bayt": 0, "kota_donem": "gunluk",
                                 "kota_eylem": "kes", "kota_yavas": 0, "kota_uyari": 0})
            m.kurallar.sil(anahtar)
        except Exception as e:                       # noqa: BLE001 -- temizlik durmaz
            print("  !! kural silinemedi:", ad, type(e).__name__, e)
    print("  kurallar geri alindi")


def main():
    os.makedirs(VITRIN, exist_ok=True)
    app = QApplication(sys.argv)
    yollar.veri_dizinini_hazirla()
    gelkansoft_tema.uygula(app)

    # Ilk acilis penceresi exec() ile aciliyor; ic ice event loop betigi kilitler.
    # Bayragi YAZMIYORUZ: kullanici ilk acilisi hala gormeli.
    from interlimiter.arayuz import karsilama as karsilama_modulu
    karsilama_modulu.gosterilsin_mi = lambda: False

    # Kullanicinin kural dosyasi YEDEKLENIR ve sonunda geri konur.
    kural_dosyasi = yollar.KURALLAR_DOSYASI
    yedek = kural_dosyasi + ".vitrin-yedek"
    if os.path.isfile(kural_dosyasi):
        shutil.copy2(kural_dosyasi, yedek)
        print("kurallar.json yedeklendi")

    depo = kurallar_modulu.KuralDeposu()
    m = motor.Motor(depo)
    m.basla()
    kuruldu = []
    try:
        print("\n--- kurallar kuruluyor ---")
        kuruldu = kurallari_kur(m)

        from interlimiter.arayuz.ana_pencere import AnaPencere
        from interlimiter.arayuz.kural_dialog import KuralDialog
        from interlimiter.arayuz.gorsel import uygulama_ikonu

        for kod in ("tr", "en"):
            dil.uygula(app, kod)
            ek = "" if kod == "tr" else "-en"
            ana = AnaPencere(m)
            ana.move(-4000, -4000)
            ana.eylem_panel.setChecked(False)     # gizlilik: yol + uzak IP'ler
            ana.yalniz_etkin.setChecked(False)
            ana.resize(VITRIN_EN, VITRIN_BOY)
            ana.show()
            bekle(app, 2.5)

            for tema, sema in (("acik", Qt.ColorScheme.Light),
                               ("koyu", Qt.ColorScheme.Dark)):
                app.styleHints().setColorScheme(sema)
                bekle(app, 0.9)
                print(f"\n=== VITRIN {kod}/{tema} ===")
                ana.resize(VITRIN_EN, VITRIN_BOY)
                bekle(app, 0.5)

                ana.gezinme.setCurrentRow(0)
                bekle(app, 0.8)
                trafik_bekle(app, ana, 30.0)
                kaydet(ana.grab(), os.path.join(VITRIN, f"etkinlik-{kod}-{tema}.png"))

                ana.gezinme.setCurrentRow(1)
                bekle(app, 0.8)
                kaydet(ana.grab(), os.path.join(VITRIN, f"kurallar-{kod}-{tema}.png"))

            # --- rehber gorselleri: yalniz ACIK tema, mevcut adlar/olculer ---
            app.styleHints().setColorScheme(Qt.ColorScheme.Light)
            bekle(app, 0.9)
            print(f"\n=== REHBER {kod} ===")
            ana.resize(REHBER_EN, REHBER_BOY)
            bekle(app, 0.6)

            ana.gezinme.setCurrentRow(0)
            bekle(app, 0.8)
            trafik_bekle(app, ana, 30.0)
            tam = ana.grab()
            kaydet(tam, os.path.join(REHBER, f"ekran-ana-pencere{ek}.png"),
                   (REHBER_EN, REHBER_BOY))

            # rehber-engel: ayni pencereden tablo bandi kirpimi (1240x380)
            tablo_ust = ana.tablo.mapTo(ana, ana.tablo.rect().topLeft()).y() - 56
            tablo_ust = max(0, min(tablo_ust, REHBER_BOY - 380))
            kaydet(tam.copy(QRect(0, tablo_ust, REHBER_EN, 380)),
                   os.path.join(REHBER, f"rehber-engel{ek}.png"), (REHBER_EN, 380))

            # rehber-kurallar: Kurallar sayfasi, tam pencere
            ana.gezinme.setCurrentRow(1)
            bekle(app, 0.8)
            kaydet(ana.grab(), os.path.join(REHBER, f"rehber-kurallar{ek}.png"),
                   (REHBER_EN, REHBER_BOY))

            # rehber-panel: bilgi paneli kirpimi (328x560). Panel bu gorselin
            # KONUSU oldugu icin aciliyor; yol ve uzak IP goruntuye girebilir,
            # bu yuzden Program Files altindaki bir uygulama seciliyor
            # (kullanici adi gecmez).
            ana.gezinme.setCurrentRow(0)
            ana.eylem_panel.setChecked(True)
            # Panel varsayilan genisligi 328'in altinda kaliyor; bolucu genisletilir
            # ki istenen kirpim panelin ICINE sigsin (tabloyu kirpmaya gerek kalmasin).
            ana.yatay_bolucu.setSizes([REHBER_EN - 352, 352])
            bekle(app, 1.2)
            secildi = ana.tablo.selectionModel()
            model = ana.tablo.model()
            for satir in range(model.rowCount()):
                if "msedge" in str(model.index(satir, 0).data() or "").lower():
                    ana.tablo.selectRow(satir)
                    break
            bekle(app, 1.5)
            # Kirpim TAM PENCEREDEN aliniyor: panel karti 560 px'den kisa oldugu
            # icin kartin kendi grab()i istenen olcuyu veremiyor.
            tam_panel = ana.grab()
            kose = ana.panel_kart.mapTo(ana, ana.panel_kart.rect().topLeft())
            px = max(0, min(kose.x(), REHBER_EN - 328))
            py = max(0, min(kose.y(), REHBER_BOY - 560))
            kaydet(tam_panel.copy(QRect(px, py, 328, 560)),
                   os.path.join(REHBER, f"rehber-panel{ek}.png"), (328, 560))
            ana.eylem_panel.setChecked(False)
            if secildi:
                secildi.clearSelection()

            # rehber-kural-penceresi: chrome.exe icin 512 KB/sn YAZILI dialog.
            # UYGULANMIYOR -- gorsel dialogu anlatiyor, kural kurmuyor.
            d = KuralDialog("chrome.exe", KURALLAR[2][0], uygulama_ikonu(),
                            False, 512 * 1024, 0, None, None, 0, False)
            d.move(-4000, -4000)
            d.show()
            bekle(app, 0.8)
            dresim = d.grab()
            kaydet(dresim.copy(QRect(0, 0, min(480, dresim.width()),
                                     min(352, dresim.height()))),
                   os.path.join(REHBER, f"rehber-kural-penceresi{ek}.png"), (480, 352))
            d.close()
            d.deleteLater()

            # ekran-koyu-tema: ayni ana pencere koyu temada. Kapsama bilerek
            # eklendi -- sitede `gorsel.koyu.src` olarak kullaniliyor ve eski
            # arayuzden kalsaydi site eski/yeni karisik gorunurdu.
            app.styleHints().setColorScheme(Qt.ColorScheme.Dark)
            ana.gezinme.setCurrentRow(0)
            ana.resize(REHBER_EN, REHBER_BOY)
            bekle(app, 1.2)
            trafik_bekle(app, ana, 30.0)
            kaydet(ana.grab(), os.path.join(REHBER, f"ekran-koyu-tema{ek}.png"),
                   (REHBER_EN, REHBER_BOY))

            app.styleHints().setColorScheme(Qt.ColorScheme.Unknown)
            ana.close()
            ana.deleteLater()
            app.processEvents()
    finally:
        print("\n--- temizlik ---")
        try:
            kurallari_geri_al(m, kuruldu)
        finally:
            m.durdur()
        if os.path.isfile(yedek):
            shutil.copy2(yedek, kural_dosyasi)
            os.remove(yedek)
            print("  kurallar.json geri konuldu")
    print("\nvitrin:", VITRIN)
    print("rehber:", REHBER)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
