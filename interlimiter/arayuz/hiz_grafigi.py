"""Secili uygulamanin son GRAFIK_ORNEK saniyesi. Ek bagimlilik yok, elle ciziliyor.

QtCharts kullanmadik: tek bir alan grafigi icin koca bir modulu yuklemek
gereksiz, ustelik tema uyumu icin yine elle mudahale gerekirdi.
"""
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QWidget

from ..ceviri import D
from . import bicim
from .gelkansoft_tema import etkin_belirtecler


def _renkler() -> tuple[QColor, QColor, QColor]:
    """(indirme, yukleme, izgara) -- etkin temanin belirteclerinden.

    Sabit renk YAZILMAZ (S5.15.6): bu deger eskiden #4c8dff / #f2a63b sabitiydi,
    ikisi de belirtec tablosunda yoktu ve koyu temada kontrasti olculmemisti.
    paintEvent her cizimde yeniden okur, boylece tema degisimi kendiliginden gelir.
    """
    b = etkin_belirtecler()
    return QColor(b.vurgu), QColor(b.uyari), QColor(b.cizgi)


class HizGrafigi(QWidget):
    def __init__(self, ebeveyn=None):
        super().__init__(ebeveyn)
        self.setMinimumHeight(140)
        self._veri: list[tuple[float, float]] = []
        self._baslik = ""

    def veri_ayarla(self, veri: list[tuple[float, float]], baslik: str = "") -> None:
        self._veri = veri
        self._baslik = baslik
        self.update()

    # --- cizim ---

    def _cizgi_yolu(self, degerler, en, boy, tavan, sol, ust):
        """Degerleri widget koordinatlarina tasiyan yol."""
        yol = QPainterPath()
        if len(degerler) < 2:
            return yol
        adim = en / (len(degerler) - 1)
        for i, deger in enumerate(degerler):
            x = sol + i * adim
            y = ust + boy - (deger / tavan) * boy
            if i == 0:
                yol.moveTo(QPointF(x, y))
            else:
                yol.lineTo(QPointF(x, y))
        return yol

    def _alan_doldur(self, boyaci, yol, en, boy, sol, ust, renk):
        if yol.elementCount() < 2:
            return
        alan = QPainterPath(yol)
        alan.lineTo(QPointF(sol + en, ust + boy))
        alan.lineTo(QPointF(sol, ust + boy))
        alan.closeSubpath()
        gecis = QLinearGradient(0, ust, 0, ust + boy)
        acik = QColor(renk)
        acik.setAlpha(90)
        gecis.setColorAt(0, acik)
        acik2 = QColor(renk)
        acik2.setAlpha(10)
        gecis.setColorAt(1, acik2)
        boyaci.fillPath(alan, gecis)

    def paintEvent(self, olay):  # noqa: N802 (Qt adlandirmasi)
        boyaci = QPainter(self)
        boyaci.setRenderHint(QPainter.Antialiasing)

        # Zemini ve kenarligi saran Kart ciziyor (bilesenler.Kart, S5.15.2):
        # burada tekrar doldurmak kartin yuvarlak kosesini koselendiriyordu.
        sol, ust = 12, 24
        en = max(self.width() - sol * 2, 10)
        boy = max(self.height() - ust - 20, 10)

        metin_renk = self.palette().text().color()
        indirme_renk, yukleme_renk, izgara_renk = _renkler()

        # Baslik: govde boyutunda (S5.15.2 pencerede en cok 3 yazi boyutu;
        # eskiden *0.95 ile govdeden kucuk dorduncu bir boyut uretiliyordu)
        boyaci.setPen(QPen(metin_renk))
        boyaci.drawText(sol, 16, self._baslik or D("grafik.secim_yok"))

        # Izgara
        boyaci.setPen(QPen(izgara_renk, 1))
        for i in range(5):
            y = ust + boy * i / 4
            boyaci.drawLine(int(sol), int(y), int(sol + en), int(y))

        if not self._veri:
            return

        indirmeler = [d for d, _ in self._veri]
        yuklemeler = [y for _, y in self._veri]
        tavan = max(max(indirmeler), max(yuklemeler), 1024.0) * 1.15

        for degerler, renk in ((indirmeler, indirme_renk), (yuklemeler, yukleme_renk)):
            yol = self._cizgi_yolu(degerler, en, boy, tavan, sol, ust)
            self._alan_doldur(boyaci, yol, en, boy, sol, ust, renk)
            boyaci.setPen(QPen(renk, 1.8))
            boyaci.drawPath(yol)

        # Tavan etiketi ve aciklama
        boyaci.setPen(QPen(metin_renk))
        boyaci.drawText(sol + 2, int(ust + 11), bicim.hiz_sifirli(tavan))

        alt = self.height() - 5
        boyaci.setPen(QPen(indirme_renk, 2))
        boyaci.drawLine(sol, alt - 4, sol + 14, alt - 4)
        boyaci.setPen(QPen(metin_renk))
        boyaci.drawText(sol + 20, alt, f"{D('tablo.indirme')}  {bicim.hiz_sifirli(indirmeler[-1])}")

        # Orantili konum: sabit 170px, dar pencerede indirme etiketinin ustune biniyordu
        orta = int(sol + en * 0.45)
        boyaci.setPen(QPen(yukleme_renk, 2))
        boyaci.drawLine(orta, alt - 4, orta + 14, alt - 4)
        boyaci.setPen(QPen(metin_renk))
        boyaci.drawText(orta + 20, alt, f"{D('tablo.yukleme')}  {bicim.hiz_sifirli(yuklemeler[-1])}")
