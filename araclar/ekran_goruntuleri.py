"""Urunun BUTUN sayfalari: TR/EN x acik/koyu.

Gercek uygulamadan, offscreen DEGIL (S5.15). Pencereler gorunur alanin disinda
(move(-4000,-4000)): kullanicinin fare imleci oynatilmaz, grab() yine dogru cizer.

Cikti: site-bilgileri/gorseller/sayfalar/<ad>-<dil>-<tema>.png
Envanteri MANIFEST.md tutar; ikinci kopya cikarilmaz (tek kaynak).
"""
import os
import sys
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KOK not in sys.path:
    sys.path.insert(0, KOK)

from PySide6.QtCore import Qt                                    # noqa: E402
from PySide6.QtWidgets import QApplication                        # noqa: E402

from interlimiter import kurallar, yollar                         # noqa: E402
from interlimiter.arayuz import dil, gelkansoft_tema              # noqa: E402
from interlimiter.sistem import motor                             # noqa: E402

CIKTI = os.path.join(KOK, "site-bilgileri", "gorseller", "sayfalar")
ANA_EN, ANA_BOY = 1100, 720


def bekle(app, sn):
    son = time.time() + sn
    while time.time() < son:
        app.processEvents()
        time.sleep(0.02)


def trafik_bekle(app, pencere, en_fazla_sn):
    """Tabloda sifir olmayan hiz gorunene kadar bekler."""
    son = time.time() + en_fazla_sn
    while time.time() < son:
        bekle(app, 1.0)
        indirme, yukleme = pencere._toplam
        if indirme > 0 or yukleme > 0:
            print("  (trafik yakalandi: %.0f/%.0f B/sn)" % (indirme, yukleme))
            return True
    print("  (uyari: trafik yakalanamadi, hizlar 0 gorunecek)")
    return False


def yaz(app, widget, ad, kod, tema):
    yol = os.path.join(CIKTI, f"{ad}-{kod}-{tema}.png")
    widget.grab().save(yol, "PNG")
    print("  %-34s %7d B  %dx%d" % (os.path.basename(yol), os.path.getsize(yol),
                                    widget.width(), widget.height()))


def pencereyi_yakala(app, pencere, ad, kod, tema, hazirla=None, bekleme=0.6):
    pencere.move(-4000, -4000)
    pencere.show()
    bekle(app, bekleme)
    if hazirla is not None:
        hazirla(pencere)
        bekle(app, 0.4)
    yaz(app, pencere, ad, kod, tema)
    pencere.close()
    pencere.deleteLater()
    app.processEvents()


def main():
    os.makedirs(CIKTI, exist_ok=True)
    app = QApplication(sys.argv)
    yollar.veri_dizinini_hazirla()
    gelkansoft_tema.uygula(app)

    # Ilk acilis penceresi exec() ile aciliyor; ic ice event loop betigi kilitler.
    # Bayragi YAZMIYORUZ: kullanici ilk acilisi hala gormeli.
    from interlimiter.arayuz import karsilama as karsilama_modulu
    karsilama_modulu.gosterilsin_mi = lambda: False

    depo = kurallar.KuralDeposu()
    m = motor.Motor(depo)
    m.basla()
    try:
        from interlimiter.arayuz.ana_pencere import AnaPencere
        from interlimiter.arayuz.ayarlar_penceresi import AyarlarPenceresi
        from interlimiter.arayuz.hakkinda import HakkindaPenceresi
        from interlimiter.arayuz.karsilama import Karsilama
        from interlimiter.arayuz.kural_dialog import KuralDialog
        from interlimiter.arayuz.yardim_penceresi import YardimPenceresi
        from interlimiter.arayuz.gorsel import uygulama_ikonu

        for kod in ("tr", "en"):
            dil.uygula(app, kod)
            ana = AnaPencere(m)
            ana.resize(ANA_EN, ANA_BOY)
            ana.move(-4000, -4000)
            ana.show()
            # BILGI PANELI KAPALI: panel acikken secili uygulamanin TAM DOSYA
            # YOLU (kullanici adi dahil) ve baglandigi UZAK IP ADRESLERI
            # goruntuye giriyor. Bu gorseller siteye/basin kitine gidebilir.
            # (paket/magaza_gorselleri.py ayni sebeple ayni seyi yapiyor.)
            ana.eylem_panel.setChecked(False)
            ana.yalniz_etkin.setChecked(False)   # liste dolu gorunsun
            bekle(app, 2.5)          # tabloda gercek trafik gorunsun

            for tema, sema in (("acik", Qt.ColorScheme.Light),
                               ("koyu", Qt.ColorScheme.Dark)):
                app.styleHints().setColorScheme(sema)
                bekle(app, 0.8)
                print(f"\n=== {kod} / {tema} ===")

                # --- ana pencerenin sol gezinme sayfalari ---
                for ad, git, trafik in (("01-etkinlik", lambda p: p.gezinme.setCurrentRow(0), True),
                                        ("02-kurallar", lambda p: p.gezinme.setCurrentRow(1), False),
                                        ("03-pro", lambda p: p._proyu_ac(), False),
                                        ("04-lisans", lambda p: p._lisansi_ac(), False)):
                    git(ana)
                    bekle(app, 0.6)
                    if trafik:
                        # Urunun vitrin ekrani "0 B/sn" gosterirse olu duruyor:
                        # ortamdaki gercek trafik yakalanana kadar beklenir
                        # (trafik URETILMEZ). Yakalanir yakalanmaz cekilir --
                        # bir tur daha beklemek hizin sonmesi demek olabiliyor.
                        trafik_bekle(app, ana, 30.0)
                    yaz(app, ana, ad, kod, tema)
                ana.gezinme.setCurrentRow(0)
                bekle(app, 0.3)

                # --- kural penceresi: Pro kapali ve acik ---
                for ad, pro in (("05-kural-pro-kapali", False), ("06-kural-pro-acik", True)):
                    d = KuralDialog("chrome.exe", r"C:\Program Files\Chrome\chrome.exe",
                                    uygulama_ikonu(), False, 512 * 1024, 256 * 1024,
                                    None, None, 1536 * 1024 * 1024, pro)
                    pencereyi_yakala(app, d, ad, kod, tema)

                # --- Ayarlar: uc bolum ---
                for no, ad in enumerate(("07-ayarlar-genel", "08-ayarlar-gorunum",
                                         "09-ayarlar-baslangic")):
                    pencereyi_yakala(app, AyarlarPenceresi(ana), ad, kod, tema,
                                     hazirla=lambda p, n=no: p.bolumler.setCurrentRow(n))

                # --- Yardim: ilk konu ve Pro konusu ---
                for konu, ad in (("baslarken", "10-yardim-baslarken"),
                                 ("pro", "11-yardim-pro")):
                    pencereyi_yakala(app, YardimPenceresi(ana, konu), ad, kod, tema)

                # --- Ilk acilis: uc adim ---
                for no, ad in enumerate(("12-karsilama-1", "13-karsilama-2",
                                         "14-karsilama-3")):
                    pencereyi_yakala(app, Karsilama(ana, False), ad, kod, tema,
                                     hazirla=lambda p, n=no: p.sayfalar.setCurrentIndex(n))

                # --- Hakkinda ---
                pencereyi_yakala(app, HakkindaPenceresi(ana), "15-hakkinda", kod, tema)

            app.styleHints().setColorScheme(Qt.ColorScheme.Unknown)
            ana.close()
            ana.deleteLater()
            app.processEvents()
    finally:
        m.durdur()
    print("\ncikti:", CIKTI)
    print("toplam:", len([a for a in os.listdir(CIKTI) if a.endswith(".png")]), "PNG")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
