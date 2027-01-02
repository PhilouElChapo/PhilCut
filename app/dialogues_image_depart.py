"""1.4.236 (Philippe, 30/12 : « comme dans CapCut, je pose une image et se crée soit une mise en scène, soit une mini vidéo IA, soit une transition ») :
une image, trois choix. Rien de neuf dessous : chacun ouvre l'outil qui existe, déjà rempli."""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

from .cartes_assistant import aide
from .langue import _
from .widgets import ouvrir_fichier

CHOIX = (("mise", _("Mise en scène"), _("L'image bouge : météo, relief, objet transformé, style dessiné… Chaque effet se voit sur votre image avant ; "
                                        "beaucoup sont gratuits.")),
         ("video", _("Mini vidéo"), _("L'IA en fait une vidéo de quelques secondes, d'après une phrase. Prix annoncé avant.")),
         ("transition", _("Transition"), _("L'image est posée après le plan sous la ligne rouge, et un passage est créé entre les deux. "
                                           "Une version est gratuite.")))


class DialogueImageDepart(QDialog):
    def __init__(self, ed, chemin=""):
        super().__init__(ed)
        self.ed, self.params, self.chemin, self.quoi = ed, ed.params, "", ""
        self.setWindowTitle(_("Partir d'une image"))
        v = QVBoxLayout(self)
        self.vue = QLabel(_("Choisissez une image"))
        self.vue.setAlignment(Qt.AlignCenter)
        self.vue.setFixedHeight(220)
        self.vue.setStyleSheet("border:1px solid palette(mid);border-radius:6px")
        v.addWidget(self.vue)
        h = QHBoxLayout()
        b = QPushButton(_("Choisir une image…"))
        from .dialogues_images_film import menu_image
        menu_image(b, lambda: self.choisir(), lambda: self.creer())
        h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.etat = aide("")
        v.addWidget(self.etat)
        self.boutons = {}
        for k, titre, dit in CHOIX:
            b = QPushButton(titre)
            b.setMinimumHeight(34)
            b.setStyleSheet("font-weight:600")
            b.clicked.connect(lambda _c=False, k=k: self.prendre(k))
            v.addWidget(b)
            v.addWidget(aide(dit))
            self.boutons[k] = b
        h = QHBoxLayout()
        h.addStretch(1)
        b = QPushButton(_("Annuler"))
        b.clicked.connect(self.reject)
        h.addWidget(b)
        v.addLayout(h)
        self.resize(520, 560)
        self.poser(chemin)

    def choisir(self, ch=None):
        self.poser(ch or ouvrir_fichier(self, _("Choisir une image"), _("Images") + " (*.png *.jpg *.jpeg *.webp)", "images", self.params))

    def creer(self):
        from .dialogues_images_film import par_phrase
        return par_phrase(self, self.params, self.poser)

    def poser(self, ch):
        if ch and os.path.isfile(ch):
            self.chemin = ch
            px = QPixmap(ch)
            if not px.isNull():
                self.vue.setPixmap(px.scaled(480, 214, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        for b in self.boutons.values():
            b.setEnabled(bool(self.chemin))

    def prendre(self, quoi):
        self.quoi = quoi
        self.accept()
