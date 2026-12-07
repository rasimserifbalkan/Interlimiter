# Sorun giderme

## "Sürücü yüklenemedi" diyor

Interlimiter ağ sürücüsü olarak WinDivert kullanır. Genelde iki sebebi olur:

- **Yönetici yetkisi yok.** Programı yönetici olarak çalıştırın.
- **Antivirüs engelledi.** WinDivert'i paketleyen programlar sık işaretlenir; antivirüs
  ayarlarından izin vermeniz gerekebilir.

## Limit koydum ama hız düşmedi

- İndirme limiti **dolaylıdır**: veri geldikten sonra yavaşlatılır, sapma %5–10 olur.
- Tarayıcılar QUIC kullanır; orada fren daha kabadır.
- Yaklaşık **121 Mbit/sn** üstünde paketlere yetişilemez.
- **Limitler açık** şalterinin kapalı olmadığından emin olun.

## Engelledim ama program hâlâ bağlanıyor

- `ping` engellenemez: ICMP'yi Windows çekirdeği gönderir.
- Dosya yolu alınamayan sistem süreçlerine güvenlik duvarı kuralı yazılamaz.
- **Engeller açık** şalteri kapalı olabilir.

## Kuralı sildim ama internet hâlâ kapalı

Güvenlik duvarında elle eklenmiş başka bir kural olabilir. Interlimiter yalnızca kendi
yazdığı (`Interlimiter -` ile başlayan) kuralları yönetir, başkalarına dokunmaz.

## Destek

Yardım → **Destek için log klasörünü aç** ile günlük dosyasına ulaşabilirsiniz. Günlükte
kişisel bilginiz yoktur. Yardım → Destek iste ile bize yazın.
