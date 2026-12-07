"""Tab sirasi gorsel siraya uyuyor mu? (talimat S5.14.4 "tam klavye")

Bu testin sebebi olculmus bir hata: `KuralDialog` Pro acikken Tab yukleme
satirindan dogrudan Uygula/Iptal dugmelerine atliyor, Kota ve Zamanlama gruplari
dugmelerden SONRA geliyordu. Sebep Qt'nin varsayilan sirasinin ebeveynlenme anina
bagli olmasi: iki grup `self` ile kurulunca zincire erken giriyor, duzene sonradan
eklenen dugmeler onlerine geciyordu.

Test QApplication gerektirir; ekran yoksa atlanir (ekran goruntusu almiyor, yalniz
odak zincirini okuyor -- offscreen cizim yasagi S5.15 ekran goruntulerine dair).
"""
import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt                                  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QWidget  # noqa: E402


@pytest.fixture(scope="module")
def app():
    mevcut = QApplication.instance()
    if mevcut is not None:
        yield mevcut
        return
    try:
        uygulama = QApplication([])
    except Exception as hata:                    # ekran yok
        pytest.skip(f"QApplication acilamadi: {hata}")
    yield uygulama


def _tab_alabilir(w: QWidget) -> bool:
    return bool(w.isVisible() and w.isEnabled() and (w.focusPolicy() & Qt.TabFocus))


def _gorsel_sira(kok: QWidget) -> list:
    """Once y, sonra x. 8 px tolerans: ayni satirdaki widgetlar birlikte."""
    bulunan = []
    for w in kok.findChildren(QWidget):
        if not _tab_alabilir(w):
            continue
        nokta = w.mapTo(kok, w.rect().topLeft())
        bulunan.append((nokta.y() // 8, nokta.x(), w))
    bulunan.sort(key=lambda t: (t[0], t[1]))
    return [w for _, _, w in bulunan]


def _tab_sirasi(kok: QWidget, ilk: QWidget, adet: int) -> list:
    """Gercek Tab sirasi.

    `nextInFocusChain` odaklanamayan widget'lari da dondurur (etiketler, gruplar),
    bu yuzden adim siniri odaklanabilir sayiya gore degil TUM cocuk sayisina gore
    verilir; yoksa zincirin sonundaki dugmeye ulasilamaz.
    """
    sira = [ilk]
    w = ilk
    for _ in range(len(kok.findChildren(QWidget)) * 2 + 10):
        w = w.nextInFocusChain()
        if w is ilk:
            break
        if w is not kok and _tab_alabilir(w) and w not in sira:
            sira.append(w)
            if len(sira) >= adet:
                break
    return sira


def _kural_dialog(pro_acik: bool):
    from interlimiter.arayuz.gorsel import uygulama_ikonu
    from interlimiter.arayuz.kural_dialog import KuralDialog

    return KuralDialog("deneme.exe", r"C:\deneme\deneme.exe", uygulama_ikonu(),
                       False, 512 * 1024, 0, None, None, 0, pro_acik)


@pytest.mark.parametrize("pro_acik", [False, True])
def test_kural_dialog_tab_sirasi_gorsel_sirayla_ayni(app, pro_acik):
    dialog = _kural_dialog(pro_acik)
    dialog.move(-4000, -4000)     # CLAUDE.md: test penceresi gorunur alanin disinda
    dialog.show()
    app.processEvents()
    try:
        gorsel = _gorsel_sira(dialog)
        assert gorsel, "odaklanabilir widget bulunamadi"
        gercek = _tab_sirasi(dialog, gorsel[0], len(gorsel))
        assert [id(w) for w in gercek] == [id(w) for w in gorsel], (
            "Tab sirasi gorsel siradan sapti:\n"
            + "\n".join(f"  {no}: gorsel={type(g).__name__} tab={type(t).__name__}"
                        for no, (g, t) in enumerate(zip(gorsel, gercek)))
        )
    finally:
        dialog.close()
        dialog.deleteLater()


def test_kota_ve_zamanlama_dugmelerden_once_geliyor(app):
    """Hatanin kendisi: gruplar Uygula/Iptal'den SONRA geliyordu."""
    dialog = _kural_dialog(True)
    dialog.move(-4000, -4000)
    dialog.show()
    app.processEvents()
    try:
        gorsel = _gorsel_sira(dialog)
        sira = _tab_sirasi(dialog, gorsel[0], len(gorsel))
        kutular = dialog.findChild(QDialogButtonBox)
        uygula = kutular.button(QDialogButtonBox.Ok)
        assert uygula in sira, "Uygula dugmesi Tab zincirinde yok"
        assert sira.index(dialog.kota_grubu.ac) < sira.index(uygula)
        assert sira.index(dialog.zamanlama_grubu.ac) < sira.index(uygula)
    finally:
        dialog.close()
        dialog.deleteLater()
