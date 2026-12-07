; Interlimiter kurulum programi.
;
; Bu dosya YALNIZ urunun kimligini ve urune ozgu temizligi tanimlar. Dil, surum
; kontrolu, guncelleme, kapatma, "verileri de sil mi?" ve kaldirma davranisi ortak
; sablondan gelir (araclar\gelkansoft.iss -- talimat S8.3). Sablon DEGISTIRILMEZ;
; yeni surum gelince yalniz o dosya gelkansoft.com'dan yeniden kopyalanir.
;
; Derleme: araclar\derle.py cagirir --
;   ISCC.exe /DSurum=<surum> /DKaynak=<nuitka .dist klasoru> araclar\kurulum.iss

#define UrunAdi "Interlimiter"
#define UrunExe "Interlimiter.exe"
; AppId ILK YAZIMLA BIREBIR kalir (sondaki tek kapama parantezi dahil). Degisirse
; guncelleme eski kurulumu bulamaz ve yan yana iki kopya olusur. 27 Eylul 2026'da
; uretildi, bir daha uretilmez.
#define AppId "{{51192629-564F-4760-ADAA-9FB7F2C6D7B4}"
#define SiteKodu "interlimiter"
; Bilgisayara kurulum: WinDivert surucusu yuklenir ve sistem geneli guvenlik duvari
; kurali yazilir, ikisi de yonetici ister (S8.3.1). Veri %ProgramData%\Interlimiter.
#define KurulumTuru "bilgisayar"
; "Windows ile baslat" programin kendi yontemiyle: zamanlanmis gorev
; ("Interlimiter Otomatik Baslat"), cunku program yonetici yetkisiyle acilmali.
#define Baslangic "program"
; Ucuncu taraf lisans metni ARTIK URETILIYOR: derle.py ortak ureticiyle
; (araclar\lisans\) tam lisans metinlerini toplayip /DLisanslar=<yol> veriyor.
; Asagidaki varsayilan yalnizca ISCC elle calistirilirsa devreye girer; o zaman
; da tabloyu gonderiyoruz, tam metinsiz bir kurulum cikmasin diye degil --
; ortak sablon v1.0.1 Lisanslar tanimsizsa zaten #error veriyor.
#ifndef Lisanslar
  #define Lisanslar "ucuncu-taraf-bilesenler.md"
#endif
; Tek tik etkinlestirme (S5.16.5 [M]): anahtar e-postasindaki bag
; gelkansoft-interlimiter:// semasiyla programi acar ve Lisans penceresi anahtar
; DOLU gelir. Program bagi isliyor (lisans_istemcisi 1.1.0 baglanti_anahtari +
; main._baglanti_anahtari), o yuzden sema kaydi yaziliyor; kaldirmada siliniyor.
; Program KENDILIGINDEN etkinlestirmez -- baska bir site de bu semayi tetikleyebilir.
#define EtkinlestirmeBagi "var"
#define Simge "..\paket\interlimiter.ico"

#include "gelkansoft.iss"
[UninstallRun]
; DIKKAT: yukaridaki bolum basligi #include'dan HEMEN sonra gelmeli, arada bos satir
; disinda bir sey olmamali. Sablonun son bolumu [Code] (Pascal) oldugu icin, basliktan
; once yazilan ";" satirlari Pascal kodu sayiliyor ve derleyici "'BEGIN' expected"
; diyor (olculdu, 27 Eylul 2026 -- once tam bu hataya dusuldu).
; ---------------------------------------------------------------- urune ozgu temizlik
;
; Kaldirirken programin guvenlik duvarina yazdigi kurallar KALMAMALI: kalirsa
; kullanicinin o programlarinin interneti kapali kalir ve geri acacak arayuz de
; silinmis olur. Kurallarin adi dinamik ("Interlimiter - <exe> [<ozet>]"), o yuzden
; netsh'e tek ad verilemiyor; programin kendisi kendi onekli kurallari sayip siliyor.
; Kullanicinin kendi kurallarina DOKUNULMAZ ("Interlimiter - oneksiz kurala dokunma").
;
; WinDivert surucusu PAYLASILAN bilesendir: silinmez.
; Zamanlanmis gorev sablonun --baslangici-kaldir cagrisiyla zaten kaldiriliyor.
Filename: "{app}\{#UrunExe}"; Parameters: "--kurallari-temizle"; \
    Flags: runhidden waituntilterminated; RunOnceId: "KurallariTemizle"
