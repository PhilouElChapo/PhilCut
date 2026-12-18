"""1.4.150 — fenêtre « Reel face caméra » (voir reel_face.py)."""
import copy
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from . import reel_face as RF
from .langue import _
from .taches import Tache, texte_erreur

LANGUES = (("", _("Détectée")), ("fr", _("Français")), ("en", _("Anglais")), ("es", _("Espagnol")), ("de", _("Allemand")),
           ("it", _("Italien")))
COLONNES = ("temps", "visuel", "grand", "accent", "plan")


class DialogueReelFace(QDialog):
    """Une vidéo face caméra → un reel 9:16 monté dans un nouveau projet ; chaque retouche donne une nouvelle version."""

    def __init__(self, fenetre, params, ed=None):
        super().__init__(fenetre)
        self.setWindowTitle(_("Reel face caméra"))
        self.fenetre, self.params, self.ed = fenetre, params, ed
        self.setWindowModality(Qt.NonModal)
        self.base = None            # le projet du reel juste après la préparation (présentateur coupé)
        self.media_id = None
        self.prep = None
        self.beats = []
        self.reglages = {}
        self.version = 0
        self.tache = None
        self.rushes = []
        lay = QVBoxLayout(self)
        lb = QLabel(_("Une vidéo où vous parlez face caméra devient un reel vertical : blancs et « euh » coupés, son au niveau "
                      "des réseaux, grands mots, accents, sous-titres mot à mot, plans de coupe (vos rushes, Pexels gratuit, ou "
                      "l'IA si rien d'autre ne convient), écrans partagés. Tout arrive dans un nouveau projet 9:16, modifiable "
                      "à la main ; chaque retouche fait une nouvelle version."))
        lb.setWordWrap(True)
        lay.addWidget(lb)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Vidéo")))
        self.c_video = QComboBox()
        for m in (ed.projet.medias if ed else []):
            if m.get("genre") == "video" and os.path.exists(m.get("chemin", "")):
                self.c_video.addItem(m.get("nom", ""), m["chemin"])
        self.c_video.addItem(_("Choisir un fichier…"), "")
        self.c_video.activated.connect(self._choisir_fichier)
        h.addWidget(self.c_video, 1)
        self.b_camera = QPushButton(_("● Me filmer…"))      # 1.4.152 (Philippe, 16/12) : caméra de l'ordinateur
        self.b_camera.setToolTip(_("Se filmer avec la caméra de l'ordinateur ; la prise devient la vidéo du reel."))
        self.b_camera.clicked.connect(lambda: self.filmer())
        h.addWidget(self.b_camera)
        h.addWidget(QLabel(_("Langue")))
        self.c_langue = QComboBox()
        for k, n in LANGUES:
            self.c_langue.addItem(n, k)
        h.addWidget(self.c_langue)
        lay.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Appel à la fin")))
        self.e_appel = QLineEdit()
        self.e_appel.setPlaceholderText(_("ex. : Abonnez-vous ! / Commentez AVION"))
        h.addWidget(self.e_appel, 1)
        lay.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Style en plus")))
        self.e_style = QLineEdit()
        self.e_style.setPlaceholderText(_("facultatif, ex. : plus d'écrans partagés, garder les couleurs des avions"))
        h.addWidget(self.e_style, 1)
        lay.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Plans de coupe :")))
        self.x_rushes = QCheckBox(_("mes rushes"))
        self.x_pexels = QCheckBox(_("Pexels (gratuit)"))
        self.x_ia = QCheckBox(_("vidéo IA (payante, prix demandé)"))
        for x in (self.x_rushes, self.x_pexels, self.x_ia):
            x.setChecked(True)
            h.addWidget(x)
        h.addStretch(1)
        lay.addLayout(h)
        h = QHBoxLayout()
        self.b_preparer = QPushButton(_("1. Préparer (transcrire, couper)"))
        self.b_preparer.clicked.connect(lambda: self.preparer())
        self.b_plan = QPushButton(_("2. Proposer le montage"))
        self.b_plan.clicked.connect(lambda: self.proposer())
        self.b_monter = QPushButton(_("3. Chercher les plans et monter"))
        self.b_monter.clicked.connect(lambda: self.monter())
        self.b_arreter = QPushButton(_("■ Arrêter"))
        self.b_arreter.clicked.connect(lambda: self.arreter())
        self.b_arreter.hide()
        # 1.4.156 (Philippe, 18/12) : la série d'animations explicatives, sur le reel qui vient d'être monté
        self.b_animations = QPushButton(_("4. Ajouter les animations explicatives…"))
        self.b_animations.setToolTip(_("Ouvre « Animations explicatives (série) » sur le reel monté : cartes de chapitre, chiffres, "
                                       "listes, d'après ce qui est dit ; la première pour accord, puis les autres."))
        self.b_animations.clicked.connect(lambda: self.animations())
        self.b_animations.setEnabled(False)
        self.ed_reel = None
        for b in (self.b_preparer, self.b_plan, self.b_monter, self.b_animations, self.b_arreter):
            h.addWidget(b)
        lay.addLayout(h)
        self.table = QTableWidget(0, len(COLONNES))
        self.table.setHorizontalHeaderLabels([_("Temps"), _("On voit"), _("Grand mot"), _("Accent"), _("Plan de coupe")])
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.Stretch)
        self.table.setMinimumHeight(220)
        self.table.itemChanged.connect(self._modifie)
        lay.addWidget(self.table, 1)
        h = QHBoxLayout()
        self.e_retouche = QLineEdit()
        self.e_retouche.setPlaceholderText(_("Retouche en une phrase : « 15 % plus serré », « grands mots 25 % plus grands »…"))
        h.addWidget(self.e_retouche, 1)
        self.b_retouche = QPushButton(_("Retoucher (nouvelle version)"))
        self.b_retouche.clicked.connect(lambda: self.retoucher())
        h.addWidget(self.b_retouche)
        lay.addLayout(h)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        lay.addWidget(self.etat)
        self.resize(900, 620)
        self._maj()

    # ---------------------------------------------------------------- outils
    def _maj(self):
        libre = self.tache is None
        self.b_arreter.setVisible(not libre)
        self.b_preparer.setEnabled(libre)
        self.b_plan.setEnabled(libre and self.prep is not None)
        self.b_monter.setEnabled(libre and bool(self.beats))
        self.b_retouche.setEnabled(libre and self.version > 0)

    def filmer(self, dialogue=None):
        """Se filmer avec la caméra de l'ordinateur ; la prise (voix améliorée si demandé) devient la vidéo du reel."""
        from .dialogues_camera import DialogueCamera, prise_pour_reel
        d = dialogue or DialogueCamera(self, self.params, _("Me filmer pour le reel"))
        if dialogue is None and d.exec() != QDialog.Accepted:
            return None
        if not (d.chemin and os.path.exists(d.chemin)):
            return None

        def pret(chemin):
            self.c_video.insertItem(0, _("Prise caméra — {n}", n=os.path.basename(chemin)), chemin)
            self.c_video.setCurrentIndex(0)
            self.etat.setText(_("Prise caméra choisie. Etape 1 : préparer."))
        return prise_pour_reel(self, d.chemin, list(d.effets or []), pret, self.etat.setText)

    def _choisir_fichier(self, i=None):
        if self.c_video.currentData():
            return
        from .widgets import ouvrir_fichier
        ch = ouvrir_fichier(self, _("Vidéo face caméra"), _("Vidéos (*.mp4 *.mov *.m4v *.mkv *.webm)"), "videos", self.params)
        if ch:
            self.c_video.insertItem(0, os.path.basename(ch), ch)
            self.c_video.setCurrentIndex(0)

    def _lancer(self, fonction, titre, fin):
        """Calcul de fond ; 1.4.154 (comme le Reel d'après ma voix) : l'avancement est toujours affiché et « ■ Arrêter »
        rend la main tout de suite."""
        self._gen = getattr(self, "_gen", 0) + 1
        n = self._gen
        self.tache = Tache(fonction, titre)
        self.etat.setText(f"{titre}…")
        self.tache.progression.connect(
            lambda f, t: n == self._gen and self.etat.setText(f"{titre} — {int(f * 100)} % {t or ''}"), Qt.QueuedConnection)

        def fini(res, e):
            if n != self._gen:                   # arrêtée entre-temps : le résultat est ignoré
                return
            self.tache = None
            self._maj()
            if e is not None:
                if not isinstance(e, InterruptedError):
                    self.etat.setText(_("✕ {e}", e=texte_erreur(e)))
                return
            fin(res)
        self.tache.fini.connect(fini, Qt.QueuedConnection)
        self.tache.start()
        self._maj()
        return self.tache

    def animations(self):
        """La série d'animations explicatives sur le reel monté (son onglet)."""
        ed = self.ed_reel
        if ed is None or not hasattr(ed, "serie_animations"):
            return None
        return ed.serie_animations()

    def arreter(self):
        """Rend la main tout de suite ; le calcul en cours s'arrête dès qu'il le peut et son résultat est ignoré."""
        if self.tache is not None:
            self.tache.arret = True
        self._gen = getattr(self, "_gen", 0) + 1
        self.tache = None
        self._maj()
        self.etat.setText(_("■ Arrêté. Vous pouvez recommencer."))

    def _remplir_table(self):
        self.table.blockSignals(True)
        lignes = RF.tableau(self.beats)
        self.table.setRowCount(len(lignes))
        for r, l in enumerate(lignes):
            for c, k in enumerate(COLONNES):
                it = QTableWidgetItem(l[k])
                if k in ("temps", "visuel"):
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(r, c, it)
        self.table.blockSignals(False)

    def _modifie(self, it):
        b = self.beats[it.row()]
        k = COLONNES[it.column()]
        t = it.text().strip()
        if k == "grand":
            b["grand"] = t.upper()
        elif k == "accent":
            b["accent"] = t
        elif k == "plan" and b.get("plan") is not None:
            b["plan"]["consigne" if b["plan"].get("source") == "ia" else "recherche"] = t
            b["plan"].pop("fichier", None)

    # ---------------------------------------------------------------- étapes
    def preparer(self):
        chemin = self.c_video.currentData()
        if not chemin or not os.path.exists(chemin):
            self.etat.setText(_("Choisissez la vidéo où vous parlez face caméra."))
            return None
        from .projet import Projet
        projet = Projet(_("Reel — {n}", n=os.path.splitext(os.path.basename(chemin))[0]), "9:16")
        m = projet.ajouter_media(chemin)
        params, langue = self.params, self.c_langue.currentData() or None

        def fin(prep):
            self.base, self.media_id, self.prep = projet, m["id"], prep
            self.etat.setText(_("Prêt : {a} s → {b} s ({c} s de blancs, « euh » et faux départs coupés). Etape 2 : proposer le "
                                "montage.", a=f"{prep['avant']:.1f}", b=f"{prep['apres']:.1f}", c=f"{prep['coupe']:.1f}"))
        return self._lancer(lambda t: RF.preparer(projet, m["id"], params, langue, lambda f, x="": t.avancer(f, x),
                                                   lambda: t.arret), _("Préparation"), fin)

    def proposer(self, demander=None):
        if not self.prep:
            return None
        from . import ia
        self.rushes = RF.rushes_disponibles(self.base, self.params, self.media_id) if self.x_rushes.isChecked() else []
        if demander is None and ia.disponible(self.params) and not getattr(self, "_test_oui", False):
            if not ia.confirmer_cout(self, self.params, len(RF.demande_plan(self.prep, self.rushes)) // 3, 0,
                                     _("le plan du reel")):
                return None
        params, prep, rushes = self.params, self.prep, self.rushes
        appel, style = self.e_appel.text().strip(), self.e_style.text().strip()
        pexels, ia_ok = self.x_pexels.isChecked(), self.x_ia.isChecked()

        def fin(res):
            beats, comment = res
            for b in beats:                              # les sources décochées sont remplacées
                p = b.get("plan")
                if p and p["source"] == "ia" and not ia_ok:
                    p["source"] = "pexels" if pexels else "rush"
                if p and p["source"] == "pexels" and not pexels:
                    p["source"] = "ia" if ia_ok else "rush"
            self.beats = beats
            self._remplir_table()
            n, prix, nom = RF.devis(beats, params, ia_ok)
            self.etat.setText(_("{k} temps forts proposés ({c}). Corrigez les grands mots, accents et plans dans le tableau, "
                                "puis étape 3.", k=len(beats), c=_("par l'IA") if comment == "ia" else _("par des règles simples"))
                              + (" " + _("{n} plan(s) à générer par l'IA : environ {p} $ ({m}).", n=n, p=f"{prix:.2f}", m=nom)
                                 if n else ""))
        return self._lancer(lambda t: RF.planifier(prep, params, rushes, appel, style, demander), _("Plan du reel"), fin)

    def monter(self, retouche=False):
        if not self.beats:
            return None
        ia_ok = self.x_ia.isChecked()
        n, prix, nom = RF.devis([b for b in self.beats if not (b.get("plan") or {}).get("fichier")], self.params, ia_ok)
        if n and not getattr(self, "_test_oui", False):
            if QMessageBox.question(self, _("Reel face caméra"), _("{n} plan(s) de coupe à générer par l'IA ({m}) : environ {p} $, "
                                                                     "facturés sur votre compte. Continuer ?", n=n, m=nom,
                                                                     p=f"{prix:.2f}")) != QMessageBox.Yes:
                return None
        params, beats, rushes = self.params, self.beats, self.rushes
        dossier = os.path.join(os.path.dirname(self.base.media(self.media_id)["chemin"]), "reel_plans")
        projet = copy.deepcopy(self.base)
        self.version += 1
        projet.nom = f"{self.base.nom} v{self.version}"
        prep, reglages, mid = self.prep, dict(self.reglages), self.media_id

        def travail(t):
            remarques = RF.sourcer([b for b in beats if not (b.get("plan") or {}).get("fichier")], params, rushes, dossier,
                                   ia_ok, lambda f, x="": t.avancer(0.9 * f, x), lambda: t.arret)
            res = RF.construire(projet, prep, beats, mid, reglages)
            return res, remarques

        def fin(res):
            resume, remarques = res
            self.projet_reel = projet
            self._remplir_table()
            if self.fenetre is not None and hasattr(self.fenetre, "ajouter_onglet"):
                ed = self.fenetre.ajouter_onglet(projet)
                self.ed_reel = ed
                self.b_animations.setEnabled(ed is not None and hasattr(ed, "serie_animations"))
                if ed is not None and hasattr(ed, "rafraichir"):
                    ed.rafraichir()
            self.etat.setText(_("✓ Version {v} montée dans un nouvel onglet : {d} s, {k} temps forts, {p} plan(s) de coupe, {t} "
                                "textes. Tout se retouche à la main, ou par une phrase ci-dessus.", v=self.version,
                                d=f"{resume['duree']:.1f}", k=resume["temps_forts"], p=resume["plans"], t=resume["textes"])
                              + ("\n" + "\n".join(remarques[:5]) if remarques else ""))
        return self._lancer(travail, _("Montage du reel"), fin)

    def retoucher(self, demander=None):
        remarque = self.e_retouche.text().strip()
        if not remarque or not self.beats:
            return None
        from . import ia
        if demander is None and not ia.disponible(self.params):
            self.etat.setText(_("La retouche en une phrase demande une IA en ligne (« Mes clefs IA ») ; sinon, corrigez le "
                                "tableau ou le montage à la main."))
            return None
        params, prep, beats, reglages = self.params, self.prep, RF.copie(self.beats), dict(self.reglages)

        def fin(res):
            self.beats, self.reglages = res
            self._remplir_table()
            self.e_retouche.clear()
            self.monter()
        return self._lancer(lambda t: RF.retoucher(beats, reglages, remarque, prep, params, demander), _("Retouche"), fin)
