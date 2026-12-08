"""Interlimiter yayin hatti: Nuitka --standalone -> duman testi -> Inno Setup -> SHA256.

Talimat S8.2 ve S8.3. PyInstaller KULLANILMAZ (CLAUDE.md [M]).

Calistirma:
    python araclar/derle.py --deneme   # deneme derlemesi, YAYINLANMAZ
    python araclar/derle.py            # yayin: eksik varsa REDDEDER

Alti adim, hepsi kapi: Nuitka --standalone -> duman testi -> butunluk imzasi +
kurcalama testi -> imzali exe kendi butunlugunu dogruluyor mu -> Inno Setup -> SHA256.
Imzalama (`araclar/imzala.py`) ve kurcalama testi YAZILDI; `_yayin_engelleri()`
artik yalnizca eksik ACIK ANAHTARLARI ve eksik derleme anahtarini sayiyor.
Reddetmek dogru davranis: eksik parcayla uretilmis bir exe'de Pro kapali kalir ve
imzasiz dagitim SmartScreen uyarisi verir.
"""
import argparse
import hashlib
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARACLAR = os.path.join(KOK, "araclar")
CIKTI = os.path.join(KOK, "dist")
DERLEME_ANAHTARI = os.path.join(os.path.expanduser("~"), ".gelkansoft",
                                "derleme_anahtari.pem")
NUITKA_CIKTI = os.path.join(KOK, "build", "nuitka")
#: [M] S8.2 m.2: derleme onbellegi URUNE OZEL. Paylasilan
#: %LOCALAPPDATA%\Nuitka\Nuitka\Cache kullanilmaz -- ayni makinede birden fazla
#: urun derlenince zehirlenebiliyor: CloakPaste'te paylasilan onbellekle
#: derlenen exe acilista `init_fs_encoding` ile coktu (74,6 MB, sabitler blogu
#: eksik), ayni komut bos ozel onbellekle 84,3 MB cikip acildi.
#: Yol KISA tutuluyor ("build\nk"): uzun yolda modul adlari MAX_PATH'i asiyor.
ONBELLEK = os.path.join(KOK, "build", "nk")
DIST_KLASORU = os.path.join(NUITKA_CIKTI, "baslat.dist")
EXE_ADI = "Interlimiter.exe"

sys.path.insert(0, KOK)

from interlimiter import SURUM, UYGULAMA_ADI  # noqa: E402
from interlimiter.lisans_istemcisi import urun_ayari  # noqa: E402

DILLER = ("tr", "en", "zh", "es", "ar", "pt", "fr", "ru", "de", "hi")
ISCC_ADAYLARI = (
    r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    r"C:\Program Files\Inno Setup 6\ISCC.exe",
)


#: Butunluk kapisinin NEDEN kosulmadigi. Bos degilse cikti sonunda buyuk harfle
#: uyariliyor: kapisiz cikan bir paketin oyle oldugu gorunmeli.
_butunluk_sinanmadi: list[str] = []
_duman_sinanmadi: list[str] = []
_duman_notlari: list[str] = []


def butunluk_uyarisi() -> list[str]:
    """Butunluk kapisi kosmadiysa cikti sonunda basilacak satirlar.

    Ayri fonksiyon, cunku `main()` icinde gomulu bir `print` blogu sinanamiyordu
    ve bu uyarinin varligi tam da sinanmasi gereken sey: sessiz atlanan bir kapi,
    "kapi var" sanip kapisiz paket cikarmak demek.
    """
    if not _butunluk_sinanmadi:
        return []
    satirlar = ["=" * 64, "!!  BU DERLEMEDE BUTUNLUK SINANMADI  !!"]
    satirlar += [f"    sebep: {s}" for s in _butunluk_sinanmadi]
    satirlar += [
        "    Exe imzasiz; calisirken butunluk dogrulamasi basarisiz olur ve",
        "    Pro gecerli anahtarla bile ACILMAZ. Bu paket YALNIZ denemelik.",
        "=" * 64,
        "",
    ]
    return satirlar


#: GUI'nin acilip yerlesmesi icin beklenen sure. Olculdu: derlenmis exe bu
#: makinede ~12 sn'de pencereyi aciyor (WinDivert surucusu yukleniyor).
GUI_ACILIS_SN = 16
GUI_KAPANIS_SN = 8


def duman_uyarisi() -> list[str]:
    """GUI duman kapisi kosmadiysa cikti sonunda basilacak satirlar.

    `butunluk_uyarisi` ile ayni gerekce: sessizce atlanan bir kapi, "kapi var"
    sanmaktan daha kotudur.
    """
    if not _duman_sinanmadi:
        return []
    satirlar = ["=" * 64, "!!  BU DERLEMEDE GUI KAPANISI SINANMADI  !!"]
    satirlar += [f"    sebep: {s}" for s in _duman_sinanmadi]
    satirlar += [
        "    Kapanista cokup cokmedigi BILINMIYOR (talimat S8.2/3).",
        "=" * 64,
        "",
    ]
    return satirlar


def marka_uyarisi() -> list[str]:
    """Marka kontrolu yapilmadiysa yayin ciktisinin sonunda basilacak satirlar.

    U-LIS-12 **[M]**: urun kimlikleri (site kodu, urun kodu, anahtar on eki)
    marka kontrolu OLUMLU cikmadan kaydedilmez. Interlimiter'da sira tersine
    donmus durumda: kimlikler kaydedildi, kontrol yapilmadi.

    Kullanici karari (1 Ekim 2026): derlemeyi DURDURMAZ, uyarir. Gerekcesi:
    1.0.4 paketi zaten hazir ve dondurulmus; kapiyi sertlestirmek onu yeniden
    derlemeyi gerektirirdi. Ama sessiz de kalinmiyor -- satis acilmadan once
    cozulmesi gereken tek [M] madde bu.

    Karar mantigi kopyalanmiyor: `araclar/marka_tarama.py` icindeki kontrol
    cagriliyor (ayni problemi iki yerde farkli cozmemek icin).
    """
    try:
        import importlib.util
        yol = os.path.join(KOK, "araclar", "marka_tarama.py")
        ozellik = importlib.util.spec_from_file_location("marka_tarama", yol)
        modul = importlib.util.module_from_spec(ozellik)
        ozellik.loader.exec_module(modul)
        with open(os.path.join(KOK, "proje.md"), encoding="utf-8") as d:
            if modul.resmi_kontrol_yapilmis_mi(d.read()):
                return []
        sebep = "proje.md'deki \"Marka kontrolu durumu\" doldurulmamis"
    except OSError as e:
        sebep = f"marka kontrolu okunamadi (kod={getattr(e, 'errno', '?')})"
    except Exception as e:                      # arac bozuksa sessiz kalma
        sebep = f"marka kontrolu denetlenemedi ({type(e).__name__})"
    return [
        "=" * 64,
        "!!  MARKA KONTROLU YAPILMADI  (U-LIS-12 [M])  !!",
        f"    sebep: {sebep}",
        "    Urun kimlikleri (site kodu / urun kodu / anahtar on eki) marka",
        "    kontrolu olumlu cikmadan kaydedilmis durumda. SATIS ACILMADAN",
        "    once cozulmeli; olumsuz cikarsa kimlikler degismek zorunda.",
        "    Tarama: python araclar/marka_tarama.py",
        "=" * 64,
        "",
    ]


def duman_notlari() -> list[str]:
    """Olumcul OLMAYAN kapanis gozlemleri: kapi degil, not.

    Yayini durdurmaz -- surec yasadi. Ama sessizce yutulmaz: tekrar ederse
    kaynagi aranmali.
    """
    if not _duman_notlari:
        return []
    return ["-- GUI kapanis notlari (yayini durdurmaz) --"] + \
           [f"   {s}" for s in _duman_notlari] + [""]


def _calisan_ornek_var_mi() -> bool:
    """Makinede calisan bir Interlimiter var mi? (yalniz TESPIT, kapatma yok)"""
    sonuc = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {EXE_ADI}", "/NH"],
                           capture_output=True, text=True, timeout=60)
    # Cikti yerellestirilmis: metni ayristirma, exe adinin GECIP gecmedigine bak
    return EXE_ADI.lower() in (sonuc.stdout or "").lower()


#: Sureci GERCEKTEN oldurenler: NTSTATUS "error" siddeti (0xC...). Ornek:
#: 0xC0000005 erisim ihlali, 0xC0000409 yigin tasmasi denetimi, 0xC00000FD yigin tasmasi.
OLUMCUL_KOD = re.compile(r"0x[cC][0-9a-fA-F]{7}")


def _cokme_boyutu() -> int:
    """`cokme.log`un boyutu (yoksa 0). Bu dosyaya faulthandler yaziyor."""
    try:
        return os.path.getsize(_cokme_yolu())
    except OSError:
        return 0


def _cokme_yolu() -> str:
    sys.path.insert(0, KOK)
    from interlimiter import yollar
    return yollar.COKME_DOSYASI


def _cokme_eki(onceki_boyut: int) -> str:
    """`cokme.log`a bu olcumde EKLENEN metin."""
    try:
        with open(_cokme_yolu(), encoding="utf-8", errors="replace") as d:
            d.seek(onceki_boyut)
            return d.read()
    except OSError:
        return ""


def _gui_duman_testi(exe: str) -> None:
    """GUI aciliyor mu ve ZORLAMASIZ kapatilinca cokme izi birakiyor mu?

    Talimat S8.2 madde 3 [M]: duman testinde kapatma zorlamasiz olmali.
    Sebep (CloakPaste, 30 Eylul 2026): duman testi `kill()` kullandigi icin
    kapanista her seferinde olan 0xC0000005 cokusu aylarca gorulmedi. Zorla
    oldurulmus bir surec her zaman "temiz" gorunur.

    Bizim `--surum` testimiz zaten oldurme kullanmiyor (program kendi cikiyor)
    ama GUI yolunu hic calistirmiyordu; bu kapi onu kapatiyor.

    Interlimiter TEPSI uygulamasi: pencereyi kapatmak programi bitirmez, tepsiye
    indirir. Bu yuzden "cikis kodu 0" yarisi burada sartsiz uygulanamaz --
    aranan sey, zorlamasiz kapatmanin **cokme izi birakmamasi**. Surec ayakta
    kalirsa kendi baslattigimiz PID ile kapatiliyor (S18: isimle kapatma yok).
    """
    # Tek ornek kilidi: makinede zaten bir Interlimiter calisiyorsa yeni surec
    # hemen cikar ve bu kapi "GUI acilir acilmaz kapandi" der -- yanlis alarm.
    # Sessizce atlamak yerine sebebi yaziliyor (bkz. butunluk_uyarisi).
    calisan = _calisan_ornek_var_mi()
    if calisan:
        _duman_sinanmadi.append(
            "GUI duman testi: makinede zaten bir Interlimiter calisiyordu "
            "(tek ornek kilidi). Kapatip derlemeyi tekrarlayin.")
        print("  ATLANDI: baska bir ornek calisiyor, GUI kapanisi sinanamadi")
        return

    once = _cokme_boyutu()
    surec = subprocess.Popen([exe])
    try:
        time.sleep(GUI_ACILIS_SN)
        if surec.poll() is not None:
            raise SystemExit(
                f"DURDU: GUI acilir acilmaz kapandi (cikis kodu {surec.returncode}). "
                "cokme.log'a bakin.")
        # Zorlamasiz kapatma: WM_CLOSE
        import ctypes, ctypes.wintypes
        _u32 = ctypes.windll.user32
        _qwins = []
        @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
        def _cb(hwnd, _):
            _p = ctypes.wintypes.DWORD()
            _u32.GetWindowThreadProcessId(hwnd, ctypes.byref(_p))
            if _p.value == surec.pid:
                _cls = ctypes.create_unicode_buffer(256)
                _u32.GetClassNameW(hwnd, _cls, 256)
                if "QWindow" in _cls.value:
                    _qwins.append(hwnd)
            return True
        _u32.EnumWindows(_cb, 0)
        if _qwins:
            for _h in _qwins:
                _u32.PostMessageW(_h, 0x0010, 0, 0)
        else:
            subprocess.run(["taskkill", "/PID", str(surec.pid)],
                           capture_output=True, timeout=30)
        time.sleep(GUI_KAPANIS_SN)
        cikti = surec.poll()
        if cikti is not None and cikti != 0:
            raise SystemExit(
                f"DURDU: zorlamasiz kapatmada cikis kodu {cikti} (0 olmaliydi)")
        durum = "cikti (kod 0)" if cikti == 0 else "tepside kaldi (beklenen)"
    finally:
        if surec.poll() is None:
            surec.kill()          # kendi baslattigimiz surec, temizlik
            surec.wait(timeout=30)
    ek = _cokme_eki(once)
    olumculler = OLUMCUL_KOD.findall(ek)
    if olumculler:
        raise SystemExit(
            f"DURDU: zorlamasiz kapanista OLUMCUL istisna: {', '.join(sorted(set(olumculler)))}. "
            f"cokme.log'a bakin ({_cokme_yolu()}).")
    if ek.strip():
        # ONEMLI: cokme.log'un BUYUMESI tek basina cokus demek DEGIL.
        # CPython faulthandler (Modules/faulthandler.c, faulthandler_ignore_exception)
        # 0x80000000 biti olan HER SEH istisnasini yazar ve
        # EXCEPTION_CONTINUE_SEARCH doner; yalnizca hata biti olmayanlari ve
        # 0xE06D7363 (MSC C++) / 0xE0434352 (CCR COM) kodlarini atlar. Yani COM'un
        # icinde yakalayip kod olarak dondurdugu bir birinci sans istisnasi
        # (ornek: 0x8001010D RPC_E_CANTCALLOUT_ININPUTSYNCCALL) da dosyaya duser
        # ve surec yasamaya devam eder. Olculdu: 30 Eylul 2026, kurulu 1.0.4,
        # dump dustu ve program yarim saat daha calisti.
        # Bu yuzden "buyudu" kapisi YANLIS ALARM olurdu; kapi olumcul koda bakiyor.
        _duman_notlari.append(
            "GUI kapanisinda olumcul olmayan istisna yazildi (0x8... HRESULT). "
            f"cokme.log: {_cokme_yolu()}")
        print("  NOT: cokme.log'a olumcul OLMAYAN istisna dustu (asagida)")
    print(f"  GUI acildi, zorlamasiz kapatildi: {durum}; olumcul istisna yok")


def _adim(metin: str) -> None:
    print(f"\n=== {metin} ", "=" * max(0, 60 - len(metin)), sep="")


def _onbellek_ortami() -> dict:
    """Derlemeyi URUNE OZEL onbellege baglayan ortam degiskenleri (S8.2 m.2 [M]).

    Nuitka'nin kendi onbellegi ve zig'in iki onbellegi ayri ayri ayarlanmali;
    yalniz `NUITKA_CACHE_DIR` vermek zig'i paylasilan klasorde birakiyor.
    """
    ortam = dict(os.environ)
    ortam["NUITKA_CACHE_DIR"] = ONBELLEK
    ortam["ZIG_GLOBAL_CACHE_DIR"] = os.path.join(ONBELLEK, "zig-g")
    ortam["ZIG_LOCAL_CACHE_DIR"] = os.path.join(ONBELLEK, "zig-l")
    return ortam


def _onbellegi_tohumla() -> None:
    """Indirilen araclari ozel onbellege BIR KEZ kopyala.

    `NUITKA_CACHE_DIR` degisince Nuitka'nin daha once indirdigi seyler de yeni
    klasorde aranmaya baslaniyor: `downloads/depends` (Dependency Walker) ve
    `downloads/pip` (zig derleyicisi). Bu makinede derleme tam burada durdu --
    Nuitka depends22_x64.zip'i indirmeye calisti ve adres cozulemedi.

    Ag varsa Nuitka bunlari kendisi indirir; burada yalnizca VARSA yerelden
    kopyalaniyor, yani internetsiz makinede de derleme yapilabiliyor.
    KOPYALANIYOR, paylasilmiyor: S8.2 m.2 [M] paylasilan onbellegin
    KULLANILMAMASINI istiyor ve kopya sonrasi derleme ona hic bakmiyor.
    Kopyalanan sey derlenmis nesne degil, ucuncu taraf arsivi -- zehirlenme
    riski tasiyan module-cache ve zig onbellekleri bastan bos basliyor.
    """
    hedef = os.path.join(ONBELLEK, "downloads")
    if os.path.isdir(hedef):
        return
    paylasilan = os.path.join(os.environ.get("LOCALAPPDATA", ""),
                              "Nuitka", "Nuitka", "Cache", "downloads")
    if not os.path.isdir(paylasilan):
        return          # ag varsa Nuitka kendisi indirir
    print("  indirilen araclar ozel onbellege kopyalaniyor (bir kez)")
    shutil.copytree(paylasilan, hedef)


def _kos(argumanlar: list[str], nerede: str = KOK) -> None:
    """Komutu calistirir; basarisiz olursa hatti DURDURUR (sessizce gecmez)."""
    print("  >", argumanlar[0], " ".join(argumanlar[1:])[:160])
    sonuc = subprocess.run(argumanlar, cwd=nerede, env=_onbellek_ortami())
    if sonuc.returncode != 0:
        raise SystemExit(f"DURDU: cikis kodu {sonuc.returncode}")


def _iscc() -> str:
    for yol in ISCC_ADAYLARI:
        if os.path.isfile(yol):
            return yol
    raise SystemExit("Inno Setup 6 (ISCC.exe) bulunamadi. https://jrsoftware.org/isdl.php")


def _yayin_engelleri() -> list[str]:
    """Yayin derlemesini engelleyen eksikler. Bos liste = yayinlanabilir."""
    engeller = []
    if urun_ayari.URUN is None or not urun_ayari.ETKINLESTIRME:
        engeller.append(
            "lisans acik anahtarlari bos (urun_ayari.URUN / ETKINLESTIRME) -- "
            "gelkansoft.com oturumu verecek; bu halde exe'de Pro kapali kalir")
    if not os.path.isfile(DERLEME_ANAHTARI):
        engeller.append(
            "ortak derleme anahtari yok (%USERPROFILE%\\.gelkansoft\\derleme_anahtari.pem) -- "
            "imzasiz exe yayinlanmaz (butunluk-imzasi.md S5)")
    return engeller


def imzala_ve_sina(exe: str) -> None:
    """Imzala -> urunun KENDI koduyla dogrula -> kurcalama testi.

    butunluk-imzasi.md S5 sirasi. Dogrulamanin urunun kendi koduyla yapilmasi
    bilincli: ayri bir dogrulayici yazilsaydi ikisi sessizce ayrisabilir ve
    "imzaladim" deyip programin kabul etmedigi bir exe yayinlanabilirdi.
    """
    _kos([sys.executable, os.path.join(ARACLAR, "imzala.py"), exe])

    # Kurcalama testi: KOPYADA tek bayt degistirilir, dogrulamanin REDDETTIGI
    # gosterilir. Asil exe'ye dokunulmaz.
    #
    # Kopya GECICI KLASORE aciliyor, exe'nin yanina DEGIL. Sebep: exe Nuitka'nin
    # dist agacinda duruyor ve gelkansoft.iss o agaci `recursesubdirs` ile
    # paketliyor. Kopya oraya acilsaydi ve `finally` calismasaydi (surec
    # oldurulur, AV handle tutar, elektrik gider) kurulum **bilerek bozulmus**
    # 15,8 MB'lik bir Interlimiter.exe kopyasi tasirdi.
    gecici = tempfile.mkdtemp(prefix="interlimiter-kurcalama-")
    kopya = os.path.join(gecici, os.path.basename(exe))
    try:
        shutil.copy2(exe, kopya)
        with open(kopya, "r+b") as d:
            yer = os.path.getsize(kopya) // 2   # ozete giren bolge (blok sonda)
            d.seek(yer)
            bayt = d.read(1)
            d.seek(yer)
            d.write(bytes([bayt[0] ^ 0xFF]))
        sonuc = subprocess.run(
            [sys.executable, os.path.join(ARACLAR, "imzala.py"), "--dogrula", kopya])
        if sonuc.returncode == 0:
            raise SystemExit(
                "DURDU: kurcalanmis exe dogrulamayi GECTI -- butunluk kontrolu ise yaramiyor")
        print("  kurcalama testi: tek bayt degisince dogrulama reddetti (dogru)")
    finally:
        shutil.rmtree(gecici, ignore_errors=True)


def _veri_dosyalari() -> list[str]:
    """Otomatik bulunmayan, eksikse program calismayan dosyalar."""
    import PySide6
    import pydivert

    bayraklar = []
    surucu = os.path.join(os.path.dirname(pydivert.__file__), "windivert_dll")
    for ad in ("WinDivert64.dll", "WinDivert64.sys"):
        kaynak = os.path.join(surucu, ad)
        if not os.path.isfile(kaynak):
            raise SystemExit(f"WinDivert dosyasi yok: {kaynak}")
        bayraklar.append(f"--include-data-files={kaynak}=pydivert/windivert_dll/{ad}")

    # Qt'nin kendi metinleri (Tamam/Iptal, dosya secici). Yalniz destekledigimiz
    # diller: hepsini koymak pakete gereksiz megabaytlar ekliyor.
    qt_ceviri = os.path.join(os.path.dirname(PySide6.__file__), "translations")
    for kod in DILLER:
        dosya = os.path.join(qt_ceviri, f"qtbase_{kod}.qm")
        if os.path.isfile(dosya):
            bayraklar.append(f"--include-data-files={dosya}=PySide6/translations/qtbase_{kod}.qm")
    return bayraklar


def derle(konsol: bool = False, temiz: bool = False) -> None:
    # Eskiden burada 1/7 "Surum kaynagi" adimi vardi: paket/surum_uret.py
    # PyInstaller'in VSVersionInfo bicimini uretiyordu. Nuitka surumu asagidaki
    # --file-version / --product-version bayraklarindan aliyor, o dosyayi
    # HICBIR YER okumuyordu; ureticisi, urettigi dosya ve testi silindi
    # (PyInstaller CLAUDE.md'de [M] ile yasak). Adim sayisi 7 -> 6.
    _adim("1/6  Nuitka --standalone")
    _onbellegi_tohumla()
    if temiz:
        # Onbellek URUNE OZEL (talimat S8.2 m.2 [M]); paylasilan
        # %LOCALAPPDATA%\Nuitka\Nuitka\Cache KULLANILMAZ. Temizlik de burada
        # yapiliyor: zig arka ucunun derledigi C nesneleri `module-cache`te
        # duruyor ve `build/nuitka`yi silmek ona dokunmuyor. Zehirlenirse
        # degismeyen moduller eski nesneyle kaliyor, taze exe acilista cokuyor.
        modul_onbellegi = os.path.join(ONBELLEK, "module-cache")
        if os.path.isdir(modul_onbellegi):
            print("  module-cache temizleniyor")
            shutil.rmtree(modul_onbellegi, ignore_errors=True)
    if temiz and os.path.isdir(NUITKA_CIKTI):
        # Yayin derlemesi BUTUN derleme klasorunu atar, yalniz .dist'i degil.
        # Sebep olculdu (29 Eylul 2026): bayat artimli onbellek, acilirken
        # SEGMENTATION FAULT veren bir exe uretti; kaynak saglamdi (ayni kaynak
        # temiz onbellekle sorunsuz derlendi, konsollu derleme de calisiyordu).
        # Duman testi yakaladi, ama yayin derlemesi bu kumara hic girmemeli.
        # Deneme derlemesi hizli kalsin diye orada temizlenmiyor.
        print("  onbellek temizleniyor (yayin derlemesi)")
        shutil.rmtree(NUITKA_CIKTI, ignore_errors=True)
    if os.path.isdir(DIST_KLASORU):
        shutil.rmtree(DIST_KLASORU)
    dortlu = SURUM + ".0"
    argumanlar = [
        sys.executable, "-m", "nuitka",
        "--standalone",
        "--assume-yes-for-downloads",
        "--enable-plugin=pyside6",
        # Arka planda calisan arayuz: konsol penceresi gorunmesin.
        #
        # KONSOL MODU BU ARAC ZINCIRINDE KIRILGAN -- iki kez carptik, ikisi de
        # olculdu (Nuitka 4.2.2 + Python 3.14.7, zig 0.16 backend):
        #   "disable" (27 Eylul 2026): uretilen exe acilirken cokuyor
        #       (0xC0000409 STATUS_STACK_BUFFER_OVERRUN, hatali modul ucrtbase.dll).
        #   "hide"    (29 Eylul 2026): once calisti, sonra ARALIKLI olarak
        #       segmentation fault vermeye basladi. Ayni kaynak, temiz onbellekle
        #       bile. Python basliyor, bir istisna olusuyor ve izi basilirken
        #       segfault geliyor ("Traceback (most recent call last):" satirindan
        #       sonrasi gelmiyor).
        # Ikisinde de ayni kaynak "force" ile SORUNSUZ derlenip calisiyor, yani
        # fark yalnizca konsol modu.
        # "attach": varsa ebeveyn konsoluna baglanir, yoksa konsol ACMAZ. Boylece
        # ne konsol yaratip gizleme dansi olur (hide), ne de ilk acilista konsol
        # parlamasi. Derleme hattinin duman testi bunu her derlemede dogruluyor;
        # kirilirsa 3/7'de durur.
        "--windows-console-mode=" + ("force" if konsol else os.environ.get(
            "INTERLIMITER_KONSOL_MODU", "attach")),
        "--windows-uac-admin",              # surucu ve guvenlik duvari icin yonetici sart
        f"--windows-icon-from-ico={os.path.join(KOK, 'paket', 'interlimiter.ico')}",
        f"--company-name={'Gelkansoft'}",
        f"--product-name={UYGULAMA_ADI}",
        f"--file-version={dortlu}",
        f"--product-version={dortlu}",
        # [M] S8.1: exe surum bilgisi dolu olacak; aciklama INGILIZCE tek cumle,
        # telif "Copyright (C) Gelkansoft" bicimi. Onceden ASCII'ye kirpilmis
        # Turkce bir cumle vardi ("Program basina internet hizi sinirlayici"):
        # bu alan Gorev Yoneticisi ve dosya ozelliklerinde dunyanin her yerinde
        # ayni gorunuyor, cevrilmiyor -- Ingilizce olmasi standardin karari.
        # Imzasiz bir exe'de kullanicinin gorebilecegi tek kimlik bilgisi bu.
        "--file-description=Per-application bandwidth limiter",
        "--copyright=Copyright (C) Gelkansoft",
        "--include-package=interlimiter",
        "--include-package-data=interlimiter",   # diller/*.json, simgeler/*.svg
        # Buyuk ama kullanmadigimiz moduller pakete girmesin
        "--nofollow-import-to=tkinter",
        "--nofollow-import-to=unittest",
        "--nofollow-import-to=pydoc",
        "--nofollow-import-to=doctest",
        f"--output-dir={NUITKA_CIKTI}",
        f"--output-filename={EXE_ADI}",
        os.path.join(KOK, "paket", "baslat.py"),
    ]
    argumanlar[-1:-1] = _veri_dosyalari()
    baslangic = time.time()
    _kos(argumanlar)
    print(f"  Nuitka suresi: {time.time() - baslangic:.0f} sn")

    exe = os.path.join(DIST_KLASORU, EXE_ADI)
    if not os.path.isfile(exe):
        raise SystemExit(f"exe uretilmedi: {exe}")

    _adim("2/6  Duman testi (exe acilip kapaniyor mu)")
    sonuc = subprocess.run([exe, "--surum"], capture_output=True, text=True, timeout=120)
    if sonuc.returncode != 0:
        raise SystemExit(f"DURDU: exe --surum cikis kodu {sonuc.returncode}\n{sonuc.stderr[:800]}")
    print(f"  exe acildi, cikis kodu 0 (bildirdigi surum: {sonuc.stdout.strip() or '(konsol kapali)'})")

    # Veri dosyalari gercekten girdi mi: eksikse program calisir ama metinsiz acilir
    for goreli in ("interlimiter/diller/tr.json",
                   "interlimiter/arayuz/gelkansoft_tema/simgeler/ic_fluent_search_20_regular.svg",
                   "pydivert/windivert_dll/WinDivert64.sys"):
        if not os.path.isfile(os.path.join(DIST_KLASORU, *goreli.split("/"))):
            raise SystemExit(f"DURDU: pakette eksik dosya: {goreli}")
    print("  veri dosyalari yerinde (diller, Fluent simgeler, WinDivert)")
    _gui_duman_testi(exe)

    _adim("3/6  Butunluk imzasi")
    if os.path.isfile(DERLEME_ANAHTARI):
        imzala_ve_sina(exe)
    else:
        # Yayin yolu bunu zaten reddeder; deneme derlemesi anahtarsiz makinede
        # de calisabilsin diye burada DURULMUYOR -- ama sessiz de kalinmiyor:
        # anahtarsiz derlemede butunluk hic sinanmiyor ve bunu soyleyen tek yer
        # burasi. Sessiz atlamak, "kapi var" sanip kapisiz paket cikarmak demekti.
        _butunluk_sinanmadi.append(
            "derleme anahtari yok (%USERPROFILE%\\.gelkansoft\\derleme_anahtari.pem)")
        print("  ATLANDI: derleme anahtari yok (yalniz deneme derlemesi)")

    _adim("4/6  Imzali exe hala aciliyor mu")
    sonuc = subprocess.run([exe, "--surum"], capture_output=True, text=True, timeout=120)
    if sonuc.returncode != 0:
        raise SystemExit(
            "DURDU: imza eklendikten sonra exe acilmiyor (cikis %d). "
            "butunluk-imzasi.md S6 deney 1: sona 76 bayt eklenince aciliyor mu?"
            % sonuc.returncode)
    print("  aciliyor, cikis kodu 0")

    # KRITIK: imzanin dosya uzerinde gecerli olmasi yetmiyor, CALISAN exe kendi
    # dosyasini bulup dogrulayabilmeli. 29 Eylul 2026'da tam burasi kacti: imza
    # gecerliydi ama Nuitka standalone'da sys.executable dist icindeki kurgusal
    # python.exe'yi gosteriyordu, dogrulama hep basarisizdi ve gecerli lisansla
    # bile Pro acilmiyordu. Artik exe'ye kendisi soruluyor.
    if os.path.isfile(DERLEME_ANAHTARI):
        sonuc = subprocess.run([exe, "--butunluk"], capture_output=True, text=True,
                               timeout=120)
        if sonuc.returncode != 0:
            raise SystemExit(
                "DURDU: imzali exe KENDI butunlugunu dogrulayamiyor (cikis %d, '%s'). "
                "Dosya uzerindeki imza gecerli olsa bile calisan surec kendi dosyasini "
                "bulamiyorsa Pro hicbir zaman acilmaz: butunluk.exe_yolu()'na bak."
                % (sonuc.returncode, sonuc.stdout.strip()))
        print("  exe kendi butunlugunu dogruladi: %s" % (sonuc.stdout.strip() or "tamam"))


def lisans_metni_uret() -> str:
    """Kurulumla giden THIRD-PARTY-LICENSES.md -- ORTAK ureticiyle (S8.3.2).

    Metinler elle yazilmaz: her dagitimin kendi paket bilgisinden (dist-info)
    aliniyor, LGPL-3.0 ve GPL-3.0 tam metinleri ureticinin yaninda duruyor.
    Onceden gonderdigimiz dosya 1.880 baytlik bir OZETTI ve LGPL'in tam metnini
    icermiyordu; LGPL dagitimla birlikte lisansin kopyasini istiyor.

    Lisans metnini bildirmeyen bir dagitim cikarsa uretici `LisansEksik` ile
    derlemeyi DURDURUR -- yayindan once fark edilmesi gereken bir eksik.
    """
    sys.path.insert(0, ARACLAR)
    from lisans.ucuncu_taraf import uret

    fluent = os.path.join(KOK, "interlimiter", "arayuz", "gelkansoft_tema",
                          "simgeler", "LICENSE-fluentui.txt")
    cikti = uret(
        UYGULAMA_ADI, SURUM,
        pathlib.Path(os.path.join(ARACLAR, "ucuncu-taraf-bilesenler.md")),
        ["PySide6", "shiboken6", "pydivert", "psutil", "Nuitka"],
        pathlib.Path(os.path.join(KOK, "build", "THIRD-PARTY-LICENSES.md")),
        ek_metinler={"Fluent UI System Icons (MIT)": pathlib.Path(fluent)},
    )
    print(f"  ucuncu taraf lisanslari: {os.path.getsize(cikti):,} B")
    return str(cikti)


def kurulum_uret(deneme: bool) -> str:
    _adim("5/6  Inno Setup")
    os.makedirs(CIKTI, exist_ok=True)
    lisanslar = lisans_metni_uret()
    cikti_adi = f"{UYGULAMA_ADI}-Setup-{SURUM}" + ("-deneme" if deneme else "")
    _kos([
        _iscc(),
        f"/DSurum={SURUM}",
        f"/DKaynak={DIST_KLASORU}",
        f"/DCiktiKlasoru={CIKTI}",
        f"/DCiktiAdi={cikti_adi}",
        f"/DLisanslar={lisanslar}",
        os.path.join(ARACLAR, "kurulum.iss"),
    ])
    return os.path.join(CIKTI, cikti_adi + ".exe")


def main() -> int:
    ayristirici = argparse.ArgumentParser(description="Interlimiter yayin hatti")
    ayristirici.add_argument("--deneme", action="store_true",
                             help="deneme derlemesi: imzalanmaz, yayinlanmaz")
    ayristirici.add_argument("--konsol", action="store_true",
                             help="TANI: konsollu derle, duman testinden sonra dur")
    secenekler = ayristirici.parse_args()

    if not secenekler.deneme:
        engeller = _yayin_engelleri()
        if engeller:
            print("YAYIN DERLEMESI REDDEDILDI. Eksikler:")
            for e in engeller:
                print("  -", e)
            print("\nDeneme derlemesi icin:  python araclar/derle.py --deneme")
            return 1

    # Yayin derlemesi onbellege guvenmez; deneme ve tani derlemeleri hizli kalir.
    # INTERLIMITER_TEMIZ=1: deneme derlemesinde de onbellekleri temizler.
    # Konsol modu / onbellek deneyleri icin; yayin yolu zaten temiz derliyor.
    derle(konsol=secenekler.konsol,
          temiz=(os.environ.get("INTERLIMITER_TEMIZ") == "1"
                 or not (secenekler.deneme or secenekler.konsol)))
    if secenekler.konsol:
        print()
        print("TANI derlemesi (konsollu): kurulum uretilmedi.")
        return 0
    kurulum = kurulum_uret(deneme=secenekler.deneme)

    _adim("6/6  SHA256")
    ozet = hashlib.sha256()
    with open(kurulum, "rb") as d:
        for parca in iter(lambda: d.read(1 << 20), b""):
            ozet.update(parca)
    boyut = os.path.getsize(kurulum)
    print(f"  {os.path.basename(kurulum)}")
    print(f"  {boyut:,} B")
    print(f"  SHA256 {ozet.hexdigest()}")
    print()
    for satir in butunluk_uyarisi():
        print(satir)
    for satir in duman_uyarisi():
        print(satir)
    for satir in duman_notlari():
        print(satir)
    for satir in marka_uyarisi():
        print(satir)
    if secenekler.deneme:
        print("DENEME derlemesi: yayinlanmaz.")
    else:
        # Authenticode AYRI bir is: bizim imzamiz kurcalamayi yakalar ama
        # SmartScreen uyarisini kaldirmaz (butunluk-imzasi.md giris).
        print("YAYIN derlemesi hazir. Not: Authenticode sertifikasi yok,")
        print("Windows SmartScreen ilk indirmede yine uyarir.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
