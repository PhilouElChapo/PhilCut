"""1.4.82 : faire tourner un objet en 3D à la souris (comme « Rotate Object » de Photoshop) : glisser pour le tourner, curseurs
pour le roulis et la lumière, aperçu immédiat (rendu sur ce poste, sans carte 3D)."""
import numpy as np
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from . import objet3d as O
from .langue import _
from .widgets import boutons_fr


class Vue3D(QWidget):
    def __init__(self, obj, angles):
        super().__init__()
        self.obj = obj
        self.lacet, self.tangage, self.roulis, self.lumiere = angles
        self.setMinimumSize(420, 420)
        self.setCursor(Qt.OpenHandCursor)
        self._prise = None
        self.maj()

    def maj(self):
        img = O.rendre(self.obj, self.lacet, self.tangage, self.roulis, 420, self.lumiere)
        # damier sous la transparence
        d = ((np.indices((420, 420)).sum(0) // 14) % 2 * 30 + 60).astype(np.uint8)[..., None]
        a = img[:, :, 3:4].astype(np.float32) / 255.0
        rgb = (img[:, :, :3].astype(np.float32) * a + d * (1 - a)).astype(np.uint8)
        rgb = np.ascontiguousarray(rgb[..., ::-1])
        self.qimg = QImage(rgb.data, 420, 420, 3 * 420, QImage.Format_RGB888).copy()
        self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#202020"))
        k = min(self.width(), self.height())
        p.drawImage(QPointF((self.width() - k) / 2, (self.height() - k) / 2), self.qimg.scaled(k, k, Qt.KeepAspectRatio,
                                                                                                 Qt.SmoothTransformation))

    def mousePressEvent(self, e):
        self._prise = (e.position(), self.lacet, self.tangage)
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if not self._prise:
            return
        p0, l0, t0 = self._prise
        d = e.position() - p0
        self.lacet = (l0 + d.x() * 0.6) % 360
        self.tangage = max(-89.0, min(89.0, t0 + d.y() * 0.6))
        self.maj()

    def mouseReleaseEvent(self, _e):
        self._prise = None
        self.setCursor(Qt.OpenHandCursor)


class DialogueTournerObjet(QDialog):
    def __init__(self, parent, obj, angles=(0.0, 0.0, 0.0, 0.35), titre=None, aide=None, ok=None):
        super().__init__(parent)
        self.setWindowTitle(titre or _("Tourner l'objet en 3D"))
        v = QVBoxLayout(self)
        aide = QLabel(aide or _("Glissez sur l'objet pour le tourner (gauche / droite, haut / bas) ; le curseur « Pencher » le fait "
                                "basculer. « Appliquer » le remet dans l'image sous cet angle ; « Harmoniser » accorde ensuite sa "
                                "lumière au décor."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        self.vue = Vue3D(obj, angles)
        v.addWidget(self.vue, 1)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Pencher")))
        self.c_roulis = QSlider(Qt.Horizontal)
        self.c_roulis.setRange(-90, 90)
        self.c_roulis.setValue(int(angles[2]))
        self.c_roulis.valueChanged.connect(lambda x: (setattr(self.vue, "roulis", float(x)), self.vue.maj()))
        h.addWidget(self.c_roulis, 1)
        h.addWidget(QLabel(_("Relief de la lumière")))
        self.c_lum = QSlider(Qt.Horizontal)
        self.c_lum.setRange(0, 100)
        self.c_lum.setValue(int(angles[3] * 100))
        self.c_lum.valueChanged.connect(lambda x: (setattr(self.vue, "lumiere", x / 100), self.vue.maj()))
        h.addWidget(self.c_lum, 1)
        v.addLayout(h)
        h = QHBoxLayout()
        for lib, a in ((_("Face"), (0, 0)), (_("Trois quarts gauche"), (-35, 0)), (_("Trois quarts droite"), (35, 0)),
                       (_("Profil"), (90, 0)), (_("De dos"), (180, 0)), (_("Vu de dessus"), (0, 45))):
            b = QPushButton(lib)
            b.clicked.connect(lambda _c=False, a=a: self._angle(*a))
            h.addWidget(b)
        v.addLayout(h)
        bb = boutons_fr(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.button(QDialogButtonBox.Ok).setText(ok or _("Appliquer"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        from .widgets import en_flux
        en_flux(self)
        self.resize(560, 660)

    def _angle(self, lacet, tangage):
        self.vue.lacet, self.vue.tangage = float(lacet), float(tangage)
        self.vue.maj()

    def angles(self):
        return self.vue.lacet, self.vue.tangage, self.vue.roulis, self.vue.lumiere
