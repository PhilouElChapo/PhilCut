"""Fenêtre « Brouillon 3D » (1.4.88) : on regarde le brouillon gris rendu par Blender, on le corrige en clair (« les ailes
s'écartent plus », « la caméra reste fixe »), puis on le valide : le modèle vidéo (Kling, Grok) le rendra réel. Le brouillon
est gratuit ; rien n'est payé dans cette fenêtre, sauf la correction par l'IA de texte (quelques centimes)."""
import os
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout)

from .langue import _
from .taches import Tache, texte_erreur


class DialogueBrouillon3D(QDialog):
    def __init__(self, parent, params, brouillon, description, modele=None, duree=None, dossier=None):
        super().__init__(parent)
        self.setWindowTitle(_("Brouillon 3D : la caméra et les gestes"))
        self.params, self.brouillon, self.dossier, self.tache = params, brouillon, dossier or os.path.dirname(brouillon["video"]), None
        self._n = 0
        v = QVBoxLayout(self)
        aide = QLabel(_("Ce brouillon gris fixe seulement la caméra, le cadrage et les mouvements, seconde par seconde. Le modèle "
                        "vidéo ({m}) le suivra, avec l'aspect de vos dessins. Regardez-le ; s'il faut changer quelque chose, "
                        "écrivez-le en clair puis « Corriger » (gratuit à rendre, quelques centimes pour l'IA).",
                        m=(modele or {}).get("nom", "?")))
        aide.setWordWrap(True)
        v.addWidget(aide)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self)
        v.addWidget(self.apercu, 1)
        v.addWidget(QLabel(_("Le plan, tel que l'IA l'a compris")))
        self.texte = QPlainTextEdit(description)
        self.texte.setMaximumHeight(90)
        v.addWidget(self.texte)
        h = QHBoxLayout()
        self.remarque = QLineEdit()
        self.remarque.setPlaceholderText(_("ex. : les ailes s'écartent davantage ; la caméra tourne plus lentement"))
        self.remarque.returnPressed.connect(self.corriger)
        h.addWidget(self.remarque, 1)
        self.b_corriger = QPushButton(_("Corriger"))
        self.b_corriger.clicked.connect(self.corriger)
        h.addWidget(self.b_corriger)
        v.addLayout(h)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.setTextVisible(False)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel("")
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        hb = QHBoxLayout()
        b_sans = QPushButton(_("Sans plan 3D (fait en dessins)"))
        b_sans.clicked.connect(self.reject)
        hb.addWidget(b_sans)
        hb.addStretch(1)
        self.b_ok = QPushButton(_("Ce brouillon me va : fabriquer le plan"))
        self.b_ok.setStyleSheet("font-weight:600;padding:6px 14px")
        self.b_ok.clicked.connect(self.accept)
        hb.addWidget(self.b_ok)
        v.addLayout(hb)
        if duree:
            self.etat.setText(_("Plan de {d} s. Prix du plan demandé au début : rien d'autre n'est payé ici.", d=duree))
        self.resize(820, 680)
        self._montrer()

    def description(self):
        return self.texte.toPlainText().strip()

    def _montrer(self):
        try:
            self.apercu.charger(self.brouillon["video"], video=True)
        except Exception as e:      # noqa: BLE001 : l'aperçu ne doit pas empêcher de valider
            self.etat.setText(_("✕ {e}", e=texte_erreur(e)[:200]))

    def corriger(self):
        remarque = self.remarque.text().strip()
        if not remarque or (self.tache is not None and self.tache.isRunning()):
            return
        from . import brouillon3d as B3
        params, scene = self.params, self.brouillon["scene"]
        self._n += 1
        sortie = os.path.join(self.dossier, f"brouillon_corrige_{self._n}_{time.strftime('%H%M%S')}.mp4")

        def travail(t):
            t.avancer(0.05, _("L'IA corrige la scène…"))
            neuve = B3.corriger(params, scene, remarque)
            return B3.fabriquer(neuve, sortie, params, lambda f, txt="": t.avancer(0.2 + 0.8 * f, txt), t.arret_demande)
        self.b_corriger.setEnabled(False)
        self.b_ok.setEnabled(False)
        self.barre.show()
        t = Tache(travail, _("Brouillon 3D"))
        t.progression.connect(lambda f, txt: (self.barre.setValue(int(f * 1000)), self.etat.setText(txt or "")), Qt.QueuedConnection)
        t.fini.connect(self._corrige, Qt.QueuedConnection)
        self.tache = t
        t.start()

    def _corrige(self, r, err):
        self.barre.hide()
        self.b_corriger.setEnabled(True)
        self.b_ok.setEnabled(True)
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
            return
        self.brouillon = r
        self.texte.appendPlainText("\n" + _("Correction : {r}", r=self.remarque.text().strip()))
        self.remarque.clear()
        self._montrer()
        self.etat.setText(_("Brouillon corrigé : regardez-le de nouveau."))

    def done(self, r):
        if self.tache is not None and self.tache.isRunning():
            return
        try:
            self.apercu.arreter()
        except (RuntimeError, AttributeError):
            pass
        super().done(r)
