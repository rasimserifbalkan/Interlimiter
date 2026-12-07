# Limit ve engelleme

## Hız limiti

Kural penceresinde indirme ve yükleme için ayrı limit yazılır. Birim seçilebilir:
KB/sn, MB/sn ya da Mbit/sn. İnternet hızınız genelde Mbit/sn ile anlatılır.

**Limit nasıl çalışır:** paketler düşürülmez, **geciktirilir**. Düşen paket TCP'yi geri
çektiği için hız hedefin altına inerdi.

**Bilmeniz gereken sınırlar:**

- Gerçek hız hedefin etrafında **%5–10** dalgalanır.
- İndirme limiti **dolaylıdır**: veri zaten geldikten sonra yavaşlatılır.
- QUIC kullanan programlarda (tarayıcılar) fren daha kabadır.
- Yaklaşık **121 Mbit/sn** üstünde paketlere yetişilemez.

## Engelleme

**İnterneti kes**, programa güvenlik duvarı kuralı yazar. Kural Windows'ta kalır: program
kapalıyken ve bilgisayar yeniden başladıktan sonra da geçerlidir.

Windows sistem klasöründeki bir programı engellemeden önce uyarı çıkar. Örneğin
`svchost.exe` engellenirse DNS çalışmaz ve bilgisayarın **tüm interneti kesilir**.

## Engellenemeyenler

- Dosya yolu alınamayan sistem süreçleri.
- `ping` (ICMP'yi Windows çekirdeği gönderiyor, program üzerinden geçmiyor).
