"""1.4.74 : « Effacer un objet de ce plan… » : désigner l'objet d'un clic, le suivre sur tout le passage, l'effacer, regarder,
puis remplacer le plan (Annuler pour revenir)."""
import os
import time

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSlider, QVBoxLayout,
                               QWidget)

from . import effacer_video as EV
from .langue import _
from .taches import Tache, texte_erreur


class ImageClics(QWidget):
    """Une image du passage ; clic gauche : l'objet, clic droit : pas l'objet."""
    clic = Signal(float, float, int)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(560, 320)
        self.qimg, self.points = None, []

    def montrer(self, img_bgr, points=()):
        if img_bgr is None:
            self.qimg = None
        else:
            h, w = img_bgr.shape[:2]
            rgb = img_bgr[..., ::-1].copy()
            self.qimg = QImage(rgb.data, w, h, 3 * w, QImage.Format_RGB888).copy()
        self.points = list(points)
        self.update()

    def _zone(self):
        from PySide6.QtCore import QRectF
        if self.qimg is None:
            return QRectF(0, 0, 1, 1)
        k = min(self.width() / self.qimg.width(), self.height() / self.qimg.height())
        w, h = self.qimg.width() * k, self.qimg.height() * k
        return QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor("#151515"))
        if self.qimg is None:
            return
        z = self._zone()
        p.drawImage(z, self.qimg)
        for x, y, l in self.points:
            c = QColor("#30e070") if l else QColor("#ff4040")
            p.setPen(QPen(QColor("#000"), 4))
            p.drawEllipse(z.x() + x * z.width() - 6, z.y() + y * z.height() - 6, 12, 12)
            p.setPen(QPen(c, 2))
            p.drawEllipse(z.x() + x * z.width() - 6, z.y() + y * z.height() - 6, 12, 12)

    def mousePressEvent(self, e):
        if self.qimg is None:
            return
        z = self._zone()
        x, y = (e.position().x() - z.x()) / z.width(), (e.position().y() - z.y()) / z.height()
        if 0 <= x <= 1 and 0 <= y <= 1:
            self.clic.emit(x, y, 0 if e.button() == Qt.RightButton else 1)


class DialogueEffacerVideo(QDialog):
    def __init__(self, editeur, clip):
        super().__init__(editeur)
        self.ed, self.clip = editeur, clip
        self.params = editeur.params
        m = editeur.projet.media(clip["media"]) or {}
        self.video = m.get("chemin")
        v_ = float(clip.get("vitesse", 1.0) or 1.0)
        t = editeur.timeline.position
        a = clip["src_debut"]
        if clip["src_fin"] - clip["src_debut"] > EV.DUREE_MAX and clip["debut"] <= t < clip["debut"] + (clip["src_fin"] - a) / v_:
            a = clip["src_debut"] + (t - clip["debut"]) * v_
        self.debut, self.fin = a, min(clip["src_fin"], a + EV.DUREE_MAX)
        self.travail = EV.nouveau_travail()
        self.taches, self.tache, self.resultat = [], None, None
        self.points, self.n, self.ips, self.suivi_fait = [], 0, 25.0, False
        self.setWindowTitle(_("Effacer un objet de ce plan"))
        self.resize(780, 760)
        v = QVBoxLayout(self)
        aide = QLabel(_("1. Cliquez l'objet à effacer (clic droit : ce qui n'en fait pas partie). 2. « Suivre l'objet » : il est "
                        "repéré sur tout le passage, en rouge. 3. « Effacer », regardez, puis remplacez le plan."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        if self.fin < clip["src_fin"] - 0.05 or self.debut > clip["src_debut"] + 0.05:
            n = QLabel(_("Passage traité : {a} s à {b} s de la source ({d} s au plus à la fois).", a=round(self.debut, 1),
                         b=round(self.fin, 1), d=int(EV.DUREE_MAX)))
            n.setStyleSheet("color:#d9a040")
            n.setWordWrap(True)
            v.addWidget(n)
        self.image = ImageClics()
        self.image.clic.connect(self.ajouter_clic)
        v.addWidget(self.image, 1)
        h = QHBoxLayout()
        self.curseur = QSlider(Qt.Horizontal)
        self.curseur.setRange(0, 0)
        self.curseur.valueChanged.connect(self.montrer)
        h.addWidget(self.curseur, 1)
        self.l_image = QLabel("")
        h.addWidget(self.l_image)
        b = QPushButton(_("Retirer les clics"))
        b.clicked.connect(self.retirer_clics)
        h.addWidget(b)
        v.addLayout(h)
        h = QHBoxLayout()
        self.b_suivre = QPushButton(_("Suivre l'objet sur le passage"))
        self.b_suivre.clicked.connect(self.suivre)
        h.addWidget(self.b_suivre)
        self.methode = QComboBox()
        for k, lib in EV.METHODES:
            self.methode.addItem(lib, k)
        self.methode.currentIndexChanged.connect(self._maj)
        h.addWidget(self.methode, 1)
        self.lisser = QCheckBox(_("Lisser dans le temps"))
        self.lisser.setChecked(True)
        self.lisser.setToolTip(_("Atténue le scintillement de la méthode rapide (plan fixe) ; à décocher si la caméra bouge"))
        v.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(self.lisser)
        self.effets = QCheckBox(_("Avec son ombre et son reflet"))
        self.effets.setChecked(True)
        self.effets.setToolTip(_("L'ombre portée (nette) et le reflet (eau calme, vitre) de l'objet sont repérés sur chaque image "
                                 "et effacés avec lui (sur ce poste)"))
        h.addWidget(self.effets)
        h.addStretch(1)
        self.b_effacer = QPushButton(_("Effacer"))
        self.b_effacer.clicked.connect(self.effacer)
        h.addWidget(self.b_effacer)
        v.addLayout(h)
        self.manque = QLabel()
        self.manque.setWordWrap(True)
        self.manque.setStyleSheet("color:#c77")
        v.addWidget(self.manque)
        self.b_pref = QPushButton(_("Ouvrir Préférences › IA locale"))
        self.b_pref.clicked.connect(self._preferences)
        v.addWidget(self.b_pref)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self)
        self.apercu.hide()
        v.addWidget(self.apercu)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel()
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hb = QHBoxLayout()
        self.b_arreter = QPushButton(_("Arrêter"))
        self.b_arreter.clicked.connect(lambda: self.tache and self.tache.stopper())
        self.b_arreter.hide()
        hb.addWidget(self.b_arreter)
        hb.addStretch(1)
        self.b_remplacer = QPushButton(_("Remplacer le plan"))
        self.b_remplacer.setEnabled(False)
        self.b_remplacer.clicked.connect(self.remplacer)
        hb.addWidget(self.b_remplacer)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        hb.addWidget(b)
        v.addLayout(hb)
        self._lancer(lambda t: EV.extraire(self.video, self.debut, self.fin, os.path.join(self.travail, "images")),
                     _("Lecture des images du passage…"), self._extrait)

    # ------------------------------------------------------------------ outils
    def _lancer(self, f, titre, fin):
        self.tache = Tache(f, titre)
        self.taches.append(self.tache)
        self.tache.lier(self)
        self._t0 = time.monotonic()
        self.tache.progression.connect(self._avance)
        self.tache.fini.connect(lambda r, e: self._fini(r, e, fin))
        self.barre.setValue(0)
        self.barre.show()
        self.b_arreter.show()
        self.etat.setText(titre)
        self.tache.start()
        self._maj()

    def _avance(self, f, txt):
        self.barre.setValue(int(f * 1000))
        e = time.monotonic() - self._t0
        reste = " · " + _("reste environ {r} s", r=int(e / f - e)) if 0.05 < f < 0.99 else ""
        self.etat.setText(f"{txt} — {_('écoulé {e} s', e=int(e))}{reste}")

    def _fini(self, r, err, fin):
        self.barre.hide()
        self.b_arreter.hide()
        if err:
            self.etat.setText(_("Calcul arrêté.") if isinstance(err, InterruptedError) else _("✕ {e}", e=texte_erreur(err)[:600]))
        else:
            fin(r)
        self._maj()

    def _preferences(self):
        f = self.ed.window()
        if hasattr(f, "preferences"):
            f.preferences(_("IA locale"))
        self._maj()

    def _maj(self):
        import sys
        occupe = self.tache is not None and self.tache.isRunning()
        m = EV.manque(self.methode.currentData())
        self.manque.setText(m)
        self.manque.setVisible(bool(m))
        self.b_pref.setVisible(bool(m) and sys.platform == "win32")
        self.b_suivre.setEnabled(not occupe and bool(self.n) and any(l for *_xy, l in self.points) and not EV.manque("rapide"))
        self.b_effacer.setEnabled(not occupe and self.suivi_fait and not m)
        self.lisser.setVisible(self.methode.currentData() == "rapide")

    # ------------------------------------------------------------------ étapes
    def _extrait(self, r):
        self.n, self.ips = r
        self.curseur.setRange(0, self.n - 1)
        self.etat.setText(_("{n} images. Cliquez l'objet à effacer.", n=self.n))
        self.montrer(0)

    def montrer(self, i):
        self.l_image.setText(f"{i + 1} / {self.n}")
        mk = os.path.join(self.travail, "masques") if self.suivi_fait else None
        img = EV.apercu(os.path.join(self.travail, "images"), mk, i)
        pts = [(x, y, l) for x, y, l, k in self.points if k == i]
        if img is not None and not self.suivi_fait and pts:
            img = self._masque_clic(img, pts)
        self.image.montrer(img, pts)

    def _masque_clic(self, img, pts):
        """Aperçu immédiat du contour sur l'image cliquée (SAM 2 de l'Atelier image, ou un découpage approximatif)."""
        import numpy as np
        from . import atelier_image as AI
        x, y, _l = next(p for p in pts if p[2])
        h, w = img.shape[:2]
        try:
            m, _meth = AI.masque_clic(img, x * w, y * h, self.params)
        except Exception:      # noqa: BLE001
            return img
        out = img.copy()
        out[m > 127] = (0.45 * out[m > 127] + 0.55 * np.array([40, 40, 255])).astype(np.uint8)
        return out

    def ajouter_clic(self, x, y, l):
        if self.suivi_fait:              # nouveaux clics : le suivi est à refaire
            self.suivi_fait = False
            self.b_remplacer.setEnabled(False)
        i = self.curseur.value()
        self.points = [p for p in self.points if p[3] == i] + [(x, y, l, i)]      # les clics valent pour une seule image
        self.montrer(i)
        self._maj()

    def retirer_clics(self):
        self.points, self.suivi_fait = [], False
        self.montrer(self.curseur.value())
        self._maj()

    def suivre(self):
        import shutil
        k = self.points[0][3]
        clics = [(x, y, l) for x, y, l, _k in self.points]
        mk = os.path.join(self.travail, "masques")
        shutil.rmtree(mk, ignore_errors=True)
        im = os.path.join(self.travail, "images")

        def fin(boites):
            self.suivi_fait = True
            perdu = sum(1 for b in boites if not b)
            self.etat.setText(_("Objet suivi : vérifiez avec le curseur (en rouge). Puis « Effacer ».")
                              + (" " + _("Perdu sur {n} image(s) : ajoutez un clic sur une de ces images et suivez à nouveau.", n=perdu)
                                 if perdu else ""))
            self.montrer(self.curseur.value())
        self._lancer(lambda t: EV.suivre(im, clics, k, mk, t.avancer, lambda: t.arret), _("Suivi de l'objet…"), fin)

    def effacer(self):
        methode = self.methode.currentData()
        base = os.path.splitext(os.path.basename(self.video))[0][:40]
        sortie = os.path.join(EV.dossier_sorties(), f"{base} sans objet {int(time.time())}.mp4")
        a, b, ips, lisser, params = self.debut, self.fin, self.ips, self.lisser.isChecked(), self.params
        effets = self.effets.isChecked()

        def fin(r):
            self.resultat = r
            self.apercu.show()
            self.apercu.charger(r, video=True)
            self.b_remplacer.setEnabled(True)
            self.etat.setText(_("Regardez le résultat. Pas assez propre ? Essayez l'autre méthode, ou ajoutez des clics."))
        self._lancer(lambda t: EV.effacer(self.travail, methode, sortie, self.video, a, b, ips, params, t.avancer, lambda: t.arret,
                                          lisser=lisser, effets=effets), _("Effacement…"), fin)

    def remplacer(self):
        """Le passage traité devient le plan (coupé avant et après s'il ne couvrait pas tout le plan). Annulable."""
        if not self.resultat:
            return
        self.apercu.arreter()
        ed, p = self.ed, self.ed.projet
        c = p.clip(self.clip["id"])
        if c is None:
            return
        v_ = float(c.get("vitesse", 1.0) or 1.0)
        t_a = c["debut"] + (self.debut - c["src_debut"]) / v_
        t_b = c["debut"] + (self.fin - c["src_debut"]) / v_
        p.marquer()
        cible = c
        if t_a > c["debut"] + 0.02:
            p.couper(c["id"], t_a)
            cible = p.clip_a(t_a + 0.01, c["piste"])
        from .projet import fin_clip
        if cible and t_b < fin_clip(cible) - 0.02:
            p.couper(cible["id"], t_b)
            cible = p.clip_a(t_b - 0.01, c["piste"])
        if cible is None:
            return
        ed.remplacer_media_clip(cible["id"], self.resultat, {"src_debut": 0.0, "src_fin": self.fin - self.debut}, marquer=False)
        self.etat.setText(_("✓ Plan remplacé : l'objet est effacé. Edition › Annuler pour revenir."))
        self.b_remplacer.setEnabled(False)

    def closeEvent(self, e):
        self.apercu.arreter()
        for t in self.taches:
            t.stopper()
        super().closeEvent(e)
