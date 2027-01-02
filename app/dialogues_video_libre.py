"""1.4.233 : la fenêtre « Laisser faire l'IA » (voir video_libre.py) : une phrase, un prix, une vidéo."""
import copy
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from . import video_libre as VL
from .cartes_assistant import aide
from .langue import _
from .taches import Tache, texte_erreur
from .widgets import ouvrir_fichier, suivre_en_fond


class DialogueVideoLibre(QDialog):
    def __init__(self, ed, texte=""):
        super().__init__(ed)
        self.ed, self.params = ed, ed.params
        self.depart, self.seq, self.tache, self.taches, self.choix, self._mots, self._cites = "", None, None, [], {}, None, []
        self.setWindowTitle(_("Laisser faire l'IA : une vidéo en une fois"))
        self.resize(720, 560)
        v = QVBoxLayout(self)
        v.addWidget(aide(_("Dites ce qu'on voit : l'IA choisit la caméra, la lumière et les gestes. Une seule vidéo, sans découpage : rapide, et un peu "
                           "au hasard. Un nom de votre bibliothèque (« la directrice ») part avec sa fiche.")))
        self.t = QPlainTextEdit(texte)
        self.t.setAccessibleName(_("Ce qu'on voit"))
        self.t.setPlaceholderText(_("Exemple : la secrétaire traverse le bureau au soleil couchant, s'assoit et sourit"))
        self.t.setMinimumHeight(80)
        v.addWidget(self.t, 1)
        self.l_noms = QLabel("")
        v.addWidget(self.l_noms)
        self.w_choix = QWidget()
        self.h_choix = QHBoxLayout(self.w_choix)
        self.h_choix.setContentsMargins(0, 0, 0, 0)
        self.w_choix.hide()
        v.addWidget(self.w_choix)
        h = QHBoxLayout()
        self.b_image = QPushButton(_("Partir d'une image… (facultatif)"))
        self.b_image.setToolTip(_("La vidéo commence exactement par cette image"))
        from .dialogues_images_film import menu_image
        menu_image(self.b_image, lambda: self.choisir_image(), lambda: self.creer_image())
        h.addWidget(self.b_image)
        self.b_sans = QPushButton(_("Retirer"))
        self.b_sans.clicked.connect(lambda: self.poser_image(""))
        self.b_sans.hide()
        h.addWidget(self.b_sans)
        h.addStretch(1)
        v.addLayout(h)
        h = QHBoxLayout()
        self.moteur = QComboBox()
        self.moteur.setAccessibleName(_("Modèle vidéo"))
        self.moteur.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.moteur.setMinimumContentsLength(30)
        h.addWidget(self.moteur, 1)
        self.duree = QComboBox()
        self.duree.setAccessibleName(_("Durée"))
        h.addWidget(self.duree)
        self.format = QComboBox()
        self.format.setAccessibleName(_("Format"))
        for f in ("16:9", "9:16"):
            self.format.addItem(f, f)
        self.format.setCurrentIndex(max(0, self.format.findData(getattr(ed.projet, "format", "16:9"))))
        h.addWidget(self.format)
        v.addLayout(h)
        self.l_avis = aide("")
        v.addWidget(self.l_avis)
        self.son = QCheckBox(_("Avec le son de l'IA (voix, ambiance)"))
        v.addWidget(self.son)
        self.accord = QCheckBox(_("Les vraies personnes montrées, c'est moi, ou elles sont d'accord"))
        v.addWidget(self.accord)
        from .dialogues_creatif import ApercuCreation
        self.apercu = ApercuCreation(self, compact=True)
        self.apercu.hide()
        v.addWidget(self.apercu)
        h = QHBoxLayout()
        self.prises = QComboBox()
        self.prises.setAccessibleName(_("Prise"))
        self.prises.currentIndexChanged.connect(lambda _i: self._montrer())
        h.addWidget(self.prises)
        self.b_poser = QPushButton(_("Poser dans le film…"))
        self.b_poser.clicked.connect(lambda: self.poser())
        h.addWidget(self.b_poser)
        self.b_suite = QPushButton(_("La travailler dans l'assistant…"))
        self.b_suite.setToolTip(_("Cette vidéo devient le plan 1 d'une création : images jointes, trajet, caméra, autres plans"))
        self.b_suite.clicked.connect(lambda: self.travailler())
        h.addWidget(self.b_suite)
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
        self._choisi = False                                 # tant qu'on n'a pas choisi, le modèle suit la phrase
        self.moteur.activated.connect(lambda _i: setattr(self, "_choisi", True))
        self.moteur.currentIndexChanged.connect(lambda _i: self._change_moteur())
        for c in (self.duree, self.format):
            c.currentIndexChanged.connect(lambda _i: self._maj())
        self.son.toggled.connect(lambda _on: self._maj())
        self.accord.toggled.connect(lambda _on: self._maj())
        self._moteurs()
        from .surbrillance import Suivi
        self.suivi = Suivi(self.t, self.l_noms, self._noms)
        self._maj()

    # ---- qui est dans la phrase
    def _noms(self, texte):
        self._cites = VL.citees(self.params, texte, self.choix)
        self._choix_noms(VL.ambigues(self.params, texte))
        if not self._choisi:
            self.moteur.setCurrentIndex(max(0, self.moteur.findData(VL.conseille(self.params, self._cites))))
        self._maj()
        from .motion_pro import fiche_de
        return [(e["nom"], noms, bool(fiche_de(e) and os.path.exists(fiche_de(e)))) for e, noms in self._cites]

    def _choix_noms(self, amb):
        cle = {m: [e["id"] for e in es] for m, es in amb.items()}
        if cle == self._mots:
            return
        self._mots = cle
        from .cartes_assistant import vider
        vider(self.h_choix)
        for mot, es in sorted(amb.items()):
            self.h_choix.addWidget(QLabel(_("« {n} » : quelle fiche ?", n=mot.capitalize())))
            c = QComboBox()
            c.setAccessibleName(_("« {n} » : quelle fiche ?", n=mot.capitalize()))
            for e in es:
                c.addItem(e["nom"], e["id"])
            c.setCurrentIndex(max(0, c.findData(self.choix.get(mot))))
            c.currentIndexChanged.connect(lambda _i, m=mot, cb=c: (self.choix.__setitem__(m, cb.currentData()), self.suivi.maj()))
            self.h_choix.addWidget(c)
        self.h_choix.addStretch(1)
        self.w_choix.setVisible(bool(amb))

    # ---- les réglages
    def _moteurs(self):
        for m in VL.moteurs(self.params):
            self.moteur.addItem(_("{m} : {p} $ la seconde", m=m["nom"], p=f"{float(m.get('prix_s') or 0):.2f}".replace(".", ",")), m["id"])
        self._change_moteur()

    def _m(self):
        from . import generateurs_video as GV
        return GV.modele(self.moteur.currentData(), self.params) if self.moteur.currentData() else None

    def _change_moteur(self):
        m = self._m()
        if m:
            voulu = self.duree.currentData() or 8
            self.duree.blockSignals(True)
            self.duree.clear()
            ds = VL.durees(m)
            for d in ds:
                self.duree.addItem(f"{d} s", d)
            self.duree.setCurrentIndex(ds.index(min(ds, key=lambda d: abs(d - voulu))))
            self.duree.blockSignals(False)
        from . import choix_moteur as CM
        self.l_avis.setText(CM.avis(m["id"]) if m else "")
        self._maj()

    def choisir_image(self):
        f = ouvrir_fichier(self, _("Choisir une image"), _("Images") + " (*.png *.jpg *.jpeg *.webp)", "images", self.params)
        if f:
            self.poser_image(f)

    def creer_image(self):
        from .dialogues_images_film import par_phrase
        return par_phrase(self, self.params, self.poser_image, format_=self.format.currentData() or "16:9")

    def poser_image(self, chemin):
        self.depart = chemin
        self.b_image.setText(_("Part de : {n}", n=os.path.basename(chemin)) if chemin else _("Partir d'une image… (facultatif)"))
        self.b_sans.setVisible(bool(chemin))
        self._maj()

    def prix(self):
        m = self._m()
        return VL.prix(self.params, m, self.duree.currentData() or 8, self.son.isChecked(), self._cites, self.depart) if m else 0.0

    def _maj(self):
        if not hasattr(self, "b_faire"):
            return
        from .assistant_creation import argent
        m, libre = self._m(), self.tache is None
        accord = VL.accord_a_dire(self._cites, self.depart)
        self.accord.setVisible(accord)
        faites = self.prises.count() > 0
        for w in (self.prises, self.b_poser, self.b_suite):
            w.setVisible(faites)
        self.b_faire.setText((_("Une autre prise ({p})", p=argent(self.prix())) if faites else _("Fabriquer la vidéo ({p})", p=argent(self.prix()))) if m
                             else _("Fabriquer la vidéo"))
        self.b_faire.setEnabled(bool(m) and libre and bool(self.t.toPlainText().strip()) and (not accord or self.accord.isChecked()))
        if not m:
            self.etat.setText(_("Il faut la clef d'un service vidéo (fal.ai, xAI ou Google) : Préférences › IA."))

    # ---- fabriquer
    def fabriquer(self):
        if not self.b_faire.isEnabled():
            return
        from .assistant_creation import argent
        m, texte = self._m(), self.t.toPlainText().strip()
        self._cites = VL.citees(self.params, texte, self.choix)
        if VL.accord_a_dire(self._cites, self.depart) and not self.accord.isChecked():
            self._maj()                                      # la phrase vient de changer : la case apparaît avant d'envoyer
            return
        if getattr(self, "_test_oui", None) is None and QMessageBox.question(self, _("Laisser faire l'IA"), _(
                "Une vidéo de {d} s par {m}, environ {p}{i}. Continuer ?", d=self.duree.currentData(), m=m["nom"], p=argent(self.prix()),
                i=_(" (image de départ comprise)") if VL.compose(self.params, m, self._cites, self.depart) else "")) != QMessageBox.Yes:
            return
        params = self.params
        neuve = VL.creation(texte, m, self.duree.currentData(), self.format.currentData(), self._cites, self.depart, self.son.isChecked())
        if self.seq is not None:                             # les prises d'avant restent, même quand la phrase change
            neuve["cree"] = self.seq["cree"]
            neuve["plans"][0]["prises"] = list(self.seq["plans"][0].get("prises") or [])
        self.tache = Tache(lambda t: (VL.fabriquer(neuve, params, t.avancer, t.arret_demande), neuve)[1], _("Laisser faire l'IA"))
        self.taches.append(self.tache)
        suivre_en_fond(self, self.tache, _("Vidéo libre par {m}", m=m["nom"]))
        self.tache.progression.connect(lambda f, _t="": self.etat.setText(_("L'IA fabrique la vidéo : {n} %. Vous pouvez fermer la fenêtre.", n=int(f * 100))),
                                       Qt.QueuedConnection)
        self.tache.fini.connect(self._fini, Qt.QueuedConnection)
        self.etat.setText(_("L'IA fabrique la vidéo…"))
        self.tache.start()
        self._maj()

    def _fini(self, seq, err):
        try:
            self.tache = None
            if err or not seq:
                self.etat.setText("✕ " + texte_erreur(err)[:300] if err else _("Arrêté."))
                self._maj()
                return
            self.seq = copy.deepcopy(seq)
            pl = self.seq["plans"][0]
            self.prises.blockSignals(True)
            self.prises.clear()
            for k, f in enumerate(pl["prises"]):
                self.prises.addItem(_("Prise {n}", n=k + 1), f)
            self.prises.setCurrentIndex(self.prises.findData(pl["fichier"]))
            self.prises.blockSignals(False)
            self.etat.setText(_("✓ Elle vous plaît ? Posez-la dans le film. Sinon, une autre prise, ou travaillez-la dans l'assistant."))
            self._montrer()
            self._maj()
        except RuntimeError:                                 # fenêtre détruite : la vidéo est gardée dans « Reprendre une création en cours »
            pass

    def _montrer(self):
        f = self.prises.currentData()
        if f and self.seq is not None:
            self.seq["plans"][0]["fichier"] = f
            if not getattr(self, "_test_sans_lecteur", False):
                self.apercu.charger(f, video=True)
            self.apercu.show()

    def poser(self):
        from .dialogues_video import DialogueClipRecu
        self._arreter_apercu()
        d = DialogueClipRecu(self.ed, self.prises.currentData(), _("Vidéo libre"))
        self._test_poser(d) if hasattr(self, "_test_poser") else d.exec()

    def travailler(self):
        self._arreter_apercu()
        d = self.ed.assistant_creation()
        if d is None:
            return
        if (d.seq or {}).get("plans"):                       # une création est déjà ouverte : on ne la remplace pas sans le dire
            if getattr(self, "_test_oui", None) is None and QMessageBox.question(d, _("Assistant de création"), _(
                    "Une création est ouverte dans l'assistant. La ranger (elle reste dans « Reprendre une création en cours ») et ouvrir cette vidéo ?")) \
                    != QMessageBox.Yes:
                return
            from . import sequence_ia as Q
            Q.enregistrer(d.seq)
        d.reprendre_sequence(VL.vers_assistant(self.seq))
        self.close()

    def _arreter_apercu(self):
        try:
            self.apercu.arreter()
        except (AttributeError, RuntimeError):
            pass

    def closeEvent(self, ev):
        self._arreter_apercu()
        super().closeEvent(ev)
