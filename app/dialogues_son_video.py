"""1.4.245 : « Son d'après l'image » (voir son_video.py) : une phrase si l'on veut, le prix, écouter, poser."""
import os
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout

from . import son_video as SV
from .cartes_assistant import aide
from .langue import _
from .taches import Tache, texte_erreur
from .widgets import suivre_en_fond


class DialogueSonVideo(QDialog):
    def __init__(self, ed, clip, debut, fin):
        super().__init__(ed)
        self.ed, self.params, self.clip, self.tache, self.taches = ed, ed.params, clip, None, []
        self.chemin = ed.projet.media(clip["media"])["chemin"]
        self.vitesse = float(clip.get("vitesse", 1.0) or 1.0)
        self.debut_film, self.duree_film = debut, min(fin - debut, SV.MAX_S)
        self.debut = float(clip["src_debut"]) + (debut - clip["debut"]) * self.vitesse
        self.setWindowTitle(_("Son d'après l'image (IA)"))
        v = QVBoxLayout(self)
        v.addWidget(aide(_("L'IA regarde le passage ({d} s) et fabrique ses bruits, calés sur les mouvements : moteur, pas, porte, vent… Le son arrive sur sa "
                           "propre piste. Pour un son précis, comme le moteur de votre voiture, rien ne vaut votre enregistrement : glissez-le sur la piste.",
                           d=f"{self.duree_film:.1f}".replace(".", ","))))
        self.t = QLineEdit()
        self.t.setAccessibleName(_("Ce qu'on doit entendre (facultatif)"))
        self.t.setPlaceholderText(_("Facultatif : moteur de Porsche, six cylindres à plat, qui ralentit puis s'arrête ; gravier sous les pneus"))
        v.addWidget(self.t)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self, compact=True)
        self.apercu.hide()
        v.addWidget(self.apercu)
        h = QHBoxLayout()
        self.essais = QComboBox()
        self.essais.setAccessibleName(_("Sons déjà faits"))
        self.essais.currentIndexChanged.connect(lambda _i: self._ecouter())
        h.addWidget(self.essais)
        self.b_poser = QPushButton(_("Poser sur une piste"))
        self.b_poser.clicked.connect(lambda: self.poser())
        h.addWidget(self.b_poser)
        h.addStretch(1)
        v.addLayout(h)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        h = QHBoxLayout()
        h.addStretch(1)
        self.b_faire = QPushButton("")
        self.b_faire.setStyleSheet("font-weight:600")
        self.b_faire.clicked.connect(lambda: self.fabriquer())
        h.addWidget(self.b_faire)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        h.addWidget(b)
        v.addLayout(h)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self.resize(620, 300)
        self._maj()

    def _maj(self):
        from .assistant_creation import argent
        p, cle = argent(SV.prix(self.duree_film)), bool((self.params.get("clef_fal") or "").strip())
        faits = self.essais.count() > 0
        self.b_faire.setText((_("Un autre ({p})", p=p) if faits else _("Fabriquer le son ({p})", p=p)) if cle else _("Il faut une clef fal.ai (Préférences › IA)"))
        self.b_faire.setEnabled(cle and self.tache is None)
        for w in (self.essais, self.b_poser):
            w.setVisible(faits)

    def fabriquer(self):
        from .assistant_creation import argent
        if not self.b_faire.isEnabled():
            return
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(self, _("Son d'après l'image (IA)"), _(
                "Le passage ({d} s) part chez fal (Sonilo), environ {p}. Continuer ?", d=f"{self.duree_film:.1f}".replace(".", ","),
                p=argent(SV.prix(self.duree_film)))) != QMessageBox.Yes:
            return
        from .dialogues_creatif import _dossier_sorties
        sortie = os.path.join(_dossier_sorties(), f"son_image_{int(time.time() * 1000)}.wav")
        params, a = self.params, (self.chemin, self.debut, self.duree_film * self.vitesse, self.vitesse, self.t.text(), sortie)
        t = self.tache = Tache(lambda t: SV.fabriquer(params, *a, t.avancer, t.arret_demande), _("Son d'après l'image (IA)"))
        self.taches.append(t)
        suivre_en_fond(self, t, _("Son d'après l'image (IA)"))
        t.progression.connect(lambda f, _t="": self.etat.setText(_("Son d'après l'image (IA)") + f" : {int(f * 100)} %") if self.tache is not None else None, Qt.QueuedConnection)
        t.fini.connect(self._fini, Qt.QueuedConnection)
        self.etat.setText(_("L'IA écoute l'image…"))
        t.start()
        self._maj()

    def _fini(self, r, err):
        try:
            self.tache = None
            if err or not r:
                self.etat.setText("✕ " + texte_erreur(err)[:300] if err else _("Arrêté."))
            else:
                self.essais.addItem(_("Son {n}", n=self.essais.count() + 1), r)
                self.essais.setCurrentIndex(self.essais.count() - 1)
                self.etat.setText(_("✓ Ecoutez-le, puis posez-le. Sinon, précisez la phrase et faites-en un autre."))
            self._maj()
        except RuntimeError:
            pass

    def _ecouter(self):
        if self.essais.currentData():
            if not getattr(self, "_test_sans_lecteur", False):
                self.apercu.charger(self.essais.currentData(), video=False)
            self.apercu.show()

    def poser(self):
        self._arreter()
        self.ed.projet.marquer()
        SV.poser(self.ed.projet, self.essais.currentData(), self.debut_film)
        self.ed.biblio.remplir(self.ed.projet)
        self.ed.rafraichir()
        self.etat.setText(_("✓ Posé au début du passage, sur une piste de sons. Ctrl+Z revient."))

    def _arreter(self):
        try:
            self.apercu.arreter()
        except (AttributeError, RuntimeError):
            pass

    def closeEvent(self, ev):
        self._arreter()
        super().closeEvent(ev)
