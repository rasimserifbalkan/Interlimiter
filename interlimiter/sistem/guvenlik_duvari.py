"""Windows Guvenlik Duvari sarmalayicisi: program bazli internet engeli.

Engeli guvenlik duvarina yaziyoruz cunku uygulamamiz kapaliyken de surmesi,
yeniden baslatmadan sonra da kalmasi gerekiyor. Kendi kurallarimizi
FIREWALL_ONEK ile isaretliyoruz ki sayabilelim ve temizleyebilelim.

netsh ciktisi yerellestirilmis (Turkce Windows'ta alan adlari Turkce), bu yuzden
cikti AYRISTIRILMIYOR: varlik sinamasi cikis koduyla, listeleme ise kendi
onekimizi deger tarafinda arayarak yapiliyor.
"""
import hashlib
import os
import subprocess

from .. import ayarlar, gunluk, yollar
from ..ceviri import D

_PENCERESIZ = 0x08000000  # CREATE_NO_WINDOW: konsol penceresi acilmasin


def _netsh(*argumanlar: str) -> tuple[int, str]:
    try:
        sonuc = subprocess.run(
            ["netsh", "advfirewall", "firewall", *argumanlar],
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
        if sonuc.returncode != 0:
            # Yalniz alt komut ve cikis kodu: argumanlar kural adini, kural adi
            # da exe yolunu tasiyor -- gunluge kullanici icerigi girmez
            gunluk.g().warning("fw alt=%s kod=%s", argumanlar[0], sonuc.returncode)
        return sonuc.returncode, (sonuc.stdout or "") + (sonuc.stderr or "")
    except (OSError, subprocess.SubprocessError) as e:
        gunluk.g().warning("fw alt=%s istisna=%s win=%s errno=%s",
                           argumanlar[0], type(e).__name__,
                           getattr(e, "winerror", "-"), getattr(e, "errno", "-"))
        return 1, str(e)


def kural_adi(exe_yolu: str) -> str:
    """Ayni isimli farkli exe'ler cakismasin diye yola gore kisa hash ekliyoruz."""
    ozet = hashlib.sha1(yollar.yol_anahtari(exe_yolu).encode("utf-8")).hexdigest()[:8]
    return f"{ayarlar.FIREWALL_ONEK} {os.path.basename(exe_yolu)} [{ozet}]"


def sistem_dosyasi_mi(exe_yolu: str) -> bool:
    """Windows klasoru altinda mi.

    Buradaki bir exe'yi engellemek makinenin tum internetini kesebilir:
    ornegin DNS istemcisi svchost.exe icinde calisir ve svchost'un yolu
    alinabildigi icin tek tikla engellenebiliyordu. Arayuz engellemeden once
    bununla uyarir.
    """
    windows = os.environ.get("SystemRoot", r"C:\Windows")
    return yollar.yol_anahtari(exe_yolu).startswith(yollar.yol_anahtari(windows) + os.sep)


def engelli_mi(exe_yolu: str) -> bool:
    kod, _ = _netsh("show", "rule", f"name={kural_adi(exe_yolu)}")
    return kod == 0


def engelle(exe_yolu: str, etkin: bool = True) -> tuple[bool, str]:
    """Giden ve gelen trafigi engelle. Zaten engelliyse dokunmaz.

    etkin=False: kural yazilir ama devre disi. Engeller ana salterden
    duraklatilmisken eklenen kural da duraklatilmis olsun diye.
    """
    if not os.path.isfile(exe_yolu):
        return False, D("fw.dosya_yok", yol=exe_yolu)
    if engelli_mi(exe_yolu):
        return True, D("fw.engellendi")

    ad = kural_adi(exe_yolu)
    for yon in ("out", "in"):
        kod, cikti = _netsh(
            "add", "rule", f"name={ad}", f"dir={yon}", "action=block",
            f"program={exe_yolu}", f"enable={'yes' if etkin else 'no'}",
        )
        if kod != 0:
            kaldir(exe_yolu)  # yarim kalmis kurali birakma
            yon_adi = "giden" if yon == "out" else "gelen"
            return False, D("fw.eklenemedi", yon=yon_adi, ayrinti=cikti.strip())
    return True, D("fw.engellendi")


def kaldir(exe_yolu: str) -> tuple[bool, str]:
    """Bu uygulamaya ait kurallari sil. Kural yoksa da basarili sayilir.

    "Kural yoktu" ile "silinemedi" ayrimini cikti metninden yapmiyoruz: netsh
    yerellestirilmis konusur (Turkce Windows'ta "eslesen kural yok" yazar) ve
    ASCII karsilastirma tutmaz. Onun yerine once varligina bakiyoruz.
    """
    if not engelli_mi(exe_yolu):
        return True, "Engel zaten yok."
    kod, cikti = _netsh("delete", "rule", f"name={kural_adi(exe_yolu)}")
    if kod != 0:
        return False, D("fw.silinemedi", ayrinti=cikti.strip())
    return True, D("fw.acildi")


def bizim_kurallarimiz() -> list[str]:
    """Guvenlik duvarindaki kendi kurallarimizin adlari.

    Kayit dosyasi kaybolsa bile artik kural birakmamak icin gerekli. Cikti
    yerellestirilmis oldugundan alan adina degil, kendi onekimizin gectigi
    satirlara bakiyoruz.
    """
    kod, cikti = _netsh("show", "rule", "name=all")
    if kod != 0:
        return []
    adlar = []
    for satir in cikti.splitlines():
        if ayarlar.FIREWALL_ONEK in satir and ":" in satir:
            ad = satir.split(":", 1)[1].strip()
            if ad.startswith(ayarlar.FIREWALL_ONEK) and ad not in adlar:
                adlar.append(ad)
    return adlar


def hepsini_etkinlestir(etkin: bool) -> tuple[int, str | None]:
    """Kendi kurallarimizi silmeden ac/kapa. (islenen_kural, hata) doner.

    Silip yeniden yazmak yerine devre disi birakiyoruz: kullanicinin kurallari
    ve hangi programa hangi engeli koydugu korunur, geri almak tek tik olur.
    """
    islenen = 0
    for ad in bizim_kurallarimiz():
        kod, cikti = _netsh("set", "rule", f"name={ad}", "new",
                            f"enable={'yes' if etkin else 'no'}")
        if kod != 0:
            return islenen, cikti.strip()
        islenen += 1
    return islenen, None


def hepsini_temizle() -> int:
    """Kendi kurallarimizin tamamini sil, silinen kural adedini dondur."""
    silinen = 0
    for ad in bizim_kurallarimiz():
        kod, _ = _netsh("delete", "rule", f"name={ad}")
        if kod == 0:
            silinen += 1
    return silinen
