"""1.4.245 : « Emporter ou reprendre tout PhilCut » (voir emporter.py) : deux boutons, un disque, la taille avant de copier."""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QProgressBar, QPushButton, QVBoxLayout)

from . import emporter as E
from .cartes_assistant import aide
from .choix_dossier import choisir_dossier
from .langue import _
from .taches import Tache, texte_erreur


class DialogueEmporter(QDialog):
    def __init__(self, fen):
        super().__init__(fen)
        self.fen, self.params, self.tache, self.taches = fen, fen.params, None, []
        self.setWindowTitle(_("Emporter ou reprendre tout PhilCut (disque externe)"))
        v = QVBoxLayout(self)
        v.addWidget(aide(_("Pour retrouver PhilCut à l'identique sur un autre ordinateur : vos créations, votre bibliothèque, vos voix, vos musiques, vos projets et "
                           "leurs vidéos d'origine. Vos clefs et mots de passe ne sont pas copiés : ils reviennent par votre Drive.")))
        g = QGroupBox(_("1. Ici : emporter"))
        h = QVBoxLayout(g)
        self.c_videos = QCheckBox(_("Avec mes vidéos d'origine"))
        self.c_videos.setChecked(True)
        self.c_modeles = QCheckBox(_("Avec les modèles d'IA et Blender (lourds ; ils se retéléchargent)"))
        h.addWidget(self.c_videos)
        h.addWidget(self.c_modeles)
        self.b_emporter = QPushButton(_("Choisir le disque et emporter…"))
        self.b_emporter.clicked.connect(lambda: self.emporter())
        h.addWidget(self.b_emporter, 0, Qt.AlignLeft)
        v.addWidget(g)
        g = QGroupBox(_("2. Sur l'autre ordinateur : reprendre"))
        h = QVBoxLayout(g)
        h.addWidget(aide(_("PhilCut ajoute ce qui manque et n'écrase rien de ce qui est déjà là.")))
        l = QHBoxLayout()
        l.addWidget(QLabel(_("Ranger projets et vidéos dans")))
        self.ou = QLineEdit(os.path.join(os.path.expanduser("~"), "PhilCut"))
        self.ou.setAccessibleName(_("Ranger projets et vidéos dans"))
        l.addWidget(self.ou, 1)
        b = QPushButton(_("Choisir…"))
        b.clicked.connect(lambda: self._choisir_ou())
        l.addWidget(b)
        h.addLayout(l)
        self.c_reglages = QCheckBox(_("Reprendre aussi mes réglages (ils remplacent ceux d'ici)"))
        self.c_reglages.setChecked(not self.params.get("comptes"))
        h.addWidget(self.c_reglages)
        self.b_reprendre = QPushButton(_("Montrer le disque et reprendre…"))
        self.b_reprendre.clicked.connect(lambda: self.reprendre())
        h.addWidget(self.b_reprendre, 0, Qt.AlignLeft)
        v.addWidget(g)
        self.barre = QProgressBar()
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        self.etat.setMinimumHeight(52)
        self.etat.setAlignment(Qt.AlignTop)
        v.addWidget(self.etat)
        v.addStretch(1)
        h = QHBoxLayout()
        h.addStretch(1)
        self.b_arret = QPushButton(_("Arrêter"))
        self.b_arret.clicked.connect(lambda: self.tache and self.tache.stopper())
        self.b_arret.hide()
        h.addWidget(self.b_arret)
        self.b_fermer = QPushButton(_("Fermer"))
        self.b_fermer.clicked.connect(self.close)
        h.addWidget(self.b_fermer)
        v.addLayout(h)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        self.resize(660, 470)

    def _choisir_ou(self):
        d = choisir_dossier(self, _("Ranger projets et vidéos dans"), self.ou.text())
        if d:
            self.ou.setText(d)

    def _ouverts(self):
        return [ed.projet.chemin for ed in self.fen.editeurs() if getattr(ed.projet, "chemin", None)] if hasattr(self.fen, "editeurs") else []

    def _oui(self, titre, texte):
        return getattr(self, "_test_oui", None) or QMessageBox.question(self, titre, texte) == QMessageBox.Yes

    def emporter(self, cible=None):
        cible = cible or choisir_dossier(self, _("Le disque externe (ou un dossier dessus)"), "")
        if not cible or self.tache is not None:
            return
        params, ouverts, videos, modeles = self.params, self._ouverts(), self.c_videos.isChecked(), self.c_modeles.isChecked()

        def compte(r):
            (tout, reste), n, pr = r
            libre = E.shutil.disk_usage(cible).free
            if self._oui(_("Emporter tout PhilCut"), _(
                    "{n} fichiers, {p} projet(s) : {t} en tout, {r} à copier. Libre sur ce disque : {l}.\n\nUn projet ouvert et non enregistré part tel qu'il est "
                    "sur le disque dur : enregistrez-le d'abord. Continuer ?", n=n, p=pr, t=E.lisible(tout), r=E.lisible(reste), l=E.lisible(libre))):
                self._lancer(lambda t: E.emporter(params, cible, ouverts, videos, modeles, t.avancer, t.arret_demande), _("Copie vers le disque"), self._emporte)

        def compter(_t):
            L, man = E.inventaire(params, ouverts, videos, modeles)
            return E.taille(L, cible), len(L), len(man["projets"])
        self._lancer(compter, _("PhilCut fait l'inventaire"), compte)

    def _rates(self, r):
        return ("\n" + _("⚠ {n} fichier(s) pas copié(s) : {l}", n=len(r["rates"]), l=" ; ".join(f"{os.path.basename(a)} ({b})" for a, b in r["rates"][:3]))) \
            if r["rates"] else ""

    def _emporte(self, r):
        self.etat.setText(_("✓ {n} fichier(s) copié(s) ({o}) dans « {d} ». Sur l'autre ordinateur : installez PhilCut, ouvrez cette fenêtre, « Reprendre ».",
                            n=r["copies"], o=E.lisible(r["octets"]), d=r["dossier"]) + self._rates(r))

    def reprendre(self, source=None):
        source = source or choisir_dossier(self, _("Le disque externe, ou son dossier « {n} »", n=E.NOM), "")
        if not source or self.tache is not None:
            return
        d = E.trouver(source)
        m = E.lire(d) if d else None
        if not m:
            self.etat.setText(_("✕ Rien à reprendre ici : montrez le disque où vous avez fait « Emporter tout PhilCut »."))
            return
        if not self._oui(_("Reprendre tout PhilCut"), _("Emporté le {q} depuis « {p} » : {n} projet(s), {v} vidéo(s). Les reprendre sur cet ordinateur ?",
                                                        q=m.get("quand", ""), p=m.get("poste", ""), n=len(m.get("projets") or {}), v=len(m.get("videos") or {}))):
            return
        params, ou, regl = self.params, self.ou.text().strip() or os.path.expanduser("~"), self.c_reglages.isChecked()
        self._lancer(lambda t: E.reprendre(params, source, ou, regl, t.avancer, t.arret_demande), _("Reprise depuis le disque"), self._repris)

    def _repris(self, r):
        self.etat.setText(_("✓ {n} fichier(s) ajouté(s), {d} déjà là, {p} projet(s) dans « Récents ». Fermez et rouvrez PhilCut pour tout voir.",
                            n=r["ajoutes"], d=r["deja"], p=len(r["projets"])) + self._rates(r))

    def _lancer(self, travail, texte, fin):
        t = self.tache = Tache(travail, _("Emporter PhilCut"))
        self.taches.append(t)
        self.etat.setText(texte + "…")
        self.barre.setValue(0)
        for w in (self.barre, self.b_arret):
            w.show()
        for w in (self.b_emporter, self.b_reprendre, self.b_fermer):
            w.setEnabled(False)
        t.progression.connect(lambda f, tx="": (self.barre.setValue(int(f * 100)), self.etat.setText(f"{texte} : {tx or ''}")), Qt.QueuedConnection)

        def fini(r, err):
            self.tache = None
            for w in (self.barre, self.b_arret):
                w.hide()
            for w in (self.b_emporter, self.b_reprendre, self.b_fermer):
                w.setEnabled(True)
            if err or r is None:
                self.etat.setText(_("Arrêté. Recommencez quand vous voulez : ce qui est copié ne le sera pas deux fois.") if err is None or isinstance(err, E.Arret)
                                  else "✕ " + texte_erreur(err)[:400])
            else:
                fin(r)
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()

    def closeEvent(self, ev):
        if self.tache is not None:
            ev.ignore()
            return
        super().closeEvent(ev)

    def reject(self):
        self.close()
