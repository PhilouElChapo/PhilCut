"""1.4.75 : avant / après sur l'image elle-même (Philippe, 09/12 : « dans toute modif image il nous faut une photo avant après
avec la barre de déplacement qui montre, quand on la déplace, la modif » ; façon « Quick Compare » de Photoshop).

Un élément de scène (QGraphicsItem) posé au-dessus de l'image : la partie « avant » est dessinée d'un côté d'une barre que l'on
glisse à la souris ; modes gauche | droite, haut | bas, ou bascule (un clic montre l'un puis l'autre)."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QGraphicsItem

from .langue import _

MODES = (("gauche", _("Gauche | droite")), ("haut", _("Haut | bas")), ("bascule", _("Bascule (un clic)")))


class Comparaison(QGraphicsItem):
    def __init__(self):
        super().__init__()
        self.pix = None
        self.mode = "gauche"
        self.t = 0.5
        self.montrer_avant = True
        self.setZValue(30)
        self.setAcceptedMouseButtons(Qt.NoButton)          # la vue (Toile) transmet les glissements

    def regler(self, pix, mode=None):
        self.prepareGeometryChange()
        self.pix = pix
        if mode:
            self.mode = mode
        self.update()

    def boundingRect(self):
        if self.pix is None:
            return QRectF()
        return QRectF(0, 0, self.pix.width(), self.pix.height())

    def glisser(self, pos):
        """pos : point de la scène sous la souris."""
        if self.pix is None:
            return
        if self.mode == "bascule":
            return
        w, h = self.pix.width(), self.pix.height()
        self.t = max(0.0, min(1.0, (pos.x() / w) if self.mode == "gauche" else (pos.y() / h)))
        self.update()

    def basculer(self):
        self.montrer_avant = not self.montrer_avant
        self.update()

    def paint(self, p, _opt, _w=None):
        if self.pix is None:
            return
        w, h = self.pix.width(), self.pix.height()
        p.setRenderHint(QPainter.Antialiasing)
        echelle = p.worldTransform().m11() or 1.0
        f = QFont()
        f.setPixelSize(max(8, int(14 / echelle)))
        f.setBold(True)
        p.setFont(f)

        def etiquette(x, y, texte, droite=False):
            m = p.fontMetrics()
            tw, th = m.horizontalAdvance(texte) + 12 / echelle, m.height() + 6 / echelle
            r = QRectF(x - (tw if droite else 0), y, tw, th)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(0, 0, 0, 160)))
            p.drawRoundedRect(r, 4 / echelle, 4 / echelle)
            p.setPen(QColor("white"))
            p.drawText(r, Qt.AlignCenter, texte)
        marge = 10 / echelle
        if self.mode == "bascule":
            if self.montrer_avant:
                p.drawPixmap(0, 0, self.pix)
            etiquette(marge, marge, _("Avant") if self.montrer_avant else _("Après"))
            return
        if self.mode == "gauche":
            x = w * self.t
            p.drawPixmap(QRectF(0, 0, x, h), self.pix, QRectF(0, 0, x, h))
            a, b = QPointF(x, 0), QPointF(x, h)
        else:
            y = h * self.t
            p.drawPixmap(QRectF(0, 0, w, y), self.pix, QRectF(0, 0, w, y))
            a, b = QPointF(0, y), QPointF(w, y)
        for coul, larg in ((QColor(0, 0, 0, 170), 5), (QColor("white"), 2)):
            pen = QPen(coul, larg)
            pen.setCosmetic(True)
            p.setPen(pen)
            p.drawLine(a, b)
        c = (a + b) / 2
        r = 11 / echelle
        p.setPen(QPen(QColor(0, 0, 0, 170), 2 / echelle))
        p.setBrush(QBrush(QColor("white")))
        p.drawEllipse(c, r, r)
        p.setPen(QPen(QColor("#333"), 2 / echelle))
        if self.mode == "gauche":
            p.drawText(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), Qt.AlignCenter, "↔")
            etiquette(marge, marge, _("Avant"))
            etiquette(w - marge, marge, _("Après"), droite=True)
        else:
            p.drawText(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), Qt.AlignCenter, "↕")
            etiquette(marge, marge, _("Avant"))
            etiquette(marge, h - marge - 30 / echelle, _("Après"))
