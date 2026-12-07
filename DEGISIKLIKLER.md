# Interlimiter — değişiklikler

Sürümün tek kaynağı `interlimiter/__init__.py` → `SURUM`. Yayınlanan her sürüm
kendi klasörüne konur; **aynı adrese farklı dosya konmaz** (indirme önbelleği
yüzünden kullanıcıda sayfadaki SHA256 ile inen dosya tutmaz).

## Yayınlanmamış (1.0.6 adayı)

- **Pro kararı artık tek bir noktadan verilmiyor (Katman 3).** Önceden kota,
  zamanlama ve profil uygulaması yalnız arayüzün sorduğu `kullanilabilir()`
  cevabına güveniyordu; o tek satırı `return True` yapmak **üç Pro özelliğini
  birden** açıyordu. Artık her özellik modülü eylem anında kendi kontrolünü
  yapıyor ve **ikinci bağımsız bir kanıt** arıyor: lisans belgesinin imzası
  ortak istemciyle yeniden doğrulanıyor ve belgenin bu bilgisayara yazıldığı
  kontrol ediliyor. Tasarım: `tasks/katman3-tasarim.md`.
  **Dürüst sınır:** bu, bir yamanın iki ayrı yeri değiştirmesini gerektirir;
  kararlı bir saldırganı **durdurmaz**, yalnız işini uzatır. "Kırılmaz" vaadi yok.
  Kullanıcıya etkisi yok: ücretsiz sürüm hiçbir koşulda kilitlenmiyor, Pro
  reddedilirse kullanıcının kuralları olduğu gibi çalışmaya devam ediyor ve
  profil dosyası silinmiyor. Ölçüldü: eylem anı maliyeti **tikin %0,30'u**
  (bütçe %1); paket döngüsüne hiç girmiyor (karar yolu 1,4 µs, 99 µs bütçesinin
  %1'i — değişmedi).

## 1.0.5 — 2 Ekim 2026

Günlük ve kabuk çağrısı düzeltmesi, derleme hattına iki yeni kapı ve iki yeni
araç. **Ürünün görünen davranışı değişmiyor**, yeni özellik yok.

**Paket:** `Interlimiter-Setup-1.0.5.exe` · 25.910.616 B ·
SHA256 `0fd8202e64379623fdfb7312f0b70e7479c97e0011ed006aaa70acdf776cfc48`
**Kaynak anlık görüntüsü:** `interlimiter-1.0.5-kaynak.zip` · 389 dosya ·
3.662.501 B · SHA256 `5452738cf0b78ceef70d2b507d495656ac42a0be869907cb4cc60ce0034521b4`
(bu sürümün kaynağına bütün olarak dönme noktası; 1.0.6 kodu bundan sonra başladı)

- **Tepsi ipucu artık seyrek yazılıyor.** İpucu canlı hız gösterdiği için her
  saniye değişiyordu ve her seferinde `Shell_NotifyIcon` (kabuk/COM) çağrılıyordu
  — günde ~86.400 çağrı. Bir çağrı, pencereye gelen girdi-eşzamanlı bir mesajın
  işlenmesine denk geldiğinde Windows çağrıyı `0x8001010D` ile reddediyor ve
  Python `cokme.log`'a 2 KB'lik "Windows fatal exception" kaydı yazıyordu.
  **Program çökmüyordu** (o saniye ipucu güncellenmiyor, hepsi bu) ama destek
  günlüğe bakınca çökme sanabilirdi. Ölçüldü: 30 Eylül 2026, kurulu 1.0.4,
  günde 2 kayıt. Artık ipucu yalnız değiştiğinde ve en sık 3 saniyede bir
  yazılıyor; aralık dolmadan gelen değişiklik erteleniyor ve son değer
  kaybolmuyor.
  **Kanıtın sınırı:** ölçülen şey tetikleyici çağrıların **%87–100 azalması**
  (15 saniyede 15 çağrı → boşta 0, trafik varken 2). Kayıtların tamamen
  kesildiği **kısa koşuyla kanıtlanmadı** — bu istisna rastlantıya bağlı
  (1.0.4'te ~11 saatte 3 kayıt), yani kısa pencerede sayılamaz. Yayından sonra
  kurulu 1.0.5'te 24 saatlik birikim ölçülecek.
- **Marka ön tarama aracı** (`araclar/marka_tarama.py`). Ürün adı için yazım
  varyantlarını üretir, anahtarsız sorgulanabilen kaynakları tarar (Microsoft
  Store, alan adı tescili, PyPI, npm, GitHub, crates.io, NuGet) ve sonucu
  `tasks/marka-taramasi.md`'ye yazar. **Marka kontrolü değildir:** resmî
  siciller (TÜRKPATENT, EUIPO, USPTO) otomasyona kapalı olduğu için araç
  yalnızca hazır arama bağlantısı üretir; kararı insan verir ve `proje.md`'ye
  tarihiyle yazar. Yazılmadıkça araç sıfırdan farklı çıkış kodu döner ve yayın
  derlemesinin sonunda uyarı basılır (derleme durmaz).
- **Kaynak anlık görüntüsü aracı** (`araclar/kaynak_anlik.py`). Bu depo bir sürüm
  kontrolü kullanmıyor; yayınlanan bir sürümün kaynağına bütün olarak
  dönebilmek için `python araclar/kaynak_anlik.py <sürüm>` tek bir zip yazıyor
  (üretilen ve indirilen her şey hariç) ve SHA256'sını veriyor. Bir sonraki
  sürümün kodu, bu zip ve SHA yazılmadan başlamıyor.
- Derleme hattına **GUI kapanış kapısı** eklendi: paket GUI'siyle açılıyor mu,
  zorlamasız kapatmada (zorla öldürme **yok**) ölümcül bir istisna bırakıyor mu.
  Zorla öldürülen bir süreç her zaman "temiz" göründüğü için bu kapı olmadan
  kapanıştaki bir çöküş fark edilmezdi.

## 1.0.4 — 30 Eylül 2026

Kullanıcının bildirdiği iki hatanın düzeltmesi, tanılama ve ortak modül
yükseltmeleri. **Yeni özellik yok** (tepsideki Pro satırı dışında).

**Düzeltmeler — ikisi de kullanıcıya görünüyordu**

- **"Windows ile başlat" kurulu programda hiç çalışmıyordu.** İki hata üst
  üsteydi: (1) derlenmişlik kontrolü PyInstaller'ın özniteliğine bakıyordu,
  Nuitka'da hep yanlış sonuç veriyordu ve görev **geliştirme makinesinin kaynak
  yoluna** işaret eden bir komutla kuruluyordu; (2) çalışan sürecin yolu
  `sys.executable`'dan alınsaydı da yanlış olurdu (Nuitka orada var olmayan bir
  yol gösteriyor). Artık yol işletim sisteminden alınıyor.
- **Konsolsuz süreçte dış komutlar patlıyordu** (`schtasks`, `netsh`):
  devralınan stdin tutamacı geçersiz oluyor ve komut `OSError win=6 / errno=9`
  ile başarısız oluyordu. Bu yalnız "Windows ile başlat"ı değil, **kaldırma
  sırasındaki güvenlik duvarı temizliğini** de vuruyordu — kaldırdıktan sonra
  engellediğiniz programlar engelli kalabilirdi. Düzeltildi ve gerçek kuralla
  uçtan uca sınandı.

**Tanılama — "program kendi kapandı" artık ayırt edilebiliyor**

- Yakalanmamış istisnalar (ana thread ve işçi thread'leri) yığın iziyle günlüğe.
  İşçi thread'inde patlayan istisna eskiden hiçbir yere yazılmıyordu.
- Python'un yakalayamadığı çöküşler ayrı `cokme.log` dosyasına.
- Her çıkış yolu sebebini yazıyor. Günlükte çıkış satırı yoksa program temiz
  kapanmamış demektir.
- Dış komut hataları artık kodlarıyla yazılıyor.
- **Günlükteki sahte uyarı kaldırıldı.** "Windows ile başlat" açık mı diye
  bakarken görev yoksa `schtasks` 1 döndürüyor ve bu bir uyarı olarak
  yazılıyordu — oysa görev olmaması, otomatik başlatmayı açmamış **her**
  kullanıcının normal durumu. Ölçüldü: 719 satırlık bir günlüğün 131 satırı bu
  tek cümleydi. Gerçek uyarılar arasında kaybolmasın diye susturuldu; komutun
  kendisi patlarsa uyarı yine yazılıyor.

**Lisans — saati ileri kaçan kullanıcı artık kilitlenmiyor**

- Başarılı etkinleştirme/yenilemede "son görülen zaman" sunucunun imzaladığı
  değere **yazılıyor** (önceden yalnız ileri gidiyordu). BIOS pili biten ya da
  saati yanlış ayarlanmış bir bilgisayarda bu değer geleceğe kaçıyor ve saat
  düzeltilse bile Pro **bir daha açılmıyordu**. Protokol gereği değer aşağı da
  inebilmeli; saati ileri almak kimseye bir şey kazandırmadığı için bu koruma
  zayıflatmıyor.

**Tek tık etkinleştirme**

- Anahtar e-postasındaki bağa tıklayınca Interlimiter açılıyor ve **Lisans
  sayfası anahtar dolu geliyor**. Etkinleştirmeyi siz başlatıyorsunuz: program
  kendiliğinden etkinleştirmez, çünkü bu bağı başka bir site de tetikleyebilir.
  Geçersiz bağ sessizce yok sayılır, hata penceresi açılmaz.
- Program zaten açıksa bağ çalışan pencereye iletilir, ikinci kopya kalmaz.
- Günlüğe anahtar yazılmaz.
- Bağ programı yönetici yetkisiyle açtığı için Windows onay isteyebilir; bu istem
  Interlimiter çalışmaya başlamadan önce gelir, engellenemez. Yardım metninde
  yazılı.

**Etkinleştirme sunucuya ulaşamıyordu**

- Ortak lisans istemcisi v1.1.1: istek `User-Agent` başlığı taşımıyordu ve
  sunucunun önündeki bot koruması isteği **HTTP 403** ile geri çeviriyordu.
  Kullanıcı tarafında bu "sunucuya ulaşılamadı" olarak görünüyordu, yani
  **hiçbir anahtar etkinleştirilemiyordu**. Ölçüldü: başlık yokken 403, varken
  200. Hata neden geç bulundu — istemci HTTP kodunu hiçbir yere yazmıyordu;
  v1.1.1 artık kodu günlüğe yazıyor (yalnız kodu, anahtarı değil).

**Arayüz**

- Tepsi menüsünde **"Pro'yu al"** satırı (Pro'da "Lisans: Pro"). Kullanıcı menüyü
  kendi açıyor; bildirim ya da balon tetiklemiyor.
- Durum çubuğundaki "Ücretsiz" etiketi tıklanabilir, Pro sayfasını açıyor.
- Ortak tema v1.2.1: koyu temada onay kutusu çerçeveleri **görünür** oldu
  (önceden neredeyse görünmezdi).

**Paketleme ve uyum**

- Üçüncü taraf lisans metni üreticisi güncellendi: sahip olmadığımız Qt ticari
  lisansının metni artık kuruluma girmiyor.
- Exe sürüm bilgisi standarda uyduruldu (İngilizce açıklama, telif biçimi).
- Derleme ürüne özel önbellek kullanıyor; paylaşılan önbellek birden fazla ürün
  derlenen makinede bozuk exe üretebiliyordu.

## 1.0.3 — 29 Eylül 2026

Lisans uyumu ve veri dayanıklılığı düzeltmesi. **Yeni özellik yok.**

- **Üçüncü taraf lisans metni artık TAM.** Kurulumla giden
  `THIRD-PARTY-LICENSES.md` bir özetti (1.880 bayt) ve LGPL'in tam metnini
  içermiyordu; LGPL dağıtımla birlikte lisansın kopyasını istiyor. Metin artık
  ortak üreticiyle her derlemede paketlerin kendi bilgisinden toplanıyor
  (~145 KB, LGPL-3.0 ve GPL-3.0 tam metinleri dahil).
- **Ayarlar, kurallar, profiller ve kota sayaçları temiz olmayan kapanışta
  kaybolabiliyordu.** Dosyalar geçici dosyaya yazılıp `os.replace` ile
  taşınıyordu; bu yeniden adlandırmayı atomik yapar ama içeriği diske indirmez.
  Elektrik kesintisi ya da zorla yeniden başlatmada dizin girdisi yeni dosyayı
  gösterirken içerik boş kalabiliyordu — `kurallar.json` için bu bütün
  kuralların kaybı demekti. Artık taşımadan önce `fsync` yapılıyor.
- Profil dosyası okunamadığında günlüğe **boyut ve sınıf** yazılıyor (içerik
  değil: profil adları kullanıcı verisidir).

## 1.0.2 — 29 Eylül 2026

Kod incelemesi turunun kalanı. **Yeni özellik yok**, görünen davranış aynı.

**Düzeltmeler**

- **Lisans durumu saniyede iki kez baştan hesaplanıyordu** (kayıt defteri + dosya
  okuma + lisanslı kullanıcıda iki Ed25519 doğrulaması, arayüz thread'inde
  ~19 ms/sn). Artık önbellekli; anahtar girildiğinde, lisans bırakıldığında ve
  dosya yazıldığında hemen tazeleniyor, ayrıca 60 saniyede bir kendiliğinden.
  Ölçüm: ~19 ms/sn → ~0,19 ms/sn.
- **Açılışta bütünlük doğrulaması arayüz thread'ini ~190 ms bekletiyordu.**
  Dilim kopyalama kaldırıldı (~85 ms) ve hesap açılış işçisine alındı.
- **Makine kimliği okunamayan makinede günlük doluyordu**: uyarı saniyede iki kez
  yazılıyor, 3 MB'lik günlük halkası birkaç saatte siliniyordu. Artık süreç
  başına bir kez.
- **Tek örnek kilidi ikinci örneği kaçırabiliyordu**: Win32 son hata kodu
  `use_last_error` olmadan okunuyordu. İki motorun aynı paketler için yarışması
  sessiz hız ve sayım bozulması demekti.
- Durum çubuğundaki "Ücretsiz" etiketi artık **tıklanabilir** (§5.16.4);
  tıklayınca Pro sayfası açılıyor. Kendiliğinden hiçbir şey açılmıyor.

**Temizlik**

- PyInstaller'dan kalan ölü üçlü silindi (`paket/surum_uret.py`,
  `paket/surum_bilgisi.txt` ve testi). Sürüm bilgisi zaten Nuitka bayraklarından
  geliyordu; derleme 7 adımdan **6**'ya indi.
- Kullanılmayan `ozellikler.derlenmis_mi()` kopyası kaldırıldı.
- Ortak kurulum şablonu **v1.0.1**'e yükseltildi (üçüncü taraf lisans metnini
  zorunlu tutuyor; Interlimiter zaten gönderiyordu).

## 1.0.1 — 29 Eylül 2026

Düzeltme sürümü. 1.0.0'dan sonra bulunan hatalar ve ortak tema yükseltmesi.
**Yeni özellik yok**, ayarlar ve kurallar olduğu gibi korunur.

**Düzeltmeler**

- **Kural sayımı yanlıştı.** Yalnız kotası olan (limiti ve engeli olmayan) bir
  kural özet kutusunda ve durum çubuğunda sayılmıyordu: üç kural varken kutu
  "2" gösteriyordu. Sayım kuralı netleşti — kutu depodaki kural sayısını,
  durum çubuğu etkiye göre kırılımı (`N limit · N engel · N kota`) gösteriyor.
  Engelli kuralda limit ve kota uygulanmadığı için kırılımda sayılmıyor.
- **Derleme hattı:** kurcalama testinin bozuk kopyası artık geçici klasörde
  üretiliyor. Önceden kurulum paketinin ağacının içinde oluşuyordu; temizlik
  çalışmazsa pakete bilerek bozulmuş bir exe kopyası girebilirdi.
- **Derleme hattı:** imzalama anahtarı yoksa bütünlük kapısı sessizce
  atlanıyordu. Artık çıktının sonunda büyük harfle uyarıyor.
- **`--butunluk` tanılama bayrağı yan etkisizdi diye belgelenmişti ama değildi:**
  başarısızlıkta günlüğü kuruyor, dolayısıyla `%ProgramData%\Interlimiter\`
  klasörünü açıyordu. Artık günlüğe hiç dokunmuyor.

**Görünüm**

- Ortak Gelkansoft teması **v1.1.0**'a yükseltildi. Ekle / Kural / Kuralı kaldır /
  Temizle eylemleri artık simgeli (önceki sürümde ortak temada bu simgeler yoktu
  ve eksik simgenin yerel çizilmesi standartça yasak).

**Paketleme**

- Windows konsol modu `hide` → `attach`. `hide` ile üretilen exe bu araç
  zincirinde aralıklı olarak açılışta çöküyordu (segmentation fault).
  Bilinen kusur: `attach` ile PowerShell'de `& Interlimiter.exe --surum` boş
  dönüyor; boru üzerinden (`cmd`, bash, betikler) doğru çalışıyor.
- Yayın derlemesi artık derleme önbelleğini temizden başlatıyor.

## 1.0.0 — 29 Eylül 2026

İlk yayın.

- Program başına indirme/yükleme hız limiti ve tam internet engelleme
  (engel güvenlik duvarına yazılır, yeniden başlatmadan sonra da sürer).
- Canlı hız tablosu, hız grafiği, bağlantı paneli, kurallar sayfası, profiller.
- Pro: kota, zamanlama, profiller, aşım uyarıları.
- Ayarlar penceresi, yerleşik yardım (8 konu, TR + EN), ilk açılış tanıtımı.
- Arayüz TR + EN tam; diğer diller İngilizceye düşer.
- Exe bütünlük imzası (Ed25519) ve Inno Setup kurulumu.
