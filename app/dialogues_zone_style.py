"""Une partie d'une photo redessinée dans un style (1.4.95), pour « + Mon image… » du motion design et ailleurs.

Demande de Philippe (11/12, 10 h 12 et 10 h 21) : « j'ai des photos, je me sers d'une partie de la photo et on crée ensuite un
cartoon de cette sélection, ou les visages en cartoon vus de côté » ; « la zone choisie dans PhilCut : un rectangle tracé à la
souris, ou un clic sur la personne pour la détourer… ça permet un fond transparent » ; « une liste Style du rendu… et bien
évidemment mettre autre chose dans le prompt IA ». Pas obligatoirement dans la bibliothèque : souvent éphémère.

Glisser : un rectangle autour du sujet ; un clic (sans glisser) : le sujet sous le clic est détouré (SAM 2 s'il est sur ce
poste, sinon un découpage approché). Puis le style, des précisions libres, et « Redessiner » (prix demandé).
"""
import os
import tempfile

import numpy as np
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton,
                               QVBoxLayout)

from .langue import _
from .taches import Tache, texte_erreur


def _qimage(img):
    import cv2
    rgba = cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA) if img.shape[2] == 4 else cv2.cvtColor(img, cv2.COLOR_BGR2RGBA)
    h, w = rgba.shape[:2]
    return QImage(rgba.data, w, h, 4 * w, QImage.Format_RGBA8888).copy()


class ImageZone(QLabel):
    """L'image, réduite pour tenir ; glisser = rectangle, clic = objet détouré. La zone choisie est teintée de violet."""
    def __init__(self, dlg, img, cote=520):
        super().__init__()
        self.dlg, self.img = dlg, img
        H, L = img.shape[:2]
        self.k = min(cote / L, cote / H, 1.0)
        self.setFixedSize(max(1, int(L * self.k)), max(1, int(H * self.k)))
        self.base = QPixmap.fromImage(_qimage(img)).scaled(self.width(), self.height(), Qt.IgnoreAspectRatio,
                                                             Qt.SmoothTransformation)
        self.masque = np.zeros((H, L), np.uint8)
        self.debut = self.fin = None
        self.setCursor(Qt.CrossCursor)
        self._dessiner()

    def _dessiner(self):
        pm = QPixmap(self.base)
        p = QPainter(pm)
        if self.masque.any():
            import cv2
            m = cv2.resize(self.masque, (self.width(), self.height()), interpolation=cv2.INTER_NEAREST)
            teinte = np.zeros((self.height(), self.width(), 4), np.uint8)
            teinte[m > 127] = (167, 139, 250, 120)
            p.drawImage(0, 0, QImage(teinte.data, self.width(), self.height(), 4 * self.width(), QImage.Format_RGBA8888))
        if self.debut is not None and self.fin is not None:
            p.setPen(QColor("#a78bfa"))
            p.drawRect(QRect(self.debut, self.fin).normalized())
        p.end()
        self.setPixmap(pm)

    def mousePressEvent(self, e):
        self.debut = self.fin = e.position().toPoint()

    def mouseMoveEvent(self, e):
        if self.debut is not None:
            self.fin = e.position().toPoint()
            self._dessiner()

    def mouseReleaseEvent(self, e):
        if self.debut is None:
            return
        r = QRect(self.debut, e.position().toPoint()).normalized()
        self.debut = self.fin = None
        if r.width() < 6 and r.height() < 6:
            self.choisir_point(r.center().x() / self.k, r.center().y() / self.k)
        else:
            self.choisir_boite((r.left() / self.k, r.top() / self.k, r.right() / self.k, r.bottom() / self.k))

    def choisir_point(self, x, y):
        from . import atelier_image as AI
        from PySide6.QtWidgets import QApplication
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.masque, meth = AI.masque_clic(self.img, x, y, self.dlg.params)
        finally:
            QApplication.restoreOverrideCursor()
        self.dlg.etat.setText(_("Sujet détouré (SAM 2).") if meth == "sam2" else
                              _("Sujet détouré approximativement ; glissez un rectangle autour pour aider."))
        self._dessiner()

    def choisir_boite(self, boite):
        from . import atelier_image as AI
        from PySide6.QtWidgets import QApplication
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.masque = AI.masque_boite(self.img, boite, self.dlg.params)
        finally:
            QApplication.restoreOverrideCursor()
        self.dlg.etat.setText(_("Zone choisie : le sujet dans le rectangle."))
        self._dessiner()


class DialogueZoneStyle(QDialog):
    """Choisir une partie d'une image et la faire redessiner dans un style. .resultat : chemin du PNG obtenu."""
    def __init__(self, parent, params, chemin, dossier=None):
        super().__init__(parent)
        from . import atelier_image as AI
        self.params, self.chemin = params, chemin
        self.dossier = dossier or tempfile.mkdtemp(prefix="zone-style-")
        self.resultat = None
        self.setWindowTitle(_("Une partie de l'image, dans un style"))
        v = QVBoxLayout(self)
        aide = QLabel(_("Glissez un rectangle autour du sujet, ou cliquez dessus pour le détourer ; sans zone, toute l'image. "
                        "Puis le style et vos précisions (ex. « vu de profil »)."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        self.img = AI.lire(chemin)
        h = QHBoxLayout()
        self.zone = ImageZone(self, self.img)
        h.addWidget(self.zone)
        self.apercu = QLabel(_("Le résultat s'affichera ici."))
        self.apercu.setFixedSize(260, 260)
        self.apercu.setAlignment(Qt.AlignCenter)
        self.apercu.setStyleSheet("background: repeating-conic-gradient(#3a3a3a 0% 25%, #2a2a2a 0% 50%) 50% / 20px 20px;")
        h.addWidget(self.apercu)
        v.addLayout(h)
        hs = QHBoxLayout()
        hs.addWidget(QLabel(_("Style du rendu")))
        self.style = QComboBox()
        self.style.setAccessibleName(_("Style du rendu"))
        for k, lib, _d in AI.STYLES:
            self.style.addItem(lib, k)
        hs.addWidget(self.style)
        self.libre = QLineEdit()
        self.libre.setAccessibleName(_("Précisions du style"))
        self.libre.setPlaceholderText(_("ex. : vu de profil, couleurs pastel"))
        hs.addWidget(self.libre, 1)
        v.addLayout(hs)
        hm = QHBoxLayout()
        hm.addWidget(QLabel(_("IA cloud")))
        self.moteur = QComboBox()
        if (params.get("clef_gemini") or "").strip() or (params.get("clef_fal") or "").strip():
            self.moteur.addItem("Nano Banana 3", "nano3")
            self.moteur.addItem("Gemini", "gemini")
        if (params.get("clef_xai") or "").strip():
            self.moteur.addItem("Grok", "grok")
        hm.addWidget(self.moteur, 1)
        self.transparent = QCheckBox(_("Fond transparent"))
        self.transparent.setChecked(True)
        hm.addWidget(self.transparent)
        v.addLayout(hm)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hb = QHBoxLayout()
        b = QPushButton(_("Effacer la zone"))
        b.clicked.connect(self.effacer_zone)
        hb.addWidget(b)
        hb.addStretch(1)
        self.b_redessiner = QPushButton(_("Redessiner (environ {p} $)", p=f"{AI.PRIX_CLOUD:.2f}".replace(".", ",")))
        self.b_redessiner.setStyleSheet("font-weight:600")
        self.b_redessiner.clicked.connect(self.redessiner)
        self.b_redessiner.setEnabled(self.moteur.count() > 0)
        if not self.moteur.count():
            self.etat.setText(_("Il faut une clef Gemini, fal ou Grok : Fabrique IA › Connecter une IA."))
        hb.addWidget(self.b_redessiner)
        self.b_utiliser = QPushButton(_("Utiliser"))
        self.b_utiliser.setEnabled(False)
        self.b_utiliser.clicked.connect(self.accept)
        hb.addWidget(self.b_utiliser)
        b = QPushButton(_("Annuler"))
        b.clicked.connect(self.reject)
        hb.addWidget(b)
        v.addLayout(hb)
        self.tache = None
        self._test_oui = False

    def effacer_zone(self):
        self.zone.masque[:] = 0
        self.zone._dessiner()

    def redessiner(self):
        from . import atelier_image as AI
        style, libre = self.style.currentData(), self.libre.text().strip()
        if style == "libre" and not libre:
            self.etat.setText(_("Ecrivez le style voulu à côté de la liste."))
            return None
        if not self._test_oui and self.params.get("ia_confirmer_cout", True) is not False:
            if QMessageBox.question(self, _("Envoi à l'IA cloud"), _("Redessiner en {s} par {m} : environ {p} $ (votre clef). Envoyer ?",
                                    s=self.style.currentText(), m=self.moteur.currentText(),
                                    p=f"{AI.PRIX_CLOUD:.2f}".replace(".", ","))) != QMessageBox.Yes:
                return None
        m = self.zone.masque.copy() if self.zone.masque.any() else None
        img, params, mot, tr, d = self.img, self.params, self.moteur.currentData(), self.transparent.isChecked(), self.dossier
        self.b_redessiner.setEnabled(False)
        self.etat.setText(_("Redessin en cours (10 à 60 s)…"))
        self.tache = Tache(lambda _t: AI.ecrire(AI.styliser_zone(params, img, m, style, libre, tr, mot, d),
                                                os.path.join(d, f"style_{style}_{os.getpid()}.png")), _("Redessin"))
        self.tache.lier(self)
        self.tache.progression.connect(lambda f, t: self.etat.setText(t) if t else None)
        self.tache.fini.connect(self._fin)
        self.tache.start()
        return self.tache

    def _fin(self, chemin, err):
        self.b_redessiner.setEnabled(True)
        if err is not None or not chemin:
            self.etat.setText("✕ " + (texte_erreur(err) if err else _("rien n'a été fait")))
            return
        self.resultat = chemin
        pm = QPixmap(chemin)
        self.apercu.setPixmap(pm.scaled(self.apercu.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.b_utiliser.setEnabled(True)
        self.etat.setText(_("✓ Redessiné. Pas comme voulu ? Changez le style ou les précisions, puis « Redessiner »."))
