# Interlimiter — third-party components

Bu dosya, kurulumla giden `THIRD-PARTY-LICENSES.md`'nin **tablo** kismidir.
Tam lisans metinleri ona ortak uretici (`araclar/lisans/ucuncu_taraf.py`)
tarafindan her derlemede eklenir; elle yazilmaz. Uretici tabloyu
"| Component |" satirindan itibaren aliyor, bu yuzden ustteki aciklama
kurulan dosyaya girmez.

Yeni bir bagimlilik eklenirse: once lisansi kontrol edilir (LGPL dinamik kalir,
GPL yok), sonra buraya bir satir ve `derle.py`'deki `dagitimlar` listesine adi
eklenir. Lisans metnini bildirmeyen dagitim yayin derlemesini DURDURUR.

| Component | Version | License | Source |
|---|---|---|---|
| Qt / PySide6 | 6.11.2 | LGPL-3.0 (dynamically linked) | https://www.qt.io/ |
| shiboken6 | 6.11.2 | LGPL-3.0 (dynamically linked) | https://www.qt.io/ |
| WinDivert | 2.2 | LGPL-3.0 or GPL-2.0 (shared driver, not modified) | https://reqrypt.org/windivert.html |
| PyDivert | 3.1.3 | LGPL-3.0 (dynamically linked) | https://github.com/ffalcinelli/pydivert |
| psutil | 7.2.2 | BSD-3-Clause | https://github.com/giampaolo/psutil |
| Nuitka | 4.2.2 | Apache-2.0 (build tool; runtime parts bundled) | https://nuitka.net/ |
| Python | 3.14 | PSF License | https://www.python.org/ |
| Fluent UI System Icons | — | MIT | https://github.com/microsoft/fluentui-system-icons |

**LGPL bileşenler dinamik bağlanır ve kendi sürümlerinizle değiştirilebilir.**
Nasıl yapılacağını öğrenmek için support@gelkansoft.com adresine yazın.
WinDivert paylaşılan bir sürücüdür: Interlimiter kaldırılırken **silinmez**,
başka programlar da kullanıyor olabilir.
