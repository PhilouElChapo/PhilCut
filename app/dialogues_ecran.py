"""1.4.82 : placer « l'écran dans l'image » : les quatre coins glissés sur une image du plan, la vidéo posée en aperçu."""
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QVBoxLayout, QWidget

from . import ecran_image as EI
from .langue import _
from .widgets import boutons_fr

NOMS = ("1", "2", "3", "4")


class ToileEcran(QWidget):
    def __init__(self, img_bgr, coins, media_img=None, ajuster="remplir"):
        super().__init__()
        self.img, self.coins, self.media, self.ajuster = img_bgr, list(coins), media_img, ajuster
        self.setMinimumSize(560, 340)
        self.prise = None
        self.maj()

    def _zone(self):
        h, w = self.img.shape[:2]
        k = min(self.width() / w, self.height() / h)
        return QRectF((self.width() - w * k) / 2, (self.height() - h * k) / 2, w * k, h * k)

    def _ecran(self, i):
        z = self._zone()
        return QPointF(z.x() + self.coins[2 * i] * z.width(), z.y() + self.coins[2 * i + 1] * z.height())

    def maj(self):
        h, w = self.img.shape[:2]
        rgb = self.img if self.media is None else EI.poser(self.img, self.media, self.coins, w, h, self.ajuster, 1.0)
        rgb = np.ascontiguousarray(rgb[..., ::-1])
        self.qimg = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        self.update()

    def paintEvent(self, _e):
        pt = QPainter(self)
        pt.setRenderHint(QPainter.Antialiasing)
        pt.fillRect(self.rect(), QColor("#202020"))
        pt.drawImage(self._zone(), self.qimg)
        poly = QPolygonF([self._ecran(i) for i in range(4)])
        pt.setPen(QPen(QColor("#ffd23f"), 2, Qt.DashLine))
        pt.drawPolygon(poly)
        for i in range(4):
            q = self._ecran(i)
            pt.setPen(QPen(QColor("#000000"), 3))
            pt.drawEllipse(q, 9, 9)
            pt.setPen(QPen(QColor("#ffd23f"), 2))
            pt.drawEllipse(q, 9, 9)
            pt.drawText(q + QPointF(12, -10), NOMS[i])

    def mousePressEvent(self, e):
        for i in range(4):
            if (self._ecran(i) - e.position()).manhattanLength() < 24:
                self.prise = i
                self.setCursor(Qt.ClosedHandCursor)
                return

    def mouseMoveEvent(self, e):
        if self.prise is None:
            ok = any((self._ecran(i) - e.position()).manhattanLength() < 24 for i in range(4))
            self.setCursor(Qt.OpenHandCursor if ok else Qt.ArrowCursor)
            return
        z = self._zone()
        x = max(0.0, min(1.0, (e.position().x() - z.x()) / z.width()))
        y = max(0.0, min(1.0, (e.position().y() - z.y()) / z.height()))
        self.coins[2 * self.prise], self.coins[2 * self.prise + 1] = round(x, 4), round(y, 4)
        self.maj()

    def mouseReleaseEvent(self, _e):
        self.prise = None
        self.setCursor(Qt.OpenHandCursor)


class DialoguePlacerEcran(QDialog):
    def __init__(self, parent, img_bgr, params, media_img=None):
        super().__init__(parent)
        self.setWindowTitle(_("Placer l'écran dans l'image"))
        v = QVBoxLayout(self)
        aide = QLabel(_("Glissez les quatre coins (1 en haut à gauche, puis dans le sens des aiguilles d'une montre) sur la zone qui "
                        "devient un écran : un mur, une fenêtre, une télévision, un panneau. La vidéo choisie s'y pose en aperçu. "
                        "Ensuite, « Suivre l'écran » le colle à la zone si la caméra bouge."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        h, w = img_bgr.shape[:2]
        k = min(1.0, 900.0 / max(w, 1))
        if k < 1:
            import cv2
            img_bgr = cv2.resize(img_bgr, (int(w * k), int(h * k)))
        self.toile = ToileEcran(img_bgr, EI.coins_de(params), media_img, params.get("ajuster") or "remplir")
        v.addWidget(self.toile, 1)
        bb = boutons_fr(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        self.resize(940, 640)

    def resultat(self):
        return {"coins": list(self.toile.coins)}
