"""« Chanter avec ma voix » (1.4.73) : la voix d'un morceau prend le timbre d'un enregistrement de votre voix, sur ce poste
(Seed-VC). Essai sur 20 s avant de fabriquer tout le morceau ; rien n'est posé sans clic."""
import os
import tempfile
import time

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QProgressBar, QPushButton,
                               QSlider, QSpinBox, QVBoxLayout)

from . import labo_local as LL
from .langue import _
from .taches import Tache, texte_erreur

SONS = " (*.mp3 *.wav *.flac *.ogg *.m4a *.aac *.opus *.mp4 *.mkv *.webm)"


class DialogueChanter(QDialog):
    def __init__(self, parent, params, morceau=None, reference=None, utiliser=None, libelle_utiliser=None):
        super().__init__(parent)
        self.params = params or {}
        self.morceau, self.reference = morceau, reference
        self.utiliser = utiliser
        self.taches, self.tache, self.resultat, self.lecteur = [], None, None, None
        self.setWindowTitle(_("Chanter avec ma voix"))
        self.setMinimumWidth(560)
        v = QVBoxLayout(self)
        aide = QLabel(_("La mélodie et les paroles du morceau sont gardées ; la voix qui chante prend le timbre de votre "
                        "enregistrement. Le résultat ressemble à votre voix, plus ou moins selon « Ressemblance » : ce n'est "
                        "pas une copie parfaite. Calcul gratuit, sur ce poste ; rien n'est envoyé."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        g = QGridLayout()
        g.setColumnStretch(1, 1)
        g.addWidget(QLabel(_("Morceau")), 0, 0)
        self.l_morceau = QLabel()
        self.l_morceau.setWordWrap(True)
        g.addWidget(self.l_morceau, 0, 1)
        b = QPushButton(_("Choisir…"))
        b.clicked.connect(self.choisir_morceau)
        g.addWidget(b, 0, 2)
        g.addWidget(QLabel(_("Votre voix")), 1, 0)
        self.l_ref = QLabel()
        self.l_ref.setWordWrap(True)
        g.addWidget(self.l_ref, 1, 1)
        b = QPushButton(_("Choisir…"))
        b.clicked.connect(self.choisir_reference)
        g.addWidget(b, 1, 2)
        conseil = QLabel(_("10 à 25 secondes de la voix seule, sans musique ni écho ; chantée, c'est encore mieux."))
        conseil.setWordWrap(True)
        conseil.setStyleSheet("color:#888")
        g.addWidget(conseil, 2, 1, 1, 2)
        self.accord = QCheckBox(_("C'est ma voix, ou celle d'une personne qui a donné son accord"))
        self.accord.toggled.connect(self._maj)
        g.addWidget(self.accord, 3, 0, 1, 3)
        g.addWidget(QLabel(_("Ressemblance")), 4, 0)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("plus libre")))
        self.ressemblance = QSlider(Qt.Horizontal)
        self.ressemblance.setRange(0, 100)
        self.ressemblance.setValue(60)
        self.ressemblance.setToolTip(_("Force avec laquelle le moteur suit votre voix. A droite, plus proche de votre "
                                       "enregistrement ; à gauche, plus libre. L'écart s'entend, sans être spectaculaire : "
                                       "faites un essai à chaque bout."))
        h.addWidget(self.ressemblance, 1)
        h.addWidget(QLabel(_("plus proche")))
        g.addLayout(h, 4, 1, 1, 2)
        g.addWidget(QLabel(_("Voix d'origine")), 5, 0)
        h = QHBoxLayout()
        self.garder = QSlider(Qt.Horizontal)
        self.garder.setRange(0, 50)
        self.garder.setValue(0)
        self.garder.setToolTip(_("Laisse entendre un peu de l'ancienne voix sous la vôtre (0 = plus du tout)"))
        self.l_garder = QLabel()
        self.garder.valueChanged.connect(lambda x: self.l_garder.setText(_("{p} % gardés", p=x)))
        h.addWidget(self.garder, 1)
        h.addWidget(self.l_garder)
        g.addLayout(h, 5, 1, 1, 2)
        g.addWidget(QLabel(_("Hauteur")), 6, 0)
        self.hauteur = QComboBox()
        self.hauteur.addItem(_("Garder la mélodie telle quelle"), 0)
        self.hauteur.addItem(_("Une octave plus bas"), -12)
        self.hauteur.addItem(_("Une octave plus haut"), 12)
        self.hauteur.setToolTip(_("Seul un saut d'une octave reste dans la tonalité de la musique. Utile si la mélodie est "
                                  "trop haute ou trop basse pour votre voix."))
        g.addWidget(self.hauteur, 6, 1, 1, 2)
        g.addWidget(QLabel(_("Qualité")), 7, 0)
        self.qualite = QComboBox()
        self.qualite.addItem(_("Rapide"), 15)
        self.qualite.addItem(_("Normale"), 30)
        self.qualite.addItem(_("Soignée (plus long)"), 50)
        self.qualite.setCurrentIndex(1)
        g.addWidget(self.qualite, 7, 1, 1, 2)
        v.addLayout(g)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Essai à partir de")))
        self.depart = QSpinBox()
        self.depart.setRange(0, 3600)
        self.depart.setSuffix(" s")
        self.depart.setValue(30)
        self.depart.setToolTip(_("L'essai dure 20 s : choisissez un passage chanté"))
        h.addWidget(self.depart)
        self.b_essai = QPushButton(_("▶ Essai sur 20 s"))
        self.b_essai.clicked.connect(lambda: self.lancer(True))
        h.addWidget(self.b_essai)
        h.addStretch(1)
        self.b_tout = QPushButton(_("Fabriquer tout le morceau"))
        self.b_tout.clicked.connect(lambda: self.lancer(False))
        h.addWidget(self.b_tout)
        v.addLayout(h)
        self.manque = QLabel()
        self.manque.setWordWrap(True)
        self.manque.setStyleSheet("color:#c77")
        v.addWidget(self.manque)
        self.b_installer = QPushButton(_("Ouvrir Préférences › IA locale"))
        self.b_installer.clicked.connect(self._preferences)
        v.addWidget(self.b_installer)
        self.barre = QProgressBar()
        self.barre.setRange(0, 1000)
        self.barre.hide()
        v.addWidget(self.barre)
        self.etat = QLabel()
        from .widgets import marquer_etat
        marquer_etat(self.etat)
        self.etat.setWordWrap(True)
        v.addWidget(self.etat)
        self.actions = QHBoxLayout()
        v.addLayout(self.actions)
        hb = QHBoxLayout()
        self.b_arreter = QPushButton(_("Arrêter"))
        self.b_arreter.clicked.connect(self.arreter)
        self.b_arreter.hide()
        hb.addWidget(self.b_arreter)
        hb.addStretch(1)
        b = QPushButton(_("Fermer"))
        b.clicked.connect(self.close)
        hb.addWidget(b)
        v.addLayout(hb)
        self.libelle_utiliser = libelle_utiliser or _("Utiliser ce morceau")
        self.garder.valueChanged.emit(0)
        self._maj()

    # ------------------------------------------------------------------ choix
    def choisir_morceau(self):
        from .widgets import ouvrir_fichier
        ch = ouvrir_fichier(self, _("Morceau à chanter avec votre voix"), _("Sons") + SONS, "musique", self.params)
        if ch:
            self.morceau = ch
            self._maj()

    def choisir_reference(self):
        from .widgets import ouvrir_fichier
        ch = ouvrir_fichier(self, _("Enregistrement de votre voix"), _("Sons") + SONS, "musique", self.params)
        if ch:
            self.reference = ch
            self.accord.setChecked(False)          # l'accord se redonne pour chaque nouvelle voix
            self._maj()

    def _maj(self):
        self.l_morceau.setText(os.path.basename(self.morceau) if self.morceau else _("(aucun)"))
        self.l_ref.setText(os.path.basename(self.reference) if self.reference else _("(aucune)"))
        m = LL.manque("voixchant")
        if not m and not self.morceau:
            m = _("Choisissez le morceau.")
        elif not m and not self.reference:
            m = _("Choisissez un enregistrement de votre voix.")
        elif not m and not self.accord.isChecked():
            m = _("Cochez la case d'accord : seulement votre voix, ou celle d'une personne d'accord.")
        if not m:
            m = LL.lent()
        self.manque.setText(m)
        self.manque.setVisible(bool(m))
        import sys
        self.b_installer.setVisible(bool(LL.manque("voixchant")) and sys.platform == "win32")
        libre = not (self.tache is not None and self.tache.isRunning())
        ok = libre and not LL.manque("voixchant") and bool(self.morceau and self.reference and self.accord.isChecked())
        self.b_essai.setEnabled(ok)
        self.b_tout.setEnabled(ok)

    def _preferences(self):
        f = self.parent().window() if self.parent() else None
        if f is not None and hasattr(f, "preferences"):
            f.preferences(_("IA locale"))
        self._maj()

    # ------------------------------------------------------------------ calcul
    def lancer(self, essai):
        from . import moteur
        if self.lecteur is not None:
            self.lecteur.stop()
        morceau, ref = self.morceau, self.reference
        cfg = 0.3 + 0.7 * self.ressemblance.value() / 100.0
        garder, demi, pas = self.garder.value() / 100.0, int(self.hauteur.currentData()), int(self.qualite.currentData())
        depart, params = self.depart.value(), self.params
        base = os.path.splitext(os.path.basename(morceau))[0][:40]
        sortie = os.path.join(LL.dossier_sorties(), f"{base} {'essai ' if essai else ''}ma voix {int(time.time())}.wav")

        def faire(t):
            src = morceau
            if essai:
                src = os.path.join(tempfile.mkdtemp(prefix="philcut-essai-chant-"), "essai.wav")
                moteur.lancer(["-y", "-v", "error", "-ss", str(depart), "-i", morceau, "-t", "20", "-ac", "2", "-ar", "44100", src])
            return LL.chanter_avec_ma_voix(src, ref, sortie, cfg, demi, garder, params, t.avancer, lambda: t.arret, pas=pas)
        self.tache = Tache(faire, _("Chanter avec ma voix"))
        self.taches.append(self.tache)
        self.tache.lier(self)
        self.tache.progression.connect(self._avance)
        self.tache.fini.connect(lambda r, e: self._fini(r, e, essai))
        self._t0 = time.monotonic()
        self.barre.setValue(0)
        self.barre.show()
        self.b_arreter.show()
        self._vider_actions()
        self.etat.setText(_("Préparation…"))
        self.tache.start()
        self._maj()

    def _avance(self, f, txt):
        self.barre.setValue(int(f * 1000))
        e = time.monotonic() - self._t0
        reste = f" · {_('reste environ {r} s', r=int(e / f - e))}" if 0.05 < f < 0.99 else ""
        self.etat.setText(f"{txt or _('Calcul…')} — {_('écoulé {e} s', e=int(e))}{reste}")

    def arreter(self):
        if self.tache is not None:
            self.tache.stopper()
            self.etat.setText(_("Arrêt demandé…"))

    def _fini(self, r, err, essai):
        self.barre.hide()
        self.b_arreter.hide()
        self._maj()
        if err:
            if isinstance(err, InterruptedError) or getattr(self.tache, "arret", False):
                self.etat.setText(_("Calcul arrêté."))
            else:
                self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:600]))
            return
        self.resultat = r
        self.etat.setText(_("Essai prêt : écoutez-le, changez les réglages si besoin, puis « Fabriquer tout le morceau ».")
                          if essai else _("Morceau prêt avec votre voix. Ecoutez-le, puis choisissez :"))
        self._action("▶ " + _("Écouter"), self.ecouter)
        if not essai:
            if self.utiliser:
                self._action(self.libelle_utiliser, self._utiliser)
            self._action(_("Enregistrer sous…"), self._enregistrer)
        self.ecouter()

    def _vider_actions(self):
        while self.actions.count():
            w = self.actions.takeAt(0).widget()
            if w:
                w.deleteLater()

    def _action(self, texte, fn):
        b = QPushButton(texte)
        b.clicked.connect(fn)
        self.actions.addWidget(b)
        return b

    def ecouter(self):
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        if not self.resultat:
            return
        if self.lecteur is None:
            self.lecteur, self._sortie = QMediaPlayer(self), QAudioOutput(self)
            self.lecteur.setAudioOutput(self._sortie)
        if self.lecteur.playbackState() == QMediaPlayer.PlayingState and self.lecteur.source() == QUrl.fromLocalFile(self.resultat):
            self.lecteur.pause()
            return
        if self.lecteur.source() != QUrl.fromLocalFile(self.resultat):
            self.lecteur.setSource(QUrl.fromLocalFile(self.resultat))
        self.lecteur.play()

    def _utiliser(self):
        if self.lecteur is not None:
            self.lecteur.stop()
        self.utiliser(self.resultat)
        self.etat.setText(_("✓ Morceau avec votre voix utilisé (Annuler pour revenir à l'ancien)."))

    def _enregistrer(self):
        from .dialogues_creatif import enregistrer_copie
        c = enregistrer_copie(self, self.resultat, self.params)
        if c:
            self.etat.setText(_("✓ Copie enregistrée : {f}", f=c))

    def closeEvent(self, e):
        if self.lecteur is not None:
            self.lecteur.stop()
        super().closeEvent(e)
