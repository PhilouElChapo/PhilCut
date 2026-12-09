"""1.4.74 : placer le projecteur d'un plan (source, cible, cible 2) en glissant sur une image du plan, avec l'aperçu du faisceau."""
import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QVBoxLayout, QWidget

from . import effets as E, generateurs as G
from .langue import _
from .widgets import boutons_fr

MARGE = 0.3          # la source peut être hors de l'image (jusqu'à 30 % de chaque côté)


class Toile(QWidget):
    change = Signal()

    def __init__(self, img_bgr, p):
        super().__init__()
        self.img, self.p = img_bgr, p
        self.setMinimumSize(640, 420)
        self.prise = None
        self.bruit = G._bruit_fumee(img_bgr.shape[1], img_bgr.shape[0], 11)
        self.maj()

    def poignees(self):
        g = lambda k, d: float(self.p.get(k, d) if self.p.get(k) is not None else d)
        out = [("source", g("source_x", 0.15), g("source_y", -0.1), _("Source")), ("cible", g("cible_x", 0.5), g("cible_y", 0.65), _("Cible"))]
        if self.p.get("mouvement") == "balayage":
            out.append(("cible2", g("cible2_x", 0.75), g("cible2_y", 0.65), _("Cible 2")))
        return out

    def _zone(self):
        h, w = self.img.shape[:2]
        tot_w, tot_h = w * (1 + 2 * MARGE), h * (1 + 2 * MARGE)
        k = min(self.width() / tot_w, self.height() / tot_h)
        ox, oy = (self.width() - tot_w * k) / 2 + w * MARGE * k, (self.height() - tot_h * k) / 2 + h * MARGE * k
        return QRectF(ox, oy, w * k, h * k)

    def _vers_ecran(self, x, y):
        z = self._zone()
        return QPointF(z.x() + x * z.width(), z.y() + y * z.height())

    def _vers_norm(self, pos):
        z = self._zone()
        return (pos.x() - z.x()) / z.width(), (pos.y() - z.y()) / z.height()

    def maj(self):
        h, w = self.img.shape[:2]
        sx, sy, cx, cy = E.positions_projecteur(self.p, 1.0)(0.0)
        c = str(self.p.get("couleur") or "#fff2d0").lstrip("#")
        try:
            coul = tuple(int(c[k:k + 2], 16) for k in (0, 2, 4))
        except ValueError:
            coul = (255, 242, 208)
        lum = G.projecteur_image(w, h, sx * w, sy * h, cx * w, cy * h, coul, float(self.p.get("force", 0.8)),
                                 float(self.p.get("largeur", 0.18)), float(self.p.get("fumee", 0.6)),
                                 float(self.p.get("assombrir", 0.35)), self.bruit)
        a = lum[..., 3:4].astype(np.float32) / 255.0
        rgb = (self.img.astype(np.float32) * (1 - a) + lum[..., :3].astype(np.float32) * a).clip(0, 255).astype(np.uint8)
        rgb = np.ascontiguousarray(rgb[..., ::-1])
        self.qimg = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        self.update()

    def paintEvent(self, _e):
        pt = QPainter(self)
        pt.setRenderHint(QPainter.Antialiasing)
        pt.fillRect(self.rect(), QColor("#202020"))
        pt.drawImage(self._zone(), self.qimg)
        for cle, x, y, nom in self.poignees():
            q = self._vers_ecran(x, y)
            pt.setPen(QPen(QColor("#000000"), 3))
            pt.drawEllipse(q, 9, 9)
            pt.setPen(QPen(QColor("#ffd23f" if cle == "source" else "#ffffff"), 2))
            pt.drawEllipse(q, 9, 9)
            pt.drawText(q + QPointF(12, -10), nom)

    def mousePressEvent(self, e):
        for cle, x, y, _n in self.poignees():
            q = self._vers_ecran(x, y)
            if (q - e.position()).manhattanLength() < 22:
                self.prise = cle
                return

    def mouseMoveEvent(self, e):
        if not self.prise:
            return
        x, y = self._vers_norm(e.position())
        lim = (-MARGE, 1 + MARGE) if self.prise == "source" else (0.0, 1.0)
        x, y = (round(max(lim[0], min(lim[1], v)), 3) for v in (x, y))
        self.p[self.prise + "_x"], self.p[self.prise + "_y"] = x, y
        self.maj()
        self.change.emit()

    def mouseReleaseEvent(self, _e):
        self.prise = None


class DialoguePlacerProjecteur(QDialog):
    def __init__(self, parent, img_bgr, params):
        super().__init__(parent)
        self.setWindowTitle(_("Placer le projecteur"))
        self.p = dict(params or {})
        v = QVBoxLayout(self)
        aide = QLabel(_("Glissez la source (jaune, elle peut être hors de l'image) et la cible (blanche) ; en balayage, la cible 2 "
                        "est l'arrivée. L'aperçu montre le faisceau sur cette image."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        h, w = img_bgr.shape[:2]
        k = min(1.0, 640.0 / max(w, 1))
        if k < 1:
            import cv2
            img_bgr = cv2.resize(img_bgr, (int(w * k), int(h * k)))
        self.toile = Toile(img_bgr, self.p)
        v.addWidget(self.toile, 1)
        bb = boutons_fr(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def resultat(self):
        return {k: self.p[k] for k in ("source_x", "source_y", "cible_x", "cible_y", "cible2_x", "cible2_y") if k in self.p}
