# Interlimiter — fikir ve pazar

> Bu dosya **şartname değildir** (talimat §3.1). Ne yapılacağını `tasks/todo.md`,
> nasıl çalışılacağını `CLAUDE.md`, Ücretsiz/Pro kararını `satis/surumler.md` tutar.
> Burada **neden** yaptığımız yazar.

## Problem

Windows, bir programın internet hızını sınırlamak için yerleşik bir yol sunmuyor.
Güvenlik duvarı ya hep ya hiç: bir programın internetini kesersiniz ama
"yavaşlat" diyemezsiniz.

İnsanların yaşadığı somut durumlar:

- Oyun oynarken arka planda güncelleme inmesi pingi bozuyor.
- Bulut yedekleme yükleme bandını doldurunca görüntülü görüşme donuyor.
- Sınırlı bağlantıda hangi programın ne kadar harcadığı görünmüyor.

## Çözüm

Program başına indirme/yükleme limiti ve tam engelleme. Limit paketleri **düşürmeden
geciktirerek** uygulanır — düşen paket TCP'yi geri çekiyor ve hız hedefin altına
iniyor (ölçüldü).

## Kime

Windows kullanan, tek bilgisayarında bant genişliğini yönetmek isteyen son kullanıcı.
Kurumsal ağ yöneticisi **hedef değil**: o pazar yönetim paneli, çoklu makine ve
raporlama istiyor; bizim tasarımımız tek makineye göre.

## Pazarda ne var (27 Eylül 2026 araştırması, kaynaklı)

| Ürün | Ücretsiz sürümü ne yapar | Ücretli |
|---|---|---|
| NetLimiter 5 | **Monitor**: yalnız izleme, hız sınırlama **yok** | Abonelik, tam sürüm ≈ 30 USD / 2 yıl |
| NetBalancer | Kayıtsız sürüm "yalnız izleme; öncelik ve kural desteklemez" | 49,95 USD |
| GlassWire | İzleme var ama **geçmiş 24 saate** kırpılmış | 2,99 USD/ay (yıllık) |
| SoftPerfect Bandwidth Manager | Ücretsiz sürüm yok, 30 gün deneme | 49 USD tek cihaz |

Kaynaklar `satis/surumler.md` §4'te tek tek yazılı.

**Boşluk:** dördünün hiçbiri **program başına hız sınırlamayı ücretsiz vermiyor.**
İkisi izlemeyi ücretsiz veriyor, biri geçmişi kırpıyor, biri yalnız süreli deneme.

## Konumlanma

Ücretsiz sürüm çekirdek işi **sınırsız** yapar; Pro bir otomasyon katmanıdır
(kota, zamanlama, profiller, aşım uyarıları). Gerekçe ve karar `satis/surumler.md`.

Bu tercih bilinçli: rakiplerin ücretsiz sürümleri kırpılmış deneme gibi duruyor.
Bizimki tek başına işe yarayınca "ücretsizken bile öneririm" diyebilecek bir kullanıcı
kitlesi oluşuyor. Bedeli de açık — Pro'nun tek satış gücü otomasyon katmanı olmak
zorunda kalıyor.

## Fiyat

**14,99 USD tek seferlik**, lansman ilk üç ay 9,99. Alan 30–50 USD (ya da abonelik);
tek seferlik 14,99 hepsinin altında. Ayrıntı ve Paddle kesintisi hesabı
`satis/surumler.md` §5.

## Teknik riskler ve deney sonuçları

Talimat §2.2: riskli teknik varsayımlar **önce küçük bir deneyle** ölçülür.
Betikler ve ham çıktılar `deney/` klasöründe; her biri yeniden koşulabilir.

| Risk | Deney | Sonuç |
|---|---|---|
| Çekirdek sürücüsü gerekiyor (WinDivert), yönetici yetkisi şart | — | Kabul edildi; kurulum `PrivilegesRequired=admin` |
| Token bucket hedef hızı tutmaz | `deney/01` | Sapma **%0,6'nın altında**; sapma şekillendiriciden gelmiyor |
| Python paket döngüsü gigabit hatta yetişmez | `deney/02` | Karar yolu 1,4 µs; döngünün tamamı ~99 µs → **~121 Mbit/sn** tavan |
| Sıcak yola log eklenirse ürün bozulur | `deney/02` | Açık dosya handler'ı paket başına **+46,9 µs** (döngüde +%47) |
| `MAKS_GECIKME_SN` yanlış seçilirse hız hedefin altına iner | `deney/03` | 0,25 → %28,6 düşen, 0,5 → %23,1, 1,0 → %12 ama kuyruk 712 pakete çıkıyor |
| Antivirüs yanlış pozitifi (WinDivert paketleyen uygulamalar sık işaretlenir) | — | **Ölçülmedi.** İmzasız ilk sürümde beklenen; Authenticode kararı beklemede |

## Yasal

Üçüncü taraf bileşenlerin tam listesi `araclar/ucuncu-taraf-lisanslar.txt`
(kuruluma giriyor). Özeti:

- **WinDivert** LGPL v3 / GPL v2 çift lisans, **PyDivert** ve **Qt/PySide6** LGPL v3
  → hepsi **dinamik bağlanıyor**, kapalı kaynak dağıtım bu yolla mümkün. Bildirim
  yükümlülüğü lisans dosyasıyla, değiştirilebilirlik yükümlülüğü dinamik bağlama ve
  destek adresiyle karşılanıyor. **GPL'li bileşen birleştirilmiyor.**
- **psutil** BSD 3-Clause, **Fluent UI System Icons** MIT, **Python** PSF.
- LGPL yorumu nihai hukuki görüş değil; ticari satış açılmadan önce bir avukata
  doğrulatılacak (`tasks/todo.md` "karar bekliyor").
- **Kişisel veri:** ürün hiçbir kullanım verisini dışarı göndermiyor. Sunucuya giden
  tek şey lisans anahtarı + site kodu + makine özeti (`lisansvekoruma.md`).

## Ad

"NetLimiter" Locktime Software'in ticari markası; ilk adımız (`PyNetLimiter`) onu
içeriyordu ve satışa çıkamazdı. **Interlimiter** seçildi: iki heceli, TR ve EN'de aynı
okunuyor, ne yaptığını anlatıyor. Depo adı tarihsel olarak `netlimiter` kaldı —
gelkansoft.com'daki ürün klasörü bu yüzden `Interlimiter-netlimiter`.

**Marka kontrolü durumu:** "NetLimiter" markasının Locktime Software'e ait olduğu
doğrulandı ve ad bu yüzden değişti. "Interlimiter" için TÜRKPATENT / EUIPO benzerlik
araması **henüz yapılmadı** — satış açılmadan önce yapılacak bekleyen karar
(`tasks/todo.md`). Alan adı da seçilmedi; ürün sayfası şimdilik gelkansoft.com altında.

## Dürüst olmamız gereken sınırlar

Pazarlama metni bunlarla çelişemez (CLAUDE.md [M]):

- İndirme limiti **dolaylıdır**, gerçek hız hedefin etrafında %5–10 dalgalanır.
- Yaklaşık **121 Mbit/sn** üstünde paketlere yetişilemiyor.
- `ping` engellenemiyor (ICMP'yi çekirdek gönderiyor).
- Yolu alınamayan sistem süreçlerine kural yazılamıyor.
- Öncelik (QoS) **yok**; yalnız limit ve engelleme var.
- "Kırılmaz" vaadi yok: koruma katmanları sıradan kopyalamayı zorlaştırır, kararlı
  birini durdurmaz.

## Karar geçmişi

| Tarih | Karar |
|---|---|
| 2026-09 | Ad değişikliği: PyNetLimiter → Interlimiter (marka riski) |
| 2026-09-27 | Ücretsiz/Pro tablosu ve fiyat onaylandı; ödeme Paddle |
| 2026-09-27 | Ücretsizde sayısal sınır **yok** (önceki "2 uygulama" önerisi geri çekildi) |
| 2026-09-28 | Çeviri TR + EN tam, diğer diller İngilizceye düşer (standart §5.11 buna göre güncellendi) |
| 2026-09-28 | Profiller ayrı dosyada anlık görüntü olarak tutuldu; `kurallar.json` şeması değişmedi |
