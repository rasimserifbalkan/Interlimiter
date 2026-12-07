"""Windows ile baslat: Gorev Zamanlayici'da oturum acilisinda calisan gorev.

Kayit defteri Run anahtari kullanilamaz, cunku yonetici yetkisi gerekiyor ve
Run anahtarindan baslayan uygulama UAC istemiyle karsilasir. Gorev Zamanlayici
'/rl highest' ile UAC istemeden yonetici olarak baslatabiliyor.
"""
import os
import subprocess
import sys

from .. import ayarlar, butunluk, gunluk
from ..ceviri import D

_PENCERESIZ = 0x08000000


def _schtasks(*argumanlar: str, kod_uyarisi: bool = True) -> tuple[int, str]:
    """kod_uyarisi=False: sifirdan farkli cikis kodu BEKLENEN bir cevap demek.

    `/query` gorev yokken 1 donuyor ve bu, otomatik baslatmayi acmamis her
    kullanicinin NORMAL durumu. Uyari yazilirsa gunluk sahte uyariyla doluyor:
    olculdu (30 Eylul 2026, kullanicinin makinesinde) -- 719 satirlik gunlugun
    131 satiri bu tek satirdi. Gercek uyarilar arasinda kaybolmasin diye
    susturuldu; istisna yolu susturulmuyor (orada gercekten bir sey bozuk).
    """
    try:
        sonuc = subprocess.run(
            ["schtasks", *argumanlar],
            capture_output=True,
            # stdin=DEVNULL SART: konsolsuz surecte (kurulum "runhidden" ile
            # calistiriyor, exe de --windows-console-mode=attach ile konsol
            # ACMIYOR) devralinan stdin tutamaci GECERSIZ oluyor ve subprocess
            # OSError win=6 ERROR_INVALID_HANDLE / errno=9 EBADF ile patliyor.
            # 30 Eylul 2026'da kurulu surumde olculdu: kurulum sirasinda
            # "--baslangici-kur" tam bu yuzden sessizce basarisizdi.
            stdin=subprocess.DEVNULL,
            text=True,
            errors="replace",
            creationflags=_PENCERESIZ,
            timeout=20,
        )
        if sonuc.returncode != 0 and kod_uyarisi:
            # Yalniz alt komut ve cikis kodu: argumanlar gorev adini ve exe
            # yolunu tasiyor, gunluge girmez
            gunluk.g().warning("gorev alt=%s kod=%s", argumanlar[0], sonuc.returncode)
        return sonuc.returncode, (sonuc.stdout or "") + (sonuc.stderr or "")
    except (OSError, subprocess.SubprocessError) as e:
        # KOD da yaziliyor: "istisna=OSError" tek basina teshis ettirmiyordu
        # (30 Eylul 2026, kurulu surumde her acilista bu satir dusuyordu ve
        # sebebi bilinmiyordu). winerror/errno kullanici icerigi degil, teknik
        # kod -- S5.6'ya uygun. Komut adi da yaziliyor cunku "schtasks bulunamadi"
        # ile "schtasks basarisiz" ayri sorunlar.
        gunluk.g().warning("gorev alt=%s istisna=%s win=%s errno=%s",
                           argumanlar[0], type(e).__name__,
                           getattr(e, "winerror", "-"), getattr(e, "errno", "-"))
        return 1, str(e)


def _baslatma_komutu() -> str:
    """Gorevin calistiracagi komut.

    Derlenmis halde exe'nin KENDISI, kaynaktan calisirken konsol penceresi
    acmayan pythonw.exe ile main modulu.

    Burada iki hata ust uste duruyordu (30 Eylul 2026, kullanici bildirdi):
      1. `getattr(sys, "frozen", False)` -- PyInstaller kalintisi ve CLAUDE.md'de
         [M] ile yasak. Nuitka'da HEP False oldugu icin kurulu programda gorev,
         gelistirme makinesinin kaynak yoluna (`cmd /c cd /d D:\\Projects\\...`)
         isaret eden bir komutla kuruluyordu: kullanicinin makinesinde o yol yok,
         "Windows ile baslat" sessizce calismiyordu.
      2. Duzeltilirken `sys.executable` kullanilsaydi is yine bozuk kalirdi:
         Nuitka `--standalone` onu dist icindeki KURGUSAL bir python.exe'ye
         ayarliyor (bkz. butunluk.exe_yolu). Calisan surecin gercek yolu
         isletim sisteminden alinmali.
    """
    if butunluk.derlenmis_mi():
        return f'"{butunluk.exe_yolu()}"'

    pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    yorumlayici = pythonw if os.path.isfile(pythonw) else sys.executable
    return f'"{yorumlayici}" -m interlimiter.main'


def acik_mi() -> bool:
    # Gorev yoksa kod 1 gelir; bu bir hata degil, "kapali" cevabidir.
    kod, _ = _schtasks("/query", "/tn", ayarlar.GOREV_ADI, kod_uyarisi=False)
    return kod == 0


def ac() -> tuple[bool, str]:
    komut = _baslatma_komutu()
    proje_koku = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

    # Kaynaktan calisirken calisma dizini onemli: -m interlimiter.main paketi
    # bulabilsin diye gorevi bir sarmalayiciyla baslatiyoruz.
    if not butunluk.derlenmis_mi():
        komut = f'cmd /c cd /d "{proje_koku}" && {komut}'

    kod, cikti = _schtasks(
        "/create", "/tn", ayarlar.GOREV_ADI, "/tr", komut,
        "/sc", "onlogon", "/rl", "highest", "/f",
    )
    if kod != 0:
        return False, D("baslangic.olusturulamadi", ayrinti=cikti.strip())
    return True, D("baslangic.acildi")


def kapat() -> tuple[bool, str]:
    # Cikti yerellestirilmis oldugu icin "gorev yoktu" ile "silinemedi" ayrimini
    # metinden degil, once varliga bakarak yapiyoruz.
    if not acik_mi():
        return True, D("baslangic.zaten_kapali")
    kod, cikti = _schtasks("/delete", "/tn", ayarlar.GOREV_ADI, "/f")
    if kod != 0:
        return False, D("baslangic.silinemedi", ayrinti=cikti.strip())
    return True, D("baslangic.kapatildi")
