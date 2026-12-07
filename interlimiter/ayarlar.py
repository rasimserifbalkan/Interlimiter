"""Yollar, sabitler ve varsayilanlar."""
import json
import os

from . import SAGLAYICI, SURUM, UYGULAMA_ADI  # noqa: F401  kimlik: __init__.py
from .yollar import AYARLAR_DOSYASI, veri_dizinini_hazirla


def surum_dortlu() -> tuple[int, int, int, int]:
    """Windows surum kaynagi 4 sayi ister; SURUM "x.y.z" ise sonuna 0 eklenir."""
    parcalar = [int(p) for p in SURUM.split(".")]
    while len(parcalar) < 4:
        parcalar.append(0)
    return tuple(parcalar[:4])


# Yollar yollar.py'de (talimat S3.1: tek yer).

# Guvenlik duvari kurallarimizi kendi kurallarimiz olarak taniyabilmek icin
FIREWALL_ONEK = f"{UYGULAMA_ADI} -"

# Gorev Zamanlayici gorev adi (Windows ile baslat)
GOREV_ADI = f"{UYGULAMA_ADI} Otomatik Baslat"

# --- Arayuz ---
GUNCELLEME_MS = 1000       # tablo tazeleme araligi
# Tepsi ipucu (`setToolTip`) en sik bu araliklarla yazilir. `setToolTip` ->
# Shell_NotifyIcon, yani kabuk/COM cagrisi; saniyede bir cagrilinca gunde ~86.400
# kez oluyordu ve bir tik pencereye gelen GIRDI-ESZAMANLI bir mesaja denk
# geldiginde cagri RPC_E_CANTCALLOUT_ININPUTSYNCCALL (0x8001010D) ile
# reddedilip faulthandler'a 2 KB'lik "Windows fatal exception" kaydi yazdiriyordu
# (olculdu: 30 Eylul 2026, kurulu 1.0.4, gunde 2 kez). Program cokmuyor ama
# cokme.log destege yanlis iz veriyor.
TEPSI_IPUCU_MS = 3000
GRAFIK_ORNEK = 60          # canli grafikte tutulan saniye sayisi

# --- Cekirdek ---
# FLOW_DELETED sonrasi portu haritada tutma suresi: kapanan baglantinin
# son FIN/ACK paketleri de dogru uygulamaya sayilsin diye.
AKIS_BEKLETME_SN = 5.0

# Token bucket kapasitesi: bu kadar saniyelik trafik birikebilir.
# Cok kucuk olursa hiz dalgalanir, cok buyuk olursa limit gec devreye girer.
KOVA_BURST_SN = 0.25

# Gecikme kuyrugunda en fazla kac paket beklesin. Asilirsa paket dusurulur
# (tikanikligi TCP'ye daha hizli bildirir, bellegi de korur).
MAKS_KUYRUK_PAKET = 2000

# Bir paket en fazla bu kadar bekletilir; daha uzunsa kuyruga alinmaz, dusurulur.
# Amac gecikmeyi sinirlamak (bufferbloat): sinirsiz kuyruk dusuk limitlerde
# saniyelerce bekleme uretiyordu. Cok dar tutmak da zararli: 0.25 sn'de 50 KB/sn
# indirmede 20 sn'de 110-180 paket dustu, TCP geri cekildi ve kova bos kaldi
# (hedefin %4-27 alti). 0.5 sn'de dusme yariya indi, sapma %-3..+1'e geldi.
MAKS_GECIKME_SN = 0.5

# WinDivert kernel kuyrugu: varsayilandan buyuk tutuyoruz ki Python bir an
# takilirsa paket dusmesin.
KUYRUK_UZUNLUK = 8192
KUYRUK_SURE_MS = 2048

# Sifir / None = limitsiz
LIMITSIZ = 0


def ayarlari_oku() -> dict:
    """Tercihler. Dosya yoksa (ilk calistirma) ya da bozuksa bos sozluk.

    Burada hata yutmuyoruz: tercih dosyasinin olmamasi normal, bozuk olmasi da
    uygulamayi durdurmamali -- varsayilanlarla acilip kullanici tercihini
    yeniden kaydedebilir.
    """
    try:
        with open(AYARLAR_DOSYASI, encoding="utf-8") as dosya:
            veri = json.load(dosya)
    except (OSError, ValueError):
        return {}
    return veri if isinstance(veri, dict) else {}


def ayar_yaz(anahtar: str, deger) -> None:
    """Tek ayari kaydet. Atomik yazma: yarim dosya kalmasin."""
    veri = ayarlari_oku()
    veri[anahtar] = deger
    veri_dizinini_hazirla()
    gecici = AYARLAR_DOSYASI + ".yeni"
    with open(gecici, "w", encoding="utf-8") as dosya:
        json.dump(veri, dosya, ensure_ascii=False, indent=2)
    os.replace(gecici, AYARLAR_DOSYASI)



