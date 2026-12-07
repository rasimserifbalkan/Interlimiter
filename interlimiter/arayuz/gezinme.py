"""Sol gezinme listesi (talimat S5.15.3).

"Ana pencere (3+ bolum): ustte menu cubugu; **solda gezinme listesi** (simge + metin,
secili oge vurgu acik zeminli); sagda icerik; altta durum cubugu."

Interlimiter'in ucuncu hedefi (Pro / Lisans sayfasi) eklenince sekme cubugu bu kalibi
karsilamaz oldu; sekmeler buraya tasindi.

**Renk burada YAZILMAZ.** Secili ogenin zemini Qt'nin `Highlight` palet rolunden gelir;
ortak tema o rolu `vurgu_acik` yapiyor (gelkansoft_tema/tema.py), yani S5.15.3'un
"vurgu acik zeminli" istegi kendiliginden karsilaniyor ve tema degisince dogru renge
donuyor. Buraya QSS yazmak o baglantiyi koparirdi.
"""
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QListWidget, QListWidgetItem

from .gelkansoft_tema import simge
from .gelkansoft_tema.belirtecler import BOSLUK_4, BOSLUK_8


class Gezinme(QListWidget):
    """Simge + metin ogelerinden olusan sol liste; secim degisince currentRowChanged."""

    GENISLIK = 176

    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        self.setFixedWidth(self.GENISLIK)
        self.setFrameShape(QListWidget.NoFrame)
        self.setIconSize(QSize(20, 20))
        self.setSpacing(BOSLUK_4)
        self.setContentsMargins(BOSLUK_8, BOSLUK_8, BOSLUK_8, BOSLUK_8)
        # Yatay kaydirma cubugu cikmasin: uzun ceviri metni kisaltilir
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setTextElideMode(Qt.ElideRight)
        self._simge_adlari: list[str] = []

    def ekle(self, simge_adi: str, metin: str, ipucu: str = "") -> int:
        """Bir hedef ekler, satir numarasini dondurur."""
        oge = QListWidgetItem(simge(simge_adi), metin, self)
        oge.setSizeHint(QSize(self.GENISLIK - BOSLUK_8, 34 - 2))
        if ipucu:
            oge.setToolTip(ipucu)
        # Ekran okuyucu icin: gorsel sira ile okunan sira ayni (S5.16.9)
        oge.setData(Qt.AccessibleTextRole, metin)
        self._simge_adlari.append(simge_adi)
        return self.count() - 1

    def oge_ayarla(self, satir: int, simge_adi: str, metin: str, ipucu: str = "") -> None:
        """Hedefin adi/simgesi degisebilir: Pro alininca "Pro" -> "Lisans" (S5.16.4a)."""
        oge = self.item(satir)
        if oge is None:
            return
        oge.setIcon(simge(simge_adi))
        oge.setText(metin)
        oge.setToolTip(ipucu)
        oge.setData(Qt.AccessibleTextRole, metin)
        self._simge_adlari[satir] = simge_adi

    def simgeleri_tazele(self) -> None:
        """Simgeler etkin metin renginde uretiliyor: tema degisince yenilenmeli."""
        for satir, ad in enumerate(self._simge_adlari):
            oge = self.item(satir)
            if oge is not None:
                oge.setIcon(simge(ad))
