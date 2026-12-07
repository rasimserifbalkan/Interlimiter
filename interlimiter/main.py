"""Giris noktasi: yetki ve surucu kontrolu, tek ornek kilidi, uygulamayi baslat.

Calistirma:  python -m interlimiter.main
"""
import sys

from . import ayarlar, gunluk, kurallar, yollar
from . import ceviri
from .ceviri import D

#: faulthandler'in yazdigi dosya; ACIK kalmali (kapanirsa cokme aninda yazamaz)
_cokme_dosyasi = None
from .sistem import guvenlik_duvari, motor, otomatik_baslat, windivert_yukle

# Kurulum programinin calistirdigi bayraklar (ortak Inno sablonu, Baslangic="program").
KURULUM_BAYRAKLARI = ("--baslangici-kur", "--baslangici-kaldir", "--kurallari-temizle")


def _kurulum_komutu(argv: list[str]) -> int | None:
    """Kurulumun/kaldirmanin cagirdigi bayraklar: pencere ACILMAZ, cikis kodu doner.

    `koruma/kurulum/gelkansoft.iss` Baslangic="program" iken kurulumda
    `--baslangici-kur`, kaldirmada `--baslangici-kaldir` calistiriyor.
    `--kurallari-temizle` de kaldirmada cagriliyor: program silinince guvenlik
    duvarinda kalan "Interlimiter -" onekli kurallar kullanicinin internetini kapali
    birakirdi ve onlari geri alacak bir arayuz de kalmazdi. Yalniz KENDI onekimizle
    yazilmis kurallar silinir; kullanicinin kendi kurallarina dokunulmaz.

    Taninmayan arguman GUI'yi engellemez (None doner): Qt'nin kendi bayraklari var.
    """
    # Duman testi: derlenmis exe'nin acilip kapandigini YAN ETKISIZ dogrular
    # (araclar/derle.py kullanir). Konsol kapali oldugu icin asil kanit cikis kodu.
    if "--surum" in argv[1:]:
        print(ayarlar.SURUM)
        return 0

    # Butunluk durumu: YAN ETKISIZ, yalniz raporlar. araclar/derle.py imzaladiktan
    # sonra bunu cagirip "tamam" beklemek zorunda -- cunku imza dosya uzerinde
    # dogruyken CALISAN exe icinde yanlis cikabiliyor (29 Eylul 2026: Nuitka
    # standalone'da sys.executable dist icindeki kurgusal python.exe'yi
    # gosteriyordu, dogrulama hep basarisizdi ve Pro hic acilmiyordu).
    if "--butunluk" in argv[1:]:
        from . import butunluk

        # `dogrula()` DEGIL `dosya_durumu()`: dogrula() basarisizlikta gunluge
        # yaziyor, gunluk kurulumu da %ProgramData%\Interlimiter\ klasorunu
        # ACIYOR. Destek "sunu calistir" dediginde kurulu olmayan bir makinede
        # klasor ve log dosyasi yoktan var oluyordu ve kaldirma calismadigi icin
        # orada kaliyordu. Bu bayrak gercekten yan etkisiz olmali.
        if not butunluk.derlenmis_mi():
            print("kaynak")          # imzalanacak exe yok
            return 0
        sonuc = butunluk.dosya_durumu(butunluk.exe_yolu(), gunluge_yaz=False)
        print({True: "tamam", False: "bozuk"}.get(sonuc, "okunamadi"))
        return 0 if sonuc else 1

    bayrak = next((a for a in argv[1:] if a in KURULUM_BAYRAKLARI), None)
    if bayrak is None:
        return None

    yollar.veri_dizinini_hazirla()
    kayit = gunluk.kur()
    if bayrak == "--baslangici-kur":
        tamam, _ = otomatik_baslat.ac()
    elif bayrak == "--baslangici-kaldir":
        tamam, _ = otomatik_baslat.kapat()
    else:
        silinen = guvenlik_duvari.hepsini_temizle()
        kayit.info("kurulum kural temizligi sayi=%d", silinen)
        tamam = True
    kayit.info("kurulum komutu=%s sonuc=%s", bayrak, "tamam" if tamam else "olmadi")
    kayit.info("cikis sebep=%s", "kurulum")
    return 0 if tamam else 1


def _tek_ornek_kilidi():
    """Ikinci bir ornek acilmasin: iki motor ayni paketler icin yarisir.

    Mutex process olene kadar yasar; None donerse baska bir ornek zaten calisiyor.

    `use_last_error=True` + `ctypes.get_last_error()` KULLANILIYOR, `kernel32.
    GetLastError()` DEGIL: ctypes, cagrisindan sonra kendi isini yaparken
    thread'in LastError'unu ezebiliyor -- bu iki API tam bu yuzden var. Deger
    kaybolursa ERROR_ALREADY_EXISTS gorulmez, ikinci ornek acilir ve yukarida
    yazan sey basimiza gelir: iki motor ayni paketler icin yarisir, sekillendirme
    bozulur, baytlar iki kez sayilir ve kullaniciya gorunen bir sebep olmaz.
    """
    import ctypes

    ZATEN_VAR = 183  # ERROR_ALREADY_EXISTS
    cekirdek = ctypes.WinDLL("kernel32", use_last_error=True)
    tutamac = cekirdek.CreateMutexW(None, False, f"Global\\{ayarlar.UYGULAMA_ADI}")
    if ctypes.get_last_error() == ZATEN_VAR:
        # Zaten var dalinda da bir tutamac donuyor; kapatilmazsa surec boyunca
        # sizar. Surec hemen cikiyor ama "sizmasi onemsiz" demek yerine kapatiyoruz.
        if tutamac:
            cekirdek.CloseHandle(tutamac)
        return None
    return tutamac


def _hata_goster(baslik: str, mesaj: str) -> None:
    """Qt ayaktaysa pencereyle, degilse konsola.

    Var olan QApplication'i kullanir, yenisini yaratmaz: ikinci bir ornek
    olusturmak "A QApplication instance already exists" ile patlar.
    """
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        if QApplication.instance() is None:
            raise RuntimeError("QApplication yok")
        QMessageBox.critical(None, baslik, mesaj)
    except Exception:
        print(f"{baslik}: {mesaj}", file=sys.stderr)




def _cokme_izini_kur() -> None:
    """Her cokme ve her kapanis gunlukte iz biraksin (talimat S5.6 [M]).

    Kullanici "program kendi kapandi" dediginde elimizdeki TEK kanit gunluk.
    30 Eylul 2026'da tam bu oldu: kullanicinin gunlugunde acilis satiri vardi,
    sonrasi bostu ve temiz cikis mi cokme mi oldugu AYIRT EDILEMEDI.

    Uc parca:
      - `sys.excepthook`: yakalanmamis istisna -> tur + yigin izi gunluge.
      - `threading.excepthook`: isci thread'inde patlayan istisna (varsayilan
        davranis onu stderr'e yaziyor; konsolsuz exe'de stderr HICBIR YERE
        gitmiyor, yani iz tamamen kayboluyordu).
      - `faulthandler`: Python'un yakalayamadigi cokusler (access violation,
        fatal error) ayri bir `cokme.log` dosyasina.

    Yigin izi dosya ve satir numarasi tasir, kullanici icerigi tasimaz (S5.6):
    `traceback` yerel degiskenleri yazmaz.
    """
    import faulthandler
    import threading
    import traceback

    def _yaz(tur, deger, iz, nereden="ana"):
        try:
            satirlar = traceback.format_exception(tur, deger, iz)
            gunluk.g().error("yakalanmamis istisna nereden=%s tur=%s\n%s",
                             nereden, getattr(tur, "__name__", tur),
                             "".join(satirlar).rstrip())
        except Exception:      # noqa: BLE001 -- kanca asla patlamamali
            pass

    def _ana_kanca(tur, deger, iz):
        _yaz(tur, deger, iz)
        sys.__excepthook__(tur, deger, iz)

    def _thread_kancasi(arg):
        _yaz(arg.exc_type, arg.exc_value, arg.exc_traceback,
             nereden="thread")

    sys.excepthook = _ana_kanca
    threading.excepthook = _thread_kancasi

    # faulthandler dosyayi ACIK tutmali: kapanirsa cokme aninda yazamaz.
    # Bu yuzden tutamac modul duzeyinde saklaniyor.
    global _cokme_dosyasi
    try:
        yollar.veri_dizinini_hazirla()
        _cokme_dosyasi = open(yollar.COKME_DOSYASI, "a", encoding="utf-8")
        faulthandler.enable(file=_cokme_dosyasi)
    except OSError as e:
        gunluk.g().warning("cokme dosyasi acilamadi kod=%s", getattr(e, "errno", "?"))




#: Calisan ornege bag iletmek icin yerel boru adi. Kullanici adini tasimaz.
BORU_ADI = "gelkansoft-interlimiter-bag"


def _baglanti_anahtari() -> str | None:
    """Komut satirindaki tek tik etkinlestirme baginin anahtari (S5.16.5).

    Cozumlemeyi ORTAK istemci yapiyor (`lisans.baglanti_anahtari`): sema, eylem,
    parametre adi, uzunluk ve imza orada dogrulaniyor. Urun kendi ayristirmasini
    yazmaz -- baska bir site de bu semayi tetikleyebilir.

    Gunluge ANAHTAR YAZILMAZ, yalnizca bir bag geldigi yazilir.
    """
    try:
        from .lisans_istemcisi import lisans as lisans_modulu
        from .lisans_istemcisi import urun_ayari

        anahtar = lisans_modulu.baglanti_anahtari(sys.argv, urun_ayari.URUN)
    except Exception:  # noqa: BLE001 -- bozuk bag programi actirmamazlik edemez
        return None
    if anahtar:
        gunluk.g().info("etkinlestirme_bagi alindi")
    return anahtar


def _bag_cagrisi_mi() -> bool:
    """Bu calistirma bir etkinlestirme BAGINDAN mi geliyor?

    Anahtarin gecerli olmasindan BAGIMSIZ: kullanici bir baga tikladi, ikinci
    kopya acmaya calismadi. S5.16.5 "anahtar gecersizse bir sey yapilmaz, hata
    penceresi ACILMAZ" diyor; "zaten calisiyor" penceresi exe'ye cift tiklayan
    kullanici icindir.

    30 Eylul 2026'da kurulu surumde olculdu: bozuk bagla ikinci surec aciliyor,
    hata penceresi gosteriyor ve kullanici kapatana kadar AYAKTA KALIYORDU.
    """
    try:
        from .lisans_istemcisi import lisans as lisans_modulu
        from .lisans_istemcisi import urun_ayari

        sema = lisans_modulu.BAGLANTI_SEMA_ONEKI + urun_ayari.SITE_KODU + "://"
    except Exception:  # noqa: BLE001
        return False
    return any(isinstance(a, str) and a.strip().lower().startswith(sema)
               for a in sys.argv[1:])

def _calisan_ornege_ilet(anahtar: str) -> bool:
    """Bagi zaten calisan ornege ilet. Basarili olursa bu surec cikar.

    UAC NOTU (olculdu, 30 Eylul 2026): sema komutu KURULU exe'yi acar ve
    manifest yonetici istedigi icin Windows, bizim kodumuz calismadan ONCE UAC
    istemini gosterir. Yani "UAC'den once iletme" surecin icinden yapilamaz;
    kullanici bir kez onaylar, ikinci surec bagi iletip hemen cikar ve ortada
    fazladan pencere ya da surec KALMAZ. Standardin istedigi de budur.
    """
    try:
        from PySide6.QtCore import QByteArray
        from PySide6.QtNetwork import QLocalSocket

        yuva = QLocalSocket()
        yuva.connectToServer(BORU_ADI)
        if not yuva.waitForConnected(1500):
            return False
        yuva.write(QByteArray(anahtar.encode("ascii")))
        yuva.flush()
        yuva.waitForBytesWritten(1500)
        yuva.disconnectFromServer()
        return True
    except Exception:  # noqa: BLE001 -- iletilemezse normal hata yolu isler
        return False


def main() -> int:
    # Cokme izi EN BASTA: bundan sonraki her hata gunluge dusebilsin
    _cokme_izini_kur()
    # Kurulum bayraklari Qt'den ONCE: bu yollarda pencere acilmamali
    kod = _kurulum_komutu(sys.argv)
    if kod is not None:
        return kod

    # QApplication her seyden once kurulur ki hata pencereleri de gosterilebilsin
    try:
        from PySide6.QtWidgets import QApplication
    except ImportError as e:
        print(D("main.pyside_yok", hata=e), file=sys.stderr)
        return 1

    uygulama = QApplication(sys.argv)
    uygulama.setApplicationName(ayarlar.UYGULAMA_ADI)
    # Pencere kapatilinca cikma: tepsiye inip limitleri uygulamaya devam et
    uygulama.setQuitOnLastWindowClosed(False)

    from .arayuz import dil, gelkansoft_tema, gorsel

    # Dil, tema ve pencerelerden once: hata pencereleri de dogru dilde ciksin
    dil.uygula(uygulama, dil.baslangic_dili())
    gelkansoft_tema.uygula(uygulama)
    uygulama.setWindowIcon(gorsel.uygulama_ikonu())

    bag_anahtari = _baglanti_anahtari()

    if _tek_ornek_kilidi() is None:
        # S5.16.5: "bag calisan ornege iletilir, yeni surec kalmaz". Hata
        # penceresi de GOSTERILMEZ -- kullanici bir bag tikladi, ikinci kopya
        # acmaya calismadi.
        if bag_anahtari and _calisan_ornege_ilet(bag_anahtari):
            gunluk.g().info("cikis sebep=%s", "bag_iletildi")
            return 0
        if _bag_cagrisi_mi():
            # Bag cagrisi: hata penceresi YOK, surec KALMAZ (S5.16.5).
            gunluk.g().info("cikis sebep=%s", "bag_yok_sayildi")
            return 0
        gunluk.g().info("cikis sebep=%s", "tek_ornek")
        _hata_goster(
            ayarlar.UYGULAMA_ADI,
            D("main.zaten_calisiyor", ad=ayarlar.UYGULAMA_ADI),
        )
        return 1

    gunluk.kur().info("acilis surum=%s dil=%s", ayarlar.SURUM, ceviri.aktif_dil())

    hazir, mesaj = windivert_yukle.durum()
    if not hazir:
        # Mesajin kendisi yol icerebilir; gunluge yalniz durum yazilir
        gunluk.g().error("surucu hazir degil")
        _hata_goster(D("main.baslatilamadi", ad=ayarlar.UYGULAMA_ADI), mesaj)
        return 1

    yollar.veri_dizinini_hazirla()

    try:
        depo = kurallar.KuralDeposu()
    except RuntimeError as e:
        gunluk.g().warning("kurallar dosyasi bozuk, yedeklendi")
        # Bozuk dosya yedeklendi; bos bir depoyla devam. Bu da basarisiz olursa
        # (ornegin yedekleme yapilamadiysa) acilmadan cikmak dogrusu.
        _hata_goster(ayarlar.UYGULAMA_ADI, str(e))
        try:
            depo = kurallar.KuralDeposu()
        except RuntimeError as e2:
            _hata_goster(D("main.baslatilamadi", ad=ayarlar.UYGULAMA_ADI), str(e2))
            return 1

    from .arayuz.ana_pencere import AnaPencere

    m = motor.Motor(depo)
    # Ana salterlerin son durumu: kullanici limitleri duraklatip cikmissa
    # program yeniden acildiginda da duraklatilmis kalmali
    tercihler = ayarlar.ayarlari_oku()
    m.limitler_acik = bool(tercihler.get("limitler_acik", True))
    m.engeller_acik = bool(tercihler.get("engeller_acik", True))
    m.basla()

    # Kayitli engellerin senkronu pencere icinde, arka planda yapiliyor
    pencere = AnaPencere(m)
    pencere.show()
    if bag_anahtari:
        # S5.16.5: Lisans penceresi anahtar DOLU aciliyor; etkinlestirmeyi
        # kullanici baslatiyor. Pencere kurulduktan sonra cagriliyor.
        pencere.etkinlestirme_bagini_isle(bag_anahtari)
    # Dil degisiminde pencere yeniden kuruluyor; referans burada yasasin
    uygulama.ana_pencere = pencere

    try:
        return uygulama.exec()
    finally:
        m.durdur()


if __name__ == "__main__":
    sys.exit(main())
