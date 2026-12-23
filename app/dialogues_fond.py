"""Fenêtre « Retirer le fond » (0.9.5) : avant / après sur damier, méthode et tolérance, PNG transparent enregistré à
côté de l'original (jamais modifié)."""
import os
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSlider, QVBoxLayout)

from . import fond as F
from .langue import _
from .taches import Tache
from .taches import texte_erreur


def _damier(w, h, c=12):
    px = QPixmap(w, h)
    px.fill(QColor("#cfcfcf"))
    p = QPainter(px)
    for y in range(0, h, c):
        for x in range((y // c) % 2 * c, w, 2 * c):
            p.fillRect(x, y, c, c, QColor("#f4f4f4"))
    p.end()
    return px


def _pixmap(img, w, h):
    import cv2
    rgba = cv2.cvtColor(img, cv2.COLOR_BGRA2RGBA)
    q = QImage(rgba.data, rgba.shape[1], rgba.shape[0], 4 * rgba.shape[1], QImage.Format_RGBA8888).copy()
    pm = QPixmap.fromImage(q).scaled(w, h, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    fond = _damier(w, h)
    p = QPainter(fond)
    p.drawPixmap((w - pm.width()) // 2, (h - pm.height()) // 2, pm)
    p.end()
    return fond


class DialogueFond(QDialog):
    def __init__(self, parent, chemin):
        super().__init__(parent)
        self.chemin = chemin
        self.resultat = None          # chemin du PNG transparent enregistré
        self.image = F.lire(chemin)
        self.sortie = None
        self.tache = None
        self.setWindowTitle(_("Retirer le fond de l'image"))
        self.resize(980, 600)
        v = QVBoxLayout(self)
        info = QLabel(_("« {n} » devient une copie PNG transparente, sur ce poste (rien n'est envoyé). L'original n'est pas modifié.",
                        n=os.path.basename(chemin)))
        info.setWordWrap(True)
        v.addWidget(info)
        h = QHBoxLayout()
        self.vue_avant, self.vue_apres = QLabel(), QLabel()
        for titre, vue in ((_("Avant"), self.vue_avant), (_("Après (le damier = transparent)"), self.vue_apres)):
            c = QVBoxLayout()
            c.addWidget(QLabel(titre))
            vue.setFixedSize(460, 380)
            vue.setAlignment(Qt.AlignCenter)
            c.addWidget(vue)
            h.addLayout(c)
        v.addLayout(h)
        self.vue_avant.setPixmap(_pixmap(self.image, 460, 380))
        hr = QHBoxLayout()
        hr.addWidget(QLabel(_("Méthode")))
        self.methode = QComboBox()
        for k, lib in F.METHODES.items():
            self.methode.addItem(lib, k)
        self.methode.currentIndexChanged.connect(self._regle)
        hr.addWidget(self.methode)
        self.lbl_tol = QLabel(_("Tolérance"))
        hr.addWidget(self.lbl_tol)
        self.tolerance = QSlider(Qt.Horizontal)
        self.tolerance.setRange(5, 90)
        self.tolerance.setValue(30)
        self.tolerance.setToolTip(_("Plus haut : retire aussi les couleurs proches du fond (ombres, dégradés) ; plus bas : garde plus de détails"))
        self.tolerance.valueChanged.connect(self._regle)
        hr.addWidget(self.tolerance, 1)
        self.recadrer = QCheckBox(_("Recadrer au sujet"))
        self.recadrer.setChecked(True)
        self.recadrer.setToolTip(_("Retire les bords devenus vides : le logo remplit sa place"))
        self.recadrer.toggled.connect(self._regle)
        hr.addWidget(self.recadrer)
        v.addLayout(hr)
        self.enferme = QCheckBox(_("Retirer aussi le fond enfermé (intérieur des lettres, d'un anneau)"))
        self.enferme.toggled.connect(self._regle)
        v.addWidget(self.enferme)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.setMaximumHeight(12)
        self.barre.setTextVisible(False)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        self.etat.setStyleSheet("color:#9aa4b2")
        v.addWidget(self.etat)
        hb = QHBoxLayout()
        self.b_main = QPushButton(_("Corriger à la main (pinceau, lasso)…"))      # 1.4.135
        self.b_main.setToolTip(_("Ouvre l'Atelier image sur l'image sans son fond : peignez ce qui en reste pour l'enlever, ou ce qui "
                                 "manque pour le remettre, puis « Garder cette image »"))
        self.b_main.setEnabled(False)
        self.b_main.clicked.connect(lambda: self.corriger_a_la_main())
        hb.addWidget(self.b_main)
        from . import atelier_image as AI_                                        # 1.4.180 : cas difficiles, par l'IA cloud
        self.b_ia = QPushButton(_("Par l'IA cloud (environ {p} $)…", p=f"{AI_.PRIX_CLOUD:.2f}".replace(".", ",")))
        self.b_ia.setToolTip(_("Cheveux, verre, sujet de la couleur du fond : Nano Banana 3 trouve la forme du sujet. Seule cette "
                               "forme est gardée : les pixels restent ceux de votre image, rien n'est redessiné. Le prix est "
                               "demandé avant l'envoi."))
        self.b_ia.clicked.connect(self.par_ia)
        hb.addWidget(self.b_ia)
        hb.addStretch(1)
        self.b_ok = QPushButton(_("Garder l'image sans fond"))
        self.b_ok.setStyleSheet("font-weight:600;padding:6px 14px")
        self.b_ok.setEnabled(False)
        self.b_ok.clicked.connect(self.garder)
        hb.addWidget(self.b_ok)
        b = QPushButton(_("Annuler"))
        b.clicked.connect(self.reject)
        hb.addWidget(b)
        v.addLayout(hb)
        self._delai = QTimer(self)
        self._delai.setSingleShot(True)
        self._delai.setInterval(200)
        self._delai.timeout.connect(self._lancer)
        if F.a_deja_transparence(self.image):
            self.etat.setText(_("Cette image a déjà de la transparence : elle est gardée, et le fond restant est retiré en plus."))
        self._regle()

    def _regle(self):
        uni = self.methode.currentData() in ("uni", "auto")
        self.lbl_tol.setEnabled(uni)
        self.tolerance.setEnabled(uni)
        self.enferme.setEnabled(uni)
        self._delai.start()

    def _lancer(self):
        if self.tache is not None and self.tache.isRunning():
            self._delai.start()
            return
        img, m, tol, rec = self.image, self.methode.currentData(), self.tolerance.value(), self.recadrer.isChecked()
        enf = self.enferme.isChecked()

        def travail(t):
            out, utilisee = F.retirer_fond(img, m, tol, progression=t.avancer, enferme=enf)
            return (F.recadrer_au_sujet(out) if rec else out), utilisee, out[:, :, 3].copy()
        self.tache = Tache(travail, _("Retirer le fond"))
        self.tache.progression.connect(lambda f, x: (self.barre.show(), self.barre.setValue(int(f * 1000)), self.etat.setText(x)),
                                       Qt.QueuedConnection)
        self.tache.fini.connect(self._fini, Qt.QueuedConnection)
        self._t0 = time.monotonic()
        self.tache.start()

    def _fini(self, r, err):
        self.barre.hide()
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
            return
        self.sortie, utilisee, alpha = r
        self.vue_apres.setPixmap(_pixmap(self.sortie, 460, 380))
        self._alpha = alpha
        self.b_ok.setEnabled(True)
        self.b_main.setEnabled(True)
        self.etat.setText(_("Fait en {s:.1f} s ({m}). Pas parfait ? Changez la méthode ou la tolérance.",
                            s=time.monotonic() - self._t0, m=F.METHODES.get(utilisee) or _("IA cloud")))

    def par_ia(self):
        """1.4.180 : le fond retiré par l'IA cloud, après accord sur le prix ; `_test_ia` (essais) : True / False."""
        from . import atelier_image as AI_
        params = getattr(self.parent(), "params", None) or {}
        oui = getattr(self, "_test_ia", None)
        if oui is None:
            from PySide6.QtWidgets import QMessageBox
            oui = params.get("ia_confirmer_cout", True) is False or QMessageBox.question(
                self, _("Envoi à l'IA cloud"),
                _("Retirer le fond par l'IA\n1 image(s) envoyée(s), environ {p} $ (facturé sur votre clef). Envoyer ?",
                  p=f"{AI_.PRIX_CLOUD:.2f}".replace(".", ","))) == QMessageBox.Yes
        if not oui or (self.tache is not None and self.tache.isRunning()):
            return
        img, rec = self.image, self.recadrer.isChecked()

        def travail(t):
            t.avancer(0.3, _("L'IA cherche la forme du sujet…"))
            out = F.appliquer_decoupe(img, AI_.detourer_cloud(params, img))
            return (F.recadrer_au_sujet(out) if rec else out), "ia", out[:, :, 3].copy()
        self.tache = Tache(travail, _("Retirer le fond"))
        self.tache.progression.connect(lambda f, x: (self.barre.show(), self.barre.setValue(int(f * 1000)), self.etat.setText(x)),
                                       Qt.QueuedConnection)
        self.tache.fini.connect(self._fini, Qt.QueuedConnection)
        self._t0 = time.monotonic()
        self.tache.start()

    def corriger_a_la_main(self, ouvrir=None):
        """1.4.135 (Philippe, 14/12 22h39 : « générer l'automatique et améliorer, puis coller au contour ») : l'Atelier image
        s'ouvre sur l'image sans son fond, prête à corriger ; ce qu'il garde devient le résultat."""
        import numpy as np
        from .dialogues_atelier_image import DialogueAtelierImage, Hote
        h = Hote()
        h.titre = os.path.basename(self.chemin)
        gardes = []
        h.garder = gardes.append
        params = getattr(self.parent(), "params", None) or {}
        # 1.4.184 : l'atelier s'ouvre sur l'image DEJA détourée : on peint ce qui reste du fond, « Enlever la zone peinte »
        import tempfile
        from . import atelier_image as AI
        decoupe = np.dstack([self.image[:, :, :3], self._alpha])
        d = DialogueAtelierImage(self, AI.ecrire(decoupe, os.path.join(tempfile.mkdtemp(prefix="fond-"), "sans_fond.png")), h,
                                 params, onglet=_("Sélection"))
        d.img_origine = self.image
        d.etat.setText(_("Le fond trouvé est déjà parti (damier). Il en reste ? Peignez-le, puis « Enlever la zone peinte ». Il manque "
                         "un morceau ? Peignez-le, puis « Remettre la zone peinte ». Ensuite « Garder cette image »."))
        (ouvrir or (lambda dl: dl.exec()))(d)
        if gardes:
            self.resultat = gardes[0]
            self.accept()

    def garder(self):
        if self.sortie is None:
            return
        self.resultat = F.enregistrer(self.sortie, F.chemin_copie(self.chemin))
        self.accept()


def retirer_fond(parent, chemin):
    """Ouvre la fenêtre ; renvoie le chemin du PNG transparent, ou None."""
    d = DialogueFond(parent, chemin)
    return d.resultat if d.exec() == QDialog.Accepted else None
