"""« Peaufiner : la table de mixage de la voix » (1.4.217) : on écoute, on bouge un curseur, on l'entend aussitôt. Rien n'est écrasé : la voix du
moteur et la musique restent à part, et l'essai d'origine n'est jamais remplacé."""
import os
import time

import numpy as np
from PySide6.QtCore import QIODevice, Qt, QTimer, Signal
from PySide6.QtWidgets import (QCheckBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton, QSlider, QVBoxLayout)

from . import table_voix as TV
from .langue import _
from .taches import Tache, texte_erreur


class Lecture(QIODevice):
    """Le mélange, calculé au moment où la carte son le demande : un curseur s'entend en un dixième de seconde."""

    def __init__(self, table, reglages, parent=None):
        super().__init__(parent)
        self.table, self.reglages, self.pos, self.gain = table, reglages, 0, 1.0
        self.open(QIODevice.ReadOnly)

    def isSequential(self):
        return True

    def bytesAvailable(self):
        return max(0, self.table.n - self.pos) * 4 + super().bytesAvailable()

    def readData(self, maxi):
        n = min(int(maxi) // 4, 8192, self.table.n - self.pos)
        if n <= 0:
            return b""
        y = self.table.mixer(self.pos, n, self.reglages())
        crete = float(np.abs(y).max(initial=0))
        vise = min(1.0, 0.97 / crete) if crete > 0 else 1.0          # descend tout de suite, remonte doucement : pas de saturation
        g = min(vise, self.gain + 0.01)
        y *= np.linspace(min(self.gain, vise), g, n, dtype=np.float32)[:, None]
        self.gain = g
        self.pos += n
        return (np.clip(y, -1, 1) * 32767).astype("<i2").tobytes()

    def writeData(self, _d):
        return -1


class DialogueTable(QDialog):
    enregistre = Signal(str)

    def __init__(self, parent, params, sortie, ecarts=None, nom_variante="", utiliser=None, libelle_utiliser=None):
        super().__init__(parent)
        self.params, self.sortie, self.utiliser = params if params is not None else {}, sortie, utiliser
        self.ecarts, self.table, self.lecture, self.sortie_son, self.taches, self.resultat = ecarts or {}, None, None, None, [], None
        self.setWindowTitle(_("Peaufiner : la table de mixage de la voix"))
        self.setMinimumWidth(620)
        v = QVBoxLayout(self)
        aide = QLabel(_("Ecoutez, bougez un curseur : vous l'entendez tout de suite. « Original » fait entendre la voix telle que le moteur l'a "
                        "rendue. Votre essai d'origine n'est jamais remplacé."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        h = QHBoxLayout()
        self.b_lire = QPushButton(_("▶ Ecouter"))
        self.b_lire.setObjectName("principal")
        self.b_lire.clicked.connect(lambda: self.lire_ou_pause())
        h.addWidget(self.b_lire)
        self.b_original = QPushButton(_("Original"))
        self.b_original.setCheckable(True)
        self.b_original.setToolTip(_("Enfoncé : la voix d'origine ; relâché : la vôtre. Pendant la lecture, sans coupure"))
        h.addWidget(self.b_original)
        self.position = QSlider(Qt.Horizontal)
        self.position.setAccessibleName(_("Position dans le morceau"))
        self.position.setRange(0, 1000)
        self.position.sliderMoved.connect(lambda x: self.aller(x / 1000.0))
        h.addWidget(self.position, 1)
        self.l_temps = QLabel("0:00")
        h.addWidget(self.l_temps)
        v.addLayout(h)
        g = QGridLayout()
        g.setColumnStretch(1, 1)
        self.curseurs, self.valeurs = {}, {}
        for k, (cle, lib, a, b, d, unite, aide_c) in enumerate(TV.CURSEURS):
            lb = QLabel(lib)
            lb.setToolTip(aide_c)
            g.addWidget(lb, k, 0)
            s = QSlider(Qt.Horizontal)
            s.setAccessibleName(lib)
            s.setToolTip(aide_c)
            s.setRange(a, b)
            s.setValue(d)
            s.setTickPosition(QSlider.NoTicks)
            val = QLabel()
            val.setMinimumWidth(56)
            s.valueChanged.connect(lambda x, val=val, u=unite: (val.setText(self._valeur(x, u)), self._change()))
            g.addWidget(s, k, 1)
            g.addWidget(val, k, 2)
            self.curseurs[cle], self.valeurs[cle] = s, val
            if cle == "restaurer":                        # 1.4.219 : montré une fois la voix restaurée
                self._ligne_restaurer = (lb, s, val)
            val.setText(self._valeur(d, unite))
        v.addLayout(g)
        h = QHBoxLayout()
        self.b_restaurer = QPushButton(_("Restaurer la voix par l'IA (gratuit, sur ce poste)"))
        self.b_restaurer.setToolTip(_("Renaissance Small : bruit, écho, son étouffé, saturation. Un curseur « Restaurer » apparaît ensuite : vous dosez "
                                      "et vous jugez à l'écoute. Votre voix n'est pas remplacée"))
        self.b_restaurer.clicked.connect(lambda: self.restaurer())
        h.addWidget(self.b_restaurer)
        h.addStretch(1)
        v.addLayout(h)
        self.c_variante = QCheckBox(_("Ajouter les réglages de la variante « {n} » au chant", n=nom_variante))
        self.c_variante.setToolTip(_("Cochez et décochez pendant l'écoute pour entendre la différence"))
        self.c_variante.toggled.connect(lambda _o: self._change())
        self.c_variante.setVisible(bool(self.ecarts))
        v.addWidget(self.c_variante)
        # un passage mal chanté se refait seul
        h = QHBoxLayout()
        self.b_debut = QPushButton(_("[ Début ici"))
        self.b_debut.clicked.connect(lambda: self._borne(0))
        self.b_fin = QPushButton(_("Fin ici ]"))
        self.b_fin.clicked.connect(lambda: self._borne(1))
        self.l_passage = QLabel()
        self.l_passage.setWordWrap(True)
        v.addWidget(self.l_passage)
        self.b_refaire = QPushButton(_("Refaire ce passage (gratuit)"))
        self.b_refaire.setToolTip(_("Pour des paroles mal comprises : une autre prise de ce passage seulement, en qualité soignée, sur ce poste"))
        self.b_refaire.clicked.connect(lambda: self.refaire())
        self.b_revenir = QPushButton(_("Reprendre l'ancienne prise"))
        self.b_revenir.setToolTip(_("Passe d'une prise à l'autre"))
        self.b_revenir.clicked.connect(lambda: self.revenir())
        self.b_revenir.hide()
        h.addWidget(self.b_debut)
        h.addWidget(self.b_fin)
        h.addWidget(self.b_refaire)
        h.addStretch(1)
        h.addWidget(self.b_revenir)
        v.addLayout(h)
        self.passage = [None, None]
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        v.addWidget(self.barre)
        self.etat = QLabel()
        from .widgets import marquer_etat
        marquer_etat(self.etat, 1)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        h = QHBoxLayout()
        self.b_depart = QPushButton(_("Revenir au départ"))
        self.b_depart.setToolTip(_("Les réglages conseillés"))
        self.b_depart.clicked.connect(lambda: self.poser(TV.DEPART))
        h.addWidget(self.b_depart)
        self.b_garder = QPushButton(_("Garder ces réglages pour les prochains"))
        self.b_garder.clicked.connect(lambda: self.garder_reglages())
        h.addWidget(self.b_garder)
        h.addStretch(1)
        v.addLayout(h)
        h = QHBoxLayout()
        self.b_morceau = QPushButton(_("Enregistrer le morceau…"))
        self.b_morceau.clicked.connect(lambda: self.enregistrer(True))
        h.addWidget(self.b_morceau)
        self.b_voix = QPushButton(_("Enregistrer la voix seule…"))
        self.b_voix.clicked.connect(lambda: self.enregistrer(False))
        h.addWidget(self.b_voix)
        h.addStretch(1)
        self.b_utiliser = QPushButton(libelle_utiliser or _("Utiliser ce morceau"))
        self.b_utiliser.setVisible(utiliser is not None)
        self.b_utiliser.clicked.connect(lambda: self.prendre())
        h.addWidget(self.b_utiliser)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        h.addWidget(b)
        v.addLayout(h)
        self._minuteur = QTimer(self)
        self._minuteur.setInterval(100)
        self._minuteur.timeout.connect(self._tic)
        self._noter = QTimer(self)                        # les réglages de CE morceau sont retenus un instant après le dernier geste
        self._noter.setSingleShot(True)
        self._noter.setInterval(700)
        self._noter.timeout.connect(lambda: self._retenir())
        self._modifie = False
        self.poser(TV.lire_recette(sortie).get("table") or self.params.get("table_voix") or TV.DEPART)
        self._modifie = False
        self._montrer_passage()
        self._actif(False)
        self.preparer()

    # ------------------------------------------------------------------ réglages
    def reglages(self):
        if self.b_original.isChecked():
            return TV.borner(TV.ORIGINAL)
        r = {k: s.value() for k, s in self.curseurs.items()}
        return TV.avec_variante(r, self.ecarts) if self.c_variante.isChecked() else TV.borner(r)

    def poser(self, r):
        r = TV.borner(r)
        for k, s in self.curseurs.items():
            s.setValue(int(round(r[k])))

    def _change(self):
        self._modifie = True
        if hasattr(self, "_noter"):
            if self.b_original.isChecked():               # un curseur touché : on veut entendre le sien
                self.b_original.setChecked(False)
            self._noter.start()

    def _retenir(self):
        try:
            TV.ecrire_recette(self.sortie, table={k: s.value() for k, s in self.curseurs.items()})
        except OSError:
            pass

    def garder_reglages(self):
        self.params["table_voix"] = {k: s.value() for k, s in self.curseurs.items()}
        if hasattr(self.params, "enregistrer"):
            self.params.enregistrer()
        self.etat.setText(_("✓ Ces réglages seront le départ des prochains morceaux."))

    # ------------------------------------------------------------------ calculs
    def _actif(self, oui):
        for b in (self.b_restaurer, self.b_lire, self.b_original, self.position, self.b_debut, self.b_fin, self.b_refaire, self.b_revenir, self.b_morceau, self.b_voix,
                  self.b_utiliser):
            b.setEnabled(oui)
        if oui:
            self._montrer_passage()

    def _lancer(self, travail, titre, fin):
        t = Tache(travail, titre)
        t.lier(self)
        self.taches = [x for x in self.taches if x.isRunning()] + [t]
        self.barre.setValue(0)
        self.barre.show()
        self._actif(False)
        t.progression.connect(lambda f, x: (self.barre.setValue(int(f * 1000)), x and self.etat.setText(x)), Qt.QueuedConnection)

        def fini(r, err):
            self.barre.hide()
            self._actif(self.table is not None)
            if err:
                self.etat.setText(_("Calcul arrêté.") if isinstance(err, InterruptedError) else _("✕ {e}", e=texte_erreur(err)[:400]))
                return
            fin(r)
        t.fini.connect(fini, Qt.QueuedConnection)
        t.start()
        return t

    def preparer(self, message=""):
        self.arreter()
        sortie = self.sortie

        def fin(table):
            self.table = table
            self._actif(True)
            for w in self._ligne_restaurer:
                w.setVisible(table.restauree)
            self.b_restaurer.setVisible(not table.restauree)
            self.etat.setText(message or _("Prêt : lancez l'écoute, puis réglez."))
            self._montrer_passage()
        return self._lancer(lambda t: TV.ouvrir(sortie, t.avancer), _("Table de mixage de la voix"), fin)

    # ------------------------------------------------------------------ écoute
    def _sink(self):
        from PySide6.QtMultimedia import QAudioFormat, QAudioSink, QMediaDevices
        f = QAudioFormat()
        f.setSampleRate(TV.TAUX)
        f.setChannelCount(2)
        f.setSampleFormat(QAudioFormat.Int16)
        s = QAudioSink(QMediaDevices.defaultAudioOutput(), f, self)
        s.setBufferSize(int(TV.TAUX * 0.12) * 4)
        return s

    def lire_ou_pause(self):
        if self.table is None:
            return
        if self.lecture is not None:
            return self.arreter()
        pos = int(self.position.value() / 1000.0 * self.table.n)
        self.lecture = Lecture(self.table, self.reglages, self)
        self.lecture.pos = 0 if pos >= self.table.n - 2000 else pos
        self.sortie_son = self._sink()
        self.sortie_son.start(self.lecture)
        self.b_lire.setText(_("⏸ Pause"))
        self._minuteur.start()

    def aller(self, fraction):
        if self.table is not None:
            if self.lecture is not None:
                self.lecture.pos = int(max(0.0, min(1.0, fraction)) * (self.table.n - 1))
            self.l_temps.setText(self._mn(fraction * self.table.n / TV.TAUX))

    def _tic(self):
        if self.lecture is None or self.table is None:
            return
        if not self.position.isSliderDown():
            self.position.setValue(int(1000 * self.lecture.pos / max(1, self.table.n)))
            self.l_temps.setText(self._mn(self.lecture.pos / TV.TAUX))
        if self.lecture.pos >= self.table.n:
            self._fins = getattr(self, "_fins", 0) + 1
            if self._fins > 3:                            # la carte son a fini de jouer ce qu'elle avait reçu
                self.arreter()
                self.position.setValue(0)
        else:
            self._fins = 0

    def arreter(self):
        self._minuteur.stop()
        if self.sortie_son is not None:
            self.sortie_son.stop()
            self.sortie_son.deleteLater()
            self.sortie_son = None
        if self.lecture is not None:
            self.lecture.close()
            self.lecture.deleteLater()
            self.lecture = None
        self.b_lire.setText(_("▶ Ecouter"))

    @staticmethod
    def _valeur(x, unite):
        return f"{x:+d} {unite}" if unite == "dB" and x else f"{x} {unite}"

    @staticmethod
    def _mn(s):
        return f"{int(s) // 60}:{int(s) % 60:02d}"

    # ------------------------------------------------------------------ un passage
    def _borne(self, k):
        t = self.position.value() / 1000.0 * self.table.n / TV.TAUX
        self.passage[k] = round(t, 2)
        a, b = self.passage
        if a is not None and b is not None and b <= a:
            self.passage[1 - k] = None
        self._montrer_passage()

    def _montrer_passage(self):
        a, b = self.passage
        self.l_passage.setText(_("Passage à refaire : de {a} à {b}", a=self._mn(a) if a is not None else "…", b=self._mn(b) if b is not None else "…")
                               if a is not None or b is not None else _("Des paroles mal comprises ? Marquez le début et la fin du passage pendant l'écoute, il sera refait seul."))
        self.b_refaire.setEnabled(self.table is not None and a is not None and b is not None)

    def refaire(self):
        a, b = self.passage
        if a is None or b is None:
            return
        self.arreter()
        params, sortie = self.params, self.sortie

        def fin(_r):
            self.b_revenir.show()
            self.position.setValue(int(1000 * max(0, a - 1) * TV.TAUX / self.table.n))
            self.preparer(_("✓ Passage refait. Ecoutez-le ; « Reprendre l'ancienne prise » revient en arrière."))
        self._lancer(lambda t: TV.refaire_passage(sortie, a, b, params, 50, t.avancer, t.arret_demande), _("Un passage rechanté"), fin)

    def restaurer(self):
        """1.4.219 : la voix passe par Renaissance ; le modèle est téléchargé une fois, après accord."""
        from . import packs_ia as P, renaissance as R
        if R.manquant(self.params):
            if not P.modeles().get(R.CLE):
                self.etat.setText(_("✕ Le modèle de restauration n'est pas disponible (pas de réseau ?)."))
                return
            from PySide6.QtWidgets import QMessageBox
            if getattr(self, "_test_oui", None) is None and QMessageBox.question(
                    self, _("Restaurer la voix"), _("Télécharger le modèle « Restaurer une voix chantée » (environ 45 Mo, gratuit, licence MIT) ? "
                                                    "Il reste ensuite sur ce poste.")) != QMessageBox.Yes:
                return
        sortie = self.sortie

        def travail(t):
            if R.manquant(self.params):
                P.installer(R.CLE, lambda f, x="": t.avancer(0.3 * f, x), t.arret_demande)
            return TV.restaurer(sortie, lambda f: t.avancer(0.3 + 0.7 * f, _("La voix est restaurée sur ce poste…")), t.arret_demande)

        def fin(_r):
            self.curseurs["restaurer"].setValue(50)
            self.preparer(_("✓ Voix restaurée, dosée à 50 %. Ecoutez, puis bougez « Restaurer » : à gauche la vôtre, à droite la restaurée."))
        self.arreter()
        self._lancer(travail, _("Voix restaurée"), fin)

    def revenir(self):
        if TV.revenir(self.sortie):
            self.preparer(_("✓ L'autre prise est revenue."))

    # ------------------------------------------------------------------ garder
    def _fichier(self, musique):
        base = os.path.splitext(self.sortie)[0]
        return f"{base} {'peaufiné' if musique else 'voix peaufinée'} {time.strftime('%H%M%S')}.wav"

    def _rendre(self, musique, fin):
        from . import atelier_son as S
        self.arreter()
        table, r, f = self.table, self.reglages(), self._fichier(musique)

        def travail(t):
            t.avancer(0.2, _("Le morceau est enregistré…"))
            return S.ecrire_wav(table.rendre(r, musique), f, TV.TAUX)
        return self._lancer(travail, _("Table de mixage de la voix"), fin)

    def enregistrer(self, musique):
        def fin(f):
            from .dialogues_creatif import enregistrer_copie
            self.resultat = f if musique else self.resultat
            c = enregistrer_copie(self, f, self.params)
            self.etat.setText(_("✓ Copie enregistrée : {f}", f=c) if c else _("Rien n'a été copié ; le son reste dans le dossier des chants de PhilCut."))
            self.enregistre.emit(f)
        return self._rendre(musique, fin)

    def prendre(self):
        def fin(f):
            self.resultat = f
            self.utiliser(f)
            self.etat.setText(_("✓ Morceau peaufiné utilisé (Annuler pour revenir à l'ancien)."))
        return self._rendre(True, fin)

    def done(self, r):
        self.arreter()
        if self._noter.isActive():
            self._noter.stop()
            self._retenir()
        for t in self.taches:
            if t.isRunning():
                t.stopper()
                t.wait(8000)
        super().done(r)

    def closeEvent(self, e):
        self.done(QDialog.Rejected)
        super().closeEvent(e)


def ouvrir(parent, params, sortie, **k):
    """La table, si la voix et la musique de ce chant sont là ; sinon None."""
    if not TV.possible(sortie):
        return None
    d = DialogueTable(parent, params, sortie, **k)
    d.exec()
    return d.resultat
