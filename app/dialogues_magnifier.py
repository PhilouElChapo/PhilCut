"""Fenêtre « Magnifier par l'IA vidéo » (1.4.187) : style, moteur et prix, résultat à comparer, puis posé au-dessus du plan."""
import os
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QProgressBar, QPushButton,
                               QVBoxLayout)

from . import magnifier as M
from .langue import _
from .taches import Tache, texte_erreur


def _p(x):
    return f"{x:.2f}".replace(".", ",")


class DialogueMagnifier(QDialog):
    def __init__(self, ed, clip, media):
        super().__init__(ed)
        self.ed, self.clip, self.media = ed, clip, media
        self.params, self.tache, self.resultat = ed.params, None, None
        self.debut = float(clip.get("src_debut") or 0.0)
        self.duree = min(M.DUREE_MAX, float(clip["src_fin"]) - self.debut)
        self.setModal(False)
        self.setWindowTitle(_("Magnifier par l'IA vidéo"))
        self.setMinimumWidth(560)
        v = QVBoxLayout(self)
        t = QLabel(_("L'IA vidéo regarde ce plan et le refait plus beau : matière, lumière, ombres, fluidité. On lui demande de garder "
                     "les objets, leurs places et le rythme. Regardez bien avant de poser : un modèle peut déformer un détail."))
        t.setWordWrap(True)
        v.addWidget(t)
        f = QFormLayout()
        self.style_ = QComboBox()
        for i, lib, _c in M.STYLES:
            self.style_.addItem(lib, i)
        f.addRow(_("Rendu"), self.style_)
        self.plus = QLineEdit()
        self.plus.setPlaceholderText(_("ex. : lumière de fin de journée, poussière sous les roues"))
        f.addRow(_("A ajouter"), self.plus)
        self.moteur = QComboBox()
        for m in M.moteurs(self.params):
            self.moteur.addItem((_("Grok : garde le mieux les formes (environ {p} $)", p=_p(M.prix(m, self.duree))) if m == "grok" else
                                 _("Muse Video 2 (environ {p} $)", p=_p(M.prix(m, self.duree)))), m)
        f.addRow(_("Fabriquer avec"), self.moteur)
        v.addLayout(f)
        n = QLabel(_("Conseil : posez les titres après, sur la piste du dessus ; une IA vidéo abîme souvent les lettres. Sortie en 720p. "
                     "Avec Grok, au-delà de 8,5 s, le plan est fait en morceaux : le rendu peut changer un peu à la jonction."))
        n.setWordWrap(True)
        n.setStyleSheet("color:#9aa4b2")
        v.addWidget(n)
        self.accord = QCheckBox(_("Les personnes réelles visibles ont donné leur accord (ou il n'y en a pas)"))
        self.accord.toggled.connect(self._maj)
        v.addWidget(self.accord)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self)
        self.apercu.hide()
        v.addWidget(self.apercu)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel("" if self.moteur.count() else _("Il faut une clef xAI ou fal.ai : Edition › Préférences › IA."))
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        h = QHBoxLayout()
        h.addStretch(1)
        self.b_original = QPushButton(_("Revoir l'original"))
        self.b_original.setCheckable(True)
        self.b_original.toggled.connect(self._comparer)
        self.b_original.hide()
        h.addWidget(self.b_original)
        self.b_fabriquer = QPushButton(_("Magnifier"))
        self.b_fabriquer.clicked.connect(self.fabriquer)
        h.addWidget(self.b_fabriquer)
        self.b_poser = QPushButton(_("Poser au-dessus du plan"))
        self.b_poser.setEnabled(False)
        self.b_poser.clicked.connect(self.poser)
        h.addWidget(self.b_poser)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        h.addWidget(b)
        v.addLayout(h)
        self.moteur.currentIndexChanged.connect(self._maj)
        self._maj()

    def _en_calcul(self):
        return self.tache is not None and self.tache.isRunning()

    def _maj(self, *_a):
        m = self.moteur.currentData()
        self.b_fabriquer.setText(_("Magnifier (environ {p} $)", p=_p(M.prix(m, self.duree))) if m else _("Magnifier"))
        self.b_fabriquer.setEnabled(bool(m) and self.accord.isChecked() and not self._en_calcul() and self.duree >= M.DUREE_MIN)

    def fabriquer(self):
        """Le bouton dit le prix : un clic suffit, rien d'autre n'est payé."""
        if self._en_calcul() or not self.moteur.currentData() or not self.accord.isChecked():
            return
        from . import motion
        from .sequence_ia import _anglais
        dossier = os.path.join(motion.dossier(), "magnifies")
        os.makedirs(dossier, exist_ok=True)
        sortie = os.path.join(dossier, f"magnifie_{int(time.time())}.mp4")
        params, m, st, plus = self.params, self.moteur.currentData(), self.style_.currentData(), self.plus.text().strip()
        ch, d0, d = self.media["chemin"], self.debut, self.duree

        def travail(t):
            return M.fabriquer(params, m, ch, d0, d, st, _anglais(plus, True) if plus else "", sortie, t.avancer, t.arret_demande)
        self.barre.show()
        self.b_fabriquer.setEnabled(False)
        self.tache = Tache(travail, _("Magnifier par l'IA vidéo"))
        self.tache.lier(self)
        from .widgets import suivre_en_fond
        suivre_en_fond(self, self.tache, _("Magnifier par l'IA vidéo"))
        self.tache.progression.connect(lambda x, txt: (self.barre.setValue(int(x * 1000)), txt and self.etat.setText(txt)),
                                       Qt.QueuedConnection)
        self.tache.fini.connect(self._fini, Qt.QueuedConnection)
        self.tache.start()

    def _fini(self, r, err):
        self.barre.hide()
        self.b_fabriquer.setEnabled(True)
        if err or not r:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)) if err else _("Arrêté."))
            return
        self.resultat = r
        self.b_original.show()
        self.b_original.setChecked(False)
        self._comparer(False)
        self.b_poser.setEnabled(True)
        self.etat.setText(_("Comparez avec l'original, puis posez-le, ou recommencez avec un autre rendu."))

    def _comparer(self, original):
        if not self.resultat:
            return
        ch = os.path.splitext(self.resultat)[0] + "_original.mp4" if original else self.resultat
        self.apercu.show()
        self.apercu.charger(ch if os.path.exists(ch) else self.resultat)

    def poser(self):
        c = self.ed.projet.clip(self.clip["id"])
        if not self.resultat or c is None:
            return
        M.poser(self.ed.projet, c, self.resultat, _("Magnifié : {n}", n=c.get("nom") or self.media.get("nom", "")))
        self.apercu.arreter()
        self.ed.biblio.remplir(self.ed.projet)
        self.ed.rafraichir()
        self.b_poser.setEnabled(False)
        self.etat.setText(_("✓ Posé au-dessus du plan, sans son. Supprimez ce clip pour revenir à l'original."))

    def closeEvent(self, ev):
        self.apercu.arreter()
        from .widgets import garder_calcul
        if garder_calcul(self, self._en_calcul()):
            ev.ignore()
            return
        super().closeEvent(ev)
