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
        self.nom_voix = ""                               # nom de la voix de la bibliothèque, plus clair que celui du fichier
        self.ecarts, self.nom_variante = {}, ""          # 1.4.217 : ce que la variante choisie change, pour la table de mixage
        self.creee = ""                                  # nom d'une voix inventée par PhilCut : elle n'est à personne, aucun accord à donner
        self.taches, self.tache, self.resultat, self.lecteur = [], None, None, None
        self.setWindowTitle(_("Chanter avec ma voix"))
        self.setMinimumWidth(560)
        v = QVBoxLayout(self)
        aide = QLabel(_("1. Le morceau. 2. La voix. 3. « Essai sur 20 s ». Le chanteur d'origine est enlevé et remplacé par la voix "
                        "choisie ; la mélodie, les paroles et la musique restent. Gratuit, sur ce poste ; rien n'est envoyé."))
        aide.setWordWrap(True)
        v.addWidget(aide)
        g = QGridLayout()
        g.setColumnStretch(1, 1)
        g.setVerticalSpacing(8)
        g.addWidget(QLabel(_("Morceau")), 0, 0)
        self.l_morceau = QLabel()
        self.l_morceau.setWordWrap(True)
        g.addWidget(self.l_morceau, 0, 1)
        hm = QHBoxLayout()
        # 1.4.200 (Philippe, 25/12 : « je ne peux pas écouter ça ») : le morceau et la voix s'écoutent avant de lancer
        self.b_ec_morceau = QPushButton(_("▶ Écouter"))
        self.b_ec_morceau.clicked.connect(lambda: self.ecouter(self.morceau))
        hm.addWidget(self.b_ec_morceau)
        b = QPushButton(_("Choisir…"))
        b.clicked.connect(lambda: self.choisir_morceau())
        hm.addWidget(b)
        g.addLayout(hm, 0, 2)
        g.addWidget(QLabel(_("La voix")), 1, 0)
        self.l_ref = QLabel()
        self.l_ref.setWordWrap(True)
        g.addWidget(self.l_ref, 1, 1)
        hb = QHBoxLayout()
        self.b_ec_voix = QPushButton(_("▶ Écouter"))
        self.b_ec_voix.clicked.connect(lambda: self.ecouter(self.reference))
        hb.addWidget(self.b_ec_voix)
        b = QPushButton(_("Choisir…"))
        b.clicked.connect(self.choisir_reference)
        hb.addWidget(b)
        # 1.4.111 (Philippe, 13/12 01h02 : « choisir voix provient d'un fichier mais cela peut être de la bibliothèque »)
        b = QPushButton(_("Ma bibliothèque…"))
        b.setToolTip(_("Une voix gardée dans votre bibliothèque (timbre ou voix parlée), avec l'accord déjà donné"))
        b.clicked.connect(lambda: self.choisir_voix_biblio())
        hb.addWidget(b)
        g.addLayout(hb, 1, 2)
        conseil = QLabel(_("10 à 25 secondes de la voix seule, sans musique ni écho ; chantée, c'est encore mieux."))
        conseil.setWordWrap(True)
        conseil.setStyleSheet("color:#888")
        g.addWidget(conseil, 2, 1, 1, 2)
        # 1.4.111 (Philippe : « quand on met un enregistrement de voix il faut se servir des outils pour séparer la voix du
        # reste ») : la voix est isolée (musique, bruits, écho retirés) sur ce poste avant d'en prendre le timbre
        from . import separation as SEP
        self.isoler = QCheckBox(_("Isoler la voix de l'enregistrement (musique et bruits retirés, gratuit, sur ce poste)"))
        m_sep = SEP.manquant(self.params)
        self.isoler.setChecked(not m_sep)
        self.isoler.setEnabled(not m_sep)
        self.isoler.setToolTip(m_sep or _("Utile pour une voix prise dans une vidéo ou une chanson ; inutile pour une voix déjà "
                                          "seule"))
        self.accord = QCheckBox(_("C'est ma voix, ou celle d'une personne qui a donné son accord"))
        self.accord.toggled.connect(self._maj)
        g.addWidget(self.accord, 3, 0, 1, 3)
        # 1.4.213 (Philippe, 26/12 : « j'ai ma voix, pourquoi ces curseurs ? ») : rien à régler d'office ; le reste est replié
        from PySide6.QtWidgets import QToolButton, QWidget
        self.b_fins = QToolButton()
        self.b_fins.setAutoRaise(True)
        self.b_fins.setCheckable(True)
        self.b_fins.setText(_("▸ Réglages fins"))
        self.boite_fins = QWidget()
        g_haut, g = g, QGridLayout(self.boite_fins)
        g.setContentsMargins(12, 0, 0, 0)
        g.setColumnStretch(1, 1)
        self.boite_fins.hide()
        self.b_fins.toggled.connect(lambda o: (self.boite_fins.setVisible(o), self.b_fins.setText(_("▾ Réglages fins") if o else _("▸ Réglages fins")),
                                               self.adjustSize(), self._ajuster()))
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
        g.addWidget(QLabel(_("Laisser entendre l'ancienne voix")), 5, 0)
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
        self.hauteur.addItem(_("Automatique : l'octave de la voix choisie"), "auto")      # 1.4.197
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
        g.addWidget(self.isoler, 8, 0, 1, 3)
        v.addLayout(g_haut)
        v.addWidget(self.b_fins)
        v.addWidget(self.boite_fins)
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

    def _ajuster(self):
        """1.4.215 (Philippe, 27/12 : boutons l'un sur l'autre après un essai) : un message ou un bouton de plus agrandit la fenêtre au lieu
        de tasser les lignes ; elle ne dépasse jamais l'écran."""
        from PySide6.QtCore import QTimer

        def faire():
            try:
                self.layout().activate()
                h = max(self.layout().totalHeightForWidth(self.width()), self.layout().totalMinimumSize().height())
                ecran = self.screen()
                if ecran is not None:
                    h = min(h, ecran.availableGeometry().height() - 60)
                if h > self.height():
                    self.resize(self.width(), h)
            except RuntimeError:                         # fenêtre fermée entre-temps
                pass
        QTimer.singleShot(0, self, faire)

    def showEvent(self, e):
        super().showEvent(e)
        self._ajuster()

    # ------------------------------------------------------------------ choix
    def choisir_morceau(self, ch=None):
        from .widgets import ouvrir_fichier
        if ch is None:
            ch = ouvrir_fichier(self, _("Morceau à chanter avec votre voix"), _("Sons") + SONS, "musique", self.params)
        if ch:
            # 1.4.111 (Philippe : « le morceau choisit une vidéo, mais si vidéo muette, peut-on lier cela à la Fabrique IA ») :
            # un fichier sans son n'est pas pris ; PhilCut propose de créer le morceau
            from . import moteur
            try:
                sans_son = not (moteur.sonder(ch) or {}).get("audio")
            except Exception:      # noqa: BLE001
                sans_son = False
            if sans_son:
                self.morceau = None
                self._vider_actions()
                self.etat.setText(_("« {f} » n'a pas de son : choisissez un morceau, ou créez-en un.", f=os.path.basename(ch)))
                self._action(_("Créer le morceau : Fabrique IA › Musique…"), self.creer_morceau)
                self._maj()
                return None
            self.morceau = ch
            self._maj()
        return ch

    def creer_morceau(self):
        """La Fabrique musique du projet ouvert ; le morceau créé se choisit ensuite ici."""
        f = self.parent().window() if self.parent() else None
        ed = getattr(f, "editeur_courant", lambda: None)() if f is not None else None
        if ed is not None and hasattr(ed, "fabrique_musique"):
            ed.fabrique_musique()
        elif f is not None and hasattr(f, "menu_fabrique"):
            f.menu_fabrique(None, _("Musique"))

    def choisir_voix_biblio(self, entree=None):
        """Une voix de la bibliothèque : son timbre gardé, sinon une voix parlée ; l'accord a été donné en la gardant."""
        from .dialogues_bibliotheque_creations import choisir_entree
        e = entree or choisir_entree(self, self.params, ("voix",), _("Ma voix, depuis la bibliothèque"))
        if not e:
            return None
        from . import voix_familles as VF
        if not entree and VF.variantes(e):               # 1.4.213 (Philippe : « on n'a plus les timbres chaud, doux ») : la variante se choisit ici
            va = self._choisir_variante(e)
            if va is None:
                return None
            if va:
                return self._prendre_variante(e, va)
        ch, seule = next(((c, s) for x, c, s, _r in VF.voix_chantees(self.params) if x["id"] == e.get("id") and c), ("", True))
        if not ch:                                       # accord non coché : l'enregistrement est pris, la case reste à cocher
            fi = e.get("fichiers") or {}
            ch = fi.get("voix_seule") or next((v for k, v in sorted(fi.items()) if k == "parole" or k.startswith("parole_")), None)
        if not ch and not (e.get("donnees") or {}).get("reel"):
            self.proposer_extrait(e)
            return None
        if not ch or not os.path.exists(ch):
            self.etat.setText(_("« {n} » n'a pas d'enregistrement de voix gardé (seulement une description).", n=e.get("nom", "")))
            return None
        if VF.creee(e, ch):
            return self.poser_creee(e["nom"], ch)
        self.reference, self.creee, self.nom_voix, self.ecarts = ch, "", VF.nom_affiche(e), {}
        accord = bool((e.get("donnees") or {}).get("accord") or e.get("accord"))
        self.accord.setChecked(accord)
        self.isoler.setChecked(not seule and self.isoler.isEnabled())      # une voix gardée est déjà seule, un fichier ajouté non
        self._maj()
        return ch

    def _choisir_variante(self, e):
        """Une variante de cette voix ; {} : la voix normale ; None : annulé."""
        from PySide6.QtWidgets import QInputDialog
        from . import voix_familles as VF
        vs = VF.variantes(e)
        if getattr(self, "_test_variante", None) is not None:
            return self._test_variante(vs)
        noms = [_("Normale")] + [x["nom"] for x in vs]
        nom, ok = QInputDialog.getItem(self, VF.nom_affiche(e), _("Quelle variante de cette voix ?"), noms, 0, False)
        return None if not ok else {} if nom == noms[0] else vs[noms.index(nom) - 1]

    def _prendre_variante(self, e, va):
        from . import voix_familles as VF
        if not VF.son_reel(e):                           # voix inventée : l'extrait de cette variante, ou on propose de la faire chanter
            ch = VF.extrait_de(e, va)
            if ch and os.path.exists(ch):
                return self.poser_creee(VF.nom_affiche(e) + " › " + va["nom"], ch)
            self.proposer_extrait(e, va)
            return None
        params, nom = self.params, VF.nom_affiche(e) + " › " + va["nom"]
        ecarts = VF.ecarts(e, va)

        def fin(r, err):
            self.barre.hide()
            self.b_arreter.hide()
            if err or not r:
                self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:400]) if err else _("Calcul arrêté."))
            else:
                self.reference, self.creee, self.nom_voix = r, "", nom
                self.ecarts, self.nom_variante = ecarts, va["nom"]
                self.accord.setChecked(True)             # l'accord est dans la fiche
                self.isoler.setChecked(False)
                self.etat.setText(_("✓ « {n} » : écoutez-la, puis faites un essai sur 20 s.", n=nom))
            self._maj()
        self._demarrer(Tache(lambda t: VF.timbre_regle(params, e, va), _("Variante d'une voix")), fin)
        return nom

    def poser_creee(self, nom, chemin):
        """1.4.200 (Philippe, 25/12 : « gardez ma voix, or je ne peux pas écouter ça ») : une voix inventée (Archangel) sert de timbre."""
        self.reference, self.creee, self.ecarts = chemin, nom, {}
        self.isoler.setChecked(self.isoler.isEnabled())      # son extrait a un piano derrière
        self._vider_actions()
        self._maj()
        return chemin

    def proposer_extrait(self, e, variante=None):
        """Cette voix n'a encore jamais chanté : PhilCut la fait chanter une fois, sur ce poste ; vous l'écoutez, elle est gardée."""
        from . import voix_familles as VF
        nom = VF.nom_affiche(e) + (" › " + variante["nom"] if variante else "")
        self._vider_actions()
        self.etat.setText(_("« {n} » est décrite, mais n'a encore jamais chanté.", n=nom))
        self._action(_("Faire chanter « {n} » 15 s (gratuit, sur ce poste)", n=nom), lambda: self.creer_extrait(e, variante))

    def creer_extrait(self, e, variante=None):
        from . import voix_familles as VF
        params, c = self.params, VF.choix(e, variante)
        sortie = os.path.join(VF.dossier_extraits(), f"pre_{os.getpid()}_{int(time.time())}.wav")

        def fin(r, err):
            self.barre.hide()
            self.b_arreter.hide()
            if err or not r:
                self.etat.setText(_("✕ {e}", e=texte_erreur(err)[:400]) if err else _("Calcul arrêté."))
                self._maj()
                return
            e2 = VF.garder_extrait(params, e, r, variante) or e
            self.poser_creee(c["nom"], VF.extrait_de(e2, next((v for v in VF.variantes(e2) if variante and v["id"] == variante["id"]), None)) or r)
            self.etat.setText(_("✓ Voici « {n} » : si elle vous plaît, faites un essai sur 20 s.", n=c["nom"]))
            self.ecouter(self.reference)
        self._demarrer(Tache(lambda t: VF.preecoute(c["voix_decrite"]["en"], "", sortie, params, "en", "local", c.get("reference"), 15,
                                                    lambda f, x="": t.avancer(f, x), lambda: t.arret), _("Pré-écoute d'une voix")), fin)

    def choisir_reference(self):
        from .widgets import ouvrir_fichier
        ch = ouvrir_fichier(self, _("Enregistrement de votre voix"), _("Sons") + SONS, "musique", self.params)
        if ch:
            self.reference, self.creee, self.nom_voix, self.ecarts = ch, "", "", {}
            self.accord.setChecked(False)          # l'accord se redonne pour chaque nouvelle voix
            self._maj()

    def _maj(self):
        self.l_morceau.setText(os.path.basename(self.morceau) if self.morceau else _("(aucun)"))
        self.l_ref.setText(_("{n} (voix créée par PhilCut)", n=self.creee) if self.creee else
                           self.nom_voix or os.path.basename(self.reference) if self.reference else _("(aucune)"))
        self.accord.setVisible(not self.creee)
        self.b_ec_morceau.setEnabled(bool(self.morceau))
        self.b_ec_voix.setEnabled(bool(self.reference))
        permis = bool(self.creee) or self.accord.isChecked()
        m = LL.manque("voixchant")
        if not m and not self.morceau:
            m = _("Choisissez le morceau.")
        elif not m and not self.reference:
            m = _("Choisissez un enregistrement de votre voix.")
        elif not m and not permis:
            m = _("Cochez la case d'accord : seulement votre voix, ou celle d'une personne d'accord.")
        if not m:
            m = LL.lent()
        self.manque.setText(m)
        self.manque.setVisible(bool(m))
        import sys
        self.b_installer.setVisible(bool(LL.manque("voixchant")) and sys.platform == "win32")
        libre = not (self.tache is not None and self.tache.isRunning())
        ok = libre and not LL.manque("voixchant") and bool(self.morceau and self.reference and permis)
        self.b_essai.setEnabled(ok)
        self.b_tout.setEnabled(ok)
        self._ajuster()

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
        isoler = self.isoler.isChecked() and self.isoler.isEnabled()
        garder, demi, pas = self.garder.value() / 100.0, self.hauteur.currentData(), int(self.qualite.currentData())
        depart, params = self.depart.value(), self.params
        base = os.path.splitext(os.path.basename(morceau))[0][:40]
        sortie = os.path.join(LL.dossier_sorties(), f"{base} {'essai ' if essai else ''}ma voix {int(time.time())}.wav")

        from . import voix_entrainement as VE
        modele = VE.modele_de_reference(params, ref)         # avant d'isoler : le fichier isolé n'est plus celui de la fiche

        def faire(t):
            nonlocal ref
            if isoler:                                  # 1.4.111 : la voix seule, comme « Séparer voix, musique et bruits »
                from . import levres
                t.avancer(0.0, _("Voix isolée de l'enregistrement (sur ce poste)…"))
                ref = levres.isoler_voix(ref, params, lambda f, txt="": t.avancer(0.1 * f, txt), lambda: t.arret)
            src = morceau
            if essai:
                src = os.path.join(tempfile.mkdtemp(prefix="philcut-essai-chant-"), "essai.wav")
                moteur.lancer(["-y", "-v", "error", "-ss", str(depart), "-i", morceau, "-t", "20", "-ac", "2", "-ar", "44100", src])
            return LL.chanter_avec_ma_voix(src, ref, sortie, cfg, demi, garder, params, t.avancer, lambda: t.arret, pas=pas, modele=modele)
        self._demarrer(Tache(faire, _("Chanter avec ma voix")), lambda r, e: self._fini(r, e, essai))

    def _demarrer(self, tache, fin):
        self.tache = tache
        self.taches.append(self.tache)
        self.tache.lier(self)
        self.tache.progression.connect(self._avance)
        self.tache.fini.connect(fin)
        self._t0 = time.monotonic()
        self.barre.setValue(0)
        self.barre.show()
        self.b_arreter.show()
        self._vider_actions()
        self.etat.setText(_("Préparation…"))
        self._ajuster()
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
        self._action("▶ " + _("Écouter"), lambda: self.ecouter())
        from . import table_voix as TV
        if TV.possible(r):                                 # 1.4.217 (Philippe, 27/12) : la voix se peaufine avant d'être gardée
            b = self._action(_("🎚 Peaufiner…"), lambda: self.peaufiner())
            b.setToolTip(_("Une table de mixage : voix, musique, corps, aigu, écho… en direct pendant l'écoute"))
        if not essai and self.utiliser:
            self._action(self.libelle_utiliser, self._utiliser)
        # 1.4.215 (Philippe, 27/12 : « comment récupérer de cette fenêtre de test ») : un essai aussi s'enregistre, et la voix sans la musique
        self._action(_("Enregistrer sous…"), lambda: self._enregistrer())
        if os.path.exists(LL.pistes_de(r)["voix"]):
            b = self._action(_("Enregistrer la voix seule…"), lambda: self._enregistrer(LL.pistes_de(self.resultat)["voix"]))
            b.setToolTip(_("La voix refaite, sans la musique"))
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
        self._ajuster()
        return b

    def ecouter(self, chemin=None):
        """Le résultat, ou le morceau, ou la voix ; un second clic met en pause."""
        chemin = chemin or self.resultat
        if not chemin or not os.path.exists(chemin):
            return
        if hasattr(self, "_test_ecoute"):
            self._test_ecoute(chemin)
            return
        from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
        if self.lecteur is None:
            self.lecteur, self._sortie = QMediaPlayer(self), QAudioOutput(self)
            self.lecteur.setAudioOutput(self._sortie)
        if self.lecteur.playbackState() == QMediaPlayer.PlayingState and self.lecteur.source() == QUrl.fromLocalFile(chemin):
            self.lecteur.pause()
            return
        if self.lecteur.source() != QUrl.fromLocalFile(chemin):
            self.lecteur.setSource(QUrl.fromLocalFile(chemin))
        self.lecteur.play()

    def peaufiner(self):
        if self.lecteur is not None:
            self.lecteur.stop()
        from . import dialogues_table_voix as DT
        essai = " essai ma voix " in os.path.basename(self.resultat)
        DT.ouvrir(self, self.params, self.resultat, ecarts=self.ecarts, nom_variante=self.nom_variante,
                  utiliser=None if essai or not self.utiliser else self.utiliser, libelle_utiliser=self.libelle_utiliser)

    def _utiliser(self):
        if self.lecteur is not None:
            self.lecteur.stop()
        self.utiliser(self.resultat)
        self.etat.setText(_("✓ Morceau avec votre voix utilisé (Annuler pour revenir à l'ancien)."))

    def _enregistrer(self, chemin=None):
        from .dialogues_creatif import enregistrer_copie
        c = enregistrer_copie(self, chemin or self.resultat, self.params)
        if c:
            self.etat.setText(_("✓ Copie enregistrée : {f}", f=c))

    def closeEvent(self, e):
        if self.lecteur is not None:
            self.lecteur.stop()
        super().closeEvent(e)
