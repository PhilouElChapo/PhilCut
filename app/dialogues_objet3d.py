"""1.4.82 : faire tourner un objet en 3D à la souris (comme « Rotate Object » de Photoshop) : glisser pour le tourner, curseurs
pour le roulis et la lumière, aperçu immédiat (rendu sur ce poste, sans carte 3D)."""
import numpy as np
from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

from . import objet3d as O
from .langue import _
from .widgets import boutons_fr


class Vue3D(QWidget):
    def __init__(self, obj, angles):
        super().__init__()
        self.obj = obj
        self.lacet, self.tangage, self.roulis, self.lumiere = angles
        self.setMinimumSize(420, 420)
        self.qimg = QImage()
        # 1.4.181 : aperçu léger pendant le geste, puis net dès que la souris s'arrête
        self._net = QTimer(self)
        self._net.setSingleShot(True)
        self._net.setInterval(180)
        self._net.timeout.connect(lambda: self.maj(True))
        self.setCursor(Qt.OpenHandCursor)
        self._prise = None
        self.maj()

    def maj(self, net=False):
        T = 640 if net else 320
        img = O.rendre(self.obj, self.lacet, self.tangage, self.roulis, T, self.lumiere, fin=net)
        if not net:
            self._net.start()
        # damier sous la transparence
        d = ((np.indices((T, T)).sum(0) // max(1, T // 30)) % 2 * 30 + 60).astype(np.uint8)[..., None]
        a = img[:, :, 3:4].astype(np.float32) / 255.0
        rgb = (img[:, :, :3].astype(np.float32) * a + d * (1 - a)).astype(np.uint8)
        rgb = np.ascontiguousarray(rgb[..., ::-1])
        self.qimg = QImage(rgb.data, T, T, 3 * T, QImage.Format_RGB888).copy()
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
    def __init__(self, parent, obj, angles=(0.0, 0.0, 0.0, 0.35), titre=None, aide=None, ok=None, finition=None,
                 refs=(), choisir_photos=None):
        """finition (1.4.181) : le prix de « Appliquer et finir par l'IA » (None : pas de bouton) ; refs : les photos de
        référence déjà choisies ; choisir_photos() : ouvre le choix de fichiers et renvoie les chemins."""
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
        self.finir, self.refs, self._choisir = False, list(refs or ()), choisir_photos
        if finition is not None:
            lb = QLabel(_("L'aperçu 3D donne la pose ; « finir par l'IA » refait ensuite l'image nette et ressemblante d'après votre "
                          "image d'origine. Pour une personne, une ou deux photos en plus (face, trois quarts, profil) aident "
                          "beaucoup."))
            lb.setWordWrap(True)
            v.addWidget(lb)
            h = QHBoxLayout()
            self.b_refs = QPushButton()
            self.b_refs.clicked.connect(self.choisir_refs)
            h.addWidget(self.b_refs)
            self.accord = QCheckBox(_("Personnes des photos d'accord (ou c'est moi)"))
            self.accord.setChecked(bool(self.refs))
            self.accord.toggled.connect(self._maj_finir)
            h.addWidget(self.accord)
            h.addStretch(1)
            self.b_finir = QPushButton(_("Appliquer et finir par l'IA (environ {p} $)…", p=f"{finition:.2f}".replace(".", ",")))
            self.b_finir.setToolTip(_("Le prix est demandé avant l'envoi. L'aperçu 3D est gardé : « Tourner en 3D… » permet de "
                                      "changer d'angle ensuite."))
            self.b_finir.clicked.connect(self._finir)
            h.addWidget(self.b_finir)
            v.addLayout(h)
            self._maj_finir()
        bb = boutons_fr(QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel))
        bb.button(QDialogButtonBox.Ok).setText(ok or _("Appliquer"))
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)
        from .widgets import en_flux
        en_flux(self)
        self.resize(620, 740)

    def choisir_refs(self):
        choix = self._choisir() if self._choisir else None
        if choix:
            self.refs = list(choix)[:4]
            self.accord.setChecked(False)
        self._maj_finir()

    def _maj_finir(self, *_a):
        """Des photos ajoutées ne partent qu'avec l'accord coché."""
        n = len(self.refs)
        self.b_refs.setText(_("Photos en plus ({n})…", n=n) if n else _("Ajouter des photos…"))
        self.accord.setVisible(bool(n))
        self.b_finir.setEnabled(not n or self.accord.isChecked())

    def _finir(self):
        self.finir = True
        self.accept()

    def _angle(self, lacet, tangage):
        self.vue.lacet, self.vue.tangage = float(lacet), float(tangage)
        self.vue.maj()

    def angles(self):
        return self.vue.lacet, self.vue.tangage, self.vue.roulis, self.vue.lumiere
