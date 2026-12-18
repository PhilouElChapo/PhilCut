"""1.4.151 — fenêtre « Reel d'après ma voix » (voir reel_voix.py)."""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
                               QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from . import reel_voix as RV
from .dialogues_reel_face import LANGUES
from .langue import _
from .taches import Tache, texte_erreur

COLONNES = ("temps", "genre", "texte", "plan")
SONS = _("Sons et vidéos (*.wav *.mp3 *.m4a *.aac *.ogg *.flac *.opus *.mp4 *.mov *.m4v *.mkv *.webm)")


class DialogueReelVoix(QDialog):
    """Une voix off → un reel documentaire monté dans un nouveau projet ; chaque retouche donne une nouvelle version."""

    def __init__(self, fenetre, params, ed=None):
        super().__init__(fenetre)
        self.setWindowTitle(_("Reel d'après ma voix"))
        self.fenetre, self.params, self.ed = fenetre, params, ed
        self.setWindowModality(Qt.NonModal)
        self.prep = None
        self.plans = []
        self.reglages = {}
        self.version = 0
        self.tache = None
        self.rushes = []
        self.photo = ""
        lay = QVBoxLayout(self)
        lb = QLabel(_("Une voix off (un son, un mémo vocal ou une vidéo où vous parlez) devient un reel documentaire : blancs "
                      "et respirations coupés, plans dans des cadres de verre, grille qui défile pendant les énumérations, "
                      "pages machine à écrire, grand mot et cartes, présentateur dans une vieille télévision, bruitages. "
                      "Tout arrive dans un nouveau projet, modifiable à la main ; chaque retouche fait une nouvelle version."))
        lb.setWordWrap(True)
        lay.addWidget(lb)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Voix")))
        self.c_voix = QComboBox()
        for m in (ed.projet.medias if ed else []):
            if m.get("genre") in ("audio", "video") and os.path.exists(m.get("chemin", "")):
                self.c_voix.addItem(m.get("nom", ""), m["chemin"])
        self.c_voix.addItem(_("Choisir un fichier…"), "")
        self.c_voix.activated.connect(self._choisir_voix)
        self.c_voix.currentIndexChanged.connect(lambda i: self._maj())
        h.addWidget(self.c_voix, 1)
        self.b_micro = QPushButton(_("● Enregistrer…"))      # 1.4.152 (Philippe, 16/12) : la voix dite au micro, ici
        self.b_micro.setToolTip(_("Dire la voix off au micro : vumètre, amélioration (débruitage, « s » adoucis, niveau), "
                                  "écoute avant / après ; la prise est choisie pour le reel."))
        self.b_micro.clicked.connect(lambda: self.enregistrer())
        h.addWidget(self.b_micro)
        self.b_camera = QPushButton(_("● Me filmer…"))
        self.b_camera.setToolTip(_("Se filmer avec la caméra de l'ordinateur : la vidéo sert de voix et de présentateur dans la "
                                   "vieille télévision (« Ma vidéo »)."))
        self.b_camera.clicked.connect(lambda: self.filmer())
        h.addWidget(self.b_camera)
        self.b_nettoyer = QPushButton(_("Nettoyer le son…"))
        self.b_nettoyer.setToolTip(_("Ouvre la voix dans l'Atelier son (débruiter, souffle, « s », spectre, niveau…) ; le son "
                                     "retouché remplace la voix pour le reel, le fichier d'origine ne change pas."))
        self.b_nettoyer.clicked.connect(lambda: self.nettoyer())
        h.addWidget(self.b_nettoyer)
        h.addWidget(QLabel(_("Langue")))
        self.c_langue = QComboBox()
        for k, n in LANGUES:
            self.c_langue.addItem(n, k)
        h.addWidget(self.c_langue)
        h.addWidget(QLabel(_("Format")))
        self.c_format = QComboBox()
        self.c_format.addItem(_("Vertical 9:16 (reel, short)"), "9:16")
        self.c_format.addItem(_("Horizontal 16:9 (YouTube)"), "16:9")
        h.addWidget(self.c_format)
        lay.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Présentateur")))
        self.c_hote = QComboBox()
        self.c_hote.addItem(_("Aucun"), "aucun")
        self.c_hote.addItem(_("Ma vidéo (la voix vient d'une vidéo où je parle, gratuit)"), "video")
        self.c_hote.addItem(_("Une photo qui parle (lèvres par l'IA, payant)"), "photo")
        self.c_hote.currentIndexChanged.connect(lambda i: self._maj())
        h.addWidget(self.c_hote, 1)
        self.b_photo = QPushButton(_("Photo…"))
        self.b_photo.clicked.connect(self._choisir_photo)
        h.addWidget(self.b_photo)
        self.x_accord = QCheckBox(_("C'est moi, ou cette personne a donné son accord"))
        self.x_accord.toggled.connect(lambda v: self._maj())
        h.addWidget(self.x_accord)
        lay.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Musique")))
        self.c_musique = QComboBox()
        self.c_musique.addItem(_("Sans musique"), "")
        for m in (ed.projet.medias if ed else []):
            if m.get("genre") == "audio" and os.path.exists(m.get("chemin", "")):
                self.c_musique.addItem(m.get("nom", ""), m["chemin"])
        self.c_musique.addItem(_("Choisir un fichier…"), "?")
        self.c_musique.activated.connect(self._choisir_musique)
        h.addWidget(self.c_musique, 1)
        h.addWidget(QLabel(_("Style en plus")))
        self.e_style = QLineEdit()
        self.e_style.setPlaceholderText(_("facultatif, ex. : plus de pages, couleur pour les avions"))
        h.addWidget(self.e_style, 2)
        lay.addLayout(h)
        h = QHBoxLayout()
        h.addWidget(QLabel(_("Images des plans :")))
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
        self.b_monter = QPushButton(_("3. Chercher, rendre et monter"))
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
        self.table.setHorizontalHeaderLabels([_("Temps"), _("On voit"), _("Texte"), _("Image cherchée")])
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setMinimumHeight(220)
        self.table.itemChanged.connect(self._modifie)
        lay.addWidget(self.table, 1)
        h = QHBoxLayout()
        self.e_retouche = QLineEdit()
        self.e_retouche.setPlaceholderText(_("Retouche en une phrase : « moins de pages », « textes 25 % plus grands »…"))
        h.addWidget(self.e_retouche, 1)
        self.b_retouche = QPushButton(_("Retoucher (nouvelle version)"))
        self.b_retouche.clicked.connect(lambda: self.retoucher())
        h.addWidget(self.b_retouche)
        lay.addLayout(h)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        lay.addWidget(self.etat)
        self.resize(960, 660)
        self._maj()

    # ---------------------------------------------------------------- outils
    def _hote(self):
        return self.c_hote.currentData()

    def _hote_ok(self):
        h = self._hote()
        if h == "video":
            return bool(self.prep and self.prep.get("video"))
        return h == "photo" and bool(self.photo) and self.x_accord.isChecked()

    def _maj(self):
        libre = self.tache is None
        self.b_arreter.setVisible(not libre)
        photo = self._hote() == "photo"
        self.b_photo.setVisible(photo)
        self.x_accord.setVisible(photo)
        self.b_preparer.setEnabled(libre)
        voix = self.c_voix.currentData() or ""
        self.b_micro.setEnabled(libre)
        self.b_camera.setEnabled(libre)
        self.b_nettoyer.setEnabled(libre and bool(voix) and not _est_video(voix))
        self.b_nettoyer.setToolTip(self.b_nettoyer.toolTip() if not _est_video(voix) else
                                   _("L'Atelier son retouche un son ; pour une vidéo, enregistrez plutôt la voix au micro."))
        self.b_plan.setEnabled(libre and self.prep is not None)
        self.b_monter.setEnabled(libre and bool(self.plans))
        self.b_retouche.setEnabled(libre and self.version > 0)

    def _choisir_voix(self, i=None):
        if self.c_voix.currentData():
            return
        from .widgets import ouvrir_fichier
        ch = ouvrir_fichier(self, _("Voix off"), SONS, "sons", self.params)
        if ch:
            self.c_voix.insertItem(0, os.path.basename(ch), ch)
            self.c_voix.setCurrentIndex(0)

    def _prendre_voix(self, chemin, nom=None):
        """Met `chemin` en tête de la liste des voix, choisi ; la préparation d'avant ne vaut plus."""
        self.c_voix.insertItem(0, nom or os.path.basename(chemin), chemin)
        self.c_voix.setCurrentIndex(0)
        self.prep = None
        self.plans = []
        self._remplir_table()
        self._maj()

    def enregistrer(self, dialogue=None):
        """La voix off dite au micro (fenêtre « Enregistrer une voix off ») ; l'amélioration choisie est appliquée au
        fichier (le reel travaille sur le son lui-même)."""
        from .dialogues_voix import DialogueEnregistrement
        from PySide6.QtWidgets import QDialogButtonBox
        d = dialogue or DialogueEnregistrement(self, self.params, 0.0, None)
        self._dlg_micro = d
        d.setWindowTitle(_("Enregistrer la voix off du reel"))
        d.bb.button(QDialogButtonBox.Ok).setText(_("Utiliser pour le reel"))
        if dialogue is None and d.exec() != QDialog.Accepted:
            return None
        if not (d.chemin and os.path.exists(d.chemin)):
            return None
        return self.utiliser_prise(d.chemin, list(d.effets or []), getattr(d, "_apres", None))

    def utiliser_prise(self, prise, effets, ecoute=None):
        """La prise devient la voix du reel ; avec une amélioration, le son amélioré est écrit à côté (l'écoute
        « Après » déjà calculée est reprise quand elle correspond)."""
        from . import voix as V
        if not effets:
            self._prendre_voix(prise, _("Prise au micro — {n}", n=os.path.basename(prise)))
            return prise
        sortie = os.path.splitext(prise)[0] + "_reel.wav"
        if ecoute and os.path.exists(ecoute) and os.path.getmtime(ecoute) >= os.path.getmtime(prise):
            import shutil
            shutil.copyfile(ecoute, sortie)
            self._prendre_voix(sortie, _("Prise au micro, améliorée — {n}", n=os.path.basename(sortie)))
            return sortie

        def fin(r):
            self._prendre_voix(r, _("Prise au micro, améliorée — {n}", n=os.path.basename(r)))
            self.etat.setText(_("Voix enregistrée et améliorée. Ecoutez-la au besoin dans « Nettoyer le son… », puis étape 1."))
        return self._lancer(lambda t: V.rendu_ecoute(prise, effets, sortie, progression=t.avancer, arret=lambda: t.arret),
                            _("Amélioration de la voix"), fin)

    def filmer(self, dialogue=None):
        """Se filmer avec la caméra de l'ordinateur ; la prise devient la voix et le présentateur (« Ma vidéo »)."""
        from .dialogues_camera import DialogueCamera, prise_pour_reel
        d = dialogue or DialogueCamera(self, self.params, _("Me filmer pour le reel"))
        if dialogue is None and d.exec() != QDialog.Accepted:
            return None
        if not (d.chemin and os.path.exists(d.chemin)):
            return None

        def pret(chemin):
            self._prendre_voix(chemin, _("Prise caméra — {n}", n=os.path.basename(chemin)))
            self.c_hote.setCurrentIndex(max(0, self.c_hote.findData("video")))
            self.etat.setText(_("Prise caméra choisie : elle sert de voix et de présentateur. Etape 1 : préparer."))
        return prise_pour_reel(self, d.chemin, list(d.effets or []), pret, self.etat.setText)

    def nettoyer(self, ouvrir=None):
        """La voix choisie dans l'Atelier son ; le son gardé remplace la voix du reel."""
        chemin = self.c_voix.currentData()
        if not chemin or not os.path.exists(chemin) or _est_video(chemin):
            return None
        from .dialogues_atelier_son import DialogueAtelierSon, Hote
        h = Hote()
        h.titre = _("Voix du reel")
        h.garder = lambda r: self._prendre_voix(r, _("Voix nettoyée — {n}", n=os.path.basename(r)))
        d = (ouvrir or DialogueAtelierSon)(self, chemin, h, dossier_sortie=os.path.dirname(chemin))
        if ouvrir is None:
            d.exec()
        return d

    def _choisir_musique(self, i=None):
        if self.c_musique.currentData() != "?":
            return
        from .widgets import ouvrir_fichier
        ch = ouvrir_fichier(self, _("Musique"), _("Sons (*.wav *.mp3 *.m4a *.aac *.ogg *.flac)"), "sons", self.params)
        if ch:
            self.c_musique.insertItem(1, os.path.basename(ch), ch)
            self.c_musique.setCurrentIndex(1)
        else:
            self.c_musique.setCurrentIndex(0)

    def _choisir_photo(self):
        from .widgets import ouvrir_fichier
        ch = ouvrir_fichier(self, _("Photo du présentateur"), _("Images (*.png *.jpg *.jpeg *.webp)"), "images", self.params)
        if ch:
            self.photo = ch
            self.b_photo.setText(os.path.basename(ch)[:24])
        self._maj()

    def _dossier(self):
        src = (self.prep or {}).get("source") or self.c_voix.currentData() or ""
        base = os.path.splitext(os.path.basename(src))[0] or "voix"
        return os.path.join(os.path.dirname(src) or os.path.expanduser("~"), f"{base}_reel_voix")

    def _lancer(self, fonction, titre, fin):
        """Calcul de fond ; 1.4.154 (Philippe, 16/12 22h36 : boutons restés grisés pendant l'amélioration de la voix,
        impossible de recommencer) : l'avancement est toujours affiché et « ■ Arrêter » rend la main tout de suite."""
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
        lignes = RV.tableau(self.plans)
        self.table.setRowCount(len(lignes))
        for r, l in enumerate(lignes):
            g = self.plans[r]["genre"]
            for c, k in enumerate(COLONNES):
                it = QTableWidgetItem(l[k])
                if k in ("temps", "genre") or (k == "plan" and g not in ("plan", "cartes")) or (k == "texte" and g == "hote"):
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(r, c, it)
        self.table.blockSignals(False)

    def _modifie(self, it):
        RV.modifier(self.plans[it.row()], COLONNES[it.column()], it.text())

    # ---------------------------------------------------------------- étapes
    def preparer(self, transcrire=None):
        chemin = self.c_voix.currentData()
        if not chemin or not os.path.exists(chemin):
            self.etat.setText(_("Choisissez la voix off (un son ou une vidéo où vous parlez)."))
            return None
        params, langue = self.params, self.c_langue.currentData() or None
        dossier = os.path.join(os.path.dirname(chemin), os.path.splitext(os.path.basename(chemin))[0] + "_reel_voix")

        def fin(prep):
            self.prep = prep
            self.plans = []
            self._remplir_table()
            if self._hote() == "video" and not prep.get("video"):
                self.c_hote.setCurrentIndex(0)
            self.etat.setText(_("Prêt : {a} s → {b} s ({c} s de blancs, respirations, « euh » et faux départs coupés). Etape "
                                "2 : proposer le montage.", a=f"{prep['avant']:.1f}", b=f"{prep['apres']:.1f}",
                                c=f"{prep['coupe']:.1f}"))
        return self._lancer(lambda t: RV.preparer(chemin, params, dossier, langue, lambda f, x="": t.avancer(f, x),
                                                   lambda: t.arret, transcrire), _("Préparation"), fin)

    def proposer(self, demander=None):
        if not self.prep:
            return None
        from . import ia
        if self._hote() == "photo" and not (self.photo and self.x_accord.isChecked()):
            self.etat.setText(_("Pour une photo qui parle : choisissez la photo et cochez l'accord (vous-même, ou une "
                                "personne d'accord ; jamais une personne connue)."))
            return None
        rushes = []
        if self.x_rushes.isChecked() and self.ed is not None:
            rushes = RF_rushes(self.ed.projet, self.params, self.prep.get("source"))
        self.rushes = rushes
        hote_ok = self._hote_ok()
        if demander is None and ia.disponible(self.params) and not getattr(self, "_test_oui", False):
            if not ia.confirmer_cout(self, self.params, len(RV.demande_plan(self.prep, rushes, hote_ok)) // 3, 0,
                                     _("le plan du reel")):
                return None
        params, prep, style = self.params, self.prep, self.e_style.text().strip()
        pexels, ia_ok = self.x_pexels.isChecked(), self.x_ia.isChecked()

        def fin(res):
            plans, comment = res
            for p in plans:                              # les sources décochées sont remplacées
                q = p.get("plan")
                if q and q["source"] == "ia" and not ia_ok:
                    q["source"] = "pexels" if pexels else "rush"
                if q and q["source"] == "pexels" and not pexels:
                    q["source"] = "ia" if ia_ok else "rush"
            self.plans = plans
            self._remplir_table()
            self.etat.setText(_("{k} plans proposés ({c}). Corrigez les textes et les images cherchées dans le tableau, puis "
                                "étape 3.", k=len(plans), c=_("par l'IA") if comment == "ia" else _("par des règles simples"))
                              + " " + self._texte_devis())
            self._maj()
        return self._lancer(lambda t: RV.planifier(prep, params, rushes, hote_ok, style, demander), _("Plan du reel"), fin)

    def _texte_devis(self):
        n, prix, nom, s_hote, prix_hote = RV.devis(self.plans, self.params, self.x_ia.isChecked(), self._hote())
        out = []
        if n:
            out.append(_("{n} plan(s) à générer par l'IA : environ {p} $ ({m}).", n=n, p=f"{prix:.2f}", m=nom))
        if prix_hote:
            out.append(_("Présentateur ({s} s, lèvres par l'IA) : environ {p} $.", s=f"{s_hote:.0f}", p=f"{prix_hote:.2f}"))
        return " ".join(out)

    def monter(self, echelle=1.0, outils=None):
        if not self.plans:
            return None
        ia_ok, hote = self.x_ia.isChecked(), self._hote()
        devis = self._texte_devis()
        if devis and not getattr(self, "_test_oui", False):
            if QMessageBox.question(self, _("Reel d'après ma voix"), devis + "\n" + _("Facturé sur votre compte. Continuer ?")) \
                    != QMessageBox.Yes:
                return None
        from .projet import Projet
        params, plans, rushes, prep = self.params, self.plans, self.rushes, self.prep
        format_ = self.c_format.currentData()
        dossier = self._dossier()
        self.version += 1
        nom = _("Reel voix — {n}", n=os.path.splitext(os.path.basename(prep.get("source", "")))[0]) + f" v{self.version}"
        reglages = dict(self.reglages)
        reglages["musique"] = self.c_musique.currentData() if self.c_musique.currentData() not in ("", "?") else ""
        photo = self.photo if self.x_accord.isChecked() else ""
        outils = outils or {}

        def travail(t):
            av = lambda a, b: (lambda f, x="": t.avancer(a + (b - a) * f, x))
            remarques = RV.sourcer(plans, params, rushes, os.path.join(dossier, "images"), ia_ok, format_, av(0.0, 0.35),
                                   lambda: t.arret, **outils.get("sourcer", {}))
            RV.hotes(plans, prep, hote, params, dossier, photo, av(0.35, 0.5), lambda: t.arret, outils.get("levres"))
            RV.rendre(plans, dossier, format_, echelle, av(0.5, 0.97), lambda: t.arret)
            projet = Projet(nom, format_)
            res = RV.construire(projet, prep, plans, reglages)
            return projet, res, remarques

        def fin(res):
            projet, resume, remarques = res
            self.projet_reel = projet
            self._remplir_table()
            if self.fenetre is not None and hasattr(self.fenetre, "ajouter_onglet"):
                ed = self.fenetre.ajouter_onglet(projet)
                self.ed_reel = ed
                self.b_animations.setEnabled(ed is not None and hasattr(ed, "serie_animations"))
                if ed is not None and hasattr(ed, "rafraichir"):
                    ed.rafraichir()
            self.etat.setText(_("✓ Version {v} montée dans un nouvel onglet : {d} s, {k} plans, {t} textes, {s} bruitages. Tout "
                                "se retouche à la main, ou par une phrase ci-dessus.", v=self.version, d=f"{resume['duree']:.1f}",
                                k=resume["plans"], t=resume["textes"], s=resume["sons"])
                              + ("\n" + "\n".join(remarques[:5]) if remarques else ""))
        return self._lancer(travail, _("Montage du reel"), fin)

    def retoucher(self, demander=None):
        remarque = self.e_retouche.text().strip()
        if not remarque or not self.plans:
            return None
        from . import ia
        if demander is None and not ia.disponible(self.params):
            self.etat.setText(_("La retouche en une phrase demande une IA en ligne (« Mes clefs IA ») ; sinon, corrigez le "
                                "tableau ou le montage à la main."))
            return None
        params, prep, plans, reglages, hote_ok = self.params, self.prep, RV.copie(self.plans), dict(self.reglages), self._hote_ok()

        def fin(res):
            self.plans, self.reglages = res
            self._remplir_table()
            self.e_retouche.clear()
            self.monter()
        return self._lancer(lambda t: RV.retoucher(plans, reglages, remarque, prep, params, hote_ok, demander), _("Retouche"),
                            fin)


def _est_video(chemin):
    return chemin.lower().endswith((".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi"))


def RF_rushes(projet, params, source):
    """Les rushes du projet ouvert (sauf la voix elle-même) et de la bibliothèque de plans."""
    from . import reel_face as RF
    m = next((x for x in projet.medias if x.get("chemin") == source), None)
    return RF.rushes_disponibles(projet, params, m["id"] if m else "")
