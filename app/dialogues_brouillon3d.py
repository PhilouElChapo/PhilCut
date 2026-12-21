"""Fenêtre « Brouillon 3D » (1.4.88) : on regarde le brouillon gris rendu par Blender, on le corrige en clair (« les ailes
s'écartent plus », « la caméra reste fixe »), puis on le valide : le modèle vidéo (Kling, Grok) le rendra réel. Le brouillon
est gratuit ; rien n'est payé dans cette fenêtre, sauf la correction par l'IA de texte (quelques centimes)."""
import os
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QProgressBar,
                               QPushButton, QVBoxLayout)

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
        # 1.4.169 (Philippe, 21/12) : l'IA regarde le brouillon rendu et le corrige, 3 tours au plus ; œuf ou pantin par personne
        from . import brouillon3d as B3
        hr = QHBoxLayout()
        self.b_relire = QPushButton(_("🔍 Faire relire par l'IA (3 tours au plus, environ {p} $ en tout)",
                                      p=f"{B3.cout_relecture(params):.2f}".replace(".", ",")))
        self.b_relire.setToolTip(_("L'IA regarde quatre images du brouillon, dit ce qui ne va pas (sujet hors cadre, personne qui "
                                   "flotte, mauvaise place, tailles fausses), corrige la scène, et Blender le refait (gratuit). "
                                   "Elle s'arrête dès qu'elle ne voit plus de défaut."))
        self.b_relire.clicked.connect(self.relire)
        hr.addWidget(self.b_relire)
        hr.addStretch(1)
        v.addLayout(hr)
        self.zone_personnes = QVBoxLayout()
        v.addLayout(self.zone_personnes)
        self._choix = {}
        self._personnes()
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

    MODELISATIONS = (("mannequin", "modélisation précise de mouvement (pantin)"),
                     ("oeuf", "modélisation simple type œuf (déplacement)"))

    def _personnes(self):
        """Une ligne par personne du brouillon : ce que l'IA a proposé (œuf ou pantin), que l'on change ici (gratuit)."""
        from . import brouillon3d as B3
        while self.zone_personnes.count():
            it = self.zone_personnes.takeAt(0)
            lay = it.layout()
            while lay is not None and lay.count():
                w = lay.takeAt(0).widget()
                if w is not None:
                    w.deleteLater()
        self._choix = {}
        libelles = {"mannequin": _("modélisation précise de mouvement (pantin)"),
                    "oeuf": _("modélisation simple type œuf (déplacement)")}
        for ident, forme in B3.personnes(self.brouillon["scene"])[:8]:
            h = QHBoxLayout()
            h.addWidget(QLabel(_("{n} :", n=ident.replace("_", " "))))
            c = QComboBox()
            for k, _l in self.MODELISATIONS:
                c.addItem(libelles[k], k)
            c.setCurrentIndex(0 if forme == "mannequin" else 1)
            c.activated.connect(lambda _i, ident=ident, c=c: self.changer_personne(ident, c.currentData()))
            h.addWidget(c)
            h.addStretch(1)
            self.zone_personnes.addLayout(h)
            self._choix[ident] = c

    def _occuper(self, oui):
        for b in (self.b_corriger, self.b_ok, self.b_relire):
            b.setEnabled(not oui)
        for c in self._choix.values():
            c.setEnabled(not oui)
        self.barre.setVisible(oui)

    def _lancer(self, travail, suite):
        self._occuper(True)
        t = Tache(travail, _("Brouillon 3D"))
        t.progression.connect(lambda f, txt: (self.barre.setValue(int(f * 1000)), self.etat.setText(txt or "")), Qt.QueuedConnection)
        t.fini.connect(suite, Qt.QueuedConnection)
        self.tache = t
        t.start()

    def changer_personne(self, ident, forme):
        """Œuf ou pantin pour cette personne : la scène est changée ici (sans IA) et Blender refait le brouillon (gratuit)."""
        if self.tache is not None and self.tache.isRunning():
            return
        from . import brouillon3d as B3
        if dict(B3.personnes(self.brouillon["scene"])).get(ident) == forme:
            return
        params, scene = self.params, self.brouillon["scene"]
        self._n += 1
        sortie = os.path.join(self.dossier, f"brouillon_personne_{self._n}_{time.strftime('%H%M%S')}.mp4")

        def travail(t):
            neuve = B3.changer_modelisation(scene, ident, forme)
            return B3.fabriquer(neuve, sortie, params, lambda f, txt="": t.avancer(0.05 + 0.95 * f, txt), t.arret_demande)
        self._lancer(travail, self._personne_changee)

    def _personne_changee(self, r, err):
        self._occuper(False)
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
        else:
            self.brouillon = r
            self._montrer()
            self.etat.setText(_("Brouillon refait : regardez-le de nouveau."))
        self._personnes()

    def relire(self):
        if self.tache is not None and self.tache.isRunning():
            return
        from . import brouillon3d as B3
        prix = f"{B3.cout_relecture(self.params):.2f}".replace(".", ",")
        if QMessageBox.question(self, _("Faire relire le brouillon par l'IA"),
                                _("L'IA va regarder le brouillon et le corriger, 3 tours au plus : environ {p} $ en tout, moins "
                                  "si elle s'arrête avant. Blender refait le brouillon gratuitement. Lancer ?", p=prix)) != QMessageBox.Yes:
            return
        params, brouillon, description = self.params, self.brouillon, self.description()
        self._n += 1
        sortie = os.path.join(self.dossier, f"brouillon_relu_{self._n}_{time.strftime('%H%M%S')}.mp4")

        def travail(t):
            return B3.relire_et_corriger(params, brouillon, description, sortie, 3, t.avancer, t.arret_demande)
        self._lancer(travail, self._relu)

    def _relu(self, r, err):
        self._occuper(False)
        if err:
            self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:300]))
            return
        self.brouillon, journal = r
        lignes = []
        for k, defauts in journal:
            lignes.append(_("Relecture {k} : {d}", k=k, d=" ; ".join(defauts) if defauts else _("rien à corriger")))
        self.texte.appendPlainText("\n" + "\n".join(lignes))
        self._montrer()
        self._personnes()
        corriges = sum(1 for _k, d in journal if d)
        self.etat.setText(_("Relecture finie : {n} tour(s), {c} avec corrections. Regardez le brouillon de nouveau.",
                            n=len(journal), c=corriges))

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
